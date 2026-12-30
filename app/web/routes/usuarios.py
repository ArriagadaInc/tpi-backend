"""Rutas web del modulo de usuarios del CRM (CRM-USUARIOS-2-MODULO).

Solo los Socios (ceo/cto) ven y usan ``/usuarios``; cualquier otro perfil recibe un
``403`` real (y el enlace no aparece en la barra). Toda accion exige token CSRF. La
baja muestra antes cuantos leads y reuniones tiene a su cargo (AC-4) y nunca borra.
``/cambiar-clave`` esta disponible para cualquier usuario autenticado.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from app.api.abuse import resolve_client_ip
from app.auth.models import AuthenticatedUser, is_superuser
from app.database.errors import DatabaseAppError
from app.models.usuario import (
    PROFILE_LABELS,
    UsuarioCurrentPasswordError,
    UsuarioError,
    profile_for_role,
)
from app.services.usuario_service import UsuarioService
from app.web.routes.auth import _RATE_LIMIT_MESSAGE, WEB_MUST_CHANGE_PASSWORD_KEY
from app.web.routes.leads import (
    _can_view_executive_dashboard,
    _get_csrf_token,
    _parse_uuid,
    _pop_flash,
    _require_web_user,
    _set_flash,
    _validate_csrf_token,
)

router = APIRouter()

_PROFILES = [
    ("socio", PROFILE_LABELS["socio"]),
    ("coordinador", PROFILE_LABELS["coordinador"]),
    ("runner", PROFILE_LABELS["runner"]),
    ("cuenta_tecnica", PROFILE_LABELS["cuenta_tecnica"]),
]


def _resolve_service(request: Request) -> UsuarioService:
    service: UsuarioService | None = getattr(request.app.state, "usuario_service", None)
    if service is not None:
        return service
    return UsuarioService()


def _base_context(request: Request, user: AuthenticatedUser, **extra: Any) -> dict[str, Any]:
    context: dict[str, Any] = {
        "request": request,
        "page_title": "Usuarios",
        "selected_user": user,
        "active_nav": "usuarios",
        "csrf_token": _get_csrf_token(request),
        "web_env_label": getattr(request.app.state, "web_env_label", ""),
        "public_site_url": getattr(request.app.state, "web_public_site_url", None),
        "can_view_executive_dashboard": _can_view_executive_dashboard(user),
        "profiles": _PROFILES,
        "flash_message": _pop_flash(request),
    }
    context.update(extra)
    return context


def _decorate_users(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    decorated: list[dict[str, Any]] = []
    for row in rows:
        rol = str(row.get("rol") or "")
        profile_key = profile_for_role(rol) or ""
        decorated.append(
            {
                **row,
                "profile_key": profile_key,
                "profile_label": PROFILE_LABELS.get(profile_key, rol),
                "activo": bool(row.get("activo")),
                "debe_cambiar_clave": bool(row.get("debe_cambiar_clave")),
            }
        )
    return decorated


def _redirect_usuarios() -> RedirectResponse:
    return RedirectResponse(url="/usuarios", status_code=303)


def _redirect_ficha(id_usuario: str) -> RedirectResponse:
    return RedirectResponse(url=f"/usuarios/{id_usuario}", status_code=303)


def _resolve_login_ip(request: Request) -> str | None:
    """IP real del cliente para el guard de intentos (None si no se puede conocer)."""
    settings = getattr(request.app.state, "settings", None)
    cidrs = getattr(settings, "web_trusted_proxy_cidrs", "") if settings else ""
    ip = resolve_client_ip(request, cidrs)
    if not ip or ip == "unknown":
        return None
    return ip


@router.get("/usuarios", response_class=HTMLResponse)
def usuarios_page(request: Request):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    service = _resolve_service(request)
    try:
        users = _decorate_users(service.list_users(user))
        load_error = None
    except (UsuarioError, DatabaseAppError):
        users = []
        load_error = "No fue posible cargar los usuarios. Intenta nuevamente."

    return request.app.state.templates.TemplateResponse(
        request,
        "usuarios.html",
        _base_context(request, user, users=users, load_error=load_error),
    )


@router.post("/usuarios", response_class=HTMLResponse)
async def usuarios_create(request: Request):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse("La sesion de seguridad ha expirado. Recarga la pagina.", 403)

    service = _resolve_service(request)
    try:
        await run_in_threadpool(
            service.create_user,
            user,
            nombre=str(form.get("nombre") or ""),
            usuario=str(form.get("usuario") or ""),
            perfil=str(form.get("perfil") or ""),
            clave=str(form.get("clave") or ""),
        )
        _set_flash(request, "Usuario creado correctamente.", "success")
    except UsuarioError as exc:
        _set_flash(request, exc.message, "error")
    except DatabaseAppError:
        _set_flash(request, "No fue posible crear el usuario.", "error")
    return _redirect_usuarios()


@router.get("/usuarios/{id_usuario}", response_class=HTMLResponse)
def usuario_ficha(request: Request, id_usuario: str):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    parsed = _parse_uuid(id_usuario)
    if parsed is None:
        return PlainTextResponse("Usuario invalido", status_code=400)

    service = _resolve_service(request)
    try:
        target = service.portfolio_counts(user, parsed)
    except UsuarioError as exc:
        return PlainTextResponse(exc.message, status_code=exc.status_code)
    except DatabaseAppError:
        return PlainTextResponse("No fue posible cargar los datos del usuario.", 400)

    es_propio = (user.username or "").strip().casefold() == str(
        target.get("usuario") or ""
    ).strip().casefold()
    return request.app.state.templates.TemplateResponse(
        request,
        "usuario_ficha.html",
        _base_context(
            request, user, target=target, es_propio=es_propio, page_title=target["nombre"]
        ),
    )


@router.get("/usuarios/{id_usuario}/baja", response_class=HTMLResponse)
def usuario_baja_confirm(request: Request, id_usuario: str):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    parsed = _parse_uuid(id_usuario)
    if parsed is None:
        return PlainTextResponse("Usuario invalido", status_code=400)

    service = _resolve_service(request)
    try:
        target = service.portfolio_counts(user, parsed)
    except UsuarioError as exc:
        return PlainTextResponse(exc.message, status_code=exc.status_code)
    except DatabaseAppError:
        return PlainTextResponse("No fue posible cargar los datos del usuario.", 400)

    return request.app.state.templates.TemplateResponse(
        request,
        "usuario_baja.html",
        _base_context(request, user, target=target),
    )


@router.post("/usuarios/{id_usuario}/baja", response_class=HTMLResponse)
async def usuario_baja(request: Request, id_usuario: str):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse("La sesion de seguridad ha expirado. Recarga la pagina.", 403)

    parsed = _parse_uuid(id_usuario)
    if parsed is None:
        return PlainTextResponse("Usuario invalido", status_code=400)

    service = _resolve_service(request)
    try:
        await run_in_threadpool(service.deactivate, user, parsed)
        _set_flash(request, "Usuario dado de baja.", "success")
    except UsuarioError as exc:
        _set_flash(request, exc.message, "error")
    except DatabaseAppError:
        _set_flash(request, "No fue posible dar de baja al usuario.", "error")
    return _redirect_usuarios()


@router.post("/usuarios/{id_usuario}/reactivar", response_class=HTMLResponse)
async def usuario_reactivar(request: Request, id_usuario: str):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse("La sesion de seguridad ha expirado. Recarga la pagina.", 403)

    parsed = _parse_uuid(id_usuario)
    if parsed is None:
        return PlainTextResponse("Usuario invalido", status_code=400)

    service = _resolve_service(request)
    try:
        await run_in_threadpool(service.reactivate, user, parsed)
        _set_flash(request, "Usuario reactivado.", "success")
    except UsuarioError as exc:
        _set_flash(request, exc.message, "error")
    except DatabaseAppError:
        _set_flash(request, "No fue posible reactivar al usuario.", "error")
    return _redirect_ficha(str(parsed))


@router.post("/usuarios/{id_usuario}/perfil", response_class=HTMLResponse)
async def usuario_cambiar_perfil(request: Request, id_usuario: str):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse("La sesion de seguridad ha expirado. Recarga la pagina.", 403)

    parsed = _parse_uuid(id_usuario)
    if parsed is None:
        return PlainTextResponse("Usuario invalido", status_code=400)

    service = _resolve_service(request)
    try:
        await run_in_threadpool(service.change_profile, user, parsed, str(form.get("perfil") or ""))
        _set_flash(request, "Perfil actualizado.", "success")
    except UsuarioError as exc:
        _set_flash(request, exc.message, "error")
    except DatabaseAppError:
        _set_flash(request, "No fue posible cambiar el perfil.", "error")
    return _redirect_ficha(str(parsed))


@router.post("/usuarios/{id_usuario}/clave", response_class=HTMLResponse)
async def usuario_restablecer_clave(request: Request, id_usuario: str):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse("La sesion de seguridad ha expirado. Recarga la pagina.", 403)

    parsed = _parse_uuid(id_usuario)
    if parsed is None:
        return PlainTextResponse("Usuario invalido", status_code=400)

    service = _resolve_service(request)
    try:
        await run_in_threadpool(service.reset_password, user, parsed, str(form.get("clave") or ""))
        _set_flash(request, "Clave restablecida. Deberá cambiarla al entrar.", "success")
    except UsuarioError as exc:
        _set_flash(request, exc.message, "error")
    except DatabaseAppError:
        _set_flash(request, "No fue posible restablecer la clave.", "error")
    return _redirect_ficha(str(parsed))


def _render_cambiar_clave(
    request: Request,
    user: AuthenticatedUser,
    *,
    error: dict[str, str] | None,
    status_code: int,
    must_change: bool,
):
    return request.app.state.templates.TemplateResponse(
        request,
        "cambiar_clave.html",
        {
            "request": request,
            "page_title": "Cambiar clave",
            "selected_user": user,
            # Sin enlace marcado como activo: la pantalla de clave no pertenece a una
            # seccion del menu (referencia usuarios1).
            "active_nav": None,
            "csrf_token": _get_csrf_token(request),
            "web_env_label": getattr(request.app.state, "web_env_label", ""),
            "public_site_url": getattr(request.app.state, "web_public_site_url", None),
            "can_view_executive_dashboard": _can_view_executive_dashboard(user),
            "must_change": must_change,
            "error": error,
        },
        status_code=status_code,
    )


@router.get("/cambiar-clave", response_class=HTMLResponse)
def cambiar_clave_form(request: Request):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    return _render_cambiar_clave(
        request,
        user,
        error=_pop_flash(request),
        status_code=200,
        must_change=bool(request.session.get(WEB_MUST_CHANGE_PASSWORD_KEY)),
    )


@router.post("/cambiar-clave", response_class=HTMLResponse)
async def cambiar_clave_submit(request: Request):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return _render_cambiar_clave(
            request,
            user,
            error={
                "message": "La sesion de seguridad ha expirado. Recarga la pagina.",
                "kind": "error",
            },
            status_code=403,
            must_change=bool(request.session.get(WEB_MUST_CHANGE_PASSWORD_KEY)),
        )

    # Con los intentos bloqueados no se evalua la clave actual: se responde igual que el
    # ingreso bloqueado y no cambia nada (AC-7). Los fallos de clave actual siguen contando
    # para el bloqueo, igual que un login fallido.
    guard = getattr(request.app.state, "login_attempt_guard", None)
    if guard is not None and guard.is_blocked(user.username, _resolve_login_ip(request)):
        return _render_cambiar_clave(
            request,
            user,
            error={"message": _RATE_LIMIT_MESSAGE, "kind": "error"},
            status_code=429,
            must_change=bool(request.session.get(WEB_MUST_CHANGE_PASSWORD_KEY)),
        )

    service = _resolve_service(request)
    try:
        result = await run_in_threadpool(
            service.change_own_password,
            user,
            clave_actual=str(form.get("clave_actual") or ""),
            clave=str(form.get("clave") or ""),
            clave_repetida=str(form.get("clave_repetida") or ""),
        )
    except UsuarioCurrentPasswordError as exc:
        # La clave actual no coincide: es un intento fallido de acceso y cuenta para
        # el bloqueo de ingreso (AC-2), igual que un login fallido.
        guard = getattr(request.app.state, "login_attempt_guard", None)
        if guard is not None:
            guard.record_failure(user.username, _resolve_login_ip(request))
        return _render_cambiar_clave(
            request,
            user,
            error={"message": exc.message, "kind": "error"},
            status_code=400,
            must_change=bool(request.session.get(WEB_MUST_CHANGE_PASSWORD_KEY)),
        )
    except UsuarioError as exc:
        return _render_cambiar_clave(
            request,
            user,
            error={"message": exc.message, "kind": "error"},
            status_code=400,
            must_change=bool(request.session.get(WEB_MUST_CHANGE_PASSWORD_KEY)),
        )
    except DatabaseAppError:
        return _render_cambiar_clave(
            request,
            user,
            error={"message": "No fue posible cambiar la clave.", "kind": "error"},
            status_code=400,
            must_change=bool(request.session.get(WEB_MUST_CHANGE_PASSWORD_KEY)),
        )

    # La sesion que concreta el cambio conserva su validez: actualiza su version para
    # que el guard no la invalide en la siguiente peticion (AC-1: "salvo la que la cambia").
    web_user = request.session.get("web_user")
    if isinstance(web_user, dict) and result.get("updated_at"):
        web_user["session_version"] = result["updated_at"]
        request.session["web_user"] = web_user

    request.session.pop(WEB_MUST_CHANGE_PASSWORD_KEY, None)
    _set_flash(request, "Clave cambiada correctamente.", "success")
    return RedirectResponse(url="/leads", status_code=303)
