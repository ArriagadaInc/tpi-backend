"""Pruebas del mini MCP Server de prueba (CRM-ASISTENTE-MCP-1, AC-3).

Cubren el protocolo MCP (initialize, tools/list, tools/call) y la triple defensa:
token invalido, X-Forwarded-For, no-loopback (indirecto via production/testclient),
flag apagado y APP_ENV=production.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.assistant.mcp_auth import resolve_mcp_token
from app.web.main import create_web_app


def _client() -> TestClient:
    app = create_web_app()
    return TestClient(app)


def _token(client: TestClient) -> str:
    return resolve_mcp_token(client.app.state.settings)


def _post(
    client: TestClient,
    payload: dict,
    *,
    token: str | None = None,
    extra_headers: dict | None = None,
) -> tuple[int, dict | None]:
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if extra_headers:
        headers.update(extra_headers)
    resp = client.post("/internal/mcp-demo", json=payload, headers=headers)
    try:
        data = resp.json()
    except Exception:
        data = None
    return resp.status_code, data


def test_initialize() -> None:
    client = _client()
    status, data = _post(
        client,
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
        token=_token(client),
    )
    assert status == 200
    assert data is not None
    assert data["result"]["serverInfo"]["name"] == "tpi-mcp-demo"
    assert "protocolVersion" in data["result"]


def test_tools_list() -> None:
    client = _client()
    status, data = _post(
        client,
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        token=_token(client),
    )
    assert status == 200
    names = {tool["name"] for tool in data["result"]["tools"]}
    assert names == {
        "obtener_fecha_hora_chile",
        "calcular_pension_referencial",
        "resumen_demo_embudo",
        "listar_citas_demo",
    }


def test_tools_call() -> None:
    client = _client()
    status, data = _post(
        client,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "obtener_fecha_hora_chile", "arguments": {}},
        },
        token=_token(client),
    )
    assert status == 200
    assert data["result"]["content"][0]["type"] == "text"
    assert "Chile" in data["result"]["content"][0]["text"]


def test_sin_token_es_404() -> None:
    client = _client()
    status, _ = _post(client, {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}})
    assert status == 404


def test_token_invalido_es_404() -> None:
    client = _client()
    status, _ = _post(
        client,
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
        token="token-incorrecto",
    )
    assert status == 404


def test_x_forwarded_for_es_404() -> None:
    client = _client()
    status, _ = _post(
        client,
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
        token=_token(client),
        extra_headers={"X-Forwarded-For": "203.0.113.7"},
    )
    assert status == 404


def test_peer_no_loopback_es_404() -> None:
    app = create_web_app()
    client = TestClient(app, client=("203.0.113.7", 50000))
    status, _ = _post(
        client,
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
        token=_token(client),
    )
    assert status == 404


def test_loopback_127_0_0_1_es_admitido() -> None:
    app = create_web_app()
    client = TestClient(app, client=("127.0.0.1", 50000))
    status, data = _post(
        client,
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
        token=_token(client),
    )
    assert status == 200
    assert data is not None
    assert data["result"]["serverInfo"]["name"] == "tpi-mcp-demo"


def test_production_es_404() -> None:
    client = _client()
    client.app.state.settings.app_env = "production"
    status, _ = _post(
        client,
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
        token=_token(client),
    )
    assert status == 404


def test_flag_demo_apagado_es_404() -> None:
    client = _client()
    client.app.state.settings.assistant_demo_mcp_enabled = False
    status, _ = _post(
        client,
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
        token=_token(client),
    )
    assert status == 404


def test_notification_initialized_devuelve_202() -> None:
    client = _client()
    status, _ = _post(
        client,
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        token=_token(client),
    )
    assert status == 202


def test_cuerpo_invalido_devuelve_error_jsonrpc() -> None:
    client = _client()
    resp = client.post(
        "/internal/mcp-demo",
        content="no-es-json",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {_token(client)}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "error" in body
