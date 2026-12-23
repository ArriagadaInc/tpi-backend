"""Pruebas del cliente DeepSeek (CRM-ASISTENTE-MCP-3-BD-REAL, AC-3).

Verifican el payload enviado a ``/chat/completions`` (modelo, mensajes, temperature,
``thinking`` deshabilitado y tools opcionales), la URL y la cabecera de autorizacion,
y los errores controlados (HTTP no 200, respuesta no JSON, fallo de red). Todo sobre
un transporte falso, sin red real.
"""

from __future__ import annotations

import json

import pytest

from app.services.assistant.llm_client import DeepSeekClient, LlmError
from app.services.assistant.transport import HttpResponse

_JSON = {"content-type": "application/json"}


class _FakeTransport:
    def __init__(self, response: HttpResponse) -> None:
        self.response = response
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
        return self.response


def _client(transport: _FakeTransport, *, model: str = "deepseek-flash") -> DeepSeekClient:
    return DeepSeekClient(
        "https://api.deepseek.com",
        "sk-test",
        model,
        transport=transport,  # pragma: allowlist secret
    )


def _ok_response() -> HttpResponse:
    return HttpResponse(
        200,
        _JSON,
        json.dumps({"choices": [{"message": {"role": "assistant", "content": "hola"}}]}).encode(),
    )


def test_payload_incluye_modelo_mensajes_y_temperature() -> None:
    transport = _FakeTransport(_ok_response())
    client = _client(transport)

    client.chat([{"role": "user", "content": "¿cuántos leads entraron?"}])

    payload = json.loads(transport.requests[0]["body"])
    assert payload["model"] == "deepseek-flash"
    assert payload["messages"] == [{"role": "user", "content": "¿cuántos leads entraron?"}]
    assert payload["temperature"] == 0.2


def test_payload_desactiva_el_razonamiento_del_modelo() -> None:
    transport = _FakeTransport(_ok_response())
    client = _client(transport)

    client.chat([{"role": "user", "content": "hola"}])

    payload = json.loads(transport.requests[0]["body"])
    assert payload["thinking"] == {"type": "disabled"}


def test_payload_incluye_tools_cuando_se_entregan() -> None:
    transport = _FakeTransport(_ok_response())
    client = _client(transport)
    tools = [
        {
            "type": "function",
            "function": {"name": "listar_citas", "description": "", "parameters": {}},
        }
    ]

    client.chat([{"role": "user", "content": "hola"}], tools=tools)

    payload = json.loads(transport.requests[0]["body"])
    assert payload["tools"] == tools


def test_url_y_cabecera_de_autorizacion() -> None:
    transport = _FakeTransport(_ok_response())
    client = _client(transport)

    client.chat([{"role": "user", "content": "hola"}])

    request = transport.requests[0]
    assert request["method"] == "POST"
    assert request["url"] == "https://api.deepseek.com/chat/completions"
    assert request["headers"]["Authorization"] == "Bearer sk-test"  # pragma: allowlist secret
    assert request["headers"]["Content-Type"] == "application/json"


def test_devuelve_el_payload_decodificado() -> None:
    transport = _FakeTransport(_ok_response())
    client = _client(transport)

    result = client.chat([{"role": "user", "content": "hola"}])

    assert result == {"choices": [{"message": {"role": "assistant", "content": "hola"}}]}


def test_error_http_no_200_lanza_llm_error() -> None:
    transport = _FakeTransport(HttpResponse(500, {}, b"boom"))
    client = _client(transport)

    with pytest.raises(LlmError):
        client.chat([{"role": "user", "content": "hola"}])


def test_respuesta_no_json_lanza_llm_error() -> None:
    transport = _FakeTransport(HttpResponse(200, _JSON, b"no-es-json"))
    client = _client(transport)

    with pytest.raises(LlmError):
        client.chat([{"role": "user", "content": "hola"}])


def test_respuesta_no_objeto_lanza_llm_error() -> None:
    transport = _FakeTransport(HttpResponse(200, _JSON, b'["lista", "no", "dict"]'))
    client = _client(transport)

    with pytest.raises(LlmError):
        client.chat([{"role": "user", "content": "hola"}])


def test_fallo_de_red_lanza_llm_error_sin_secretos() -> None:
    class _BoomTransport:
        def request(self, method, url, *, headers=None, body=None, timeout=20.0):
            raise OSError("sin red")

    client = DeepSeekClient(
        "https://api.deepseek.com",
        "sk-test",
        "deepseek-flash",
        transport=_BoomTransport(),  # pragma: allowlist secret
    )

    with pytest.raises(LlmError) as exc:
        client.chat([{"role": "user", "content": "hola"}])

    assert "sk-test" not in str(exc.value)  # pragma: allowlist secret
