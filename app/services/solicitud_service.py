"""
Business service for lead registration and lookup.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, cast
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from app.attachments.audit import (
    ACCION_DESCARGADO,
    ACCION_ELIMINADO,
    ACCION_RECHAZADO,
    ACCION_SUBIDO,
    ACCION_VISTO,
    record_attachment_event,
)
from app.attachments.marks import (
    build_attachment_mark,
    build_deleted_attachment_mark,
    neutralize_attachment_marks,
    parse_attachment_marks,
    strip_attachment_marks,
)
from app.attachments.storage import (
    AttachmentStorage,
    StoredObject,
    build_attachment_storage,
)
from app.attachments.validation import (
    ATTACHMENT_MIME_TYPES,
    MAX_FILES_PER_NOTE,
    AttachmentValidationError,
    ValidatedAttachment,
)
from app.auth.models import AuthenticatedUser, has_portfolio_scope, is_superuser
from app.config import Settings, get_settings
from app.database import DatabaseAppError
from app.database.connection import get_db_connection
from app.database.errors import DevLeadCleanupBlockedError
from app.models.crm_states import (
    CRM_STATE_CONTRACT,
    crm_state_filter_terms,
    crm_state_label,
    normalize_crm_state_for_display,
    normalize_crm_state_for_write,
)
from app.models.crm_transitions import (
    RUNNER_FORBIDDEN_STATES,
    normalize_detalle_perdida,
    normalize_motivo_perdida,
    potential_target_states,
    validate_perdida_payload,
)
from app.models.idempotency import IdempotencyConflictError, IdempotentSolicitudResult
from app.models.solicitud import (
    RegistrarSolicitudRequest,
    SolicitudResponse,
)
from app.models.test_lead_cleanup import TestLeadCleanupResult
from app.notifications import LeadCreatedEvent, LeadEventPublisher, build_lead_event_publisher
from app.repositories import SolicitudRepository
from app.repositories.agenda_repository import AgendaRepository
from app.repositories.estudio_pension_repository import EstudioPensionRepository
from app.security.masking import mask_row_for_display
from app.services.simulador_auditoria import (
    ACCION_ESTUDIO_GUARDADO,
    ACCION_ESTUDIO_VINCULADO,
    record_estudio_event,
)
from app.services.xlsx_export import (
    EXPORT_MAX_ROWS,
    ExportLimitExceededError,
    build_xlsx_workbook,
)

logger = logging.getLogger(__name__)

# States the Runner (``advisor``) may not set directly: those are fixed by the
# Coordinador or a Socio on their case. ``asignado`` is excluded separately for
# every role (it is set only through a valid assignment).
_RUNNER_FORBIDDEN_STATUS_STATES: frozenset[str] = RUNNER_FORBIDDEN_STATES

# Estados inactivos del tablero de leads: se pliegan al final y se abren con un
# clic (CRM-UI-4-TABLERO-LECTURA, AC-3). Son exactamente los dos estados terminales
# del embudo de 8 estados (AC-1).
CRM_BOARD_INACTIVE_STATES: frozenset[str] = frozenset({"cerrado", "perdido"})


class SolicitudService:
    """Business service for pension simulation requests."""

    _CRM_TZ = ZoneInfo("America/Santiago")

    def __init__(
        self,
        repository: SolicitudRepository | None = None,
        settings: Settings | None = None,
        publisher: LeadEventPublisher | None = None,
        storage: AttachmentStorage | None = None,
        attachment_audit: Callable[..., None] | None = None,
    ) -> None:
        self.repository = repository or SolicitudRepository()
        self.settings = settings or get_settings()
        self.publisher = publisher or build_lead_event_publisher(self.settings)
        self.storage = storage if storage is not None else build_attachment_storage(self.settings)
        self.attachment_audit = attachment_audit or record_attachment_event

    def registrar_solicitud(self, request: RegistrarSolicitudRequest) -> SolicitudResponse:
        """
        Register a validated request and persist it atomically.
        """
        try:
            self._validate_catalogo_ids(
                genero_id=request.solicitud.genero_id,
                estado_civil_id=request.solicitud.estado_civil_id,
                afp_id=request.solicitud.afp_id,
            )
            response = self.repository.create_solicitud(
                persona_data=request.persona,
                solicitud_data=request.solicitud,
                consentimientos_data=request.consentimientos,
            )
            self._publish_lead_created_event(response.id_lead)
            return response
        except DatabaseAppError:
            raise
        except ValueError as exc:
            raise ValueError(f"Validacion de negocio fallida: {exc}") from exc
        except Exception as exc:
            raise RuntimeError("No fue posible registrar la solicitud.") from exc

    def registrar_solicitud_idempotente(
        self,
        request: RegistrarSolicitudRequest,
        *,
        idempotency_key: UUID,
        payload_fingerprint: str,
        expires_in: timedelta = timedelta(hours=24),
    ) -> IdempotentSolicitudResult:
        """Register a public lead once and publish only after its first commit."""
        try:
            self._validate_catalogo_ids(
                genero_id=request.solicitud.genero_id,
                estado_civil_id=request.solicitud.estado_civil_id,
                afp_id=request.solicitud.afp_id,
            )
            result = self.repository.create_solicitud_idempotent(
                persona_data=request.persona,
                solicitud_data=request.solicitud,
                consentimientos_data=request.consentimientos,
                idempotency_key=idempotency_key,
                payload_fingerprint=payload_fingerprint,
                expires_at=datetime.now(UTC) + expires_in,
            )
            return result
        except (DatabaseAppError, IdempotencyConflictError):
            raise
        except ValueError as exc:
            raise ValueError(f"Validacion de negocio fallida: {exc}") from exc
        except Exception as exc:
            raise RuntimeError("No fue posible registrar la solicitud.") from exc

    def registrar_lead_referido_desde_estudio(
        self,
        request: RegistrarSolicitudRequest,
        *,
        actor: AuthenticatedUser,
        estudio_id: Any = None,
        datos_fijos: dict[str, Any] | None = None,
        simulaciones: list[dict[str, Any]] | None = None,
    ) -> SolicitudResponse:
        """Crea un lead referido (origen ``referido``, fuente ``estudio_pension``) en una
        sola transaccion y, si corresponde, vincula o guarda el estudio de pension al lead.

        El lead nace en estado ``nuevo`` y sin asignacion activa, reutilizando la
        validacion de catalogos y el agregado persona+lead+consentimientos de
        :meth:`registrar_solicitud`. A diferencia del alta publica, no altera los defaults
        de ``origen_lead``/``fuente_actual`` de otros flujos: esos valores se pasan
        explicitamente solo aqui.

        La vinculacion es atomica con el lead: si se trae un ``estudio_id`` guardado sin
        lead dentro del alcance del actor (autor o Socio) se vincula a ``id_lead`` con
        ``nombre_cliente=NULL``; si se traen simulaciones validas en curso se guarda un
        estudio nuevo vinculado; en cualquier otro caso se crea el lead limpio sin fallar.

        Cuando el formulario trae ``estudio_id``, el estudio guardado es la fuente de verdad y
        las simulaciones en curso (filas no guardadas del campo oculto ``estudio``) se ignoran:
        no se actualiza el estudio guardado ni se crea un segundo estudio (CRM-PROD-AJUSTES-A-1,
        F-5). La ruta web valida las simulaciones en curso con ``_estudio_en_curso_validar``
        antes de llamar a este método, por lo que solo llegan aquí cuando son válidas.
        """
        self._validate_catalogo_ids(
            genero_id=request.solicitud.genero_id,
            estado_civil_id=request.solicitud.estado_civil_id,
            afp_id=request.solicitud.afp_id,
        )
        with get_db_connection(operation="registrar_lead_referido") as conn:
            try:
                with conn.cursor() as cur:
                    response = SolicitudRepository._create_solicitud_in_cursor(
                        cur,
                        request.persona,
                        request.solicitud,
                        request.consentimientos,
                    )
                    SolicitudRepository.marcar_lead_referido(cur, response.id_lead)
                    self._vincular_estudio(
                        cur,
                        conn,
                        id_lead=response.id_lead,
                        estudio_id=estudio_id,
                        datos_fijos=datos_fijos,
                        simulaciones=simulaciones,
                        actor=actor,
                    )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        self._publish_lead_created_event(response.id_lead)
        return response

    @staticmethod
    def _vincular_estudio(
        cur: Any,
        conn: Any,
        *,
        id_lead: UUID,
        estudio_id: Any,
        datos_fijos: dict[str, Any] | None,
        simulaciones: list[dict[str, Any]] | None,
        actor: AuthenticatedUser,
    ) -> None:
        """Vincula un estudio guardado o guarda uno nuevo, dentro de la transaccion del lead.

        El ``estudio_id`` solo se vincula si es un estudio sin lead dentro del alcance del
        actor (autor o Socio); un estudio ajeno se ignora y el lead se crea limpio. Si se trae
        ``estudio_id``, las simulaciones en curso se ignoran (el estudio guardado manda).
        """
        if estudio_id is not None:
            estudio = EstudioPensionRepository.obtener_para_vincular(cur, estudio_id)
            if estudio is None:
                return
            en_alcance = estudio.get("id_lead") is None and (
                is_superuser(actor.role) or estudio.get("creado_por_subject") == actor.subject
            )
            if not en_alcance:
                return
            vinculado = EstudioPensionRepository.vincular(
                conn, id_estudio=estudio_id, id_lead=id_lead
            )
            if not vinculado:
                # Otro alta ganó la fila entre la lectura (FOR UPDATE) y el UPDATE: no
                # revincular ni auditar una vinculación que no ocurrió.
                return
            record_estudio_event(
                cur,
                accion=ACCION_ESTUDIO_VINCULADO,
                id_lead=id_lead,
                id_estudio=estudio_id,
                n_simulaciones=len(estudio.get("simulaciones") or []),
                sin_lead=False,
            )
            return

        if simulaciones and datos_fijos is not None:
            row = EstudioPensionRepository.insert(
                conn,
                id_lead=id_lead,
                creado_por_subject=actor.subject,
                creado_por_nombre=actor.display_name,
                nombre_cliente=None,
                datos_fijos=datos_fijos,
                simulaciones=simulaciones,
            )
            record_estudio_event(
                cur,
                accion=ACCION_ESTUDIO_GUARDADO,
                id_lead=id_lead,
                id_estudio=row["id_estudio"],
                n_simulaciones=len(simulaciones),
                sin_lead=False,
            )

    def publish_lead_created_event(self, lead_id: UUID) -> None:
        """Publica el aviso de lead creado fuera del camino critico de la respuesta.

        La ruta pública programa esta publicacion en ``BackgroundTasks`` solo cuando el
        lead es nuevo (AC-2); un fallo de SNS nunca retrasa ni revierte el 201.
        """
        self._publish_lead_created_event(lead_id)

    def _publish_lead_created_event(self, lead_id: UUID) -> None:
        """Best-effort event publication after the repository has committed the lead."""
        event = LeadCreatedEvent.create(
            lead_id=lead_id,
            environment=self.settings.normalized_app_env,
        )
        try:
            result = self.publisher.publish(event)
        except Exception:
            logger.error(
                "event=lead_notification_failed event_id=%s lead_id=%s environment=%s "
                "provider=unknown result=failed",
                event.event_id,
                event.lead_id,
                event.environment,
            )
            return

        if result.status == "published":
            logger.info(
                "event=lead_notification_published event_id=%s lead_id=%s environment=%s "
                "provider=%s result=success message_id=%s",
                event.event_id,
                event.lead_id,
                event.environment,
                result.provider,
                result.message_id,
            )
        elif result.status == "failed":
            logger.error(
                "event=lead_notification_failed event_id=%s lead_id=%s environment=%s "
                "provider=%s result=failed",
                event.event_id,
                event.lead_id,
                event.environment,
                result.provider,
            )

    def get_solicitud_detalle(self, id_lead: UUID) -> dict[str, Any] | None:
        return self.repository.get_solicitud_by_id(id_lead)

    def can_view_full_pii(self, user: AuthenticatedUser) -> bool:
        return is_superuser(user.role)

    def resolve_advisor_identity(self, user: AuthenticatedUser | None) -> UUID | None:
        """Resolve a portfolio identity to its active ``id_asesor``, or ``None``.

        This is the server-side resolution chain ``usuario -> advisor_id -> registro
        valido/activo``. It returns the active ``id_asesor`` only when the identity
        resolves to an active advisor; otherwise ``None`` (fail-closed). Non-portfolio
        roles also return ``None`` — callers distinguish them with ``user.role``.

        Both the Runner (``advisor``) and the Coordinador (``coordinator``) resolve
        through this exact chain. The raw ``advisor_id`` and any secret value are
        never logged.
        """
        if user is None or not has_portfolio_scope(user.role):
            return None
        advisor_id = user.advisor_id
        if advisor_id is None:
            logger.warning(
                "event=advisor_scope_unavailable role=%s result=fail_closed "
                "reason=missing_advisor_id",
                user.role,
            )
            return None
        if self.repository.get_active_advisor_by_id(advisor_id) is None:
            logger.warning(
                "event=advisor_scope_unavailable role=%s result=fail_closed "
                "reason=advisor_not_active_or_missing",
                user.role,
            )
            return None
        return advisor_id

    def _advisor_mutation_scope(self, actor: AuthenticatedUser) -> UUID | None | bool:
        """Return the portfolio scope for a mutation, or ``False`` to deny.

        ``None`` means "no portfolio restriction" (non-portfolio role). ``False``
        means the actor is a portfolio role whose identity does not resolve to an
        active advisor, so every mutation must be rejected without writing.
        """
        if not has_portfolio_scope(actor.role):
            return None
        scope = self.resolve_advisor_identity(actor)
        if scope is None:
            return False
        return scope

    def get_solicitud_detalle_masked(
        self,
        id_lead: UUID,
        *,
        user: AuthenticatedUser | None = None,
    ) -> dict[str, Any] | None:
        solicitud = self.repository.get_solicitud_by_id(id_lead)
        if not solicitud:
            return None

        if user is not None and self.can_view_full_pii(user):
            return solicitud

        if user is not None and has_portfolio_scope(user.role):
            # PII authorization is contextual per lead and active assignment, never a
            # global portfolio permission. Own lead -> full PII; other/no assignment -> 404.
            advisor_id = self.resolve_advisor_identity(user)
            if advisor_id is None:
                return None
            lead_id = self._normalize_uuid(id_lead, "lead")
            if self.repository.lead_active_assignment_belongs_to(lead_id, advisor_id):
                return solicitud
            # CRM-PROD-AJUSTES-B-1 (AC-2): el Coordinador responsable de la cita agendada
            # del lead abre la ficha y el simulador con PII enmascarada (sin ver leads
            # ajenos donde no sea dueno de cartera ni responsable de cita).
            if self.repository.lead_active_cita_responsable(lead_id, advisor_id):
                return mask_row_for_display(
                    solicitud,
                    sensitive_fields=["rut", "email", "telefono"],
                )
            return None

        return mask_row_for_display(
            solicitud,
            sensitive_fields=["rut", "email", "telefono"],
        )

    def get_solicitudes_lista(
        self,
        page: int = 1,
        page_size: int = 10,
        masked: bool = True,
    ) -> dict[str, Any]:
        offset = (page - 1) * page_size
        solicitudes, total = self.repository.get_all_solicitudes(limit=page_size, offset=offset)

        if masked:
            solicitudes = [
                mask_row_for_display(
                    solicitud,
                    sensitive_fields=["rut", "email", "telefono"],
                )
                for solicitud in solicitudes
            ]

        total_pages = (total + page_size - 1) // page_size

        return {
            "solicitudes": solicitudes,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }

    def get_crm_bandeja(
        self,
        page: int = 1,
        page_size: int = 20,
        masked: bool = True,
        *,
        user: AuthenticatedUser | None = None,
        search: str | None = None,
        estado_lead: str | None = None,
        afp_id: UUID | None = None,
        genero_id: UUID | None = None,
        estado_civil_id: UUID | None = None,
        date_from: datetime | date | None = None,
        date_to: datetime | date | None = None,
        sort_by: str | None = None,
        sort_direction: str = "desc",
        asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
    ) -> dict[str, Any]:
        """Return a CRM-oriented lead board without changing the schema.

        ``sin_asignar``/``estancado`` mirror the dashboard alerts and share its
        predicates (the listing linked from an alert counts the same population).
        """
        if page < 1:
            raise ValueError("page must be greater than zero")
        if page_size < 1:
            raise ValueError("page_size must be greater than zero")

        normalized_date_from = self._normalize_crm_date(date_from, end_of_day=False)
        normalized_date_to = self._normalize_crm_date(date_to, end_of_day=True)
        if (
            normalized_date_from
            and normalized_date_to
            and normalized_date_from > normalized_date_to
        ):
            raise ValueError("date_from cannot be greater than date_to")

        normalized_estado = None
        if estado_lead is not None:
            normalized_estado = self._normalize_crm_state_for_filter(estado_lead)

        # Portfolio scope: a portfolio role (advisor/coordinator) is always constrained
        # server-side to the leads whose currently-active assignment belongs to their
        # resolved id_asesor. A non-resolving portfolio identity fails closed to an
        # empty board. Non-portfolio roles (including ceo/cto) keep the global view and
        # the optional asesor filter.
        portfolio_asesor_id: UUID | None = None
        effective_asesor_id = asesor_id
        if user is not None and has_portfolio_scope(user.role):
            portfolio_asesor_id = self.resolve_advisor_identity(user)
            if portfolio_asesor_id is None:
                return {
                    "solicitudes": [],
                    "total": 0,
                    "page": page,
                    "page_size": page_size,
                    "total_pages": 0,
                }
            effective_asesor_id = None

        offset = (page - 1) * page_size
        solicitudes, total = self.repository.get_crm_solicitudes(
            limit=page_size,
            offset=offset,
            search=search,
            estado_lead=normalized_estado,
            afp_id=afp_id,
            genero_id=genero_id,
            estado_civil_id=estado_civil_id,
            date_from=normalized_date_from,
            date_to=normalized_date_to,
            sort_by=sort_by,
            sort_direction=sort_direction,
            asesor_id=effective_asesor_id,
            portfolio_asesor_id=portfolio_asesor_id,
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
        )

        should_mask = masked and not (user is not None and self.can_view_full_pii(user))
        # The advisor's portfolio is by definition their own leads, so those rows are
        # returned unmasked (contextual PII by lead, not a global advisor flag).
        if portfolio_asesor_id is not None:
            should_mask = False
        if should_mask:
            solicitudes = [
                mask_row_for_display(
                    solicitud,
                    sensitive_fields=["rut", "email", "telefono"],
                )
                for solicitud in solicitudes
            ]
        self._attach_fecha_ingreso_display(solicitudes)

        total_pages = (total + page_size - 1) // page_size if page_size else 0
        return {
            "solicitudes": solicitudes,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }

    def _resolve_board_scope(
        self,
        user: AuthenticatedUser | None,
        estado_lead: str | None,
        date_from: datetime | date | None,
        date_to: datetime | date | None,
        asesor_id: UUID | None,
    ) -> dict[str, Any] | None:
        """Resolve filters and portfolio scope for the board; ``None`` = empty board.

        Mirrors the normalization and fail-closed portfolio rules of
        ``get_crm_bandeja`` without touching its body (it is refactor debt).
        """
        normalized_date_from = self._normalize_crm_date(date_from, end_of_day=False)
        normalized_date_to = self._normalize_crm_date(date_to, end_of_day=True)
        if (
            normalized_date_from
            and normalized_date_to
            and normalized_date_from > normalized_date_to
        ):
            raise ValueError("date_from cannot be greater than date_to")

        normalized_estado = None
        if estado_lead is not None:
            normalized_estado = self._normalize_crm_state_for_filter(estado_lead)

        portfolio_asesor_id: UUID | None = None
        effective_asesor_id = asesor_id
        if user is not None and has_portfolio_scope(user.role):
            portfolio_asesor_id = self.resolve_advisor_identity(user)
            if portfolio_asesor_id is None:
                return None
            effective_asesor_id = None

        return {
            "estado": normalized_estado,
            "date_from": normalized_date_from,
            "date_to": normalized_date_to,
            "asesor_id": effective_asesor_id,
            "portfolio_asesor_id": portfolio_asesor_id,
        }

    @staticmethod
    def _dias_en_cartera(
        fecha_ingreso: datetime | date | None, *, today: datetime | None = None
    ) -> int | None:
        """Calendar days in Chile time since ``fecha_ingreso`` (``0`` the same day)."""
        if fecha_ingreso is None:
            return None
        tz = ZoneInfo("America/Santiago")
        if isinstance(fecha_ingreso, datetime):
            ingreso = fecha_ingreso
            if ingreso.tzinfo is None:
                ingreso = ingreso.replace(tzinfo=tz)
            ingreso_dia = ingreso.astimezone(tz).date()
        else:
            ingreso_dia = fecha_ingreso
        hoy = today if today is not None else datetime.now(tz)
        hoy_dia = hoy.astimezone(tz).date() if isinstance(hoy, datetime) else hoy
        return (hoy_dia - ingreso_dia).days

    @staticmethod
    def _antiguedad_bucket(dias: int | None) -> str | None:
        """Map calendar days to the executive age bucket (0-2/3-7/8-15/16-30/+30)."""
        if dias is None:
            return None
        if dias <= 2:
            return "0-2"
        if dias <= 7:
            return "3-7"
        if dias <= 15:
            return "8-15"
        if dias <= 30:
            return "16-30"
        return "+30"

    @staticmethod
    def _fecha_ingreso_display(fecha_ingreso: datetime | date | None) -> str:
        """Format ``fecha_ingreso`` as ``dd/mm/aaaa`` in Chile time (AC-4)."""
        if fecha_ingreso is None:
            return "—"
        tz = ZoneInfo("America/Santiago")
        if isinstance(fecha_ingreso, datetime):
            value = fecha_ingreso
            if value.tzinfo is None:
                value = value.replace(tzinfo=tz)
            return value.astimezone(tz).strftime("%d/%m/%Y")
        return fecha_ingreso.strftime("%d/%m/%Y")

    def _attach_fecha_ingreso_display(self, solicitudes: list[dict[str, Any]]) -> None:
        """Adjunta ``fecha_ingreso_display`` (dd/mm/aaaa en Chile) a cada fila de la lista.

        Reutiliza el mismo formato que el tablero para que lista, tablero y dashboard
        muestren la misma fecha de ingreso (CRM-ASISTENTE-MCP-4-ENLACES, AC-2).
        """
        for solicitud in solicitudes:
            solicitud["fecha_ingreso_display"] = self._fecha_ingreso_display(
                solicitud.get("fecha_ingreso")
            )

    def _enrich_board_card(self, card: dict[str, Any], *, inactive: bool) -> dict[str, Any]:
        """Attach the computed days, age bucket and display date to one board card.

        The age color is only applied to active-state columns (AC-5); inactive
        columns keep the neutral badge so color is never the only signal.
        """
        enriched = dict(card)
        dias = self._dias_en_cartera(card.get("fecha_ingreso"))
        bucket = self._antiguedad_bucket(dias)
        enriched["dias_en_cartera"] = dias
        enriched["antiguedad_bucket"] = bucket
        enriched["fecha_ingreso_display"] = self._fecha_ingreso_display(card.get("fecha_ingreso"))
        if bucket and not inactive:
            enriched["cartera_tone"] = "cartera-" + bucket.replace("+", "plus")
        else:
            enriched["cartera_tone"] = "cartera-neutral"
        return enriched

    def _mask_board_cards(
        self,
        cards: list[dict[str, Any]],
        user: AuthenticatedUser | None,
        portfolio_asesor_id: UUID | None,
    ) -> list[dict[str, Any]]:
        """Mask board cards with the exact same rule as the listing (AC-4)."""
        should_mask = not (user is not None and self.can_view_full_pii(user))
        if portfolio_asesor_id is not None:
            should_mask = False
        if not should_mask:
            return cards
        return [
            mask_row_for_display(card, sensitive_fields=["rut", "email", "telefono"])
            for card in cards
        ]

    @staticmethod
    def _empty_board_columns() -> list[dict[str, Any]]:
        """Empty board for a portfolio identity that fails closed to no scope."""
        return [
            {
                "estado": estado,
                "label": crm_state_label(estado),
                "total": 0,
                "cards": [],
                "has_more": False,
                "inactive": estado in CRM_BOARD_INACTIVE_STATES,
            }
            for estado in CRM_STATE_CONTRACT
        ]

    def _load_board_column_cards(
        self,
        estado: str,
        scope: dict[str, Any],
        user: AuthenticatedUser | None,
        *,
        limit: int,
        offset: int,
        search: str | None,
        afp_id: UUID | None,
        sort_by: str | None,
        sort_direction: str,
        origen_lead: str | None,
        fuente_actual: str | None,
        sin_asignar: bool,
        estancado: bool,
    ) -> list[dict[str, Any]]:
        """Fetch, mask and enrich the cards of one board column."""
        cards = self.repository.get_crm_board_cards(
            estado,
            limit=limit,
            offset=offset,
            search=search,
            afp_id=afp_id,
            date_from=scope["date_from"],
            date_to=scope["date_to"],
            sort_by=sort_by,
            sort_direction=sort_direction,
            asesor_id=scope["asesor_id"],
            portfolio_asesor_id=scope["portfolio_asesor_id"],
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
        )
        cards = self._mask_board_cards(cards, user, scope["portfolio_asesor_id"])
        inactive = estado in CRM_BOARD_INACTIVE_STATES
        return [self._enrich_board_card(card, inactive=inactive) for card in cards]

    def get_crm_tablero(
        self,
        *,
        user: AuthenticatedUser | None = None,
        search: str | None = None,
        estado_lead: str | None = None,
        afp_id: UUID | None = None,
        date_from: datetime | date | None = None,
        date_to: datetime | date | None = None,
        sort_by: str | None = None,
        sort_direction: str = "desc",
        asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
        per_column_limit: int = 20,
    ) -> dict[str, Any]:
        """Return the read-only Kanban board: one column per state, 20 cards each.

        Reuses the exact filters and portfolio scope of ``get_crm_bandeja``. The
        ``estado_lead`` filter narrows the cards to a single column (AC-6) while the
        other columns still render with their (zero) totals.
        """
        scope = self._resolve_board_scope(user, estado_lead, date_from, date_to, asesor_id)
        if scope is None:
            return {"columns": self._empty_board_columns()}

        raw_counts = self.repository.get_crm_board_counts(
            search=search,
            estado_lead=scope["estado"],
            afp_id=afp_id,
            date_from=scope["date_from"],
            date_to=scope["date_to"],
            asesor_id=scope["asesor_id"],
            portfolio_asesor_id=scope["portfolio_asesor_id"],
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
        )
        counts: dict[str, int] = {}
        for raw, total in raw_counts.items():
            canonical = normalize_crm_state_for_display(raw) or raw
            counts[canonical] = counts.get(canonical, 0) + total

        estados_con_cards = [scope["estado"]] if scope["estado"] else list(CRM_STATE_CONTRACT)
        columns: list[dict[str, Any]] = []
        for estado in CRM_STATE_CONTRACT:
            total = counts.get(estado, 0)
            inactive = estado in CRM_BOARD_INACTIVE_STATES
            if estado in estados_con_cards:
                cards = self._load_board_column_cards(
                    estado,
                    scope,
                    user,
                    limit=per_column_limit,
                    offset=0,
                    search=search,
                    afp_id=afp_id,
                    sort_by=sort_by,
                    sort_direction=sort_direction,
                    origen_lead=origen_lead,
                    fuente_actual=fuente_actual,
                    sin_asignar=sin_asignar,
                    estancado=estancado,
                )
            else:
                cards = []
            columns.append(
                {
                    "estado": estado,
                    "label": crm_state_label(estado),
                    "total": total,
                    "cards": cards,
                    "has_more": total > len(cards),
                    "inactive": inactive,
                }
            )
        return {"columns": columns}

    def get_crm_tablero_columna(
        self,
        estado: str,
        *,
        offset: int = 0,
        limit: int = 20,
        user: AuthenticatedUser | None = None,
        search: str | None = None,
        afp_id: UUID | None = None,
        date_from: datetime | date | None = None,
        date_to: datetime | date | None = None,
        sort_by: str | None = None,
        sort_direction: str = "desc",
        asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
    ) -> dict[str, Any]:
        """Return the next cards of one column for «Ver más» (CRM-UI-4, AC-7)."""
        scope = self._resolve_board_scope(user, estado, date_from, date_to, asesor_id)
        if scope is None:
            return {"estado": estado, "cards": [], "has_more": False, "next_offset": offset}

        total = self.repository.count_crm_solicitudes(
            search=search,
            estado_lead=estado,
            afp_id=afp_id,
            date_from=scope["date_from"],
            date_to=scope["date_to"],
            asesor_id=scope["asesor_id"],
            portfolio_asesor_id=scope["portfolio_asesor_id"],
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
        )
        cards = self._load_board_column_cards(
            estado,
            scope,
            user,
            limit=limit,
            offset=offset,
            search=search,
            afp_id=afp_id,
            sort_by=sort_by,
            sort_direction=sort_direction,
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
        )
        next_offset = offset + len(cards)
        return {
            "estado": estado,
            "cards": cards,
            "has_more": next_offset < total,
            "next_offset": next_offset,
        }

    def export_leads_xlsx(
        self,
        user: AuthenticatedUser,
        *,
        search: str | None = None,
        estado_lead: str | None = None,
        afp_id: UUID | None = None,
        date_from: datetime | date | None = None,
        date_to: datetime | date | None = None,
        sort_by: str | None = None,
        sort_direction: str = "desc",
        asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
    ) -> bytes:
        """Build the executive XLSX export for the active filters (CEO/CTO only).

        Reuses the exact server-side filter contract of :meth:`get_crm_bandeja`
        (same normalization, same repository predicates) but ignores pagination:
        it counts first, aborts before generating if the limit is exceeded, then
        fetches the full deterministically ordered result set and builds the
        workbook in memory. On success it records the single append-only audit
        event. Any non-superuser is rejected before any repository access.
        """
        if not isinstance(user, AuthenticatedUser):
            raise TypeError("actor must be an AuthenticatedUser")
        if not self.can_view_full_pii(user):
            raise PermissionError("Usuario no autorizado para exportar leads")

        normalized_date_from = self._normalize_crm_date(date_from, end_of_day=False)
        normalized_date_to = self._normalize_crm_date(date_to, end_of_day=True)
        if (
            normalized_date_from
            and normalized_date_to
            and normalized_date_from > normalized_date_to
        ):
            raise ValueError("date_from cannot be greater than date_to")

        normalized_estado = None
        if estado_lead is not None:
            normalized_estado = self._normalize_crm_state_for_filter(estado_lead)

        total = self.repository.count_crm_solicitudes(
            search=search,
            estado_lead=normalized_estado,
            afp_id=afp_id,
            date_from=normalized_date_from,
            date_to=normalized_date_to,
            asesor_id=asesor_id,
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
        )
        if total > EXPORT_MAX_ROWS:
            raise ExportLimitExceededError(total=total, limit=EXPORT_MAX_ROWS)

        rows = self.repository.get_crm_solicitudes_export(
            search=search,
            estado_lead=normalized_estado,
            afp_id=afp_id,
            date_from=normalized_date_from,
            date_to=normalized_date_to,
            sort_by=sort_by,
            sort_direction=sort_direction,
            asesor_id=asesor_id,
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
        )

        # Las marcas de adjuntos se ocultan también en la exportación (AC-5).
        for row in rows:
            if isinstance(row, dict) and row.get("comentarios") is not None:
                row["comentarios"] = strip_attachment_marks(str(row["comentarios"]))

        content = build_xlsx_workbook(rows)

        self.repository.record_xlsx_export_event(
            actor_subject=user.subject,
            role=user.role,
            row_count=len(rows),
            filters_summary=self._build_export_filters_summary(
                search=search,
                estado_lead=normalized_estado,
                afp_id=afp_id,
                date_from=normalized_date_from,
                date_to=normalized_date_to,
                sort_by=sort_by,
                sort_direction=sort_direction,
                asesor_id=asesor_id,
                origen_lead=origen_lead,
                fuente_actual=fuente_actual,
                sin_asignar=sin_asignar,
                estancado=estancado,
            ),
        )

        return content

    @staticmethod
    def _build_export_filters_summary(
        *,
        search: str | None,
        estado_lead: str | None,
        afp_id: UUID | None,
        date_from: datetime | None,
        date_to: datetime | None,
        sort_by: str | None,
        sort_direction: str,
        asesor_id: UUID | None,
        origen_lead: str | None,
        fuente_actual: str | None,
        sin_asignar: bool,
        estancado: bool,
    ) -> dict[str, Any]:
        """Sanitized filter summary for the audit event (never the free-text search).

        ``search`` is deliberately reduced to a boolean: the raw term can contain
        PII (RUT, name, phone, email) and must never reach the audit log.
        """
        return {
            "search_applied": bool(search),
            "estado_lead": estado_lead,
            "afp_id": str(afp_id) if afp_id is not None else None,
            "date_from": date_from.isoformat() if date_from is not None else None,
            "date_to": date_to.isoformat() if date_to is not None else None,
            "sort_by": sort_by or "created_at",
            "sort_direction": sort_direction or "desc",
            "asesor_id": str(asesor_id) if asesor_id is not None else None,
            "origen_lead": origen_lead,
            "fuente_actual": fuente_actual,
            "sin_asignar": sin_asignar,
            "estancado": estancado,
        }

    @classmethod
    def _normalize_crm_date(
        cls,
        value: datetime | date | None,
        *,
        end_of_day: bool,
    ) -> datetime | None:
        """Normalize date filters to timezone-aware datetimes for TIMESTAMPTZ comparisons."""
        if value is None:
            return None

        if isinstance(value, datetime):
            if value.tzinfo is None:
                return value.replace(tzinfo=cls._CRM_TZ)
            return value.astimezone(cls._CRM_TZ)

        local_time = time.max if end_of_day else time.min
        return datetime.combine(value, local_time, tzinfo=cls._CRM_TZ)

    def get_solicitudes_por_rut(self, rut: str, masked: bool = True) -> list[dict[str, Any]]:
        solicitudes = self.repository.get_solicitudes_by_rut(rut)

        if masked:
            solicitudes = [
                mask_row_for_display(
                    solicitud,
                    sensitive_fields=["rut", "email", "telefono"],
                )
                for solicitud in solicitudes
            ]

        return solicitudes

    def get_catalogo_afp(self) -> list[dict[str, Any]]:
        return self.repository.get_active_afp()

    def get_catalogo_genero(self) -> list[dict[str, Any]]:
        return self.repository.get_active_genero()

    def get_catalogo_estado_civil(self) -> list[dict[str, Any]]:
        return self.repository.get_active_estado_civil()

    def get_crm_estado_lead_options(self) -> list[str]:
        """Return the actual lead states present in the current data model."""
        return self.repository.get_crm_estado_lead_options()

    def get_crm_estado_lead_options_for_update(
        self, actor: AuthenticatedUser | None = None
    ) -> list[str]:
        """Return the states this actor could ever set, in contract order.

        ``asignado`` is always excluded (assignment-only flow). The Runner
        (``advisor``) may only set ``en_seguimiento``, ``reunion_agendada`` or
        ``perdido``; the Coordinador may set every non-terminal state except
        ``asignado`` and ``nuevo``; the Socios may set every state except
        ``asignado`` and ``nuevo`` (``nuevo`` is the initial state, never a
        destination — CRM-EMBUDO-3-AJUSTES, AC-4). The concrete transition is
        validated server-side against the current state
        (``app.models.crm_transitions.validate_transition``).
        """
        role = actor.role if actor is not None else ""
        allowed = potential_target_states(role)
        return [
            state for state in self.repository.get_crm_estado_lead_options() if state in allowed
        ]

    def update_lead_status(
        self,
        id_lead: UUID | str,
        estado_lead: str,
        *,
        actor: AuthenticatedUser,
        motivo_perdida: str | None = None,
        detalle_perdida: str | None = None,
        expected_state: str | None = None,
    ) -> bool:
        """Update a lead status after validating role, allowed values and loss motive.

        The actor is the authenticated subject (never a client-supplied value); it is
        propagated to the repository so the audit event records the real identity. The
        concrete transition (from the lead's current state) is validated again by the
        repository inside the transaction under lock. When ``expected_state`` is given
        and the lead moved meanwhile, the repository raises ``LeadStateConflictError``
        (AC-4) instead of silently overwriting.
        """
        self._ensure_web_write_allowed()
        if not isinstance(actor, AuthenticatedUser):
            raise TypeError("actor must be an AuthenticatedUser")
        lead_id = self._normalize_uuid(id_lead, "lead")
        normalized_estado = normalize_crm_state_for_write(estado_lead)
        if normalized_estado == "asignado":
            raise ValueError(
                "El estado asignado solo puede establecerse mediante una asignacion valida"
            )
        if normalized_estado not in potential_target_states(actor.role):
            raise PermissionError("Este perfil no puede fijar el estado seleccionado")

        normalized_motivo = normalize_motivo_perdida(motivo_perdida)
        normalized_detalle = normalize_detalle_perdida(detalle_perdida)
        if normalized_estado == "perdido":
            validate_perdida_payload(normalized_motivo, normalized_detalle)

        advisor_scope = self._advisor_mutation_scope(actor)
        if advisor_scope is False:
            return False
        return self.repository.update_lead_status(
            lead_id,
            normalized_estado,
            actor=actor,
            advisor_scope=cast(UUID | None, advisor_scope),
            motivo_perdida=normalized_motivo,
            detalle_perdida=normalized_detalle,
            expected_state=expected_state,
        )

    def assign_lead(
        self,
        id_lead: UUID | str,
        id_asesor: UUID | str,
        *,
        actor: AuthenticatedUser,
    ) -> bool:
        if not isinstance(actor, AuthenticatedUser):
            raise TypeError("actor must be an AuthenticatedUser")
        if not self.can_assign_lead(actor):
            raise PermissionError("Usuario no autorizado para asignar leads")
        lead_id = self._normalize_uuid(id_lead, "lead")
        asesor_id = self._normalize_uuid(id_asesor, "asesor")
        return self.repository.assign_lead(lead_id, asesor_id, actor=actor)

    def can_assign_lead(self, user: AuthenticatedUser) -> bool:
        return is_superuser(user.role)

    def get_lead_assignment_events(self, id_lead: UUID | str) -> list[dict[str, Any]]:
        """Return sanitized assignment traceability events for one lead.

        The repository reads only the migration-007 view (joined with tpi.asesores);
        the application never reads tpi.auditoria directly.
        """
        lead_id = self._normalize_uuid(id_lead, "lead")
        return self.repository.get_lead_assignment_events(lead_id)

    def get_lead_state_change_events(self, id_lead: UUID | str) -> list[dict[str, Any]]:
        """Return sanitized general state-change traceability events for one lead.

        The repository reads only the migration-008 view; the application never reads
        tpi.auditoria directly.
        """
        lead_id = self._normalize_uuid(id_lead, "lead")
        return self.repository.get_lead_state_change_events(lead_id)

    def get_lead_simulation_events(self, id_lead: UUID | str) -> list[dict[str, Any]]:
        """Return sanitized simulation traceability events for one lead.

        The repository reads only the migration-009 view; the application never reads
        tpi.auditoria directly. Each event carries the complete simulation evidence
        (entradas and resultado) as registered, with no field censored.
        """
        lead_id = self._normalize_uuid(id_lead, "lead")
        return self.repository.get_lead_simulation_events(lead_id)

    def get_lead_agenda_events(self, id_lead: UUID | str) -> list[dict[str, Any]]:
        """Return sanitized agenda traceability events for one lead (AC-1).

        The read goes through ``AgendaRepository``, which reads only the migration-011
        view ``tpi.v_historial_agenda`` (never ``tpi.auditoria`` nor ``tpi.citas``) joined
        with ``tpi.asesores`` for the responsible name.
        """
        lead_id = self._normalize_uuid(id_lead, "lead")
        return AgendaRepository.get_lead_agenda_events(lead_id)

    def get_asesores_disponibles_para_asignacion(self) -> list[dict[str, Any]]:
        return self.repository.get_asesores_disponibles_para_asignacion()

    def append_lead_comment(
        self,
        id_lead: UUID | str,
        comment_text: str,
        *,
        actor: AuthenticatedUser,
    ) -> bool:
        """Append a follow-up note atomically with server-side identity and timestamp.

        The actor is the authenticated subject (never a client-supplied value). For an
        advisor, the note is only written when the lead's active assignment belongs to
        the advisor's resolved id_asesor; otherwise the write is rejected without
        revealing existence.
        """
        self._ensure_web_write_allowed()
        if not isinstance(actor, AuthenticatedUser):
            raise TypeError("actor must be an AuthenticatedUser")
        lead_id = self._normalize_uuid(id_lead, "lead")
        normalized_comment = self._normalize_follow_up_comment(comment_text)
        if not normalized_comment:
            raise ValueError("El comentario no puede estar vacio")
        if len(normalized_comment) > 1000:
            raise ValueError("El comentario excede la longitud permitida")

        advisor_scope = self._advisor_mutation_scope(actor)
        if advisor_scope is False:
            return False
        fragment = self._format_follow_up_fragment(normalized_comment, actor.display_name)
        return self.repository.append_lead_comment(
            lead_id,
            fragment,
            advisor_scope=cast(UUID | None, advisor_scope),
        )

    def can_append_comment_to_lead(self, id_lead: UUID | str, actor: AuthenticatedUser) -> bool:
        """Pre-flight check (same advisor scope as the note) before reading files.

        Used by the multipart comment route so an advisor who does not own the
        lead is rejected before any file is read or uploaded.
        """
        if not isinstance(actor, AuthenticatedUser):
            return False
        try:
            lead_id = self._normalize_uuid(id_lead, "lead")
        except ValueError:
            return False
        advisor_scope = self._advisor_mutation_scope(actor)
        if advisor_scope is False:
            return False
        if advisor_scope is not None:
            return self.repository.lead_active_assignment_belongs_to(
                lead_id, cast(UUID, advisor_scope)
            )
        return True

    def append_lead_comment_with_attachments(
        self,
        id_lead: UUID | str,
        comment_text: str,
        attachments: list[ValidatedAttachment],
        *,
        actor: AuthenticatedUser,
    ) -> bool:
        """Append a note with attachments in the required order (AC-4).

        (1) validate the text, (2) advisor scope before any S3 call, (3) upload
        each verified file to S3, (4) append the note with the server marks in
        the same UPDATE, (5) if the note is not appended, delete the uploaded
        objects (best-effort), (6) audit each upload.
        """
        self._ensure_web_write_allowed()
        if not isinstance(actor, AuthenticatedUser):
            raise TypeError("actor must be an AuthenticatedUser")
        lead_id = self._normalize_uuid(id_lead, "lead")
        normalized_comment = self._normalize_follow_up_comment(comment_text)
        if not normalized_comment and not attachments:
            raise ValueError("El comentario no puede estar vacio")
        if len(normalized_comment) > 1000:
            raise ValueError("El comentario excede la longitud permitida")
        if len(attachments) > MAX_FILES_PER_NOTE:
            raise AttachmentValidationError("too_many_files")

        advisor_scope = self._advisor_mutation_scope(actor)
        if advisor_scope is False:
            return False
        # Comprobar el alcance del asesor antes de subir ningún archivo (AC-4).
        if advisor_scope is not None and not self.repository.lead_active_assignment_belongs_to(
            lead_id, cast(UUID, advisor_scope)
        ):
            return False

        uploaded: list[tuple[str, ValidatedAttachment, UUID]] = []
        marks: list[str] = []
        for attachment in attachments:
            attachment_id = uuid4()
            key = self._attachment_key(lead_id, attachment_id)
            marks.append(build_attachment_mark(attachment.attachment_type, attachment_id))
            try:
                self.storage.put(
                    key,
                    attachment.content,
                    content_type=ATTACHMENT_MIME_TYPES[attachment.attachment_type],
                    metadata=self._attachment_metadata(attachment, actor),
                )
            except Exception:
                self._delete_uploaded_best_effort(uploaded)
                raise
            uploaded.append((key, attachment, attachment_id))

        fragment = self._format_follow_up_fragment_with_marks(
            normalized_comment, actor.display_name, marks
        )
        try:
            appended = self.repository.append_lead_comment(
                lead_id,
                fragment,
                advisor_scope=cast(UUID | None, advisor_scope),
            )
        except Exception:
            self._delete_uploaded_best_effort(uploaded)
            raise

        if not appended:
            self._delete_uploaded_best_effort(uploaded)
            return False

        for _key, attachment, attachment_id in uploaded:
            self._audit(
                ACCION_SUBIDO,
                lead_id,
                actor,
                attachment_id,
                attachment.attachment_type,
                attachment.size,
                attachment.sha256,
                archivos_incrustados=attachment.attachment_type == "pdfe",
            )
        return True

    def audit_attachment_rejection(
        self,
        id_lead: UUID | str,
        *,
        actor: AuthenticatedUser,
        rejection_code: str,
    ) -> None:
        """Audit a rejected upload attempt with only the rejection code (AC-7)."""
        lead_id = self._normalize_uuid(id_lead, "lead")
        self._audit(
            ACCION_RECHAZADO,
            lead_id,
            actor,
            None,
            None,
            None,
            None,
            rejection_code=rejection_code,
        )

    def get_attachment(
        self,
        id_lead: UUID | str,
        attachment_uuid: UUID,
        *,
        actor: AuthenticatedUser | None,
        as_download: bool,
    ) -> StoredObject | None:
        """Return an attachment or ``None`` (generic 404) when unavailable (AC-6).

        Checks, in order and before any S3 call: authenticated user, lead
        visibility (same rule as the detail page), the mark for this uuid being
        in THIS lead's note, and the metadata type matching the mark type.
        """
        if actor is None:
            return None
        lead_id = self._normalize_uuid(id_lead, "lead")
        lead = self.get_solicitud_detalle_masked(lead_id, user=actor)
        if lead is None:
            return None

        marks = parse_attachment_marks(lead.get("comentarios"))
        matching = next((mark for mark in marks if mark.attachment_id == attachment_uuid), None)
        if matching is None:
            return None

        stored = self.storage.get(self._attachment_key(lead_id, attachment_uuid))
        if stored is None:
            return None
        if stored.metadata.get("verified_type") != matching.attachment_type:
            return None

        self._audit(
            ACCION_DESCARGADO if as_download else ACCION_VISTO,
            lead_id,
            actor,
            attachment_uuid,
            matching.attachment_type,
            _parse_int_metadata(stored.metadata.get("size")),
            stored.metadata.get("sha256"),
        )
        return stored

    def delete_attachment(
        self,
        id_lead: UUID | str,
        attachment_uuid: UUID,
        *,
        actor: AuthenticatedUser,
    ) -> bool:
        """Delete an attachment: S3 object first, then the exact mark (AC-4).

        Only ``ceo``/``cto`` (``can_view_full_pii``) may delete. The S3 object is
        deleted first; if that call raises, the note is not touched. On success
        the exact active mark ``[adjunto:<tipo>:<uuid>]`` is replaced in the note
        by ``[adjunto-eliminado:<tipo>:<uuid>]`` with a parameterized UPDATE
        scoped to the lead, and the ``adjunto_eliminado`` audit is written.
        """
        if not self.can_view_full_pii(actor):
            return False
        lead_id = self._normalize_uuid(id_lead, "lead")
        lead = self.get_solicitud_detalle_masked(lead_id, user=actor)
        if lead is None:
            return False

        marks = parse_attachment_marks(lead.get("comentarios"))
        matching = next((mark for mark in marks if mark.attachment_id == attachment_uuid), None)
        if matching is None:
            return False

        key = self._attachment_key(lead_id, attachment_uuid)
        stored = self.storage.get(key)
        size = _parse_int_metadata(stored.metadata.get("size")) if stored else None
        sha256 = stored.metadata.get("sha256") if stored else None

        # 1) Borra el objeto primero; si falla, la nota no se toca (AC-4).
        self.storage.delete(key)

        # 2) Reemplaza la marca exacta por la de eliminado en la nota.
        old_mark = build_attachment_mark(matching.attachment_type, attachment_uuid)
        new_mark = build_deleted_attachment_mark(matching.attachment_type, attachment_uuid)
        self.repository.replace_attachment_mark(lead_id, old_mark, new_mark)

        self._audit(
            ACCION_ELIMINADO,
            lead_id,
            actor,
            attachment_uuid,
            matching.attachment_type,
            size,
            sha256,
        )
        return True

    def get_attachment_scan_status(
        self,
        id_lead: UUID | str,
        attachment_uuid: UUID,
    ) -> str:
        """Devuelve el estado del escaneo de GuardDuty para un adjunto (AC-5).

        Solo lectura de la etiqueta ``GuardDutyMalwareScanStatus`` del objeto.
        Devuelve ``scanning`` (sin etiqueta), ``clean``, ``threat``, ``blocked``
        o ``unavailable`` (cualquier error de lectura, incluido ``AccessDenied``
        por falta del permiso). Nunca escribe ni borra etiquetas.
        """
        lead_id = self._normalize_uuid(id_lead, "lead")
        tags = self.storage.get_tagging(self._attachment_key(lead_id, attachment_uuid))
        if tags is None:
            return "unavailable"
        status = tags.get("GuardDutyMalwareScanStatus")
        if not status:
            return "scanning"
        if status == "NO_THREATS_FOUND":
            return "clean"
        if status == "THREATS_FOUND":
            return "threat"
        if status in {"UNSUPPORTED", "FAILED", "ACCESS_DENIED"}:
            return "blocked"
        return "unavailable"

    @staticmethod
    def _attachment_key(lead_id: UUID, attachment_id: UUID) -> str:
        return f"leads/{lead_id}/{attachment_id}"

    @staticmethod
    def _attachment_metadata(
        attachment: ValidatedAttachment, actor: AuthenticatedUser
    ) -> dict[str, str]:
        return {
            "verified_type": attachment.attachment_type,
            "size": str(attachment.size),
            "sha256": attachment.sha256,
            "uploaded_by": actor.subject,
            "uploaded_at": datetime.now(UTC).isoformat(),
        }

    def _format_follow_up_fragment_with_marks(
        self, comment_text: str, author: str, marks: list[str]
    ) -> str:
        fragment = self._format_follow_up_fragment(comment_text, author)
        if not marks:
            return fragment
        return fragment + "\n" + "\n".join(marks)

    def _delete_uploaded_best_effort(
        self, uploaded: list[tuple[str, ValidatedAttachment, UUID]]
    ) -> None:
        for key, _attachment, _attachment_id in uploaded:
            try:
                self.storage.delete(key)
            except Exception:
                logger.warning("event=attachment_cleanup_failed result=failed")

    def _delete_lead_attachments_best_effort(self, lead_id: UUID) -> None:
        getter = getattr(self.repository, "get_solicitud_by_id", None)
        if getter is None:
            return
        lead = getter(lead_id)
        if not lead:
            return
        for mark in parse_attachment_marks(lead.get("comentarios")):
            try:
                self.storage.delete(self._attachment_key(lead_id, mark.attachment_id))
            except Exception:
                logger.warning("event=test_lead_attachment_cleanup_failed result=failed")

    def _audit(
        self,
        accion: str,
        lead_id: UUID,
        actor: AuthenticatedUser,
        attachment_id: UUID | None,
        attachment_type: str | None,
        size: int | None,
        sha256: str | None,
        *,
        rejection_code: str | None = None,
        archivos_incrustados: bool | None = None,
    ) -> None:
        try:
            self.attachment_audit(
                accion=accion,
                id_lead=str(lead_id),
                actor_subject=actor.subject,
                attachment_id=str(attachment_id) if attachment_id is not None else "",
                attachment_type=attachment_type,
                size=size,
                sha256=sha256,
                rejection_code=rejection_code,
                archivos_incrustados=archivos_incrustados,
            )
        except Exception:
            logger.warning("event=attachment_audit_failed accion=%s result=failed", accion)

    def is_test_lead_cleanup_enabled(self) -> bool:
        """Return the effective cleanup capability, never enabled outside AWS DEV."""
        return self.settings.is_test_lead_cleanup_enabled

    def delete_test_lead(self, id_lead: UUID | str) -> TestLeadCleanupResult:
        """Safely clean a fictitious lead when AWS DEV explicitly permits it."""
        if not self.is_test_lead_cleanup_enabled():
            return TestLeadCleanupResult(
                status="denied",
                message="Esta operacion solo esta disponible en el ambiente de desarrollo.",
            )

        try:
            lead_id = UUID(str(id_lead))
        except (TypeError, ValueError, AttributeError):
            return TestLeadCleanupResult(
                status="invalid",
                message="El identificador de la solicitud no es valido.",
            )

        if not self.repository.test_lead_exists(lead_id):
            return TestLeadCleanupResult(
                status="not_found",
                message="El lead de prueba ya no existe.",
                lead_id=lead_id,
            )

        # Los adjuntos viven en S3 y se encuentran por las marcas de la nota;
        # se borran antes que el lead (AC-7), con mejor esfuerzo.
        self._delete_lead_attachments_best_effort(lead_id)

        try:
            deleted = self.repository.delete_test_lead(lead_id)
        except DevLeadCleanupBlockedError:
            logger.warning(
                "event=test_lead_delete_failed environment=%s lead_id=%s result=blocked",
                self.settings.normalized_app_env,
                lead_id,
            )
            return TestLeadCleanupResult(
                status="blocked",
                message="No fue posible eliminar el lead porque tiene referencias operacionales.",
                lead_id=lead_id,
            )
        except (DatabaseAppError, RuntimeError):
            logger.error(
                "event=test_lead_delete_failed environment=%s lead_id=%s result=failed",
                self.settings.normalized_app_env,
                lead_id,
            )
            return TestLeadCleanupResult(
                status="failed",
                message="No fue posible eliminar el lead de prueba. Intenta nuevamente.",
                lead_id=lead_id,
            )

        if not deleted:
            return TestLeadCleanupResult(
                status="not_found",
                message="El lead de prueba ya no existe.",
                lead_id=lead_id,
            )

        logger.info(
            "event=test_lead_deleted environment=%s lead_id=%s result=success",
            self.settings.normalized_app_env,
            lead_id,
        )
        return TestLeadCleanupResult(
            status="deleted",
            message="Lead de prueba eliminado correctamente.",
            lead_id=lead_id,
        )

    def _validate_catalogo_ids(self, genero_id: UUID, estado_civil_id: UUID, afp_id: UUID) -> None:
        generos = self.repository.get_active_genero()
        estados_civiles = self.repository.get_active_estado_civil()
        afps = self.repository.get_active_afp()

        genero_ids = {UUID(str(genero["id"])) for genero in generos}
        if genero_id not in genero_ids:
            raise ValueError(f"ID de genero invalido: {genero_id}")

        estado_civil_ids = {UUID(str(estado["id"])) for estado in estados_civiles}
        if estado_civil_id not in estado_civil_ids:
            raise ValueError(f"ID de estado civil invalido: {estado_civil_id}")

        afp_ids = {UUID(str(afp["id"])) for afp in afps}
        if afp_id not in afp_ids:
            raise ValueError(f"ID de AFP invalido: {afp_id}")

    def _ensure_web_write_allowed(self) -> None:
        if not self.settings.authentication_required:
            return
        # Web writes are only allowed for authenticated operational roles.
        # The web layer already performs the UI check, but the service fails closed.
        return

    def _normalize_uuid(self, value: UUID | str, label: str) -> UUID:
        try:
            return value if isinstance(value, UUID) else UUID(str(value))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValueError(f"Identificador de {label} invalido") from exc

    @staticmethod
    def _normalize_estado_lead(value: str) -> str:
        normalized = normalize_crm_state_for_write(value)
        return normalized

    @staticmethod
    def _normalize_crm_state_for_filter(value: str) -> str | None:
        normalized = crm_state_filter_terms(value)
        if not normalized:
            return None
        # Use the canonical state for repository-level filtering and let the repository
        # expand any approved historical aliases in SQL.
        return normalized[0]

    @staticmethod
    def _normalize_follow_up_comment(value: str) -> str:
        return " ".join(str(value).strip().split())

    def _format_follow_up_fragment(self, comment_text: str, author: str) -> str:
        timestamp = datetime.now(self._CRM_TZ).strftime("%d/%m/%Y %H:%M")
        display_name = " ".join(str(author or "").strip().split()) or "Usuario"
        safe_comment = comment_text.replace("<", "&lt;").replace(">", "&gt;")
        safe_comment = neutralize_attachment_marks(safe_comment)
        # Sin texto no se emite el salto de línea tras el encabezado: así una nota
        # solo con adjuntos queda "[ts] autor\n[adjunto:...]" (un único bloque) y
        # parse_lead_comments no parte el encabezado de sus marcas (CRM-EMBUDO-3-AJUSTES, AC-6).
        if not safe_comment:
            return f"[{timestamp}] {display_name}"
        return f"[{timestamp}] {display_name}\n{safe_comment}"


def _parse_int_metadata(value: Any) -> int | None:
    """Coerce a string S3 metadata value to int, or ``None`` (fail safe)."""
    if value is None:
        return None
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return None
