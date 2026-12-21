"""Cliente MCP Streamable HTTP JSON-RPC 2.0 (urllib3 + stdlib).

Implementa el flujo minimo del protocolo: ``initialize`` (conservando el
``Mcp-Session-Id`` si el servidor lo entrega), ``notifications/initialized``,
``tools/list`` y ``tools/call``. Acepta respuestas ``application/json`` y
``text/event-stream`` (SSE). Envia ``Authorization: Bearer`` opcional y el contexto
de rol ``X-TPI-User-Role`` para el futuro RBAC del MCP de RDS.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from app.services.assistant.mcp_protocol import (
    MCP_PROTOCOL_VERSION,
    MCP_SESSION_HEADER,
    jsonrpc_notification,
    jsonrpc_request,
)
from app.services.assistant.transport import HttpResponse, HttpTransport, Urllib3HttpTransport

_ACCEPT = "application/json, text/event-stream"


class McpError(RuntimeError):
    """Error controlado del protocolo MCP (sin secretos en el mensaje)."""


class McpTransportError(McpError):
    """Fallo de red, timeout o estado HTTP inesperado."""


class McpProtocolError(McpError):
    """Respuesta MCP malformada o error JSON-RPC."""


@dataclass(frozen=True, slots=True)
class McpTool:
    """Herramienta descubierta via ``tools/list``."""

    name: str
    description: str
    input_schema: dict[str, Any]


class McpStreamableHttpClient:
    """Cliente del protocolo MCP Streamable HTTP sobre un transporte inyectable."""

    def __init__(
        self,
        url: str,
        *,
        token: str | None = None,
        role: str | None = None,
        transport: HttpTransport | None = None,
        timeout: float = 20.0,
    ) -> None:
        self._url = url
        self._token = token
        self._role = role
        self._transport: HttpTransport = transport or Urllib3HttpTransport()
        self._timeout = timeout
        self._session_id: str | None = None
        self._id_counter = 0

    def _headers(self, *, with_body: bool) -> dict[str, str]:
        headers = {"Accept": _ACCEPT}
        if with_body:
            headers["Content-Type"] = "application/json"
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        if self._role:
            headers["X-TPI-User-Role"] = self._role
        if self._session_id:
            headers[MCP_SESSION_HEADER] = self._session_id
        return headers

    def _next_id(self) -> int:
        self._id_counter += 1
        return self._id_counter

    def _post(self, payload: dict[str, Any]) -> Any:
        body = json.dumps(payload).encode("utf-8")
        try:
            response = self._transport.request(
                "POST",
                self._url,
                headers=self._headers(with_body=True),
                body=body,
                timeout=self._timeout,
            )
        except McpError:
            raise
        except Exception as exc:
            raise McpTransportError("No se pudo conectar con el servidor MCP") from exc

        session_id = response.headers.get(MCP_SESSION_HEADER)
        if session_id:
            self._session_id = session_id

        if response.status == 202:
            return None
        if response.status not in (200, 201):
            raise McpTransportError(f"El servidor MCP respondió {response.status}")
        return self._parse_body(response)

    def _parse_body(self, response: HttpResponse) -> Any:
        content_type = (response.headers.get("content-type") or "").split(";", maxsplit=1)[0]
        content_type = content_type.strip().lower()
        text = response.body.decode("utf-8", errors="replace")
        if content_type == "text/event-stream":
            return self._parse_sse(text)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise McpProtocolError("Respuesta MCP no es JSON válido") from exc

    @staticmethod
    def _parse_sse(text: str) -> Any:
        data_lines: list[str] = []
        for line in text.splitlines():
            if line.startswith("data:"):
                data_lines.append(line[len("data:") :].strip())
        if not data_lines:
            raise McpProtocolError("Respuesta SSE sin datos")
        try:
            return json.loads("\n".join(data_lines))
        except json.JSONDecodeError as exc:
            raise McpProtocolError("Respuesta SSE no es JSON válido") from exc

    def initialize(self) -> dict[str, Any]:
        """Negocia el protocolo y confirma con ``notifications/initialized``."""
        payload = jsonrpc_request(
            "initialize",
            {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "tpi-assistant", "version": "1.0"},
            },
            0,
        )
        result = self._unwrap(self._post(payload))
        if not isinstance(result, dict):
            raise McpProtocolError("initialize no devolvió un resultado válido")
        self._post(jsonrpc_notification("notifications/initialized"))
        return result

    def list_tools(self) -> list[McpTool]:
        """Descubre dinamicamente las herramientas disponibles."""
        result = self._call("tools/list", {})
        raw_tools = result.get("tools") if isinstance(result, dict) else None
        tools: list[McpTool] = []
        for tool in raw_tools or []:
            if not isinstance(tool, dict) or not tool.get("name"):
                continue
            raw_schema = tool.get("inputSchema")
            input_schema = raw_schema if isinstance(raw_schema, dict) else {}
            tools.append(
                McpTool(
                    name=str(tool["name"]),
                    description=str(tool.get("description") or ""),
                    input_schema=input_schema,
                )
            )
        return tools

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Ejecuta una herramienta y devuelve su resultado MCP."""
        result = self._call("tools/call", {"name": name, "arguments": arguments or {}})
        if not isinstance(result, dict):
            raise McpProtocolError("tools/call no devolvió un resultado válido")
        return result

    def _call(self, method: str, params: dict[str, Any]) -> Any:
        payload = jsonrpc_request(method, params, self._next_id())
        return self._unwrap(self._post(payload))

    @staticmethod
    def _unwrap(response: Any) -> Any:
        """Extrae ``result`` de un sobre JSON-RPC 2.0 o lanza ante un ``error``."""
        if response is None:
            raise McpProtocolError("Respuesta MCP vacía")
        if isinstance(response, dict) and "error" in response:
            message = (
                response["error"].get("message") if isinstance(response["error"], dict) else None
            )
            raise McpProtocolError(message or "Error del servidor MCP")
        if isinstance(response, dict) and "result" in response:
            return response["result"]
        return response
