"""Authentication routes for the CRM web UX."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from app.api.abuse import resolve_client_ip
from app.auth.models import AuthenticationResult

router = APIRouter()

_RATE_LIMIT_MESSAGE = "Demasiados intentos fallidos. Intenta nuevamente en unos minutos."
_UNAVAILABLE_MESSAGE = "Autenticacion no disponible. Revisa la configuracion del ambiente."
_INVALID_MESSAGE = "Credenciales invalidas."

# Marca de sesion que obliga a cambiar la clave antes de seguir usando el CRM
# (CRM-USUARIOS-2-MODULO, AC-5). La fija el login cuando la clave es inicial o fue
# restablecida por un Socio, y la quita /cambiar-clave al concretar el cambio.
# pragma: allowlist nextline secret
WEB_MUST_CHANGE_PASSWORD_KEY = "_tpi_web_must_change_password"  # noqa: S105


def _resolve_auth_provider(request: Request):
    provider = getattr(request.app.state, "auth_provider", None)
    return provider


def _resolve_login_ip(request: Request, trusted_proxy_cidrs: str) -> str | None:
    """Resuelve la IP real del cliente; ``None`` si no se puede conocer (AC-1)."""
    ip = resolve_client_ip(request, trusted_proxy_cidrs)
    if not ip or ip == "unknown":
        return None
    return ip


def _login_template_response(request: Request, error: str, status_code: int):
    return request.app.state.templates.TemplateResponse(
        request,
        "login.html",
        {
            "request": request,
            "page_title": "Acceso CRM",
            "error": error,
            "provisional_mode": False,
        },
        status_code=status_code,
    )


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    if request.session.get("web_user"):
        return RedirectResponse(url="/leads", status_code=307)
    return request.app.state.templates.TemplateResponse(
        request,
        "login.html",
        {
            "request": request,
            "page_title": "Acceso CRM",
            "error": None,
            "provisional_mode": True,
        },
    )


@router.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request):
    form = await request.form()
    username = str(form.get("username", "")).strip()
    password = str(form.get("password", "")).strip()

    provider = _resolve_auth_provider(request)
    if provider is None:
        return _login_template_response(request, _UNAVAILABLE_MESSAGE, 503)

    settings = request.app.state.settings
    ip = _resolve_login_ip(request, settings.web_trusted_proxy_cidrs)
    guard = request.app.state.login_attempt_guard
    if guard.is_blocked(username, ip):
        # Sin evaluar la clave y sin revelar si el usuario existe (AC-1).
        return _login_template_response(request, _RATE_LIMIT_MESSAGE, 429)

    result: AuthenticationResult = await run_in_threadpool(
        provider.authenticate, username, password
    )
    if result.status == "authenticated" and result.user is not None:
        guard.reset_user(username, ip)
        request.session["web_user"] = {
            "subject": result.user.subject,
            "username": result.user.username,
            "display_name": result.user.display_name,
            "role": result.user.role,
            "advisor_id": (
                str(result.user.advisor_id) if result.user.advisor_id is not None else None
            ),
            "session_version": result.session_version,
        }
        if result.must_change_password:
            # Clave inicial o restablecida: obligar al cambio antes de seguir (AC-5).
            request.session[WEB_MUST_CHANGE_PASSWORD_KEY] = True
            return RedirectResponse(url="/cambiar-clave", status_code=303)
        return RedirectResponse(url="/leads", status_code=303)

    if result.status == "unavailable":
        error = _UNAVAILABLE_MESSAGE
        status_code = 503
    else:
        error = _INVALID_MESSAGE
        status_code = 401
        guard.record_failure(username, ip)

    return _login_template_response(request, error, status_code)


@router.get("/logout")
def logout(request: Request) -> RedirectResponse:
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)
