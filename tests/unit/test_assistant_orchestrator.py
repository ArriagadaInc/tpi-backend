"""Pruebas del orquestador del asistente (CRM-ASISTENTE-MCP-1, AC-2).

Cubren la degradacion sin API key, el bucle de tool-calling, el limite de rondas,
la degradacion ante fallo de red y la ausencia de secretos en la respuesta.
"""

from __future__ import annotations

import json

from pydantic import SecretStr

from app.config import Settings
from app.services.assistant.orchestrator import AssistantOrchestrator, _collect_lead_ids
from app.services.assistant.transport import HttpResponse

_JSON = {"content-type": "application/json"}


def _settings(**overrides) -> Settings:
    base = dict(
        ASSISTANT_ENABLED=True,
        ASSISTANT_LLM_API_KEY=SecretStr("sk-test"),
        ASSISTANT_LLM_BASE_URL="https://api.deepseek.com",
        ASSISTANT_MCP_URL="http://127.0.0.1:8501/internal/mcp-demo",
        ASSISTANT_MAX_TOOL_ROUNDS=2,
    )
    base.update(overrides)
    return Settings(**base)


class _FakeMcpTransport:
    def __init__(self, tools: dict[str, str] | None = None) -> None:
        self.tools = tools or {"resumen_demo_embudo": "embudo demo"}
        self.calls: list[str] = []

    def request(self, method, url, *, headers=None, body=None, timeout=20.0) -> HttpResponse:
        payload = json.loads(body)
        name = payload.get("method")
        self.calls.append(name)
        if name == "initialize":
            result = {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {}}
            return HttpResponse(
                200,
                {**_JSON, "mcp-session-id": "s"},
                json.dumps({"jsonrpc": "2.0", "id": payload.get("id"), "result": result}).encode(),
            )
        if name == "notifications/initialized":
            return HttpResponse(202, {}, b"")
        if name == "tools/list":
            tools = [{"name": n, "description": "", "inputSchema": {}} for n in self.tools]
            return HttpResponse(
                200,
                _JSON,
                json.dumps(
                    {"jsonrpc": "2.0", "id": payload.get("id"), "result": {"tools": tools}}
                ).encode(),
            )
        if name == "tools/call":
            tool_name = payload["params"]["name"]
            text = self.tools.get(tool_name, "")
            result = {"content": [{"type": "text", "text": text}], "isError": False}
            return HttpResponse(
                200,
                _JSON,
                json.dumps({"jsonrpc": "2.0", "id": payload.get("id"), "result": result}).encode(),
            )
        return HttpResponse(200, _JSON, b'{"jsonrpc":"2.0","id":0,"result":{}}')


class _FakeLlmTransport:
    def __init__(self, responses: list[dict]) -> None:
        self.responses = responses
        self.calls: list[dict] = []

    def request(self, method, url, *, headers=None, body=None, timeout=20.0) -> HttpResponse:
        self.calls.append(json.loads(body))
        data = self.responses.pop(0)
        return HttpResponse(200, _JSON, json.dumps(data).encode())


def _tool_call_response(name: str) -> dict:
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": name, "arguments": "{}"},
                        }
                    ],
                }
            }
        ]
    }


def _text_response(text: str) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": text}}]}


def test_sin_api_key_degrada() -> None:
    settings = _settings(ASSISTANT_LLM_API_KEY=None)
    result = AssistantOrchestrator(settings).ask("hola")
    assert result["tools_used"] == []
    assert "no está configurado" in result["reply"]


def test_bucle_de_tool_calling() -> None:
    settings = _settings()
    llm = _FakeLlmTransport(
        [_tool_call_response("resumen_demo_embudo"), _text_response("El embudo (demo) está sano.")]
    )
    mcp = _FakeMcpTransport()
    orchestrator = AssistantOrchestrator(settings, transport=mcp, llm_transport=llm)

    result = orchestrator.ask("¿Cómo va el embudo?")

    assert result["tools_used"] == ["resumen_demo_embudo"]
    assert result["reply"] == "El embudo (demo) está sano."
    assert result["demo_mode"] is True
    # El segundo mensaje que llega al LLM incluye el resultado de la herramienta.
    assert any(msg.get("role") == "tool" for msg in llm.calls[-1]["messages"])


def test_limite_de_rondas() -> None:
    settings = _settings(assistant_max_tool_rounds=2)
    llm = _FakeLlmTransport(
        [
            _tool_call_response("resumen_demo_embudo"),
            _tool_call_response("resumen_demo_embudo"),
            _text_response("fin"),
        ]
    )
    orchestrator = AssistantOrchestrator(settings, transport=_FakeMcpTransport(), llm_transport=llm)

    result = orchestrator.ask("pregunta")

    # 2 rondas de tools + 1 llamada final sin tools.
    assert len(llm.calls) == 3
    assert result["tools_used"] == ["resumen_demo_embudo", "resumen_demo_embudo"]
    assert result["reply"] == "fin"


def test_fallo_de_red_degrada_sin_secretos() -> None:
    class _BoomTransport:
        def request(self, method, url, *, headers=None, body=None, timeout=20.0):
            raise OSError("sin red")

    orchestrator = AssistantOrchestrator(
        _settings(),
        transport=_BoomTransport(),
        llm_transport=_FakeLlmTransport([_text_response("x")]),
    )
    result = orchestrator.ask("hola")

    assert result["tools_used"] == []
    assert "No pude obtener una respuesta" in result["reply"]
    assert "sk-test" not in result["reply"]


def test_fallo_del_llm_degrada() -> None:
    class _BoomTransport:
        def request(self, method, url, *, headers=None, body=None, timeout=20.0):
            raise OSError("sin red")

    orchestrator = AssistantOrchestrator(
        _settings(), transport=_FakeMcpTransport(), llm_transport=_BoomTransport()
    )
    result = orchestrator.ask("hola")

    assert result["tools_used"] == []
    assert "No pude obtener una respuesta" in result["reply"]


def test_propaga_el_rol_al_transporte_mcp() -> None:
    class _RoleCapturingMcpTransport(_FakeMcpTransport):
        def __init__(self) -> None:
            super().__init__()
            self.role_headers: list[str | None] = []

        def request(self, method, url, *, headers=None, body=None, timeout=20.0) -> HttpResponse:
            self.role_headers.append((headers or {}).get("X-TPI-User-Role"))
            return super().request(method, url, headers=headers, body=body, timeout=timeout)

    mcp = _RoleCapturingMcpTransport()
    llm = _FakeLlmTransport([_text_response("ok")])
    orchestrator = AssistantOrchestrator(_settings(), transport=mcp, llm_transport=llm)

    result = orchestrator.ask("¿Cómo va el embudo?", role="coordinator")

    assert result["reply"] == "ok"
    assert mcp.role_headers[0] == "coordinator"


def test_respuesta_llm_no_json_degrada() -> None:
    class _MalformedLlmTransport:
        def request(self, method, url, *, headers=None, body=None, timeout=20.0):
            return HttpResponse(200, _JSON, b"no-es-json")

    orchestrator = AssistantOrchestrator(
        _settings(), transport=_FakeMcpTransport(), llm_transport=_MalformedLlmTransport()
    )
    result = orchestrator.ask("hola")

    assert result["tools_used"] == []
    assert "No pude obtener una respuesta" in result["reply"]


def test_respuesta_llm_con_choices_malformado_degrada() -> None:
    llm = _FakeLlmTransport([{"choices": [None]}])
    orchestrator = AssistantOrchestrator(
        _settings(), transport=_FakeMcpTransport(), llm_transport=llm
    )
    result = orchestrator.ask("hola")

    assert result["tools_used"] == []
    assert "El modelo devolvió una respuesta vacía" in result["reply"]


def test_timeout_degrada() -> None:
    class _TimeoutTransport:
        def request(self, method, url, *, headers=None, body=None, timeout=20.0):
            raise TimeoutError("timeout")

    orchestrator = AssistantOrchestrator(
        _settings(), transport=_FakeMcpTransport(), llm_transport=_TimeoutTransport()
    )
    result = orchestrator.ask("hola")

    assert result["tools_used"] == []
    assert "No pude obtener una respuesta" in result["reply"]


def test_sanitiza_respuesta_del_modelo_a_texto_plano() -> None:
    llm = _FakeLlmTransport([_text_response("## Resumen\nEl embudo está **sano**.")])
    orchestrator = AssistantOrchestrator(
        _settings(), transport=_FakeMcpTransport(), llm_transport=llm
    )

    result = orchestrator.ask("¿Cómo va el embudo?")

    assert result["reply"] == "Resumen\nEl embudo está sano."


def test_system_prompt_incluye_fecha_de_hoy_y_regla_de_oculto() -> None:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    llm = _FakeLlmTransport([_text_response("ok")])
    orchestrator = AssistantOrchestrator(
        _settings(), transport=_FakeMcpTransport(), llm_transport=llm
    )

    orchestrator.ask("¿qué reuniones hay hoy?")

    system = llm.calls[0]["messages"][0]
    assert system["role"] == "system"
    content = system["content"]
    assert "America/Santiago" in content
    assert "(oculto)" in content
    assert "id_lead" in content
    dias = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
    assert any(f" {dia} " in content or content.startswith(dia) for dia in dias)
    hoy = datetime.now(ZoneInfo("America/Santiago")).strftime("%d/%m/%Y")
    assert hoy in content


def test_system_prompt_demo_solo_cuando_demo_habilitado() -> None:
    llm_demo = _FakeLlmTransport([_text_response("ok")])
    AssistantOrchestrator(_settings(), transport=_FakeMcpTransport(), llm_transport=llm_demo).ask(
        "hola"
    )
    content_demo = llm_demo.calls[0]["messages"][0]["content"]
    assert "demostración" in content_demo
    assert "(oculto)" in content_demo

    llm_real = _FakeLlmTransport([_text_response("ok")])
    AssistantOrchestrator(
        _settings(ASSISTANT_DEMO_MCP_ENABLED=False),
        transport=_FakeMcpTransport(),
        llm_transport=llm_real,
    ).ask("hola")
    content_real = llm_real.calls[0]["messages"][0]["content"]
    assert "demostración" not in content_real
    assert "(oculto)" in content_real


def test_system_prompt_pide_id_lead_completo_sin_abreviar() -> None:
    llm = _FakeLlmTransport([_text_response("ok")])
    AssistantOrchestrator(_settings(), transport=_FakeMcpTransport(), llm_transport=llm).ask("hola")

    content = llm.calls[0]["messages"][0]["content"]
    assert "id_lead completo y sin abreviar" in content


def test_system_prompt_incluye_reglas_de_resumen_de_cartera() -> None:
    llm = _FakeLlmTransport([_text_response("ok")])
    AssistantOrchestrator(_settings(), transport=_FakeMcpTransport(), llm_transport=llm).ask("hola")

    content = llm.calls[0]["messages"][0]["content"]
    # (a) usa la herramienta de cartera cuando existe.
    assert "estado_actual_de_la_cartera" in content
    assert "resumen ejecutivo de la cartera" in content
    # (b) excepcion de longitud solo para el resumen ejecutivo.
    assert "15 líneas" in content
    assert "máximo de 2 a 4 líneas" in content
    assert "sin asignar" in content
    assert "atraso promedio en días sin movimiento" in content
    assert "sin primer seguimiento" in content
    assert "sin notas en 7 días" in content
    assert "reuniones pendientes y sin cerrar" in content
    # (c) nunca inventa ni rellena con ceros.
    assert "Nunca completes con ceros" in content


# --------------------------------------------------------------------------- #
# AC-3: lead_ids desde los resultados JSON de las herramientas
# --------------------------------------------------------------------------- #

_LEAD_A = "11111111-2222-4333-8444-555555555555"
_LEAD_B = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"


def _json_mcp(result_payload: dict) -> _FakeMcpTransport:
    class _JsonMcpTransport(_FakeMcpTransport):
        def request(self, method, url, *, headers=None, body=None, timeout=20.0):
            payload = json.loads(body)
            if payload.get("method") == "tools/call":
                return HttpResponse(
                    200,
                    _JSON,
                    json.dumps(
                        {"jsonrpc": "2.0", "id": payload.get("id"), "result": result_payload}
                    ).encode(),
                )
            return super().request(method, url, headers=headers, body=body, timeout=timeout)

    return _JsonMcpTransport()


def test_orquestador_recoge_lead_ids_desde_resultado_json() -> None:
    payload = {
        "content": [
            {
                "type": "text",
                "text": json.dumps(
                    {
                        "leads": [
                            {"id_lead": _LEAD_A, "id_asesor": "asesor-x"},
                            {"id_lead": _LEAD_B},
                            {"id_usuario": "usuario-y"},
                        ]
                    }
                ),
            }
        ],
        "isError": False,
    }
    llm = _FakeLlmTransport([_tool_call_response("listar_leads"), _text_response("ok")])
    orchestrator = AssistantOrchestrator(
        _settings(), transport=_json_mcp(payload), llm_transport=llm
    )

    result = orchestrator.ask("¿cuáles leads?")

    assert set(result["lead_ids"]) == {_LEAD_A, _LEAD_B}
    assert result["tools_used"] == ["listar_leads"]


def test_lead_ids_vacio_para_resultado_no_json() -> None:
    # Las herramientas demo devuelven texto plano (no JSON): se ignoran.
    llm = _FakeLlmTransport([_tool_call_response("resumen_demo_embudo"), _text_response("ok")])
    orchestrator = AssistantOrchestrator(
        _settings(), transport=_FakeMcpTransport(), llm_transport=llm
    )

    result = orchestrator.ask("¿cómo va el embudo?")

    assert result["lead_ids"] == []


def test_lead_ids_vacio_en_respuesta_degradada() -> None:
    settings = _settings(ASSISTANT_LLM_API_KEY=None)
    result = AssistantOrchestrator(settings).ask("hola")
    assert result["lead_ids"] == []


def test_collect_lead_ids_ignora_otros_ids_y_deduplica() -> None:
    value = {
        "rows": [
            {"id_lead": _LEAD_A, "id_asesor": "x", "id_usuario": "y"},
            {"id_lead": _LEAD_A},
            {"id_lead": "no-es-uuid"},
            {"id_lead": 123},
        ],
        "content": [{"type": "text", "text": json.dumps({"id_lead": _LEAD_B})}],
        "texto_plano": "id_lead: aaaa-bbbb-cccc-dddd-eeee",
    }

    assert _collect_lead_ids(value) == [_LEAD_A, _LEAD_B]


def test_collect_lead_ids_limite_500() -> None:
    ids = [f"00000000-0000-4000-8000-{i:012d}" for i in range(600)]
    assert _collect_lead_ids({"leads": [{"id_lead": value} for value in ids]}) == ids[:500]
