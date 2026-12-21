"""Mini MCP Server de prueba en DEV (CRM-ASISTENTE-MCP-1, AC-3).

Ruta interna ``POST /internal/mcp-demo`` que implementa el protocolo MCP Streamable
HTTP JSON-RPC 2.0 (initialize, notifications/initialized, tools/list, tools/call) con
4 herramientas sinteticas. Triple defensa en profundidad:

1. Caddy bloquea ``/internal/*`` con 404 en el borde (ver ``deployment/caddy/Caddyfile``).
2. Esta ruta rechaza con 404 cualquier peticion con ``X-Forwarded-For`` o cuyo
   ``client.host`` no sea loopback (127.0.0.1/::1; testclient solo en APP_ENV=testing).
3. Exige el token interno valido (configurado o efimero por proceso).

Solo se monta cuando ``assistant_demo_mcp_enabled`` y nunca en APP_ENV=production.
"""

from __future__ import annotations

import secrets
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from app.services.assistant.demo_tools import DEMO_TOOLS, DemoToolError, call_demo_tool
from app.services.assistant.mcp_auth import resolve_mcp_token
from app.services.assistant.mcp_protocol import (
    INVALID_REQUEST,
    MCP_PROTOCOL_VERSION,
    MCP_SESSION_HEADER,
    METHOD_NOT_FOUND,
    jsonrpc_error,
    jsonrpc_result,
    tool_text_result,
)

router = APIRouter()

_LOOPBACK_HOSTS = {"127.0.0.1", "::1"}
_TESTCLIENT_HOST = "testclient"


@lru_cache(maxsize=1)
def _demo_session_id() -> str:
    return secrets.token_urlsafe(16)


def _is_loopback(request: Request) -> bool:
    """Defensa 2: sin X-Forwarded-For y con peer en loopback (o testclient en testing)."""
    if request.headers.get("x-forwarded-for"):
        return False
    host = request.client.host if request.client else ""
    if host in _LOOPBACK_HOSTS:
        return True
    if host == _TESTCLIENT_HOST and request.app.state.settings.is_testing:
        return True
    return False


def _authorized(request: Request) -> bool:
    """Defensa 3: exige ``Authorization: Bearer <token interno>`` valido."""
    expected = resolve_mcp_token(request.app.state.settings)
    header = request.headers.get("authorization") or ""
    if not header.startswith("Bearer "):
        return False
    provided = header[len("Bearer ") :].strip()
    return secrets.compare_digest(provided, expected)


def _initialize_result(request_id: int | None) -> dict[str, Any]:
    return jsonrpc_result(
        request_id,
        {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "tpi-mcp-demo", "version": "1.0"},
        },
    )


def _tools_list_result(request_id: int | None) -> dict[str, Any]:
    return jsonrpc_result(request_id, {"tools": DEMO_TOOLS})


def _tools_call_result(request_id: int | None, params: dict[str, Any]) -> dict[str, Any]:
    name = params.get("name")
    if not isinstance(name, str):
        return jsonrpc_result(
            request_id, tool_text_result("Falta el nombre de la herramienta.", is_error=True)
        )
    try:
        arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        text = call_demo_tool(name, arguments)
        return jsonrpc_result(request_id, tool_text_result(text))
    except DemoToolError as exc:
        return jsonrpc_result(request_id, tool_text_result(str(exc), is_error=True))


def _dispatch(payload: Any) -> tuple[dict[str, Any] | None, int]:
    """Despacha un mensaje JSON-RPC 2.0 y devuelve ``(cuerpo, estado_http)``."""
    if not isinstance(payload, dict):
        return jsonrpc_error(None, INVALID_REQUEST, "Invalid Request"), 200
    method = payload.get("method")
    raw_params = payload.get("params")
    params: dict[str, Any] = raw_params if isinstance(raw_params, dict) else {}
    request_id = payload.get("id")

    if method == "initialize":
        return _initialize_result(request_id), 200
    if method == "notifications/initialized":
        return None, 202
    if method == "tools/list":
        return _tools_list_result(request_id), 200
    if method == "tools/call":
        return _tools_call_result(request_id, params), 200
    return jsonrpc_error(request_id, METHOD_NOT_FOUND, f"Method not found: {method}"), 200


@router.post("/internal/mcp-demo")
async def internal_mcp_demo(request: Request) -> Response:
    """Punto unico del mini MCP Server (POST JSON-RPC, respuestas JSON o 202)."""
    settings = request.app.state.settings
    if not settings.assistant_demo_mcp_enabled or settings.is_production:
        return Response(status_code=404)
    if not _is_loopback(request):
        return Response(status_code=404)
    if not _authorized(request):
        return Response(status_code=404)

    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(
            jsonrpc_error(None, INVALID_REQUEST, "Invalid Request"), status_code=200
        )

    body, status_code = _dispatch(payload)
    if body is None:
        return Response(status_code=status_code)
    response = JSONResponse(body, status_code=status_code)
    response.headers[MCP_SESSION_HEADER] = _demo_session_id()
    return response
