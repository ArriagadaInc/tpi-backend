"""Pruebas de CRM-PROD-CONFIG-1 AC-3: plantilla docker-compose.prod.yml aislada de DEV.

Verifican la topologia de imagen inmutable (api, backoffice y caddy, sin mcp), los
valores seguros de produccion (APP_ENV, TLS verify-full, pool por servicio, timeouts,
autenticacion de base de datos fail-closed y flags de seguridad) y que las variables
obligatorias no tienen literales de DEV.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_REPO_ROOT = Path(__file__).resolve().parents[2]
_COMPOSE_PATH = _REPO_ROOT / "deployment" / "aws" / "docker-compose.prod.yml"

_REQUIRED_SERVICES = {"api", "backoffice", "caddy"}
# Marcadores que identifican el entorno DEV: cuenta, prefijo de recursos, dominio
# publico, y hosted zone de Route53. Ninguno debe aparecer en el compose de PROD.
_DEV_MARKERS = (
    "821656895812",
    "tpi-dev-",
    "dev.tupensioninteligente.cl",
    "Z07053592LX0W8GJXNI1C",
)


def _load_compose() -> dict[str, Any]:
    return yaml.safe_load(_COMPOSE_PATH.read_text(encoding="utf-8"))


def _env(service: dict[str, Any]) -> dict[str, str]:
    environment = service.get("environment")
    assert isinstance(environment, dict)
    return {str(key): str(value) for key, value in environment.items()}


def _service_env(service_name: str) -> dict[str, str]:
    return _env(_load_compose()["services"][service_name])


def test_services_are_api_backoffice_and_caddy_without_mcp() -> None:
    compose = _load_compose()

    assert set(compose["services"]) == _REQUIRED_SERVICES
    assert "mcp" not in compose["services"]


def test_production_environment_invariants_for_all_services() -> None:
    for name in ("api", "backoffice"):
        env = _service_env(name)
        assert env["APP_ENV"] == "production"
        assert env["DATABASE_SSLMODE"] == "verify-full"
        assert env["DATABASE_SSLROOTCERT"] == "/etc/ssl/certs/rds-us-east-2-bundle.crt"
        assert env["DATABASE_STATEMENT_TIMEOUT_MS"] == "${DATABASE_STATEMENT_TIMEOUT_MS:-10000}"
        assert env["DATABASE_LOCK_TIMEOUT_MS"] == "${DATABASE_LOCK_TIMEOUT_MS:-3000}"


def test_pool_max_size_defaults_per_service() -> None:
    assert _service_env("api")["DATABASE_POOL_MAX_SIZE"] == "${DATABASE_POOL_MAX_SIZE:-10}"
    assert _service_env("backoffice")["DATABASE_POOL_MAX_SIZE"] == "${DATABASE_POOL_MAX_SIZE:-15}"


def test_backoffice_auth_and_safety_flags() -> None:
    env = _service_env("backoffice")

    assert env["AUTH_ENABLED"] == "true"
    assert env["AUTH_MODE"] == "database"
    assert "AUTH_USERS_JSON" not in env
    assert env["WEB_SESSION_SECRET"] == "${WEB_SESSION_SECRET:?WEB_SESSION_SECRET is required}"
    assert env["WEB_MASK_PII"] == "true"
    assert env["DEV_DELETE_ENABLED"] == "false"
    assert env["ASSISTANT_ENABLED"] == "false"
    assert env["ASSISTANT_DEMO_MCP_ENABLED"] == "false"
    assert env["ATTACHMENTS_ENABLED"] == "true"


def test_lead_state_history_cutover_forwarded_only_to_backoffice() -> None:
    # CRM-PROD-AJUSTES-A-1 (AC-1): la fecha de corte del historial de estados llega
    # al contenedor backoffice (donde vive el funnel del Dashboard Ejecutivo) con el
    # patron ${VAR:-} y sin valor fijo; el servicio api no la recibe.
    assert _service_env("backoffice")["LEAD_STATE_HISTORY_CUTOVER"] == (
        "${LEAD_STATE_HISTORY_CUTOVER:-}"
    )
    assert "LEAD_STATE_HISTORY_CUTOVER" not in _service_env("api")


def test_required_environment_variables_are_mandatory_and_without_dev_literals() -> None:
    compose = _load_compose()
    required: dict[str, list[str]] = {
        "backoffice": [
            "ATTACHMENTS_BUCKET",
            "TPI_PUBLIC_SITE_URL",
        ],
        "caddy": [
            "TPI_ROUTE53_HOSTED_ZONE_ID",
            "TPI_PUBLIC_SITE_ADDRESS",
            "TPI_BACKOFFICE_SITE_ADDRESS",
        ],
    }

    for service, names in required.items():
        env = _env(compose["services"][service])
        for name in names:
            value = env[name]
            # Sintaxis de variable obligatoria de compose (aborta si falta).
            assert value.startswith("${") and ":?" in value
            for marker in _DEV_MARKERS:
                assert marker not in value


def test_compose_full_text_has_no_dev_literals() -> None:
    text = _COMPOSE_PATH.read_text(encoding="utf-8")

    for marker in _DEV_MARKERS:
        assert marker not in text


def test_compose_has_required_structure() -> None:
    compose = _load_compose()

    # Topologia de imagen inmutable: cada servicio referencia una imagen por variable
    # obligatoria (nunca un digest/literal fijo), y la red y los volumenes existen.
    for name in _REQUIRED_SERVICES:
        image = compose["services"][name]["image"]
        assert isinstance(image, str)
        assert image.startswith("${") and ":?" in image

    assert "tpi_internal" in compose["networks"]
    assert set(compose["volumes"]) == {"caddy_data", "caddy_config"}
