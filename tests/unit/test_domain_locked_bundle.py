"""Regression tests for the domain-locked DEV H3.3 bundle."""

from __future__ import annotations

import importlib.util
import json
import zipfile
from pathlib import Path
from typing import Any

APP_IMAGE = (
    "821656895812.dkr.ecr.us-east-2.amazonaws.com/tpi-dev-app@"
    "sha256:79737222a5901871857f59143c8dc696879b2e88aa740eb7304225ffa4cd9631"
)
CADDY_IMAGE = (
    "821656895812.dkr.ecr.us-east-2.amazonaws.com/tpi-dev-caddy@"
    "sha256:30ace9145a21209f41799d345f4d6f641f0b882478fede76d0e19a575656aaaf"
)
MCP_IMAGE = (
    "821656895812.dkr.ecr.us-east-2.amazonaws.com/tpi-dev-mcp@"
    "sha256:420855b4860e833996c5da06c7d48ca0152dea82ef5d118de6dd969bf4fc993b"
)
RUNTIME_SHA = "43101be7835088f93267bee85b0f11c8bc879867"
EXPECTED_BUNDLE_SHA256 = (
    "650697d8be59e9d0aae1670d9cf4086382653196ca0b0eae25c895d50c76b2ac"  # pragma: allowlist secret
)

DOMAIN_LOCK = {
    "TPI_PUBLIC_SITE_URL": "https://dev.tupensioninteligente.cl/",
    "TPI_PUBLIC_SITE_ADDRESS": "https://dev.tupensioninteligente.cl",
    "TPI_BACKOFFICE_SITE_ADDRESS": "https://backoffice.dev.tupensioninteligente.cl",
    "TPI_ROUTE53_HOSTED_ZONE_ID": "Z07053592LX0W8GJXNI1C",
}


def _load_bundle_module() -> Any:
    spec = importlib.util.spec_from_file_location(
        "build_eb_ecr_bundle", "deployment/build_eb_ecr_bundle.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bundle_builder = _load_bundle_module()


def _build(tmp_path: Path) -> tuple[Path, dict[str, Any], str]:
    output = tmp_path / "tpi-dev-ecr-43101be-domainlocked.zip"
    bundle, manifest_path = bundle_builder.build_domain_locked_bundle(
        template=Path("deployment/aws/docker-compose.domainlocked.yml"),
        output=output,
        app_image=APP_IMAGE,
        caddy_image=CADDY_IMAGE,
        runtime_git_sha=RUNTIME_SHA,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    with zipfile.ZipFile(bundle) as archive:
        compose = archive.read("docker-compose.yml").decode("utf-8")
    return bundle, manifest, compose


def test_domain_locked_bundle_has_literal_tpi_values_and_exact_images(tmp_path: Path) -> None:
    bundle, manifest, compose = _build(tmp_path)

    for name, value in DOMAIN_LOCK.items():
        assert f'{name}: "{value}"' in compose

    assert "genialabs.cl" not in compose
    assert compose.count(APP_IMAGE) == 2
    assert compose.count(CADDY_IMAGE) == 1
    assert "build:" not in compose
    assert "${TPI_ROUTE53_HOSTED_ZONE_ID" not in compose
    assert "${TPI_PUBLIC_SITE_ADDRESS" not in compose
    assert "${TPI_BACKOFFICE_SITE_ADDRESS" not in compose
    assert "${TPI_PUBLIC_SITE_URL" not in compose

    with zipfile.ZipFile(bundle) as archive:
        assert archive.namelist() == ["docker-compose.yml"]


def test_domain_locked_bundle_forwards_lead_state_history_cutover_to_backoffice(
    tmp_path: Path,
) -> None:
    _, _, compose = _build(tmp_path)

    backoffice = compose.split("  backoffice:", 1)[1].split("  caddy:", 1)[0]
    api = compose.split("  api:", 1)[1].split("  backoffice:", 1)[0]

    # The deploy-time EB environment property must reach the backoffice
    # container (the only service that runs the executive dashboard) using the
    # same `${VAR:-}` forwarding pattern as the other runtime variables. The
    # public API must not receive it.
    assert "LEAD_STATE_HISTORY_CUTOVER: ${LEAD_STATE_HISTORY_CUTOVER:-}" in backoffice
    assert "LEAD_STATE_HISTORY_CUTOVER" not in api


def test_domain_locked_bundle_enables_attachments_only_in_backoffice(tmp_path: Path) -> None:
    _, _, compose = _build(tmp_path)

    backoffice = compose.split("  backoffice:", 1)[1].split("  caddy:", 1)[0]
    api = compose.split("  api:", 1)[1].split("  backoffice:", 1)[0]

    # La función de adjuntos se enciende solo en el backoffice con valores
    # literales (el cutover es version-only, sin option settings de EB).
    assert 'ATTACHMENTS_ENABLED: "true"' in backoffice
    assert 'ATTACHMENTS_BUCKET: "tpi-dev-adjuntos-821656895812-us-east-2"' in backoffice
    assert "ATTACHMENTS_ENABLED" not in api
    assert "ATTACHMENTS_BUCKET" not in api
    assert "${ATTACHMENTS_ENABLED" not in compose
    assert "${ATTACHMENTS_BUCKET" not in compose


def test_domain_locked_bundle_has_readonly_mcp_service(tmp_path: Path) -> None:
    _, _, compose = _build(tmp_path)

    mcp = compose.split("  mcp:", 1)[1].split("volumes:", 1)[0]

    # Servidor MCP de solo lectura junto al backoffice (loopback): imagen fijada por
    # sha256, sin puertos publicados, comparte la red del backoffice y enmascara
    # nombres por defecto (CRM-ASISTENTE-MCP-3-BD-REAL, AC-1/AC-2).
    assert f"image: {MCP_IMAGE}" in mcp
    assert 'network_mode: "service:backoffice"' in mcp
    assert "ports:" not in mcp
    assert "TPI_MCP_HTTP_HOST: 127.0.0.1" in mcp
    assert "TPI_MCP_DB_USER: tpi_mcp_ro" in mcp
    assert 'TPI_MCP_MOSTRAR_NOMBRES: "0"' in mcp
    # No alcanzable desde Caddy: el servicio MCP no publica 80 ni 443.
    assert "TPI_MCP_HTTP_HOST" not in compose.split("  caddy:", 1)[1].split("  mcp:", 1)[0]


def test_domain_locked_bundle_forwards_assistant_vars_only_to_backoffice(
    tmp_path: Path,
) -> None:
    _, _, compose = _build(tmp_path)

    backoffice = compose.split("  backoffice:", 1)[1].split("  caddy:", 1)[0]
    api = compose.split("  api:", 1)[1].split("  backoffice:", 1)[0]

    # El asistente nace apagado por defecto (ASSISTANT_ENABLED:-false) y sus vars
    # solo llegan al backoffice; la API publica no debe recibirlas.
    assert "ASSISTANT_ENABLED: ${ASSISTANT_ENABLED:-false}" in backoffice
    assert (
        "ASSISTANT_MCP_URL: ${ASSISTANT_MCP_URL:-http://127.0.0.1:8501/internal/mcp-demo}"
        in backoffice
    )
    assert "ASSISTANT_ENABLED" not in api
    assert "ASSISTANT_MCP_URL" not in api


def test_domain_locked_bundle_manifest_and_reproducibility(tmp_path: Path) -> None:
    first, first_manifest, _ = _build(tmp_path)
    second, second_manifest, _ = _build(tmp_path / "second")

    assert first.read_bytes() == second.read_bytes()
    assert first_manifest["artifact_type"] == "domain-locked"
    assert first_manifest["runtime_git_sha"] == RUNTIME_SHA
    assert first_manifest["app_image_digest"] == (
        "sha256:79737222a5901871857f59143c8dc696879b2e88aa740eb7304225ffa4cd9631"
    )
    assert first_manifest["caddy_image_digest"] == (
        "sha256:30ace9145a21209f41799d345f4d6f641f0b882478fede76d0e19a575656aaaf"
    )
    assert first_manifest["bundle_sha256"] == EXPECTED_BUNDLE_SHA256
    assert second_manifest["bundle_sha256"] == EXPECTED_BUNDLE_SHA256
