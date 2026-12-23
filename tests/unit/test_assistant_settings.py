"""Pruebas de la configuración del asistente (CRM-ASISTENTE-MCP-1, AC-1)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import Settings


def test_defaults_seguros() -> None:
    settings = Settings()
    assert settings.assistant_enabled is False
    assert settings.assistant_llm_api_key is None
    assert settings.assistant_llm_base_url == "https://api.deepseek.com"
    assert settings.assistant_llm_model == "deepseek-flash"
    assert settings.assistant_mcp_url == "http://127.0.0.1:8501/internal/mcp-demo"
    assert settings.assistant_demo_mcp_enabled is True
    assert settings.assistant_allowed_roles_set == {"ceo", "cto", "coordinator"}


def test_allowed_roles_parseado() -> None:
    settings = Settings(ASSISTANT_ALLOWED_ROLES="ceo, cto , coordinator")
    assert settings.assistant_allowed_roles_set == {"ceo", "cto", "coordinator"}


def test_demo_mcp_forzado_false_en_production() -> None:
    settings = Settings(APP_ENV="production", ASSISTANT_DEMO_MCP_ENABLED=True)
    assert settings.is_production is True
    assert settings.assistant_demo_mcp_enabled is False


def test_url_https_externa_permitida() -> None:
    settings = Settings(ASSISTANT_LLM_BASE_URL="https://api.deepseek.com")
    assert settings.assistant_llm_base_url == "https://api.deepseek.com"


def test_url_http_loopback_permitida() -> None:
    settings = Settings(ASSISTANT_MCP_URL="http://localhost:8501/internal/mcp-demo")
    assert settings.assistant_mcp_url == "http://localhost:8501/internal/mcp-demo"


def test_url_http_externa_rechazada() -> None:
    with pytest.raises(ValidationError):
        Settings(ASSISTANT_MCP_URL="http://mcp.ejemplo.cl/internal")


def test_url_esquema_invalido_rechazado() -> None:
    with pytest.raises(ValidationError):
        Settings(ASSISTANT_MCP_URL="ftp://127.0.0.1/x")


def test_limites_positivos() -> None:
    with pytest.raises(ValidationError):
        Settings(ASSISTANT_HTTP_TIMEOUT_SECONDS=0)
    with pytest.raises(ValidationError):
        Settings(ASSISTANT_MAX_TOOL_ROUNDS=-1)
