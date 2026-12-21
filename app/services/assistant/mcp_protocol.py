"""Constantes y helpers compartidos del protocolo MCP Streamable HTTP (JSON-RPC 2.0).

Tanto el cliente (``mcp_client``) como el mini MCP Server de prueba (ruta
``/internal/mcp-demo``) construyen y leen los mismos mensajes, para no duplicar la
forma de hablar JSON-RPC 2.0.
"""

from __future__ import annotations

from typing import Any

MCP_PROTOCOL_VERSION = "2024-11-05"
JSONRPC_VERSION = "2.0"
MCP_SESSION_HEADER = "mcp-session-id"

# Codigos de error JSON-RPC 2.0 estandar.
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


def jsonrpc_request(method: str, params: dict[str, Any], request_id: int) -> dict[str, Any]:
    """Mensaje de peticion JSON-RPC 2.0 con id correlativo."""
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "method": method,
        "params": params,
    }


def jsonrpc_notification(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """Mensaje de notificacion JSON-RPC 2.0 (sin id, sin respuesta)."""
    payload: dict[str, Any] = {"jsonrpc": JSONRPC_VERSION, "method": method}
    if params is not None:
        payload["params"] = params
    return payload


def jsonrpc_result(request_id: int | None, result: Any) -> dict[str, Any]:
    """Respuesta de exito JSON-RPC 2.0 (id puede ser nulo para errores de protocolo)."""
    return {"jsonrpc": JSONRPC_VERSION, "id": request_id, "result": result}


def jsonrpc_error(request_id: int | None, code: int, message: str) -> dict[str, Any]:
    """Respuesta de error JSON-RPC 2.0 (id nulo para errores de parseo)."""
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def tool_text_result(text: str, *, is_error: bool = False) -> dict[str, Any]:
    """Resultado de ``tools/call`` en el formato de contenido MCP (un solo texto)."""
    return {"content": [{"type": "text", "text": text}], "isError": is_error}
