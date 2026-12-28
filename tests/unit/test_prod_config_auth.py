"""Pruebas de CRM-PROD-CONFIG-1 AC-1: autenticacion de base de datos y sesion
fail-closed en APP_ENV=production.

Verifican que ``validate_auth_configuration()`` acepta ``AUTH_MODE=database`` sin
exigir ``AUTH_USERS_JSON``, que en produccion exige ``AUTH_ENABLED=true``,
``AUTH_MODE=database`` y un ``WEB_SESSION_SECRET`` de al menos 32 caracteres no
vacios, que ``create_web_app()`` (via ``_resolve_session_secret``) falla rapido sin
generar un secreto efimero, y que no hay regresiones en local, testing y aws-dev.
"""

from __future__ import annotations

import pytest

from app.config import Settings
from app.web.main import _resolve_session_secret

_LONG_SECRET = "s" * 48


def _production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "APP_ENV": "production",
        "AUTH_ENABLED": True,
        "AUTH_MODE": "database",
        "WEB_SESSION_SECRET": _LONG_SECRET,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_production_accepts_database_auth_with_valid_session_secret() -> None:
    settings = _production_settings()

    settings.validate_auth_configuration()  # no debe lanzar


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"AUTH_ENABLED": False}, "AUTH_ENABLED=true"),
        ({"AUTH_MODE": "simple-dev"}, "AUTH_MODE=database"),
        ({"AUTH_MODE": "oidc"}, "AUTH_MODE=database"),
        ({"WEB_SESSION_SECRET": None}, "WEB_SESSION_SECRET"),
        ({"WEB_SESSION_SECRET": "x" * 16}, "WEB_SESSION_SECRET"),
        ({"WEB_SESSION_SECRET": " " * 40}, "WEB_SESSION_SECRET"),
    ],
)
def test_production_rejects_invalid_auth_configuration(
    overrides: dict[str, object], message: str
) -> None:
    settings = _production_settings(**overrides)

    with pytest.raises(ValueError, match=message):
        settings.validate_auth_configuration()


def test_production_session_secret_resolution_is_fail_closed() -> None:
    assert _resolve_session_secret(_production_settings()) == _LONG_SECRET


def test_production_session_secret_missing_fails_fast_without_ephemeral_secret() -> None:
    with pytest.raises(ValueError, match="WEB_SESSION_SECRET"):
        _resolve_session_secret(_production_settings(WEB_SESSION_SECRET=None))


def test_production_auth_disabled_fails_fast() -> None:
    with pytest.raises(ValueError, match="AUTH_ENABLED=true"):
        _resolve_session_secret(_production_settings(AUTH_ENABLED=False))


def test_create_web_app_fails_fast_without_valid_production_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.web import main as web_main

    monkeypatch.setattr(web_main, "get_settings", lambda: _production_settings(AUTH_ENABLED=False))

    with pytest.raises(ValueError, match="AUTH_ENABLED=true"):
        web_main.create_web_app()


# ---------------------------------------------------------------------------
# Regresiones: local, testing y aws-dev siguen igual.
# ---------------------------------------------------------------------------


def test_aws_dev_database_auth_needs_no_auth_users_json() -> None:
    settings = Settings(
        _env_file=None,
        APP_ENV="aws-dev",
        AUTH_ENABLED=True,
        AUTH_MODE="database",
    )

    settings.validate_auth_configuration()  # no debe lanzar


def test_aws_dev_simple_dev_still_requires_auth_users_json() -> None:
    settings = Settings(
        _env_file=None,
        APP_ENV="aws-dev",
        AUTH_ENABLED=True,
        AUTH_MODE="simple-dev",
    )

    with pytest.raises(ValueError, match="AUTH_USERS_JSON"):
        settings.validate_auth_configuration()


def test_local_and_testing_defaults_skip_auth_validation() -> None:
    Settings(_env_file=None, APP_ENV="local").validate_auth_configuration()
    Settings(_env_file=None, APP_ENV="testing").validate_auth_configuration()
