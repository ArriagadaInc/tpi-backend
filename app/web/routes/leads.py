"""CRM leads routes for the web UX."""

from __future__ import annotations

import secrets
from datetime import UTC, date, datetime, timedelta
from typing import Any, cast
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException

from app.attachments.validation import (
    ATTACHMENT_MIME_TYPES,
    MAX_ATTACHMENT_BYTES,
    MAX_FILES_PER_NOTE,
    MAX_REQUEST_BYTES,
    AttachmentValidationError,
    ValidatedAttachment,
    validate_attachment_content,
)
from app.auth.models import AuthenticatedUser, UserRole, is_superuser
from app.database.errors import DatabaseAppError
from app.models.crm_states import (
    CRM_STATE_CONTRACT,
    crm_state_label,
    normalize_crm_state_for_display,
)
from app.models.crm_transitions import (
    MOTIVO_NO_RECONTACTAR,
    MOTIVOS_PERDIDA,
    PerdidaValidationError,
    allowed_transition_targets,
    normalize_motivo_perdida,
)
from app.models.lead_assignment import (
    LeadAssignmentConflictError,
    LeadAssignmentValidationError,
)
from app.models.lead_state import LeadStateConflictError
from app.services.xlsx_export import ExportLimitExceededError
from app.web.agenda_presentation import build_lead_agenda_context, resolve_agenda_service
from app.web.dependencies import build_service_for_web, resolve_estudio_pension_service
from app.web.lead_funnel_timeline import build_lead_funnel_timeline
from app.web.presentation import (
    build_study_timeline_items,
    build_timeline_items,
    merge_timeline_items,
    parse_lead_comments,
    state_history_cutover_notice,
)

router = APIRouter()
_WRITE_ROLES = {"tester", "advisor", "coordinator", "operations", "admin"}
_CLEANUP_ROLES = {"tester", "admin"}
_FLASH_KEY = "_tpi_web_flash"
_CSRF_KEY = "_tpi_web_csrf_token"


def _require_web_user(request: Request) -> AuthenticatedUser | None:
    user = request.session.get("web_user")
    if not isinstance(user, dict):
        return None
    subject = str(user.get("subject", "")).strip()
    username = str(user.get("username", "")).strip()
    display_name = str(user.get("display_name", "")).strip()
    role = str(user.get("role", "")).strip()
    if not subject or not username or not display_name or not role:
        return None
    return AuthenticatedUser(
        subject=subject,
        username=username,
        display_name=display_name,
        role=cast(UserRole, role),
        advisor_id=_parse_session_advisor_id(user.get("advisor_id")),
    )


def _parse_session_advisor_id(value: Any) -> UUID | None:
    """Parse the session ``advisor_id``; a malformed value fails closed to ``None``.

    The session value is derived server-side at login from the authenticated user,
    never from client input, but it is still validated on read.
    """
    if value is None:
        return None
    try:
        return UUID(str(value).strip())
    except (ValueError, AttributeError):
        return None


def _can_write(user: AuthenticatedUser | None) -> bool:
    if not user:
        return False
    return is_superuser(user.role) or user.role in _WRITE_ROLES


def _can_simulate(user: AuthenticatedUser | None) -> bool:
    """Whether the user may open the simulator and see the «Estudios de pensión» card."""
    if not user:
        return False
    return is_superuser(user.role) or user.role in {"executive", "coordinator"}


def _can_view_executive_dashboard(user: AuthenticatedUser | None) -> bool:
    """Whether to render the dashboard nav link.

    This only hides a link: /dashboard enforces the real 403 server-side.
    """
    return bool(user) and is_superuser(user.role)  # type: ignore[union-attr]


def _can_export_xlsx(user: AuthenticatedUser | None) -> bool:
    """Whether to render the export button.

    This only hides a button: /leads/export.xlsx enforces the real server-side
    authorization (403 for any non-ceo/cto authenticated role).
    """
    return bool(user) and is_superuser(user.role)  # type: ignore[union-attr]


def _export_filename(now: datetime | None = None) -> str:
    """Server-generated, predictable download filename (no user-controlled input)."""
    timestamp = now or datetime.now(UTC)
    return f"leads_export_{timestamp.strftime('%Y%m%d_%H%M%S')}.xlsx"


def _export_error_html(message: str) -> str:
    """Minimal, self-contained error page for the export (clear message, no PII)."""
    return (
        "<!doctype html><html lang='es'><head><meta charset='utf-8'>"
        "<title>Exportacion XLSX</title></head><body style='font-family:sans-serif;"
        "max-width:40rem;margin:3rem auto;padding:0 1rem'>"
        f"<h1>Exportacion XLSX</h1><p>{message}</p>"
        "<p><a href='/leads'>Volver a Leads</a></p></body></html>"
    )


def _active_filter_labels(sin_asignar: bool, estancado: bool) -> list[str]:
    """Visible chips describing the operational filters coming from the dashboard."""
    labels: list[str] = []
    if sin_asignar:
        labels.append("Solo leads sin asignar")
    if estancado:
        labels.append("Solo leads estancados")
    return labels


def _can_cleanup(user: AuthenticatedUser | None) -> bool:
    if not user:
        return False
    return is_superuser(user.role) or user.role in _CLEANUP_ROLES


def _estudio_fecha_label(value: Any) -> str:
    """Fecha/hora de guardado de un estudio en America/Santiago (AC-9)."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        try:
            return value.astimezone(ZoneInfo("America/Santiago")).strftime("%d/%m/%Y %H:%M")
        except (ValueError, OSError):
            return value.strftime("%d/%m/%Y %H:%M")
    return str(value)


_ATTACHMENT_EXTENSIONS = {"pdf": "pdf", "pdfe": "pdf", "png": "png", "jpg": "jpg"}


def _attachments_enabled(request: Request) -> bool:
    settings = getattr(request.app.state, "settings", None)
    return bool(getattr(settings, "attachments_enabled", False))


def _attachments_allow_pdf_embedded_files(request: Request) -> bool:
    settings = getattr(request.app.state, "settings", None)
    return bool(getattr(settings, "attachments_allow_pdf_embedded_files", True))


def _attachment_not_found() -> PlainTextResponse:
    """404 genérico para las causas de adjunto no disponible en el borrado."""
    return PlainTextResponse("No disponible", status_code=404)


def _attachment_unavailable_page() -> HTMLResponse:
    """Página amable para un adjunto no disponible (AC-6).

    La misma respuesta para un lead no visible, un uuid sin marca y un objeto
    no disponible: no revela cuál de las causas aplica.
    """
    return HTMLResponse(
        "<!doctype html><html lang='es'><head><meta charset='utf-8'>"
        "<title>Adjunto no disponible</title></head><body>"
        "<p>Este adjunto no esta disponible: puede estar escaneandose, "
        "bloqueado o eliminado.</p></body></html>",
        status_code=404,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


_ATTACHMENT_REJECTION_REASONS = {
    "empty_file": "el archivo esta vacio",
    "too_large": "supera el limite de 10 MB",
    "unsupported_type": "el tipo no esta permitido (solo PDF, PNG y JPEG)",
    "invalid_content": "el contenido esta danado o incompleto",
    "too_many_pixels": "la imagen tiene dimensiones excesivas",
    "pdf_encrypted": "PDF cifrado",
    "pdf_javascript": "PDF con JavaScript o acciones automaticas",
    "pdf_launch": "PDF con acciones automaticas",
    "pdf_embedded_files": "PDF con archivos incrustados",
}

_PDF_RESAVE_SUGGESTION = "vuelve a guardarlo con «Imprimir y Guardar como PDF»"


def _attachment_rejection_reason(code: str) -> str:
    reason = _ATTACHMENT_REJECTION_REASONS.get(code, "no es valido")
    if code in {"pdf_encrypted", "pdf_javascript", "pdf_launch"}:
        return f"{reason}; {_PDF_RESAVE_SUGGESTION}"
    return reason


def _build_attachment_rejection_message(rejections: list[tuple[int, int, str]]) -> str:
    """Arma el mensaje con la posición y el motivo de cada archivo rechazado (AC-1)."""
    parts = [
        f"Archivo {position} de {total}: {_attachment_rejection_reason(code)}"
        for position, total, code in rejections
    ]
    return "No se subio ningun archivo. " + "; ".join(parts) + "."


def _attachment_download_filename(verified_type: str) -> str:
    extension = _ATTACHMENT_EXTENSIONS.get(verified_type, "bin")
    return f"adjunto-{datetime.now(UTC).strftime('%Y%m%d')}.{extension}"


def _attachment_content_security_policy(verified_type: str) -> str:
    # El visor de PDF integrado del navegador no funciona con sandbox (AC-6);
    # la excepción queda documentada en docs/ADJUNTOS_COMENTARIOS_DISENO.md.
    if verified_type in ("pdf", "pdfe"):
        return "default-src 'none'"
    return "default-src 'none'; sandbox"


def _build_query_url(base_path: str, params: dict[str, Any]) -> str:
    query = {key: value for key, value in params.items() if value not in (None, "", [])}
    return f"{base_path}?{urlencode(query, doseq=True)}" if query else base_path


def _sanitize_return_to(return_to: str | None) -> str | None:
    if not return_to:
        return None

    candidate = return_to.strip()
    if not candidate or candidate.startswith("//"):
        return None

    parts = urlsplit(candidate)
    if parts.scheme or parts.netloc:
        return None
    if not parts.path.startswith("/leads"):
        return None

    return _build_query_url(
        parts.path, {key: values for key, values in parse_qs(parts.query).items()}
    )


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def _parse_uuid(value: str | None) -> UUID | None:
    """Accept only a well-formed UUID; anything else is ignored (fail closed)."""
    if not value:
        return None
    try:
        return UUID(str(value).strip())
    except (ValueError, AttributeError):
        return None


def _normalize_text(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = " ".join(str(value).strip().split())
    return normalized or None


def _parse_flag(value: str | None) -> bool:
    """Whitelisted truthy values for boolean query params."""
    if value is None:
        return False
    return str(value).strip().casefold() in {"1", "true", "si", "sí", "on", "yes"}


def _parse_int(value: str | None, default: int) -> int:
    if not value:
        return default
    try:
        return max(1, int(value))
    except ValueError:
        return default


def _resolve_service(request: Request):
    return getattr(request.app.state, "web_service", None) or build_service_for_web()


def _get_csrf_token(request: Request) -> str:
    token = request.session.get(_CSRF_KEY)
    if not isinstance(token, str) or not token:
        token = secrets.token_urlsafe(32)
        request.session[_CSRF_KEY] = token
    return token


def _validate_csrf_token(request: Request, token: str | None) -> bool:
    current = request.session.get(_CSRF_KEY)
    return (
        isinstance(current, str) and bool(current) and isinstance(token, str) and token == current
    )


def _set_flash(request: Request, message: str, kind: str = "success") -> None:
    request.session[_FLASH_KEY] = {"message": message, "kind": kind}


def _pop_flash(request: Request) -> dict[str, str] | None:
    payload = request.session.pop(_FLASH_KEY, None)
    if not isinstance(payload, dict):
        return None
    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        return None
    kind = payload.get("kind")
    return {
        "message": message.strip(),
        "kind": kind if isinstance(kind, str) else "success",
    }


def _parse_board_filters(params: Any) -> dict[str, Any]:
    """Parse and normalize the board query parameters into the service filters."""
    estado_raw = params.get("estado_lead") or None
    asesor_id = _parse_uuid(params.get("asesor"))
    return {
        "page": _parse_int(params.get("page"), 1),
        "page_size": 10,
        "search": params.get("search") or None,
        "afp_id": params.get("afp_id") or None,
        "estado": normalize_crm_state_for_display(estado_raw) or estado_raw,
        "sort_by": params.get("sort_by") or "created_at",
        "sort_direction": params.get("sort_direction") or "desc",
        "date_from": _parse_date(params.get("date_from")),
        "date_to": _parse_date(params.get("date_to")),
        "asesor_id": asesor_id,
        "origen": _normalize_text(params.get("origen")),
        "fuente": _normalize_text(params.get("fuente")),
        "sin_asignar": _parse_flag(params.get("sin_asignar")),
        "estancado": _parse_flag(params.get("estancado")),
    }


def _build_board_current_query(params: Any, filters: dict[str, Any]) -> dict[str, Any]:
    """Build the raw current-query dict used to rebuild URLs (page not included)."""
    return {
        "search": filters["search"],
        "afp_id": filters["afp_id"],
        "estado_lead": filters["estado"],
        "date_from": params.get("date_from") or None,
        "date_to": params.get("date_to") or None,
        "sort_by": filters["sort_by"],
        "sort_direction": filters["sort_direction"],
        "asesor": str(filters["asesor_id"]) if filters["asesor_id"] is not None else None,
        "origen": filters["origen"],
        "fuente": filters["fuente"],
        "sin_asignar": "1" if filters["sin_asignar"] else None,
        "estancado": "1" if filters["estancado"] else None,
    }


def _build_board_current_filters(params: Any, filters: dict[str, Any]) -> dict[str, Any]:
    """Build the template-facing ``current_filters`` dict (strings, empty defaults)."""
    return {
        "search": filters["search"] or "",
        "afp_id": filters["afp_id"] or "",
        "estado_lead": filters["estado"] or "",
        "date_from": params.get("date_from") or "",
        "date_to": params.get("date_to") or "",
        "sort_by": filters["sort_by"],
        "sort_direction": filters["sort_direction"],
        "asesor": str(filters["asesor_id"]) if filters["asesor_id"] is not None else "",
        "origen": filters["origen"] or "",
        "fuente": filters["fuente"] or "",
        "sin_asignar": filters["sin_asignar"],
        "estancado": filters["estancado"],
    }


def _board_page_url(current_query: dict[str, Any], page_number: int) -> str | None:
    """Build the pagination URL for ``page_number`` preserving the active filters."""
    if page_number < 1:
        return None
    query: dict[str, str | int] = {
        key: value for key, value in current_query.items() if value not in (None, "")
    }
    query["page"] = page_number
    return _build_query_url("/leads", query)


def _attach_board_detail_urls(board: dict[str, Any], current_board_url: str) -> dict[str, Any]:
    """Attach a ``detail_url`` (with the return-to URL) to every board solicitud."""
    board_solicitudes = []
    for row in list(board.get("solicitudes") or []):
        if isinstance(row, dict):
            item = dict(row)
            lead_id = item.get("id_lead")
            if lead_id:
                item["detail_url"] = _build_query_url(
                    f"/leads/{lead_id}",
                    {"return_to": current_board_url},
                )
            board_solicitudes.append(item)
        else:
            board_solicitudes.append(row)
    return {**board, "solicitudes": board_solicitudes}


def _resolve_board_data(request: Request) -> dict[str, Any]:
    service = _resolve_service(request)
    user = _require_web_user(request)
    params = request.query_params
    filters = _parse_board_filters(params)

    # PII masking is unconditionally role-based: only can_view_full_pii
    # (ceo/cto) bypasses masking. The environment flag does not override roles.
    effective_mask_pii = not (user is not None and service.can_view_full_pii(user))

    board = service.get_crm_bandeja(
        page=filters["page"],
        page_size=filters["page_size"],
        search=filters["search"],
        estado_lead=filters["estado"],
        afp_id=filters["afp_id"],
        date_from=filters["date_from"],
        date_to=filters["date_to"],
        sort_by=filters["sort_by"],
        sort_direction=filters["sort_direction"],
        masked=True,
        user=user,
        asesor_id=filters["asesor_id"],
        origen_lead=filters["origen"],
        fuente_actual=filters["fuente"],
        sin_asignar=filters["sin_asignar"],
        estancado=filters["estancado"],
    )
    afp_options = service.get_catalogo_afp()
    estado_options = service.get_crm_estado_lead_options()
    current_query = _build_board_current_query(params, filters)
    current_board_url = _build_query_url("/leads", current_query | {"page": filters["page"]})
    board = _attach_board_detail_urls(board, current_board_url)
    page = filters["page"]
    total_pages = int(board.get("total_pages") or 0)

    return {
        "board": board,
        "mask_pii": effective_mask_pii,
        "afp_options": afp_options,
        "estado_options": estado_options,
        "current_filters": _build_board_current_filters(params, filters),
        "active_filter_labels": _active_filter_labels(filters["sin_asignar"], filters["estancado"]),
        "page_title": "Leads",
        "selected_user": user,
        "can_view_executive_dashboard": _can_view_executive_dashboard(user),
        "can_export_xlsx": _can_export_xlsx(user),
        "export_url": _build_query_url("/leads/export.xlsx", current_query),
        "active_nav": "leads",
        # El boton Lista/Tablero solo pertenece a la bandeja /leads; la ficha y el
        # estudio tambien usan active_nav == 'leads' para el menu, pero no deben
        # mostrar el alternador (CRM-UI-4-AJUSTES, AC-2).
        "show_board_toggle": True,
        "can_write": _can_write(user),
        "csrf_token": _get_csrf_token(request),
        "web_env_label": getattr(request.app.state, "web_env_label", ""),
        "web_cleanup_enabled": bool(getattr(request.app.state, "web_cleanup_enabled", False)),
        "simulator_url": getattr(request.app.state, "web_simulator_url", None),
        "public_site_url": getattr(request.app.state, "web_public_site_url", None),
        "service_mode": "real" if hasattr(service, "repository") else "mock",
        "pagination_prev_url": _board_page_url(current_query, page - 1) if page > 1 else None,
        "pagination_next_url": (
            _board_page_url(current_query, page + 1) if page < total_pages else None
        ),
    }


def _board_return_url(current_query: dict[str, Any]) -> str:
    """Build the return-to URL for board cards (no page: the board is not paginated)."""
    return _build_query_url("/leads", current_query)


def _attach_card_detail_urls(cards: list[Any], return_to_url: str) -> list[Any]:
    """Attach a ``detail_url`` (with the return-to URL) to a list of board cards."""
    out: list[Any] = []
    for card in list(cards):
        if not isinstance(card, dict):
            out.append(card)
            continue
        item = dict(card)
        lead_id = item.get("id_lead")
        if lead_id:
            item["detail_url"] = _build_query_url(f"/leads/{lead_id}", {"return_to": return_to_url})
        out.append(item)
    return out


def _attach_active_meeting_flags(cards: list[Any], request: Request) -> None:
    """Mark board cards that already have an active meeting (CRM-UI-5-AJUSTES).

    The board cannot schedule a new meeting for a lead that already has one: the
    ficha would show «Reagendar» instead of the agendar form. The client uses the
    flag to explain why and what to do instead of navigating to a formless ficha.
    Fail-soft: if the agenda lookup is unavailable, no card is marked and the
    client keeps its existing behavior.
    """
    lead_ids: list[Any] = [
        card.get("id_lead") for card in cards if isinstance(card, dict) and card.get("id_lead")
    ]
    if not lead_ids:
        return
    try:
        agenda_service = resolve_agenda_service(request)
        active = agenda_service.get_lead_ids_with_agendada_cita(lead_ids)
    except DatabaseAppError:
        return
    if not active:
        return
    for card in cards:
        if isinstance(card, dict) and card.get("id_lead") and str(card["id_lead"]) in active:
            card["tiene_reunion_vigente"] = True


def _move_targets_for_lead(
    user: AuthenticatedUser | None, estado_lead: Any, motivo_perdida: Any
) -> list[str]:
    """Destinos permitidos para este perfil y lead, en el orden del embudo.

    Sale de ``allowed_transition_targets`` (unica fuente de las reglas); ni las
    plantillas ni el JavaScript duplican las transiciones (CRM-EMBUDO-3-TABLERO).
    """
    role = user.role if user is not None else ""
    estado = normalize_crm_state_for_display(estado_lead)
    motivo = normalize_motivo_perdida(motivo_perdida)
    allowed = allowed_transition_targets(role, estado, motivo)
    return [estado for estado in CRM_STATE_CONTRACT if estado in allowed]


def _attach_card_move_targets(cards: list[Any], user: AuthenticatedUser | None) -> list[Any]:
    """Enriquece cada tarjeta con sus destinos, estado canonico y motivo normalizado."""
    for card in cards:
        if not isinstance(card, dict):
            continue
        estado_canonical = normalize_crm_state_for_display(card.get("estado_lead"))
        motivo = normalize_motivo_perdida(card.get("motivo_perdida"))
        card["estado_canonical"] = estado_canonical
        card["motivo_perdida"] = motivo
        card["is_no_recontact"] = motivo == MOTIVO_NO_RECONTACTAR
        card["move_targets"] = _move_targets_for_lead(user, estado_canonical, motivo)
    return cards


def _detail_transition_context(
    user: AuthenticatedUser | None, selected_lead: Any
) -> dict[str, Any]:
    """Contexto de transicion de la ficha: estado canonico, motivo/detalle y destinos."""
    estado = normalize_crm_state_for_display(
        (selected_lead or {}).get("estado_lead") if selected_lead else None
    )
    motivo = normalize_motivo_perdida(
        (selected_lead or {}).get("motivo_perdida") if selected_lead else None
    )
    detalle = normalize_motivo_perdida(
        (selected_lead or {}).get("detalle_perdida") if selected_lead else None
    )
    return {
        "selected_lead_state_canonical": estado,
        "selected_lead_motivo_perdida": motivo,
        "selected_lead_detalle_perdida": detalle,
        "selected_lead_is_no_recontact": motivo == MOTIVO_NO_RECONTACTAR,
        "lead_transition_options": _move_targets_for_lead(user, estado, motivo),
        "motivos_perdida": list(MOTIVOS_PERDIDA),
    }


def _tablero_move_success_payload(
    user: AuthenticatedUser, estado_lead: str, motivo_perdida: str | None
) -> dict[str, Any]:
    """Respuesta de exito de ``/leads/tablero/{id}/mover`` con los nuevos destinos."""
    new_state = normalize_crm_state_for_display(estado_lead)
    new_motivo = normalize_motivo_perdida(motivo_perdida) if new_state == "perdido" else None
    return {
        "ok": True,
        "estado_lead": new_state,
        "motivo_perdida": new_motivo,
        "move_targets": _move_targets_for_lead(user, new_state, new_motivo),
    }


def _resolve_tablero_data(request: Request) -> dict[str, Any]:
    """Resolve the read-only Kanban board context from the same filters as the list."""
    service = _resolve_service(request)
    user = _require_web_user(request)
    params = request.query_params
    filters = _parse_board_filters(params)

    result = service.get_crm_tablero(
        user=user,
        search=filters["search"],
        estado_lead=filters["estado"],
        afp_id=filters["afp_id"],
        date_from=filters["date_from"],
        date_to=filters["date_to"],
        sort_by=filters["sort_by"],
        sort_direction=filters["sort_direction"],
        asesor_id=filters["asesor_id"],
        origen_lead=filters["origen"],
        fuente_actual=filters["fuente"],
        sin_asignar=filters["sin_asignar"],
        estancado=filters["estancado"],
    )
    current_query = _build_board_current_query(params, filters)
    return_to_url = _board_return_url(current_query)
    columns: list[dict[str, Any]] = []
    for column in result["columns"]:
        cards = _attach_card_detail_urls(column["cards"], return_to_url)
        _attach_active_meeting_flags(cards, request)
        cards = _attach_card_move_targets(cards, user)
        item = {**column, "cards": cards}
        if column["has_more"]:
            item["more_url"] = _build_query_url(
                "/leads/tablero/columna",
                {**current_query, "estado": column["estado"], "offset": len(cards)},
            )
        columns.append(item)
    return {
        "columns": columns,
        "current_filters": _build_board_current_filters(params, filters),
        # Movimiento de tarjetas (CRM-UI-5): solo roles de escritura; el cliente
        # refleja exactamente lo que el servicio permite y nunca inventa reglas.
        "can_move": _can_write(user),
        "move_states": service.get_crm_estado_lead_options_for_update(actor=user),
        "motivos_perdida": list(MOTIVOS_PERDIDA),
        "csrf_token": _get_csrf_token(request),
    }


def _resolve_tablero_columna_data(request: Request) -> dict[str, Any]:
    """Resolve one column's next cards for the «Ver más» gesture (AC-7)."""
    service = _resolve_service(request)
    user = _require_web_user(request)
    params = request.query_params
    estado = normalize_crm_state_for_display(params.get("estado"))
    if estado is None:
        raise ValueError("estado invalido")
    filters = _parse_board_filters(params)
    offset_raw = params.get("offset")
    try:
        offset = max(0, int(offset_raw)) if offset_raw else 0
    except ValueError:
        offset = 0

    result = service.get_crm_tablero_columna(
        estado,
        offset=offset,
        user=user,
        search=filters["search"],
        afp_id=filters["afp_id"],
        date_from=filters["date_from"],
        date_to=filters["date_to"],
        sort_by=filters["sort_by"],
        sort_direction=filters["sort_direction"],
        asesor_id=filters["asesor_id"],
        origen_lead=filters["origen"],
        fuente_actual=filters["fuente"],
        sin_asignar=filters["sin_asignar"],
        estancado=filters["estancado"],
    )
    current_query = _build_board_current_query(params, filters)
    return_to_url = _board_return_url(current_query)
    cards = _attach_card_detail_urls(result["cards"], return_to_url)
    _attach_active_meeting_flags(cards, request)
    cards = _attach_card_move_targets(cards, user)
    return {
        "estado": result["estado"],
        "cards": cards,
        "has_more": result["has_more"],
        "next_offset": result["next_offset"],
        "more_url": (
            _build_query_url(
                "/leads/tablero/columna",
                {**current_query, "estado": result["estado"], "offset": result["next_offset"]},
            )
            if result["has_more"]
            else None
        ),
        "can_move": _can_write(user),
        "move_states": service.get_crm_estado_lead_options_for_update(actor=user),
        "csrf_token": _get_csrf_token(request),
    }


def _build_return_to_url(request: Request) -> str:
    params = {
        key: value
        for key, value in request.query_params.items()
        if key != "return_to" and value not in (None, "")
    }
    return _build_query_url("/leads", params)


def _build_detail_redirect_url(request: Request, lead_id: str) -> str:
    return_to = _sanitize_return_to(request.query_params.get("return_to")) or _build_return_to_url(
        request
    )
    return _build_query_url(f"/leads/{lead_id}", {"return_to": return_to})


def _build_detail_redirect_url_from_value(lead_id: str, return_to: str | None) -> str:
    clean_return_to = _sanitize_return_to(return_to) or "/leads"
    return _build_query_url(f"/leads/{lead_id}", {"return_to": clean_return_to})


_SCAN_STATUS_WINDOW = timedelta(minutes=30)
_SCAN_STATUS_MAX_QUERIES = 20
_SCAN_STATUS_TZ = ZoneInfo("America/Santiago")


def _attach_attachment_scan_statuses(
    service: Any, lead_id: str, timeline_items: list[dict[str, Any]]
) -> None:
    """Lee la etiqueta de GuardDuty de los adjuntos recientes, con tope (AC-5).

    Solo los adjuntos de notas de los últimos 30 minutos (hora de la cabecera de
    la nota, America/Santiago) consultan S3; los más antiguos conservan la imagen
    o el enlace sin tocar S3. Nunca se superan 20 consultas por página.
    """
    now = datetime.now(_SCAN_STATUS_TZ)
    queries = 0
    for item in timeline_items:
        if item["kind"] != "note":
            continue
        note_ts = item["timestamp"]
        if now - note_ts > _SCAN_STATUS_WINDOW:
            continue
        for attachment in item["attachments"]:
            if queries >= _SCAN_STATUS_MAX_QUERIES:
                return
            getter = getattr(service, "get_attachment_scan_status", None)
            if getter is None:
                return
            attachment["scan_status"] = getter(lead_id, attachment["attachment_id"])
            queries += 1


def _load_agenda_events(service: Any, lead_id: str) -> list[dict[str, Any]]:
    """Eventos de la agenda para la linea de tiempo del historial, fail-soft (AC-4).

    Solo se consulta cuando el lead ya es visible: el detalle aplico antes el mismo
    control de alcance (``selected_lead`` no None). Si el id no es un UUID valido o la
    lectura de la vista falla, se devuelve lista vacia sin registrar el error ni datos
    personales y el resto del historial sigue intacto.
    """
    try:
        return cast(list[dict[str, Any]], service.get_lead_agenda_events(lead_id))
    except (DatabaseAppError, ValueError, TypeError):
        return []


def _cargar_estudios_pension(
    request: Request, lead_id: str, user: AuthenticatedUser | None, selected_lead: Any
) -> tuple[list[dict[str, Any]], bool]:
    """Estudios guardados del lead para la tarjeta del detalle (AC-9)."""
    if selected_lead is None:
        return [], False
    estudios: list[dict[str, Any]] = []
    es_socio = bool(user and is_superuser(user.role))
    try:
        for estudio in resolve_estudio_pension_service(request).listar_por_lead(lead_id):
            estudio["puede_eliminar"] = es_socio or estudio.get("creado_por_subject") == (
                user.subject if user else None
            )
            estudio["fecha_guardado_label"] = _estudio_fecha_label(estudio.get("updated_at"))
            estudios.append(estudio)
    except Exception:
        return estudios, True
    return estudios, False


def _build_detail_timeline(
    service: Any,
    request: Request,
    lead_id: str,
    notes: list[Any],
    selected_lead: Any,
    user: AuthenticatedUser | None,
    estudios_pension: list[dict[str, Any]],
    estudios_error: bool,
) -> list[dict[str, Any]]:
    """Línea de tiempo del detalle: eventos, notas, agenda y estudios guardados (AC-1..AC-3)."""
    if selected_lead is None:
        return []
    events = service.get_lead_assignment_events(lead_id)
    state_changes = service.get_lead_state_change_events(lead_id)
    simulations = service.get_lead_simulation_events(lead_id)
    agenda_events = _load_agenda_events(service, lead_id)
    timeline_items = build_timeline_items(events, notes, state_changes, simulations, agenda_events)
    # Los estudios guardados entran al Seguimiento solo para quien ya ve la tarjeta
    # «Estudios de pensión» (AC-2) y solo cuando su lectura no falló (AC-3): un error
    # deja la línea de tiempo intacta y la tarjeta conserva su aviso.
    if _can_simulate(user) and not estudios_error:
        timeline_items = merge_timeline_items(
            timeline_items, build_study_timeline_items(estudios_pension)
        )
    if _attachments_enabled(request):
        _attach_attachment_scan_statuses(service, lead_id, timeline_items)
    return timeline_items


def _build_lead_funnel_timeline_context(
    selected_lead: Any, timeline_items: list[dict[str, Any]]
) -> Any:
    """Recorrido del lead (CRM-EMBUDO-5-LINEA-TIEMPO) sin consultas nuevas a BD.

    Reutiliza los eventos de historial ya presentes en ``timeline_items`` (asignaciones
    y cambios de estado) y el ``fecha_ingreso``/``created_at`` del lead ya leído.
    """
    if selected_lead is None:
        return None
    return build_lead_funnel_timeline(
        estado_lead=selected_lead.get("estado_lead"),
        motivo_perdida=selected_lead.get("motivo_perdida"),
        fecha_ingreso=selected_lead.get("fecha_ingreso"),
        created_at=selected_lead.get("created_at"),
        history_events=[
            item for item in timeline_items if item.get("kind") in ("event", "state_change")
        ],
    )


def _resolve_detail_context(
    request: Request,
    lead_id: str,
    *,
    lead: dict[str, Any] | None = None,
    status_code: int = 200,
    lead_not_found: bool = False,
    error_message: str | None = None,
) -> tuple[dict[str, Any], int]:
    service = _resolve_service(request)
    user = _require_web_user(request)
    selected_lead = lead
    if selected_lead is None:
        selected_lead = service.get_solicitud_detalle_masked(lead_id, user=user)

    transition_context = _detail_transition_context(user, selected_lead)
    can_assign = bool(user and service.can_assign_lead(user))
    parsed_comments = parse_lead_comments(
        (selected_lead or {}).get("comentarios") if selected_lead else None
    )
    estudios_pension, estudios_error = _cargar_estudios_pension(
        request, lead_id, user, selected_lead
    )
    timeline_items = _build_detail_timeline(
        service,
        request,
        lead_id,
        parsed_comments.notes,
        selected_lead,
        user,
        estudios_pension,
        estudios_error,
    )

    funnel_timeline = _build_lead_funnel_timeline_context(selected_lead, timeline_items)

    app_settings = getattr(request.app.state, "settings", None)
    cutover = getattr(app_settings, "lead_state_history_cutover", None)
    context = {
        "request": request,
        "selected_user": user,
        "can_view_executive_dashboard": _can_view_executive_dashboard(user),
        "can_simulate": _can_simulate(user),
        "active_nav": "leads",
        "can_write": _can_write(user),
        "can_assign": can_assign,
        "can_cleanup": _can_cleanup(user),
        "web_env_label": getattr(request.app.state, "web_env_label", ""),
        "web_cleanup_enabled": bool(getattr(request.app.state, "web_cleanup_enabled", False)),
        "public_site_url": getattr(request.app.state, "web_public_site_url", None),
        "mask_pii": not (user is not None and service.can_view_full_pii(user)),
        "attachments_enabled": _attachments_enabled(request),
        "can_delete_attachments": user is not None and service.can_view_full_pii(user),
        "selected_lead": selected_lead,
        "selected_lead_id": lead_id,
        **transition_context,
        "assignment_asesores": (
            service.get_asesores_disponibles_para_asignacion() if can_assign else []
        ),
        "comment_view": parsed_comments,
        "timeline_items": timeline_items,
        "funnel_timeline": funnel_timeline,
        "estudios_pension": estudios_pension,
        "estudios_error": estudios_error,
        "state_history_cutover_notice": state_history_cutover_notice(cutover),
        "csrf_token": _get_csrf_token(request),
        "submission_token": str(uuid4()),
        "return_to_url": _sanitize_return_to(request.query_params.get("return_to"))
        or _build_return_to_url(request),
        "flash_message": _pop_flash(request),
        "error_message": error_message,
        "lead_not_found": lead_not_found,
    }
    context["agenda"] = (
        build_lead_agenda_context(resolve_agenda_service(request), lead_id, user)
        if selected_lead is not None and user is not None
        else None
    )
    return context, status_code


async def _resolve_detail_context_in_thread(
    request: Request,
    lead_id: str,
    *,
    lead: dict[str, Any] | None = None,
    status_code: int = 200,
    lead_not_found: bool = False,
    error_message: str | None = None,
) -> tuple[dict[str, Any], int]:
    """Lee la ficha fuera del event loop en rutas async def (AC-1)."""
    return await run_in_threadpool(
        _resolve_detail_context,
        request,
        lead_id,
        lead=lead,
        status_code=status_code,
        lead_not_found=lead_not_found,
        error_message=error_message,
    )


@router.get("/leads", response_class=HTMLResponse)
def leads_page(request: Request):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    context = _resolve_board_data(request)
    template = request.app.state.templates.TemplateResponse(
        request, "leads.html", {"request": request, **context}
    )
    return template


@router.get("/leads/board", response_class=HTMLResponse)
def leads_board(request: Request):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    context = _resolve_board_data(request)
    return request.app.state.templates.TemplateResponse(
        request,
        "leads_board.html",
        {"request": request, **context},
    )


@router.get("/leads/tablero", response_class=HTMLResponse)
def leads_tablero(request: Request):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    context = _resolve_tablero_data(request)
    return request.app.state.templates.TemplateResponse(
        request,
        "leads_tablero.html",
        {"request": request, **context},
    )


@router.get("/leads/tablero/columna", response_class=HTMLResponse)
def leads_tablero_columna(request: Request):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    try:
        context = _resolve_tablero_columna_data(request)
    except ValueError:
        return PlainTextResponse("Estado invalido", status_code=400)
    return request.app.state.templates.TemplateResponse(
        request,
        "leads_tablero_columna.html",
        {"request": request, **context},
    )


@router.post("/leads/tablero/{lead_id}/mover", response_class=JSONResponse)
async def lead_tablero_move(request: Request, lead_id: str):
    """Cambia el estado de un lead desde el tablero y responde JSON (CRM-UI-5).

    Reutiliza ``SolicitudService.update_lead_status``: mismos permisos, validaciones
    y auditoria ``cambio_estado_lead`` que el formulario de la ficha. La ruta de la
    ficha (``POST /leads/{id}/status``) no cambia. El cliente nunca envia
    ``reunion_agendada`` aqui: para ese estado abre el formulario de agendar.
    """
    user = _require_web_user(request)
    if not user:
        return JSONResponse(
            {"ok": False, "error": "Sesion no iniciada."},
            status_code=401,
        )
    if not _can_write(user):
        return JSONResponse(
            {"ok": False, "error": "Esta accion no esta disponible para este usuario."},
            status_code=403,
        )

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return JSONResponse(
            {
                "ok": False,
                "error": "La sesion de seguridad ha expirado. Recarga la pagina e intenta nuevamente.",
            },
            status_code=403,
        )

    estado_lead = str(form.get("estado_lead") or "").strip()
    if not estado_lead:
        return JSONResponse(
            {"ok": False, "error": "Debes seleccionar un estado valido."},
            status_code=400,
        )

    expected_state = str(form.get("expected_state") or "").strip() or None
    motivo_perdida = str(form.get("motivo_perdida") or "").strip() or None
    detalle_perdida = str(form.get("detalle_perdida") or "").strip() or None

    service = _resolve_service(request)
    try:
        updated = await run_in_threadpool(
            service.update_lead_status,
            lead_id,
            estado_lead,
            actor=user,
            motivo_perdida=motivo_perdida,
            detalle_perdida=detalle_perdida,
            expected_state=expected_state,
        )
    except LeadStateConflictError as exc:
        return _status_conflict_json(exc.current_state)
    except PermissionError:
        return JSONResponse(
            {"ok": False, "error": "Este perfil no puede fijar el estado seleccionado."},
            status_code=403,
        )
    except PerdidaValidationError as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
    except ValueError:
        return JSONResponse(
            {"ok": False, "error": "No fue posible actualizar el estado."},
            status_code=400,
        )

    if not updated:
        return JSONResponse(
            {"ok": False, "error": "No encontramos el lead solicitado."},
            status_code=404,
        )

    # El cliente actualiza el menu y el arrastre sin recargar con los destinos que
    # quedan permitidos desde el nuevo estado; el servidor sigue siendo la unica
    # fuente de las reglas (CRM-EMBUDO-3-TABLERO, AC-2/AC-3).
    return JSONResponse(_tablero_move_success_payload(user, estado_lead, motivo_perdida))


@router.get("/leads/clear", response_class=HTMLResponse)
def leads_clear(request: Request):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    return RedirectResponse(url="/leads", status_code=303)


@router.get("/leads/export.xlsx")
def leads_export(request: Request):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    service = _resolve_service(request)
    params = request.query_params
    estado_raw = params.get("estado_lead") or None
    estado = normalize_crm_state_for_display(estado_raw) or estado_raw

    try:
        content = service.export_leads_xlsx(
            user,
            search=params.get("search") or None,
            estado_lead=estado,
            afp_id=params.get("afp_id") or None,
            date_from=_parse_date(params.get("date_from")),
            date_to=_parse_date(params.get("date_to")),
            sort_by=params.get("sort_by") or "created_at",
            sort_direction=params.get("sort_direction") or "desc",
            asesor_id=_parse_uuid(params.get("asesor")),
            origen_lead=_normalize_text(params.get("origen")),
            fuente_actual=_normalize_text(params.get("fuente")),
            sin_asignar=_parse_flag(params.get("sin_asignar")),
            estancado=_parse_flag(params.get("estancado")),
        )
    except ExportLimitExceededError as exc:
        message = (
            f"La exportacion supera el limite de {exc.limit} filas "
            f"({exc.total} coinciden). Acota los filtros e intenta nuevamente."
        )
        return HTMLResponse(_export_error_html(message), status_code=413)
    except (ValueError, TypeError):
        return HTMLResponse(
            _export_error_html("No fue posible generar la exportacion."),
            status_code=400,
        )
    except Exception:
        # Fail closed without a traceback: the exception message could embed a
        # cell value (PII). The client gets a clear page; nothing is logged here.
        return HTMLResponse(
            _export_error_html("No fue posible generar la exportacion. Intenta nuevamente."),
            status_code=500,
        )

    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{_export_filename()}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/leads/{lead_id}", response_class=HTMLResponse)
def lead_detail(request: Request, lead_id: str):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    service = _resolve_service(request)
    user = _require_web_user(request)
    # PII masking is unconditionally role-based; always use masked variant.
    lead = service.get_solicitud_detalle_masked(lead_id, user=user)
    if not lead:
        context, _ = _resolve_detail_context(
            request,
            lead_id,
            lead=None,
            status_code=404,
            lead_not_found=True,
            error_message="No encontramos el lead solicitado.",
        )
        return request.app.state.templates.TemplateResponse(
            request,
            "lead_detail.html",
            context,
            status_code=404,
        )
    context, _ = _resolve_detail_context(request, lead_id, lead=lead)
    return request.app.state.templates.TemplateResponse(
        request,
        "lead_detail.html",
        context,
    )


@router.post("/leads/{lead_id}/assign", response_class=HTMLResponse)
async def lead_assign(request: Request, lead_id: str):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    user = _require_web_user(request)
    service = _resolve_service(request)
    if not user or not service.can_assign_lead(user):
        context, _ = await _resolve_detail_context_in_thread(
            request,
            lead_id,
            lead_not_found=False,
            error_message="Esta accion no esta disponible para este usuario.",
        )
        return request.app.state.templates.TemplateResponse(
            request,
            "lead_detail.html",
            context,
            status_code=403,
        )

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        context, _ = await _resolve_detail_context_in_thread(
            request,
            lead_id,
            lead_not_found=False,
            error_message="La sesion de seguridad ha expirado. Recarga la pagina e intenta nuevamente.",
        )
        return request.app.state.templates.TemplateResponse(
            request,
            "lead_detail.html",
            context,
            status_code=403,
        )

    id_asesor = str(form.get("id_asesor") or "").strip()
    if not id_asesor:
        context, _ = await _resolve_detail_context_in_thread(
            request,
            lead_id,
            lead_not_found=False,
            error_message="Debes seleccionar un ejecutivo valido.",
        )
        return request.app.state.templates.TemplateResponse(
            request,
            "lead_detail.html",
            context,
            status_code=400,
        )

    try:
        assigned = await run_in_threadpool(service.assign_lead, lead_id, id_asesor, actor=user)
    except LeadAssignmentConflictError:
        context, _ = await _resolve_detail_context_in_thread(
            request,
            lead_id,
            lead_not_found=False,
            error_message="El lead ya tiene una asignacion activa.",
        )
        return request.app.state.templates.TemplateResponse(
            request,
            "lead_detail.html",
            context,
            status_code=409,
        )
    except (LeadAssignmentValidationError, TypeError, ValueError, PermissionError):
        context, _ = await _resolve_detail_context_in_thread(
            request,
            lead_id,
            lead_not_found=False,
            error_message="No fue posible asignar el lead.",
        )
        return request.app.state.templates.TemplateResponse(
            request,
            "lead_detail.html",
            context,
            status_code=400,
        )

    if not assigned:
        context, _ = await _resolve_detail_context_in_thread(
            request,
            lead_id,
            lead_not_found=True,
            error_message="No encontramos el lead solicitado.",
        )
        return request.app.state.templates.TemplateResponse(
            request,
            "lead_detail.html",
            context,
            status_code=404,
        )

    return_to = str(form.get("return_to") or "")
    _set_flash(request, "Lead asignado correctamente.")
    return RedirectResponse(
        url=_build_detail_redirect_url_from_value(lead_id, return_to),
        status_code=303,
    )


@router.post("/leads/{lead_id}/status", response_class=HTMLResponse)
async def lead_status_update(request: Request, lead_id: str):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    user = _require_web_user(request)
    if not user or not _can_write(user):
        return await _status_error_response(
            request, lead_id, "Esta accion no esta disponible para este usuario.", 403
        )

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return await _status_error_response(
            request,
            lead_id,
            "La sesion de seguridad ha expirado. Recarga la pagina e intenta nuevamente.",
            403,
        )

    estado_lead = str(form.get("estado_lead") or "").strip()
    if not estado_lead:
        return await _status_error_response(
            request, lead_id, "Debes seleccionar un estado valido.", 400
        )

    expected_state = str(form.get("expected_state") or "").strip() or None
    motivo_perdida = str(form.get("motivo_perdida") or "").strip() or None
    detalle_perdida = str(form.get("detalle_perdida") or "").strip() or None

    service = _resolve_service(request)
    try:
        updated = await run_in_threadpool(
            service.update_lead_status,
            lead_id,
            estado_lead,
            actor=user,
            motivo_perdida=motivo_perdida,
            detalle_perdida=detalle_perdida,
            expected_state=expected_state,
        )
    except LeadStateConflictError as exc:
        return await _status_error_response(
            request,
            lead_id,
            _lead_state_conflict_message(exc.current_state, tablero=False),
            409,
        )
    except PermissionError:
        return await _status_error_response(
            request, lead_id, "Este perfil no puede fijar el estado seleccionado.", 403
        )
    except PerdidaValidationError as exc:
        return await _status_error_response(request, lead_id, str(exc), 400)
    except ValueError:
        return await _status_error_response(
            request, lead_id, "No fue posible actualizar el estado.", 400
        )

    if not updated:
        return await _status_error_response(
            request, lead_id, "No encontramos el lead solicitado.", 404, lead_not_found=True
        )

    return_to = str(form.get("return_to") or "")
    _set_flash(request, "Estado actualizado correctamente.")
    return RedirectResponse(
        url=_build_detail_redirect_url_from_value(lead_id, return_to),
        status_code=303,
    )


async def _status_error_response(
    request: Request,
    lead_id: str,
    error_message: str,
    status_code: int,
    *,
    lead_not_found: bool = False,
) -> Response:
    context, _ = await run_in_threadpool(
        _resolve_detail_context,
        request,
        lead_id,
        lead_not_found=lead_not_found,
        error_message=error_message,
    )
    return cast(
        Response,
        request.app.state.templates.TemplateResponse(
            request,
            "lead_detail.html",
            context,
            status_code=status_code,
        ),
    )


def _lead_state_conflict_message(current_state: str, *, tablero: bool) -> str:
    """Mensaje amable de colision optimista con el estado real del lead (AC-4)."""
    estado_actual = crm_state_label(current_state) or current_state
    destino = "el tablero" if tablero else "la ficha"
    return (
        "El lead cambió de estado mientras lo editabas. "
        f"Ahora está en «{estado_actual}». Revisa {destino} e intenta nuevamente."
    )


def _status_conflict_json(current_state: str) -> JSONResponse:
    """Respuesta 409 del tablero ante una colision optimista (AC-4)."""
    return JSONResponse(
        {"ok": False, "error": _lead_state_conflict_message(current_state, tablero=True)},
        status_code=409,
    )


async def _comment_error_response(
    request: Request,
    lead_id: str,
    *,
    error_message: str,
    status_code: int,
    lead_not_found: bool = False,
) -> Response:
    context, _ = await run_in_threadpool(
        _resolve_detail_context,
        request,
        lead_id,
        lead_not_found=lead_not_found,
        error_message=error_message,
    )
    return cast(
        Response,
        request.app.state.templates.TemplateResponse(
            request,
            "lead_detail.html",
            context,
            status_code=status_code,
        ),
    )


def _comment_success_redirect(request: Request, lead_id: str, return_to: str) -> RedirectResponse:
    _set_flash(request, "Seguimiento agregado.")
    return RedirectResponse(
        url=_build_detail_redirect_url_from_value(lead_id, return_to),
        status_code=303,
    )


def _acquire_submission_dedup(
    request: Request, user: AuthenticatedUser, lead_id: str, form: Any
) -> tuple[Any | None, tuple[str, str, str] | None, Response | None]:
    """Adquiere el token de envio y devuelve el redirect si ya fue procesado (AC-3)."""
    dedup = getattr(request.app.state, "submission_deduplicator", None)
    submission_token = str(form.get("submission_token") or "").strip() or None
    if not submission_token or dedup is None:
        return dedup, None, None
    key = (user.subject, str(lead_id), submission_token)
    if not dedup.try_acquire(key):
        return (
            dedup,
            key,
            _comment_success_redirect(request, lead_id, str(form.get("return_to") or "")),
        )
    return dedup, key, None


def _release_submission_dedup(dedup: Any, dedup_key: tuple[str, str, str] | None) -> None:
    """Libera el token de envio para permitir un reintento real (AC-3/F-1)."""
    if dedup_key is not None and dedup is not None:
        dedup.release(dedup_key)


async def _comment_request_size_gate(
    request: Request, lead_id: str, attachments_enabled: bool
) -> Response | None:
    # Límites de tamaño de la petición (AC-4). El Content-Length declarado corta
    # la subida en 413 antes de leer el cuerpo.
    content_length_raw = request.headers.get("content-length")
    try:
        content_length = int(content_length_raw) if content_length_raw else None
    except ValueError:
        content_length = None

    if content_length is not None and content_length > MAX_REQUEST_BYTES:
        return await _comment_error_response(
            request,
            lead_id,
            error_message="La peticion excede el limite de tamano permitido.",
            status_code=413,
        )

    # Sin Content-Length válido, max_part_size de Starlette solo limita los campos
    # de texto, no las partes de archivo (MultiPartParser.on_part_data): una
    # petición con Transfer-Encoding: chunked escribiría todo el cuerpo a un
    # temporal en disco antes de que la validación por contenido la rechace. Con
    # adjuntos activos se rechaza con 411 antes de leer el cuerpo (hallazgo F-1).
    if attachments_enabled and content_length is None:
        return await _comment_error_response(
            request,
            lead_id,
            error_message="La peticion no declara su tamano; recarga la pagina e intenta nuevamente.",
            status_code=411,
        )
    return None


async def _comment_parse_form(request: Request, lead_id: str) -> Any:
    try:
        return await request.form(
            # +1: la parte `files` vacía que el navegador envía cuando no se elige
            # archivo (filename="") también cuenta para el límite de Starlette; la
            # descartamos después y aplicamos abajo el límite real de 5 archivos.
            max_files=MAX_FILES_PER_NOTE + 1,
            max_fields=30,
            max_part_size=MAX_ATTACHMENT_BYTES + 1,
        )
    except MultiPartException as exc:
        if "Too many files" in str(getattr(exc, "message", "")):
            error_message = "Superaste el maximo de 5 archivos."
        else:
            error_message = "Un archivo excede el limite de 10 MB."
        return await _comment_error_response(
            request,
            lead_id,
            error_message=error_message,
            status_code=400,
        )


async def _comment_csrf_gate(request: Request, lead_id: str, form: Any) -> Response | None:
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return await _comment_error_response(
            request,
            lead_id,
            error_message="La sesion de seguridad ha expirado. Recarga la pagina e intenta nuevamente.",
            status_code=403,
        )
    return None


def _comment_extract_files(form: Any, attachments_enabled: bool) -> list[UploadFile]:
    # La parte `files` vacía del navegador (filename="") no es un archivo real:
    # se descarta para que la nota siga la ruta de solo texto. Un archivo con
    # nombre y 0 bytes sigue teniendo filename y se rechaza como empty_file.
    if not attachments_enabled:
        return []
    return [
        item for item in form.getlist("files") if isinstance(item, UploadFile) and item.filename
    ]


async def _comment_append_text_only(
    request: Request,
    service: Any,
    lead_id: str,
    comment_text: str,
    user: AuthenticatedUser,
    form: Any,
) -> Response:
    try:
        updated = await run_in_threadpool(
            service.append_lead_comment,
            lead_id,
            comment_text,
            actor=user,
        )
    except ValueError:
        return await _comment_error_response(
            request,
            lead_id,
            error_message="La nota de seguimiento no es valida.",
            status_code=400,
        )

    if not updated:
        return await _comment_error_response(
            request,
            lead_id,
            error_message="No encontramos el lead solicitado.",
            status_code=404,
            lead_not_found=True,
        )

    return _comment_success_redirect(request, lead_id, str(form.get("return_to") or ""))


async def _comment_rate_limit_gate(
    request: Request, lead_id: str, user: AuthenticatedUser, files: list[UploadFile]
) -> Response | None:
    limiter = getattr(request.app.state, "attachment_rate_limiter", None)
    if limiter is None:
        return None
    for _upload in files:
        if not limiter.allow(user.subject):
            return await _comment_error_response(
                request,
                lead_id,
                error_message="Demasiados adjuntos. Intenta nuevamente mas tarde.",
                status_code=429,
            )
    return None


async def _comment_validate_attachments(
    request: Request, files: list[UploadFile]
) -> tuple[list[ValidatedAttachment], list[tuple[int, int, str]]]:
    attachments: list[ValidatedAttachment] = []
    rejections: list[tuple[int, int, str]] = []
    total_files = len(files)
    for position, upload in enumerate(files, start=1):
        content = await upload.read()
        try:
            attachments.append(
                await run_in_threadpool(
                    validate_attachment_content,
                    content,
                    allow_pdf_embedded_files=_attachments_allow_pdf_embedded_files(request),
                )
            )
        except AttachmentValidationError as exc:
            rejections.append((position, total_files, exc.code))
    return attachments, rejections


async def _comment_append_with_files(
    request: Request,
    service: Any,
    lead_id: str,
    comment_text: str,
    user: AuthenticatedUser,
    form: Any,
    files: list[UploadFile],
) -> Response:
    # Ruta con adjuntos: el alcance del asesor se comprueba antes de leer o subir
    # ningún archivo (AC-4), con la misma respuesta 404 que la nota de hoy.
    can_append = await run_in_threadpool(service.can_append_comment_to_lead, lead_id, user)
    if not can_append:
        return await _comment_error_response(
            request,
            lead_id,
            error_message="No encontramos el lead solicitado.",
            status_code=404,
            lead_not_found=True,
        )

    response = await _comment_rate_limit_gate(request, lead_id, user, files)
    if response is not None:
        return response

    attachments, rejections = await _comment_validate_attachments(request, files)

    # Todo o nada: si falla uno, no se sube ninguno y se informan todos los
    # fallos juntos, cada uno con su posición y su motivo concreto (AC-1).
    if rejections:
        for _position, _total, code in rejections:
            await run_in_threadpool(
                service.audit_attachment_rejection,
                lead_id,
                actor=user,
                rejection_code=code,
            )
        return await _comment_error_response(
            request,
            lead_id,
            error_message=_build_attachment_rejection_message(rejections),
            status_code=400,
        )

    try:
        updated = await run_in_threadpool(
            service.append_lead_comment_with_attachments,
            lead_id,
            comment_text,
            attachments,
            actor=user,
        )
    except AttachmentValidationError as exc:
        return await _comment_error_response(
            request,
            lead_id,
            error_message=_attachment_rejection_reason(exc.code),
            status_code=400,
        )
    except ValueError:
        return await _comment_error_response(
            request,
            lead_id,
            error_message="La nota de seguimiento no es valida.",
            status_code=400,
        )

    if not updated:
        return await _comment_error_response(
            request,
            lead_id,
            error_message="No encontramos el lead solicitado.",
            status_code=404,
            lead_not_found=True,
        )

    return _comment_success_redirect(request, lead_id, str(form.get("return_to") or ""))


async def _comment_append_or_redirect(
    request: Request,
    service: Any,
    lead_id: str,
    comment_text: str,
    user: AuthenticatedUser,
    form: Any,
    files: list[UploadFile],
    *,
    dedup: Any,
    dedup_key: tuple[str, str, str] | None,
) -> Response:
    """Ejecuta el append y libera el token ante excepcion o fallo de validacion (F-1)."""
    try:
        if not files:
            result = await _comment_append_text_only(
                request, service, lead_id, comment_text, user, form
            )
        else:
            result = await _comment_append_with_files(
                request, service, lead_id, comment_text, user, form, files
            )
    except Exception:
        # Un fallo de subida a S3 o de BD no pasa por la via de validacion; se libera
        # el token para que el reintento con el mismo token vuelva a guardar la nota.
        _release_submission_dedup(dedup, dedup_key)
        raise

    # Un fallo de validacion/subida/BD libera el token para permitir reintento; un
    # exito (303) o un duplicado ya consumido lo conserva.
    if getattr(result, "status_code", 303) >= 400:
        _release_submission_dedup(dedup, dedup_key)
    return result


@router.post("/leads/{lead_id}/comments", response_class=HTMLResponse)
async def lead_comment_append(request: Request, lead_id: str):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    user = _require_web_user(request)
    if not user or not _can_write(user):
        return await _comment_error_response(
            request,
            lead_id,
            error_message="Esta accion no esta disponible para este usuario.",
            status_code=403,
        )

    service = _resolve_service(request)
    attachments_enabled = _attachments_enabled(request)

    response = await _comment_request_size_gate(request, lead_id, attachments_enabled)
    if response is not None:
        return response

    form = await _comment_parse_form(request, lead_id)
    if isinstance(form, Response):
        return form

    response = await _comment_csrf_gate(request, lead_id, form)
    if response is not None:
        return response

    comment_text = str(form.get("new_comment") or "").strip()
    files = _comment_extract_files(form, attachments_enabled)

    # AC-3: idempotencia thread-safe por submission_token. El token es opcional para
    # no romper tests/clientes que no lo envian; un doble clic o dos envios
    # simultaneos con el mismo token solo procesan la nota una vez.
    dedup, dedup_key, duplicate = _acquire_submission_dedup(request, user, lead_id, form)
    if duplicate is not None:
        return duplicate

    if len(files) > MAX_FILES_PER_NOTE:
        _release_submission_dedup(dedup, dedup_key)
        return await _comment_error_response(
            request,
            lead_id,
            error_message="Superaste el maximo de 5 archivos.",
            status_code=400,
        )

    # Un adjunto sin nota es válido (CRM-EMBUDO-3-AJUSTES, AC-6); solo se rechaza
    # cuando faltan tanto la nota como los archivos.
    if not comment_text and not files:
        _release_submission_dedup(dedup, dedup_key)
        return await _comment_error_response(
            request,
            lead_id,
            error_message="Debes ingresar una nota de seguimiento.",
            status_code=400,
        )

    return await _comment_append_or_redirect(
        request,
        service,
        lead_id,
        comment_text,
        user,
        form,
        files,
        dedup=dedup,
        dedup_key=dedup_key,
    )


@router.get("/leads/{lead_id}/adjuntos/{attachment_uuid}")
def attachment_view_or_download(request: Request, lead_id: str, attachment_uuid: str):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    if not _attachments_enabled(request):
        return _attachment_unavailable_page()

    try:
        parsed_uuid = UUID(str(attachment_uuid).strip())
    except (ValueError, AttributeError):
        return _attachment_unavailable_page()

    user = _require_web_user(request)
    service = _resolve_service(request)
    as_download = _parse_flag(request.query_params.get("descargar"))
    stored = service.get_attachment(lead_id, parsed_uuid, actor=user, as_download=as_download)
    if stored is None:
        return _attachment_unavailable_page()

    verified_type = stored.metadata.get("verified_type")
    if verified_type not in ATTACHMENT_MIME_TYPES:
        return _attachment_unavailable_page()

    disposition_type = "attachment" if as_download else "inline"
    return Response(
        content=stored.content,
        media_type=ATTACHMENT_MIME_TYPES[verified_type],
        headers={
            "Content-Disposition": (
                f'{disposition_type}; filename="{_attachment_download_filename(verified_type)}"'
            ),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": _attachment_content_security_policy(verified_type),
            "Referrer-Policy": "no-referrer",
        },
    )


@router.post("/leads/{lead_id}/adjuntos/{attachment_uuid}/eliminar")
async def attachment_delete(request: Request, lead_id: str, attachment_uuid: str):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    if not _attachments_enabled(request):
        return _attachment_not_found()
    user = _require_web_user(request)
    if not user or not is_superuser(user.role):
        return PlainTextResponse("No autorizado", status_code=403)

    try:
        parsed_uuid = UUID(str(attachment_uuid).strip())
    except (ValueError, AttributeError):
        return _attachment_not_found()

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse("No autorizado", status_code=403)

    service = _resolve_service(request)
    deleted = await run_in_threadpool(service.delete_attachment, lead_id, parsed_uuid, actor=user)
    if not deleted:
        return _attachment_not_found()

    _set_flash(request, "Adjunto eliminado.")
    return RedirectResponse(
        url=_build_detail_redirect_url_from_value(lead_id, str(form.get("return_to") or "")),
        status_code=303,
    )


@router.post("/leads/{lead_id}/cleanup")
async def cleanup_lead(request: Request, lead_id: str):
    if not _require_web_user(request):
        return RedirectResponse(url="/login", status_code=307)
    user = _require_web_user(request)
    if not _can_cleanup(user):
        board_context = await run_in_threadpool(_resolve_board_data, request)
        return request.app.state.templates.TemplateResponse(
            request,
            "leads.html",
            {
                "request": request,
                **board_context,
                "cleanup_message": "Esta accion no esta disponible para este usuario.",
            },
            status_code=403,
        )
    service = _resolve_service(request)
    if not service.is_test_lead_cleanup_enabled():
        board_context = await run_in_threadpool(_resolve_board_data, request)
        return request.app.state.templates.TemplateResponse(
            request,
            "leads.html",
            {
                "request": request,
                **board_context,
                "cleanup_message": "Cleanup no disponible.",
            },
            status_code=403,
        )

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        board_context = await run_in_threadpool(_resolve_board_data, request)
        return request.app.state.templates.TemplateResponse(
            request,
            "leads.html",
            {
                "request": request,
                **board_context,
                "cleanup_message": "La sesion de seguridad ha expirado. Recarga la pagina e intenta nuevamente.",
            },
            status_code=403,
        )

    result = await run_in_threadpool(service.delete_test_lead, lead_id)
    board_context = await run_in_threadpool(_resolve_board_data, request)
    return request.app.state.templates.TemplateResponse(
        request,
        "leads.html",
        {
            "request": request,
            **board_context,
            "cleanup_result": result,
        },
    )
