"""Pruebas de los endpoints web del asistente (CRM-ASISTENTE-MCP-1, AC-4 y AC-5).

Cubren RBAC (anonimo, Runner, Coordinador, Socio), flag apagado 404, CSRF 403,
rate limit 429 y el render condicional del widget en la plantilla.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

from fastapi.testclient import TestClient

from app.api.abuse import InMemoryRateLimiter
from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.web.main import create_web_app

REPO_ROOT = Path(__file__).resolve().parents[2]


class _FakeAuthProvider:
    def __init__(self, role: str) -> None:
        self.role = role

    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        if username == "ok" and password == "clave":  # pragma: allowlist secret
            return AuthenticationResult(
                status="authenticated",
                user=AuthenticatedUser(
                    subject="subject-ok",
                    username="ok",
                    display_name="Usuario OK",
                    role=cast(UserRole, self.role),
                ),
                session_version="v1",
            )
        return AuthenticationResult(status="invalid")


class _FakeUsuarioService:
    def __init__(self, role: str) -> None:
        self.role = role

    def session_state(self, username: str) -> dict[str, Any] | None:
        return {
            "activo": True,
            "rol": self.role,
            "debe_cambiar_clave": False,
            "nombre": "Usuario OK",
            "id_asesor": None,
            "updated_at": "v1",
        }

    def list_users(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        return []


def _client(role: str = "ceo") -> TestClient:
    app = create_web_app()
    app.state.auth_provider = _FakeAuthProvider(role=role)
    app.state.usuario_service = _FakeUsuarioService(role=role)
    app.state.settings.assistant_enabled = True
    return TestClient(app)


def _login(client: TestClient) -> None:
    resp = client.post(
        "/login",
        data={"username": "ok", "password": "clave"},  # pragma: allowlist secret
        follow_redirects=False,
    )
    assert resp.status_code == 303


def _csrf(client: TestClient) -> str:
    page = client.get("/usuarios")
    match = re.search(r'name="csrf_token" value="([^"]+)"', page.text)
    assert match is not None
    return match.group(1)


# ------------------------------------------------------------------ AC-4 / AC-5


def test_estado_socio_200() -> None:
    client = _client("ceo")
    _login(client)
    resp = client.get("/asistente/estado")
    assert resp.status_code == 200
    assert resp.json()["enabled"] is True
    assert resp.json()["allowed"] is True


def test_estado_coordinador_200() -> None:
    client = _client("coordinator")
    _login(client)
    resp = client.get("/asistente/estado")
    assert resp.status_code == 200


def test_estado_runner_403() -> None:
    client = _client("advisor")
    _login(client)
    resp = client.get("/asistente/estado")
    assert resp.status_code == 403


def test_estado_anonimo_401() -> None:
    client = _client("ceo")
    resp = client.get("/asistente/estado")
    assert resp.status_code == 401


def test_flag_apagado_404() -> None:
    client = _client("ceo")
    client.app.state.settings.assistant_enabled = False
    _login(client)
    resp = client.get("/asistente/estado")
    assert resp.status_code == 404


def test_preguntar_sin_csrf_403() -> None:
    client = _client("ceo")
    _login(client)
    resp = client.post("/asistente/preguntar", json={"mensaje": "hola"})
    assert resp.status_code == 403


def test_preguntar_con_csrf_devuelve_json_estructurado() -> None:
    client = _client("ceo")
    _login(client)
    token = _csrf(client)
    resp = client.post(
        "/asistente/preguntar",
        json={"mensaje": "¿Cómo va el embudo?", "csrf_token": token},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"reply", "tools_used", "demo_mode", "lead_ids"}
    assert "sk-" not in json.dumps(body)
    assert "127.0.0.1" not in json.dumps(body)


def test_preguntar_mensaje_vacio_400() -> None:
    client = _client("ceo")
    _login(client)
    token = _csrf(client)
    resp = client.post("/asistente/preguntar", json={"mensaje": "   ", "csrf_token": token})
    assert resp.status_code == 400


def test_rate_limit_429() -> None:
    client = _client("ceo")
    client.app.state.assistant_rate_limiter = InMemoryRateLimiter(max_requests=1, window_seconds=60)
    _login(client)
    token = _csrf(client)
    first = client.post("/asistente/preguntar", json={"mensaje": "hola", "csrf_token": token})
    second = client.post("/asistente/preguntar", json={"mensaje": "hola", "csrf_token": token})
    assert first.status_code == 200
    assert second.status_code == 429


def test_widget_se_renderiza_para_socio() -> None:
    client = _client("ceo")
    _login(client)
    resp = client.get("/usuarios")
    assert "Asistente TPI" in resp.text
    assert 'id="assistant-widget"' in resp.text


def test_widget_no_se_renderiza_para_runner() -> None:
    client = _client("advisor")
    _login(client)
    resp = client.get("/usuarios")
    assert "assistant-widget" not in resp.text


def test_widget_no_se_renderiza_si_flag_apagado() -> None:
    client = _client("ceo")
    client.app.state.settings.assistant_enabled = False
    _login(client)
    resp = client.get("/usuarios")
    assert "assistant-widget" not in resp.text


def test_widget_chip_pendientes_de_hoy_reemplaza_estimar_pension() -> None:
    client = _client("ceo")
    _login(client)
    resp = client.get("/usuarios")
    html = resp.text

    # El servidor MCP real no calcula pensiones: el chip sugerido pasa a
    # «Pendientes de hoy» (CRM-ASISTENTE-MCP-3-BD-REAL, AC-4).
    assert "Pendientes de hoy" in html
    assert "Estimar pensión" not in html


def test_widget_primer_chip_estado_actual_de_la_cartera() -> None:
    client = _client("ceo")
    _login(client)
    resp = client.get("/usuarios")
    html = resp.text

    # El primer boton sugerido pasa a ser el resumen ejecutivo de la cartera
    # (CRM-ASISTENTE-MCP-5-RESUMEN, AC-2); los tres anteriores se conservan.
    assert 'data-question="Estado actual de la cartera"' in html
    assert 'data-question="¿Cómo va el embudo?"' in html
    assert 'data-question="Citas de hoy"' in html
    assert 'data-question="Pendientes de hoy"' in html
    cartera_pos = html.index('data-question="Estado actual de la cartera"')
    embudo_pos = html.index('data-question="¿Cómo va el embudo?"')
    assert cartera_pos < embudo_pos


def test_preguntar_runner_403() -> None:
    client = _client("advisor")
    _login(client)
    resp = client.post("/asistente/preguntar", json={"mensaje": "hola", "csrf_token": "cualquiera"})
    assert resp.status_code == 403


def test_preguntar_mensaje_demasiado_largo_400() -> None:
    client = _client("ceo")
    _login(client)
    token = _csrf(client)
    max_chars = client.app.state.settings.assistant_max_message_chars
    resp = client.post(
        "/asistente/preguntar",
        json={"mensaje": "a" * (max_chars + 1), "csrf_token": token},
    )
    assert resp.status_code == 400


def test_no_fuga_de_secretos_con_asistente_configurado(monkeypatch) -> None:
    from pydantic import SecretStr

    from app.services.assistant import orchestrator as orchestrator_mod
    from app.services.assistant.mcp_client import McpError

    client = _client("ceo")
    settings = client.app.state.settings
    settings.assistant_llm_api_key = SecretStr("sk-fake-secret-leak")
    settings.assistant_mcp_token = SecretStr("mcp-fake-token-leak")
    settings.assistant_mcp_url = "http://127.0.0.1:9999/internal/mcp-demo"
    _login(client)

    class _FailingMcp:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def initialize(self) -> None:
            raise McpError("mcp caido")

    monkeypatch.setattr(orchestrator_mod, "McpStreamableHttpClient", _FailingMcp)

    page = client.get("/usuarios")
    assert "sk-fake-secret-leak" not in page.text
    assert "mcp-fake-token-leak" not in page.text
    assert "127.0.0.1:9999/internal/mcp-demo" not in page.text

    estado = client.get("/asistente/estado")
    assert "sk-fake-secret-leak" not in estado.text
    assert "mcp-fake-token-leak" not in estado.text
    assert "127.0.0.1:9999/internal/mcp-demo" not in estado.text

    token = _csrf(client)
    resp = client.post("/asistente/preguntar", json={"mensaje": "hola", "csrf_token": token})
    assert resp.status_code == 200
    body = resp.json()
    assert body["reply"]
    assert "sk-fake-secret-leak" not in resp.text
    assert "mcp-fake-token-leak" not in resp.text
    assert "127.0.0.1:9999/internal/mcp-demo" not in resp.text


def test_respuesta_con_marcado_html_se_sirve_como_json(monkeypatch) -> None:
    from app.web.routes import asistente as asistente_mod

    client = _client("ceo")
    _login(client)

    class _XssOrchestrator:
        def __init__(self, settings) -> None:
            pass

        def ask(self, message, history=None, role=None):
            return {"reply": "<script>alert(1)</script>", "tools_used": [], "demo_mode": True}

    monkeypatch.setattr(asistente_mod, "AssistantOrchestrator", _XssOrchestrator)

    token = _csrf(client)
    resp = client.post("/asistente/preguntar", json={"mensaje": "hola", "csrf_token": token})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/json")
    body = resp.json()
    assert body["reply"] == "<script>alert(1)</script>"


def test_widget_construye_dom_sin_innerhtml() -> None:
    js = (REPO_ROOT / "app" / "web" / "static" / "js" / "asistente.js").read_text(encoding="utf-8")
    assert ".innerHTML" not in js
    assert "textContent" in js
    assert "createElement" in js


def test_widget_renderiza_mayordomo_sin_cerebro_anterior() -> None:
    client = _client("ceo")
    _login(client)
    resp = client.get("/usuarios")
    html = resp.text

    # Icono de mayordomo (Variante A): viewBox 32, cabeza peinada y corbatín.
    assert 'viewBox="0 0 32 32"' in html
    assert "M12.9 4.8" in html
    assert "M10.4 23" in html
    assert "M21.6 23" in html
    # El SVG de cerebro anterior ya no existe.
    assert "M9.5 3.2" not in html


def test_widget_orden_panel_antes_de_fab() -> None:
    client = _client("ceo")
    _login(client)
    resp = client.get("/usuarios")
    html = resp.text

    panel_pos = html.index('id="assistant-panel"')
    fab_pos = html.index('id="assistant-fab"')
    assert panel_pos < fab_pos


def test_js_indica_pensando_y_sin_svg_de_cerebro() -> None:
    js = (REPO_ROOT / "app" / "web" / "static" / "js" / "asistente.js").read_text(encoding="utf-8")
    assert "Pensando..." in js
    assert "M9.5 3.2" not in js
    assert "M12.9 4.8" in js


def test_preguntar_propaga_lead_ids_del_orquestador(monkeypatch) -> None:
    from app.web.routes import asistente as asistente_mod

    client = _client("ceo")
    _login(client)

    lead_id = "11111111-2222-4333-8444-555555555555"

    class _LeadsOrchestrator:
        def __init__(self, settings) -> None:
            pass

        def ask(self, message, history=None, role=None):
            return {
                "reply": "Ver lead 11111111",
                "tools_used": ["listar_leads"],
                "demo_mode": False,
                "lead_ids": [lead_id],
            }

    monkeypatch.setattr(asistente_mod, "AssistantOrchestrator", _LeadsOrchestrator)

    token = _csrf(client)
    resp = client.post(
        "/asistente/preguntar",
        json={"mensaje": "¿cuáles leads?", "csrf_token": token},
    )
    assert resp.status_code == 200
    assert resp.json()["lead_ids"] == [lead_id]


def test_widget_enlaza_lead_ids_en_respuestas_del_asistente() -> None:
    js = (REPO_ROOT / "app" / "web" / "static" / "js" / "asistente.js").read_text(encoding="utf-8")

    # El enlace se arma con createElement/textContent (sin innerHTML) y abre la ficha
    # en otra pestaña sin opener.
    assert 'link.className = "assistant-lead-link"' in js
    assert 'link.href = "/leads/" + id' in js
    assert 'link.target = "_blank"' in js
    assert 'link.rel = "noopener"' in js
    assert '"Ver lead " + id.slice(0, 8)' in js
    # Solo las respuestas del asistente se enlazan; los mensajes del usuario van como texto.
    assert 'if (role === "assistant")' in js
    assert "bubble.textContent = text;" in js
    # «Limpiar conversación» olvida los identificadores acumulados.
    assert "leadIds = [];" in js
    assert "leadIds.indexOf(id) === -1" in js
