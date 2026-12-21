"""Rutas web del asistente (CRM-ASISTENTE-MCP-1, AC-4).

``POST /asistente/preguntar`` y ``GET /asistente/estado`` con RBAC estricto, CSRF,
rate limit y ejecucion no bloqueante. Reglas fail-closed: flag apagado -> 404; sin
sesion -> 401; rol no autorizado -> 403; CSRF invalido -> 403; rate limit -> 429.
Ningun endpoint expone API keys, tokens ni URLs internas.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.services.assistant.orchestrator import AssistantOrchestrator
from app.web.routes.leads import _require_web_user, _validate_csrf_token

router = APIRouter()

_HISTORY_MAX_TURNS = 20
_HISTORY_MAX_CONTENT_CHARS = 2000


def _error(message: str, status_code: int) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status_code)


def _authorized(request: Request) -> JSONResponse | None:
    """Devuelve la respuesta de rechazo o ``None`` si la peticion esta autorizada."""
    settings = request.app.state.settings
    if not settings.assistant_enabled:
        return _error("No disponible", 404)
    user = _require_web_user(request)
    if user is None:
        return _error("No autenticado", 401)
    if user.role not in settings.assistant_allowed_roles_set:
        return _error("No autorizado", 403)
    return None


def _safe_history(raw: Any) -> list[dict[str, Any]]:
    """Recorte seguro del historial: solo turnos user/assistant, contenido acotado."""
    if not isinstance(raw, list):
        return []
    cleaned: list[dict[str, Any]] = []
    for item in raw[-_HISTORY_MAX_TURNS:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in {"user", "assistant"} or not isinstance(content, str):
            continue
        cleaned.append({"role": role, "content": content[:_HISTORY_MAX_CONTENT_CHARS]})
    return cleaned


@router.get("/asistente/estado")
async def asistente_estado(request: Request) -> JSONResponse:
    """Estado del asistente para el widget (solo usuarios autorizados)."""
    rejection = _authorized(request)
    if rejection is not None:
        return rejection
    settings = request.app.state.settings
    return JSONResponse(
        {
            "enabled": True,
            "allowed": True,
            "demo_mode": settings.assistant_demo_mcp_enabled,
        }
    )


@router.post("/asistente/preguntar")
async def asistente_preguntar(request: Request) -> JSONResponse:
    """Responde una pregunta del usuario, sin bloquear el event loop."""
    rejection = _authorized(request)
    if rejection is not None:
        return rejection

    settings = request.app.state.settings
    user = _require_web_user(request)
    if user is None:
        return _error("No autenticado", 401)

    try:
        payload = await request.json()
    except Exception:
        return _error("Cuerpo inválido", 400)
    if not isinstance(payload, dict):
        return _error("Cuerpo inválido", 400)

    if not _validate_csrf_token(request, payload.get("csrf_token")):
        return _error("Token CSRF inválido", 403)

    limiter = request.app.state.assistant_rate_limiter
    if not limiter.allow(user.username):
        return _error("Demasiadas preguntas. Intenta de nuevo más tarde.", 429)

    message = str(payload.get("mensaje") or "").strip()
    if not message:
        return _error("Escribe una pregunta.", 400)
    if len(message) > settings.assistant_max_message_chars:
        return _error("La pregunta es demasiado larga.", 400)

    history = _safe_history(payload.get("historial"))
    orchestrator = AssistantOrchestrator(settings)
    result = await run_in_threadpool(orchestrator.ask, message, history, user.role)
    return JSONResponse(result)
