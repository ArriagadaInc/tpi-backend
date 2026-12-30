"""Rutas web de la agenda de reuniones (CRM-AGENDA-2-CALENDARIO).

GET /agenda muestra la vista de semana (con navegacion anterior/siguiente/hoy) y la
vista de lista de proximas reuniones, con filtro por responsable. Las acciones de
agendar, reagendar, cancelar, marcar realizada y marcar no asistio viven bajo
``/leads/{lead_id}/agenda/*`` y comparten el token CSRF, la autorizacion server-side y
el fallo cerrado del resto del CRM. La autorizacion la resuelve el servicio con la base;
la interfaz solo guia (AC-2, AC-3, AC-6).
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from app.auth.models import AuthenticatedUser
from app.database.errors import DatabaseAppError
from app.models.agenda import (
    AGENDA_TZ,
    AgendaConflictError,
    AgendaNotFoundError,
    AgendaPermissionError,
    AgendaValidationError,
)
from app.web.agenda_presentation import (
    HORA_FIN,
    HORA_INI,
    agrupar_por_dia,
    build_week_grid,
    color_map,
    rango_label,
    resolve_agenda_service,
    resumen_semana,
)
from app.web.routes.leads import (
    _build_detail_redirect_url_from_value,
    _build_query_url,
    _can_view_executive_dashboard,
    _get_csrf_token,
    _parse_date,
    _parse_uuid,
    _pop_flash,
    _require_web_user,
    _resolve_detail_context,
    _set_flash,
    _validate_csrf_token,
)

router = APIRouter()

_DIAS_SEMANA = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")


def _render_detail_error(request: Request, lead_id: str, message: str, status_code: int) -> Any:
    context, _ = _resolve_detail_context(
        request,
        lead_id,
        lead_not_found=(status_code == 404),
        error_message=message,
    )
    return request.app.state.templates.TemplateResponse(
        request, "lead_detail.html", context, status_code=status_code
    )


def _handle_agenda_error(request: Request, lead_id: str, exc: Exception) -> Any:
    if isinstance(exc, AgendaNotFoundError):
        return _render_detail_error(request, lead_id, str(exc), 404)
    if isinstance(exc, AgendaPermissionError):
        return _render_detail_error(request, lead_id, str(exc), 403)
    if isinstance(exc, AgendaConflictError):
        return _render_detail_error(request, lead_id, str(exc), 409)
    if isinstance(exc, (AgendaValidationError, ValueError, TypeError)):
        return _render_detail_error(request, lead_id, str(exc), 400)
    if isinstance(exc, DatabaseAppError):
        return _render_detail_error(
            request, lead_id, "No fue posible completar la operación de la agenda.", 400
        )
    raise exc


def _monday_of(fecha: date) -> date:
    return fecha - timedelta(days=fecha.weekday())


def _resolve_responsable_por_identidad(
    user: AuthenticatedUser, responsables: list[dict[str, Any]]
) -> dict[str, Any] | None:
    """Responsable del propio calendario del usuario, o ``None`` si no lo tiene.

    CRM-PROD-AJUSTES-B-2 (AC-2): el Coordinador y el Socio se resuelven por su
    ``advisor_id`` si es un responsable activo. Un Socio antiguo o en simple-dev sin
    ``advisor_id`` cae a una coincidencia exacta normalizada (strip + casefold) de
    ``display_name`` contra responsables con ``rol == "socio"``, solo si el match es
    unico. Fuera de esos casos no hay calendario personal.
    """
    advisor_id = getattr(user, "advisor_id", None)
    for responsable in responsables:
        if advisor_id is not None and str(responsable.get("id_asesor")) == str(advisor_id):
            return responsable

    if user.role != "ceo":
        return None
    nombre = (user.display_name or "").strip().casefold()
    if not nombre:
        return None
    coincidencias = [
        r
        for r in responsables
        if str(r.get("rol")) == "socio" and str(r.get("nombre") or "").strip().casefold() == nombre
    ]
    return coincidencias[0] if len(coincidencias) == 1 else None


def _resolve_responsable_filter(
    raw: str | None, user: AuthenticatedUser, responsables: list[dict[str, Any]]
) -> UUID | None:
    """Resuelve el filtro de responsable de GET /agenda (CRM-PROD-AJUSTES-B-1, AC-1).

    ``responsable=todos`` es explicito y deliberado; sin parametro, el Coordinador y
    el Socio abren su propio calendario personal y la Cuenta tecnica (cto) abre
    siempre «Todos» (no tiene calendario comercial); cualquier otro perfil abre
    «Todos».
    """
    if raw is not None:
        if str(raw).strip() == "todos":
            return None
        return _parse_uuid(raw)

    if user.role == "cto":
        return None
    if user.role in {"ceo", "coordinator"}:
        responsable = _resolve_responsable_por_identidad(user, responsables)
        return UUID(str(responsable["id_asesor"])) if responsable is not None else None
    return None


def _agenda_subline(
    responsable_id: UUID | None,
    responsables: list[dict[str, Any]],
    user: AuthenticatedUser,
) -> str:
    """Subtitulo de /agenda en lenguaje de negocio para la vista actual (AC-1)."""
    if responsable_id is None:
        return "Calendario común de reuniones de asesoría."
    nombre = next(
        (r.get("nombre") for r in responsables if str(r.get("id_asesor")) == str(responsable_id)),
        None,
    )
    if nombre is None:
        return "Calendario común de reuniones de asesoría."
    propio = _resolve_responsable_por_identidad(user, responsables)
    if propio is not None and str(propio.get("id_asesor")) == str(responsable_id):
        return "Tu calendario personal de asesoría."
    return f"Calendario de asesoría de {nombre}."


def _build_chips_responsable(
    responsables: list[dict[str, Any]],
    responsable_id: UUID | None,
    colores: dict[str, str],
    base: dict[str, Any],
    vista_actual: str,
) -> list[dict[str, Any]]:
    todos = {
        "label": "Todos",
        "color": None,
        "activo": responsable_id is None,
        "url": _build_query_url("/agenda", {**base, "responsable": "todos", "vista": vista_actual}),
    }
    resto = [
        {
            "label": r.get("nombre"),
            "color": colores.get(str(r.get("nombre")), "slate"),
            "activo": responsable_id is not None and str(r.get("id_asesor")) == str(responsable_id),
            "url": _build_query_url(
                "/agenda", {**base, "responsable": str(r.get("id_asesor")), "vista": vista_actual}
            ),
        }
        for r in responsables
    ]
    return [todos, *resto]


@router.get("/agenda", response_class=HTMLResponse)
def agenda_page(request: Request):
    user = _require_web_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=307)

    agenda = resolve_agenda_service(request)
    now = datetime.now(AGENDA_TZ)
    hoy = now.date()
    fecha_ref = _parse_date(request.query_params.get("fecha")) or hoy
    monday = _monday_of(fecha_ref)
    desde = datetime.combine(monday, time(0, 0), tzinfo=AGENDA_TZ)
    hasta = desde + timedelta(days=7)
    vista = request.query_params.get("vista") or "semana"

    try:
        responsables = agenda.list_responsables()
        responsable_id = _resolve_responsable_filter(
            request.query_params.get("responsable"), user, responsables
        )
        citas_semana = agenda.get_agenda(
            desde=desde, hasta=hasta, responsable_id=responsable_id, user=user
        )
        proximas = agenda.get_proximas_citas(desde=now, responsable_id=responsable_id, user=user)
        unavailable = False
    except (DatabaseAppError, ValueError, TypeError):
        responsables = []
        responsable_id = None
        citas_semana = []
        proximas = []
        unavailable = True

    colores = color_map(responsables)
    dias_semana = build_week_grid(citas_semana, monday, hoy, now, colores)
    grupos_proximas = agrupar_por_dia(proximas, hoy, colores)
    vista_actual = "lista" if vista == "lista" else "semana"
    base = {
        "fecha": monday.isoformat(),
        "responsable": "todos" if responsable_id is None else str(responsable_id),
    }
    chips_responsable = _build_chips_responsable(
        responsables, responsable_id, colores, base, vista_actual
    )

    context: dict[str, Any] = {
        "request": request,
        "selected_user": user,
        "active_nav": "agenda",
        "can_view_executive_dashboard": _can_view_executive_dashboard(user),
        "web_env_label": getattr(request.app.state, "web_env_label", ""),
        "public_site_url": getattr(request.app.state, "web_public_site_url", None),
        "csrf_token": _get_csrf_token(request),
        "page_title": "Agenda",
        "subline": _agenda_subline(responsable_id, responsables, user),
        "vista": vista,
        "dias_semana": dias_semana,
        "proximas": proximas,
        "responsables": responsables,
        "responsable_id": str(responsable_id) if responsable_id else None,
        "semana_label": f"{monday:%d/%m/%Y}",
        "rango_label": rango_label(monday),
        "vista_actual": vista_actual,
        "grupos_proximas": grupos_proximas,
        "resumen": resumen_semana(citas_semana),
        "chips_responsable": chips_responsable,
        "horas": list(range(HORA_INI, HORA_FIN)),
        "hora_ini": HORA_INI,
        "vista_urls": {
            "semana": _build_query_url("/agenda", {**base, "vista": "semana"}),
            "lista": _build_query_url("/agenda", {**base, "vista": "lista"}),
        },
        "semana_anterior": _build_query_url(
            "/agenda",
            {**base, "fecha": (monday - timedelta(days=7)).isoformat(), "vista": vista_actual},
        ),
        "semana_siguiente": _build_query_url(
            "/agenda",
            {**base, "fecha": (monday + timedelta(days=7)).isoformat(), "vista": vista_actual},
        ),
        "semana_hoy": _build_query_url(
            "/agenda", {**base, "fecha": hoy.isoformat(), "vista": vista_actual}
        ),
        "unavailable": unavailable,
        "flash_message": _pop_flash(request),
    }
    return request.app.state.templates.TemplateResponse(request, "agenda.html", context)


@router.get("/agenda/disponibilidad", response_class=JSONResponse)
def agenda_disponibilidad(request: Request):
    user = _require_web_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=307)
    agenda = resolve_agenda_service(request)
    if not agenda.can_agendar(user):
        return JSONResponse({"detail": "Esta acción no está disponible para este perfil"}, 403)
    responsable_id = _parse_uuid(request.query_params.get("responsable_id"))
    fecha = _parse_date(request.query_params.get("fecha"))
    if responsable_id is None or fecha is None:
        return JSONResponse({"detail": "Faltan responsable y fecha"}, 400)
    excluir_cita_id = _parse_uuid(request.query_params.get("excluir_cita_id"))
    try:
        ocupados = agenda.get_disponibilidad(
            responsable_id=responsable_id, fecha=fecha, excluir_cita_id=excluir_cita_id
        )
    except (DatabaseAppError, ValueError, TypeError):
        return JSONResponse({"detail": "No disponible"}, 503)
    return JSONResponse({"ocupados": ocupados})


def _parse_duracion(value: str | None) -> int:
    try:
        return int(str(value or "").strip())
    except ValueError as exc:
        raise AgendaValidationError("La duración no es válida") from exc


def _parse_agendar_form(form: Any) -> dict[str, Any]:
    return {
        "responsable_id": _parse_uuid(str(form.get("responsable_id") or "")),
        "fecha": str(form.get("fecha") or "").strip(),
        "hora": str(form.get("hora") or "").strip(),
        "duracion": _parse_duracion(str(form.get("duracion") or "")),
        "modalidad": str(form.get("modalidad") or "").strip(),
        "enlace": str(form.get("enlace") or "").strip() or None,
        "nota": str(form.get("nota") or "").strip() or None,
    }


def _guard_form(request: Request, lead_id: str, form: Any) -> Any:
    user = _require_web_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=307)
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return _render_detail_error(
            request,
            lead_id,
            "La sesión de seguridad ha expirado. Recarga la página e intenta nuevamente.",
            403,
        )
    return user


@router.post("/leads/{lead_id}/agenda/agendar", response_class=HTMLResponse)
async def agenda_agendar(request: Request, lead_id: str):
    form = await request.form()
    guarded = _guard_form(request, lead_id, form)
    if isinstance(guarded, HTMLResponse) or isinstance(guarded, RedirectResponse):
        return guarded
    user: AuthenticatedUser = guarded
    return_to = str(form.get("return_to") or "")
    try:
        data = _parse_agendar_form(form)
        if data["responsable_id"] is None or not data["fecha"] or not data["hora"]:
            raise AgendaValidationError("Completa fecha, hora y responsable")
        agenda = resolve_agenda_service(request)
        await run_in_threadpool(
            agenda.agendar,
            lead_id=UUID(lead_id),
            responsable_id=data["responsable_id"],
            fecha=data["fecha"],
            hora=data["hora"],
            duracion=data["duracion"],
            modalidad=data["modalidad"],
            link=data["enlace"],
            nota=data["nota"],
            actor=user,
        )
    except (
        AgendaNotFoundError,
        AgendaPermissionError,
        AgendaConflictError,
        AgendaValidationError,
        DatabaseAppError,
        ValueError,
        TypeError,
    ) as exc:
        return _handle_agenda_error(request, lead_id, exc)
    _set_flash(request, "Reunión agendada correctamente.")
    return RedirectResponse(
        url=_build_detail_redirect_url_from_value(lead_id, return_to), status_code=303
    )


@router.post("/leads/{lead_id}/agenda/reagendar", response_class=HTMLResponse)
async def agenda_reagendar(request: Request, lead_id: str):
    form = await request.form()
    guarded = _guard_form(request, lead_id, form)
    if isinstance(guarded, HTMLResponse) or isinstance(guarded, RedirectResponse):
        return guarded
    user: AuthenticatedUser = guarded
    return_to = str(form.get("return_to") or "")
    try:
        data = _parse_agendar_form(form)
        cita_id = _parse_uuid(str(form.get("cita_id") or ""))
        if cita_id is None:
            raise AgendaValidationError("Falta la reunión a reagendar")
        if data["responsable_id"] is None or not data["fecha"] or not data["hora"]:
            raise AgendaValidationError("Completa fecha, hora y responsable")
        agenda = resolve_agenda_service(request)
        await run_in_threadpool(
            agenda.reagendar,
            cita_id=cita_id,
            responsable_id=data["responsable_id"],
            fecha=data["fecha"],
            hora=data["hora"],
            duracion=data["duracion"],
            modalidad=data["modalidad"],
            link=data["enlace"],
            nota=data["nota"],
            actor=user,
        )
    except (
        AgendaNotFoundError,
        AgendaPermissionError,
        AgendaConflictError,
        AgendaValidationError,
        DatabaseAppError,
        ValueError,
        TypeError,
    ) as exc:
        return _handle_agenda_error(request, lead_id, exc)
    _set_flash(request, "Reunión reagendada correctamente.")
    return RedirectResponse(
        url=_build_detail_redirect_url_from_value(lead_id, return_to), status_code=303
    )


@router.post("/leads/{lead_id}/agenda/cancelar", response_class=HTMLResponse)
async def agenda_cancelar(request: Request, lead_id: str):
    form = await request.form()
    guarded = _guard_form(request, lead_id, form)
    if isinstance(guarded, HTMLResponse) or isinstance(guarded, RedirectResponse):
        return guarded
    user: AuthenticatedUser = guarded
    return_to = str(form.get("return_to") or "")
    try:
        cita_id = _parse_uuid(str(form.get("cita_id") or ""))
        if cita_id is None:
            raise AgendaValidationError("Falta la reunión a cancelar")
        motivo = str(form.get("motivo") or "").strip()
        agenda = resolve_agenda_service(request)
        await run_in_threadpool(agenda.cancelar, cita_id=cita_id, motivo=motivo, actor=user)
    except (
        AgendaNotFoundError,
        AgendaPermissionError,
        AgendaConflictError,
        AgendaValidationError,
        DatabaseAppError,
        ValueError,
        TypeError,
    ) as exc:
        return _handle_agenda_error(request, lead_id, exc)
    _set_flash(request, "Reunión cancelada.")
    return RedirectResponse(
        url=_build_detail_redirect_url_from_value(lead_id, return_to), status_code=303
    )


@router.post("/leads/{lead_id}/agenda/realizada", response_class=HTMLResponse)
async def agenda_realizada(request: Request, lead_id: str):
    return await _agenda_outcome(request, lead_id, realizada=True)


@router.post("/leads/{lead_id}/agenda/no-asistio", response_class=HTMLResponse)
async def agenda_no_asistio(request: Request, lead_id: str):
    return await _agenda_outcome(request, lead_id, realizada=False)


async def _agenda_outcome(request: Request, lead_id: str, *, realizada: bool) -> Any:
    form = await request.form()
    guarded = _guard_form(request, lead_id, form)
    if isinstance(guarded, HTMLResponse) or isinstance(guarded, RedirectResponse):
        return guarded
    user: AuthenticatedUser = guarded
    return_to = str(form.get("return_to") or "")
    try:
        cita_id = _parse_uuid(str(form.get("cita_id") or ""))
        if cita_id is None:
            raise AgendaValidationError("Falta la reunión a actualizar")
        agenda = resolve_agenda_service(request)
        if realizada:
            await run_in_threadpool(agenda.marcar_realizada, cita_id=cita_id, actor=user)
        else:
            await run_in_threadpool(agenda.marcar_no_asistio, cita_id=cita_id, actor=user)
    except (
        AgendaNotFoundError,
        AgendaPermissionError,
        AgendaConflictError,
        AgendaValidationError,
        DatabaseAppError,
        ValueError,
        TypeError,
    ) as exc:
        return _handle_agenda_error(request, lead_id, exc)
    _set_flash(
        request,
        "Reunión marcada como realizada." if realizada else "Reunión marcada como no asistida.",
    )
    return RedirectResponse(
        url=_build_detail_redirect_url_from_value(lead_id, return_to), status_code=303
    )
