"""Pruebas de CRM-PROD-CONFIG-1 AC-2: bundle CA publico de Amazon RDS us-east-2
empaquetado para DATABASE_SSLMODE=verify-full.

Verifican que ``deployment/aws/certs/rds-us-east-2-bundle.crt`` existe con extension
``.crt``, contiene unicamente certificados X.509 publicos (cero claves privadas) y
que ``Settings`` con ``APP_ENV=production``, ``DATABASE_SSLMODE=verify-full`` y
``DATABASE_SSLROOTCERT`` apuntando al bundle valida correctamente.
"""

from __future__ import annotations

import ssl
import time
from pathlib import Path

import pytest

from app.config import Settings

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CERT_PATH = _REPO_ROOT / "deployment" / "aws" / "certs" / "rds-us-east-2-bundle.crt"
_CERTS_DIR = _CERT_PATH.parent


def _production_db_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "APP_ENV": "production",
        "DATABASE_HOST": "db.example.com",
        "DATABASE_PORT": "5432",
        "DATABASE_NAME": "tpi",
        "DATABASE_USER": "tpi_app",
        "DATABASE_PASSWORD": "secret-value",
        "DATABASE_SSLMODE": "verify-full",
        "DATABASE_SSLROOTCERT": str(_CERT_PATH),
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def _pem_certificate_blocks(text: str) -> list[str]:
    """Devuelve cada bloque ``-----BEGIN/END CERTIFICATE-----`` del bundle."""
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        current.append(line)
        if line.strip() == "-----END CERTIFICATE-----":
            blocks.append("\n".join(current) + "\n")
            current = []
    return blocks


def _ca_certificates() -> list[dict[str, object]]:
    """Carga el bundle como store de CA y devuelve los certificados interpretados."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cafile=str(_CERT_PATH))
    return ctx.get_ca_certs()


def _subject_issuer_text(cert: dict[str, object]) -> str:
    """Concatena los valores de subject e issuer para buscarlos por nombre."""
    values: list[str] = []
    for field in ("subject", "issuer"):
        for rdn in cert.get(field, ()):  # type: ignore[union-attr]
            for _key, value in rdn:  # type: ignore[union-attr]
                values.append(str(value))
    return " ".join(values)


def test_cert_bundle_exists_with_crt_extension() -> None:
    assert _CERT_PATH.is_file()
    assert _CERT_PATH.suffix == ".crt"
    assert not list(_CERTS_DIR.glob("*.pem"))


def test_cert_bundle_contains_only_public_x509_certificates() -> None:
    text = _CERT_PATH.read_text(encoding="utf-8")

    assert "BEGIN CERTIFICATE" in text
    assert "PRIVATE KEY" not in text
    assert text.count("BEGIN CERTIFICATE") == text.count("END CERTIFICATE")

    blocks = _pem_certificate_blocks(text)
    assert len(blocks) >= 1
    for block in blocks:
        # Lanza ValueError si el bloque no es un certificado X.509 PEM valido.
        ssl.PEM_cert_to_DER_cert(block)

    # Interpretar cada bloque como X.509 (no solo decodificar base64): el store de CA
    # del contexto parsea vigencia (notAfter) y emisor/sujeto.
    certs = _ca_certificates()
    assert len(certs) == len(blocks)
    now = time.time()
    for cert in certs:
        not_after = ssl.cert_time_to_seconds(str(cert["notAfter"]))
        assert not_after > now
        names = _subject_issuer_text(cert)
        assert "Amazon RDS" in names
        assert "us-east-2" in names


def test_production_verify_full_accepts_bundle_as_sslrootcert() -> None:
    config = _production_db_settings().database_config

    assert config.sslmode == "verify-full"
    assert config.sslrootcert == str(_CERT_PATH)


def test_production_verify_full_rejects_missing_bundle() -> None:
    settings = _production_db_settings(DATABASE_SSLROOTCERT="/nonexistent/bundle.crt")

    with pytest.raises(ValueError, match="DATABASE_SSLROOTCERT"):
        _ = settings.database_config
