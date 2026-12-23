"""Orquestador del asistente: descubre herramientas MCP y guia al LLM (DeepSeek).

Flujo: ``initialize`` + ``tools/list`` -> prompt de sistema en espanol acotado al
dominio TPI -> bucle de ``tool_calls`` limitado a ``assistant_max_tool_rounds`` ->
respuesta estructurada ``{reply, tools_used, demo_mode}``. Cualquier falta de API
key, timeout o fallo de red degrada a un mensaje amable, nunca a un HTTP 500 ni a
la fuga de secretos.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.config import Settings
from app.services.assistant.formatting import sanitize_plain_text_reply
from app.services.assistant.llm_client import DeepSeekClient, LlmError
from app.services.assistant.mcp_auth import resolve_mcp_token
from app.services.assistant.mcp_client import McpError, McpStreamableHttpClient, McpTool
from app.services.assistant.transport import HttpTransport

_SANTIAGO_TZ = ZoneInfo("America/Santiago")
_DIAS_SEMANA = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")

_SYSTEM_PROMPT_BASE = (
    "Eres el Asistente TPI del CRM 'Tu Pensión Inteligente'. Responde en español, de forma "
    "honesta, concisa y útil. Responde SIEMPRE en texto plano estricto: está prohibido usar "
    "Markdown (nada de **, __, *, #, backticks, enlaces [texto](url) ni tablas |---|---|). "
    "Sé muy escueto y directo: máximo 2 a 4 líneas cortas, o una lista breve con viñetas "
    "simples «• » cuando enumeres elementos, sin introducciones ni cierres redundantes. "
    "Puedes usar herramientas MCP para obtener datos y debes basar tu respuesta solo en esos "
    "datos. Nunca inventes cifras, nombres ni hechos; si no tienes la "
    "información, dilo y sugiere cómo obtenerla. No reveles tokens, claves ni URLs internas."
)

_SYSTEM_PROMPT_DEMO = (
    "Los datos de este entorno son de demostración (demo): aclara cuando corresponda "
    "que son referenciales."
)

_SYSTEM_PROMPT_OCULTO = (
    "Si el resultado de una herramienta muestra un cliente como «(oculto)», no inventes su "
    "nombre ni sus datos: cita su id_lead y remite a la ficha del lead."
)


def _fecha_hoy_santiago() -> str:
    """Fecha de hoy en America/Santiago con el dia de la semana en espanol."""
    now = datetime.now(_SANTIAGO_TZ)
    dia = _DIAS_SEMANA[now.weekday()]
    return f"{dia} {now.strftime('%d/%m/%Y')}"


def _build_system_prompt(*, demo_enabled: bool) -> str:
    """Prompt de sistema dinamico: fecha de hoy, aviso demo condicional y regla de «(oculto)»."""
    fecha = (
        f"Hoy es {_fecha_hoy_santiago()} en Chile (zona America/Santiago). Usa esta fecha "
        "para interpretar referencias relativas como «el jueves» o «el 5 de enero»."
    )
    parts = [_SYSTEM_PROMPT_BASE, fecha]
    if demo_enabled:
        parts.append(_SYSTEM_PROMPT_DEMO)
    parts.append(_SYSTEM_PROMPT_OCULTO)
    return " ".join(parts)


_HISTORY_MAX_TURNS = 20
_HISTORY_MAX_CONTENT_CHARS = 2000


class AssistantOrchestrator:
    """Coordina el dialogo entre el usuario, DeepSeek y el MCP Server."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: HttpTransport | None = None,
        llm_transport: HttpTransport | None = None,
    ) -> None:
        self._settings = settings
        self._transport = transport
        self._llm_transport = llm_transport

    def ask(
        self,
        message: str,
        history: list[dict[str, Any]] | None = None,
        role: str | None = None,
    ) -> dict[str, Any]:
        """Responde una pregunta; devuelve ``{reply, tools_used, demo_mode}``."""
        cleaned_message = (message or "").strip()
        cleaned_history = self._sanitize_history(history)
        api_key = self._api_key()
        if not api_key:
            return self._degraded("El asistente no está configurado en este entorno.")
        if not cleaned_message:
            return self._degraded("Escribe una pregunta para el asistente.")
        try:
            result = self._run(cleaned_message, cleaned_history, api_key, role)
        except (McpError, LlmError):
            result = self._degraded(
                "No pude obtener una respuesta en este momento. Intenta de nuevo en unos segundos."
            )
        result["reply"] = sanitize_plain_text_reply(result.get("reply") or "")
        return result

    def _run(
        self,
        message: str,
        history: list[dict[str, Any]],
        api_key: str,
        role: str | None,
    ) -> dict[str, Any]:
        settings = self._settings
        llm = DeepSeekClient(
            settings.assistant_llm_base_url,
            api_key,
            settings.assistant_llm_model,
            timeout=settings.assistant_http_timeout_seconds,
            transport=self._llm_transport,
        )
        mcp = McpStreamableHttpClient(
            settings.assistant_mcp_url,
            token=resolve_mcp_token(settings),
            role=role,
            transport=self._transport,
            timeout=settings.assistant_http_timeout_seconds,
        )
        mcp.initialize()
        tools = mcp.list_tools()
        tool_specs = [_openai_tool(tool) for tool in tools]

        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": _build_system_prompt(demo_enabled=settings.assistant_demo_mcp_enabled),
            },
            *history,
            {"role": "user", "content": message},
        ]
        tools_used: list[str] = []

        for _ in range(settings.assistant_max_tool_rounds):
            data = llm.chat(messages, tools=tool_specs or None)
            assistant_message = _extract_assistant_message(data)
            if assistant_message is None:
                return self._degraded("El modelo devolvió una respuesta vacía.")
            messages.append(assistant_message)

            tool_calls = assistant_message.get("tool_calls")
            if not tool_calls:
                return {
                    "reply": _message_text(assistant_message),
                    "tools_used": tools_used,
                    "demo_mode": settings.assistant_demo_mcp_enabled,
                }

            for call in tool_calls:
                messages.append(self._execute_tool(mcp, call, tools_used))

        # Se agotaron las rondas de herramientas: pedir una respuesta final sin tools.
        final_message = _extract_assistant_message(llm.chat(messages))
        reply = _message_text(final_message or {}) or "No pude concretar una respuesta."
        return {
            "reply": reply,
            "tools_used": tools_used,
            "demo_mode": settings.assistant_demo_mcp_enabled,
        }

    def _execute_tool(
        self, mcp: McpStreamableHttpClient, call: Any, tools_used: list[str]
    ) -> dict[str, Any]:
        name = _tool_call_name(call)
        call_id = _tool_call_id(call)
        if not name:
            return {"role": "tool", "tool_call_id": call_id, "content": "Herramienta inválida."}
        try:
            result = mcp.call_tool(name, _tool_call_arguments(call))
            tools_used.append(name)
            text = _tool_result_text(result)
        except McpError:
            text = "La herramienta no pudo ejecutarse."
        return {"role": "tool", "tool_call_id": call_id, "content": text}

    def _api_key(self) -> str | None:
        secret = self._settings.assistant_llm_api_key
        if secret is None:
            return None
        value = secret.get_secret_value().strip()
        return value or None

    def _degraded(self, reason: str) -> dict[str, Any]:
        return {
            "reply": sanitize_plain_text_reply(reason),
            "tools_used": [],
            "demo_mode": self._settings.assistant_demo_mcp_enabled,
        }

    @staticmethod
    def _sanitize_history(history: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        if not isinstance(history, list):
            return []
        cleaned: list[dict[str, Any]] = []
        for item in history[-_HISTORY_MAX_TURNS:]:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            content = item.get("content")
            if role not in {"user", "assistant"} or not isinstance(content, str):
                continue
            cleaned.append({"role": role, "content": content[:_HISTORY_MAX_CONTENT_CHARS]})
        return cleaned


def _openai_tool(tool: McpTool) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.input_schema or {"type": "object", "properties": {}},
        },
    }


def _extract_assistant_message(data: dict[str, Any]) -> dict[str, Any] | None:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return None
    first = choices[0]
    if not isinstance(first, dict):
        return None
    message = first.get("message")
    if not isinstance(message, dict):
        return None
    content = message.get("content")
    normalized: dict[str, Any] = {
        "role": "assistant",
        "content": content if isinstance(content, str) else "",
    }
    tool_calls = message.get("tool_calls")
    if isinstance(tool_calls, list) and tool_calls:
        normalized["tool_calls"] = tool_calls
    return normalized


def _message_text(message: dict[str, Any]) -> str:
    content = message.get("content")
    return content.strip() if isinstance(content, str) else ""


def _tool_call_name(call: Any) -> str:
    function = call.get("function") if isinstance(call, dict) else None
    name = function.get("name") if isinstance(function, dict) else None
    return name if isinstance(name, str) else ""


def _tool_call_id(call: Any) -> str:
    if isinstance(call, dict):
        call_id = call.get("id")
        if isinstance(call_id, str):
            return call_id
    return "call_unknown"


def _tool_call_arguments(call: Any) -> dict[str, Any]:
    function = call.get("function") if isinstance(call, dict) else None
    raw = function.get("arguments") if isinstance(function, dict) else None
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return {}
    return {}


def _tool_result_text(result: dict[str, Any]) -> str:
    content = result.get("content")
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text") or ""))
        return "\n".join(parts)
    return json.dumps(result)
