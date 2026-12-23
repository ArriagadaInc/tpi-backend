"""Cliente DeepSeek compatible con OpenAI Chat Completions (urllib3 + stdlib).

Solo cubre lo que el orquestador necesita: ``/chat/completions`` con soporte de
``tools`` y ``tool_calls``, timeout acotado y transporte inyectable para pruebas.
"""

from __future__ import annotations

import json
from typing import Any

from app.services.assistant.transport import HttpTransport, Urllib3HttpTransport


class LlmError(RuntimeError):
    """Error controlado de la llamada al LLM (sin secretos en el mensaje)."""


class DeepSeekClient:
    """Cliente minimo del endpoint OpenAI-compatible de DeepSeek."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        *,
        timeout: float = 20.0,
        transport: HttpTransport | None = None,
    ) -> None:
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._transport: HttpTransport = transport or Urllib3HttpTransport()

    def chat(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        """Llama a ``/chat/completions`` y devuelve el payload JSON decodificado."""
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": 0.2,
            # deepseek-flash razona por defecto; al combinar razonamiento con tools el
            # servidor exigiria devolver reasoning_content, que el orquestador descarta.
            # Se desactiva el razonamiento para recibir solo content (CRM-ASISTENTE-MCP-3-BD-REAL).
            "thinking": {"type": "disabled"},
        }
        if tools:
            payload["tools"] = tools
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }
        try:
            response = self._transport.request(
                "POST", self._url, headers=headers, body=body, timeout=self._timeout
            )
        except LlmError:
            raise
        except Exception as exc:
            raise LlmError("No se pudo conectar con el modelo") from exc

        if response.status != 200:
            raise LlmError(f"El modelo respondió {response.status}")

        try:
            data = json.loads(response.body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise LlmError("Respuesta del modelo ilegible") from exc

        if not isinstance(data, dict):
            raise LlmError("Respuesta del modelo inválida")
        return data
