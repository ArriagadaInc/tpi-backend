"""Pruebas del cliente MCP Streamable HTTP (CRM-ASISTENTE-MCP-1, AC-2).

Cubren initialize (con Mcp-Session-Id), notifications/initialized, tools/list,
tools/call, respuestas JSON y SSE, cabeceras de auth/rol y los errores controlados.
Todo sobre un transporte falso, sin red real.
"""

from __future__ import annotations

import json

import pytest

from app.services.assistant.mcp_client import (
    McpProtocolError,
    McpStreamableHttpClient,
    McpTool,
    McpTransportError,
)
from app.services.assistant.transport import HttpResponse

_JSON = {"content-type": "application/json"}
_SSE = {"content-type": "text/event-stream"}


class _FakeTransport:
    def __init__(self, responses: list[HttpResponse]) -> None:
        self.responses = responses
        self.requests: list[dict] = []

    def request(self, method, url, *, headers=None, body=None, timeout=20.0) -> HttpResponse:
        self.requests.append(
            {
                "method": method,
                "url": url,
                "headers": headers or {},
                "body": body,
                "timeout": timeout,
            }
        )
        return self.responses.pop(0)


def _json_response(
    result: dict, request_id: int | None = 0, *, headers: dict | None = None
) -> HttpResponse:
    return HttpResponse(
        200,
        {**_JSON, **(headers or {})},
        json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}).encode(),
    )


def _tool_response(name: str, text: str, request_id: int) -> HttpResponse:
    return _json_response(
        {"content": [{"type": "text", "text": text}], "isError": False}, request_id
    )


def test_initialize_preserva_session_y_notifica() -> None:
    transport = _FakeTransport(
        [
            HttpResponse(
                200,
                {**_JSON, "mcp-session-id": "sesion-abc"},
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 0,
                        "result": {
                            "protocolVersion": "2024-11-05",
                            "capabilities": {},
                            "serverInfo": {"name": "demo", "version": "1"},
                        },
                    }
                ).encode(),
            ),
            HttpResponse(202, {}, b""),
        ]
    )
    client = McpStreamableHttpClient("http://127.0.0.1:8501/internal/mcp-demo", transport=transport)

    result = client.initialize()

    assert result["protocolVersion"] == "2024-11-05"
    assert len(transport.requests) == 2
    first, second = transport.requests
    assert json.loads(first["body"])["method"] == "initialize"
    assert second["headers"].get("mcp-session-id") == "sesion-abc"
    assert json.loads(second["body"])["method"] == "notifications/initialized"


def test_headers_de_autorizacion_y_rol() -> None:
    transport = _FakeTransport(
        [
            HttpResponse(
                200, {**_JSON, "mcp-session-id": "s"}, b'{"jsonrpc":"2.0","id":0,"result":{}}'
            ),
            HttpResponse(202, {}, b""),
        ]
    )
    client = McpStreamableHttpClient(
        "http://127.0.0.1:8501/internal/mcp-demo",
        token="token-interno",
        role="ceo",
        transport=transport,
    )
    client.initialize()

    headers = transport.requests[0]["headers"]
    assert headers["Authorization"] == "Bearer token-interno"
    assert headers["X-TPI-User-Role"] == "ceo"


def test_list_tools_desde_json() -> None:
    transport = _FakeTransport(
        [
            _json_response({"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {}}),
            HttpResponse(202, {}, b""),
            _json_response(
                {
                    "tools": [
                        {"name": "t1", "description": "d1", "inputSchema": {"type": "object"}},
                        {"name": "t2", "description": "d2", "inputSchema": {}},
                    ]
                },
                request_id=1,
            ),
        ]
    )
    client = McpStreamableHttpClient("http://x", transport=transport)
    client.initialize()

    tools = client.list_tools()

    assert tools == [
        McpTool(name="t1", description="d1", input_schema={"type": "object"}),
        McpTool(name="t2", description="d2", input_schema={}),
    ]


def test_call_tool_desde_json() -> None:
    transport = _FakeTransport(
        [
            _json_response({"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {}}),
            HttpResponse(202, {}, b""),
            _tool_response("obtener_fecha_hora_chile", "hoy", request_id=1),
        ]
    )
    client = McpStreamableHttpClient("http://x", transport=transport)
    client.initialize()

    result = client.call_tool("obtener_fecha_hora_chile", {})

    assert result["content"][0]["text"] == "hoy"


def test_parseo_de_respuesta_sse() -> None:
    sse_body = (
        'event: message\ndata: {"jsonrpc":"2.0","id":1,"result":{"content":'
        '[{"type":"text","text":"respuesta-sse"}]}}\n\n'
    )
    transport = _FakeTransport(
        [
            _json_response({"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {}}),
            HttpResponse(202, {}, b""),
            HttpResponse(200, _SSE, sse_body.encode()),
        ]
    )
    client = McpStreamableHttpClient("http://x", transport=transport)
    client.initialize()

    result = client.call_tool("t", {})

    assert result["content"][0]["text"] == "respuesta-sse"


def test_error_jsonrpc_lanza_mcp_protocol_error() -> None:
    transport = _FakeTransport(
        [
            HttpResponse(
                200,
                _JSON,
                b'{"jsonrpc":"2.0","id":1,"error":{"code":-32601,"message":"Method not found"}}',
            ),
        ]
    )
    client = McpStreamableHttpClient("http://x", transport=transport)

    with pytest.raises(McpProtocolError):
        client.call_tool("t", {})


def test_error_de_transporte_lanza_mcp_transport_error() -> None:
    class _BoomTransport:
        def request(self, method, url, *, headers=None, body=None, timeout=20.0):
            raise OSError("red caida")

    client = McpStreamableHttpClient("http://x", transport=_BoomTransport())

    with pytest.raises(McpTransportError):
        client.initialize()


def test_cuerpo_no_json_lanza_mcp_protocol_error() -> None:
    transport = _FakeTransport([HttpResponse(200, _JSON, b"no-es-json")])
    client = McpStreamableHttpClient("http://x", transport=transport)

    with pytest.raises(McpProtocolError):
        client.call_tool("t", {})


def test_sse_no_json_lanza_mcp_protocol_error() -> None:
    transport = _FakeTransport([HttpResponse(200, _SSE, b"data: no-es-json\n\n")])
    client = McpStreamableHttpClient("http://x", transport=transport)

    with pytest.raises(McpProtocolError):
        client.call_tool("t", {})
