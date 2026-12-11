"""Pruebas unitarias del escaneo de secretos del CI (CRM-CALIDAD-2-SECRETOS-CI)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from detect_secrets.core import scan
from detect_secrets.settings import default_settings

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = REPO_ROOT / ".github" / "secrets.baseline"
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
PUBLISH_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "publish-dev-ecr-images.yml"


def _scan_types(path: Path) -> list[str]:
    """Tipos de hallazgo que detect-secrets reporta para un archivo."""
    with default_settings():
        return [secret.type for secret in scan.scan_file(str(path))]


def test_detecta_clave_aws_y_clave_privada_sinteticas(tmp_path: Path) -> None:
    """Los secretos sinteticos armados en tiempo de ejecucion se detectan."""
    # Concatenados para que este mismo archivo no active el escaneo de secretos.
    aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
    private_key_header = "-----BEGIN " + "RSA PRIVATE KEY-----"
    secret_file = tmp_path / "leak.txt"
    secret_file.write_text(f"{aws_key}\n{private_key_header}\n", encoding="utf-8")

    types = _scan_types(secret_file)
    assert "AWS Access Key" in types
    assert "Private Key" in types


def test_archivo_limpio_sin_hallazgos(tmp_path: Path) -> None:
    """Un archivo limpio no produce hallazgos."""
    clean_file = tmp_path / "clean.txt"
    clean_file.write_text("Texto de ejemplo sin credenciales.\n", encoding="utf-8")

    assert _scan_types(clean_file) == []


def test_baseline_versionado_es_json_valido_y_solo_falsos_positivos() -> None:
    """El baseline versionado es JSON valido y solo contiene falsos positivos auditados."""
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    assert baseline["version"] == "1.5.0"
    assert isinstance(baseline.get("results"), dict)
    for filename, items in baseline["results"].items():
        for item in items:
            assert item.get("is_secret") is False, f"{filename}: hallazgo sin auditar"
            assert "hashed_secret" in item


def test_ci_usa_el_baseline_versionado() -> None:
    """El job Secret Scan del CI usa el baseline versionado y excluye el propio baseline."""
    ci_text = CI_WORKFLOW.read_text(encoding="utf-8")
    assert ".github/secrets.baseline" in ci_text
    assert re.search(r"detect-secrets\s+scan", ci_text)
    # El escaneo excluye el propio baseline y los artefactos del Harness que cambian por tarea.
    assert "secrets\\.baseline" in ci_text

    publish_text = PUBLISH_WORKFLOW.read_text(encoding="utf-8")
    assert ".github/secrets.baseline" in publish_text
