"""
Capa de acceso a datos para Solicitudes de SimulaciÃ³n.

Responsabilidades:
- Insertar personas, solicitudes y consentimientos
- Consultar solicitudes con datos relacionados
- Mantener integridad referencial y transaccional
"""

import json
import re
from datetime import UTC, date, datetime, time
from typing import Any
from uuid import UUID

from psycopg import sql
from psycopg.errors import ForeignKeyViolation, UniqueViolation

from app.auth.models import AuthenticatedUser
from app.database.connection import get_db_connection
from app.database.errors import DevLeadCleanupBlockedError
from app.models.agenda import CITA_ESTADO_AGENDADA
from app.models.crm_states import (
    CRM_STATE_CONTRACT,
    crm_state_filter_terms,
    normalize_crm_state_for_display,
    normalize_crm_state_for_write,
)
from app.models.crm_transitions import (
    normalize_detalle_perdida,
    normalize_motivo_perdida,
    validate_perdida_payload,
    validate_transition,
)
from app.models.executive_dashboard import estancamiento_dias_default
from app.models.idempotency import IdempotencyConflictError, IdempotentSolicitudResult
from app.models.lead_assignment import (
    ASSIGNMENT_ACTIVE_STATE,
    LeadAssignmentConflictError,
    LeadAssignmentValidationError,
)
from app.models.lead_state import LeadStateConflictError
from app.models.solicitud import (
    ConsentimientosData,
    PersonaData,
    SolicitudData,
    SolicitudResponse,
)
from app.repositories.lead_activity_sql import (
    estancado_params,
    estancado_predicate,
    sin_asignar_params,
    sin_asignar_predicate,
)

# Queries de cambio de estado (CRM-EMBUDO-2-REGLAS): se mantienen como constantes de
# módulo para que ``_update_lead_status_tx`` no crezca por encima del baseline.
_LEAD_STATUS_LOCK_QUERY = """
    SELECT estado_lead, motivo_perdida, id_persona
    FROM tpi.leads
    WHERE id_lead = %s
    FOR UPDATE
"""
_LEAD_STATUS_OWNERSHIP_QUERY = """
    SELECT 1
    FROM tpi.asignaciones
    WHERE id_lead = %s
      AND estado_asignacion = %s
      AND id_asesor = %s
    LIMIT 1
"""
_LEAD_STATUS_UPDATE_QUERY = """
    UPDATE tpi.leads
    SET estado_lead = %s,
        motivo_perdida = %s,
        detalle_perdida = %s,
        updated_at = NOW()
    WHERE id_lead = %s
"""
_LEAD_STATUS_TRACE_QUERY = """
    INSERT INTO tpi.auditoria
        (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
    VALUES (%s, %s, %s, %s, %s, %s)
"""

# Fragmentos SQL de la busqueda del CRM (CRM-LEADS-BUSCADOR-1, AC-1).
# La busqueda es precisa: solo por RUT (prefijo normalizado) o por nombre
# (tokens, insensible a mayusculas y tildes). Nunca por email, telefono,
# estado, AFP ni comentarios. Los comodines LIKE se escapan y los valores
# viajan por parametros (%s); nada de aqui se interpola.
# El mapeo incluye mayusculas y minusculas acentuadas: translate() se aplica
# tras UPPER(), y UPPER() puede no convertir las minusculas acentuadas cuando el
# ctype de la BD es C. Cubrir ambos casos evita depender de la configuracion
# regional (CRM-LEADS-BUSCADOR-1, F-3).
_ACCENTED_CHARS = "\u00c1\u00c9\u00cd\u00d3\u00da\u00dc\u00d1\u00e1\u00e9\u00ed\u00f3\u00fa\u00fc\u00f1"  # ÁÉÍÓÚÜÑáéíóúüñ
_UNACCENTED_CHARS = "AEIOUUNAEIOUUN"
_ACCENT_TRANSLATION = str.maketrans(_ACCENTED_CHARS, _UNACCENTED_CHARS)
_RUT_LIKE_RE = re.compile(r"^[0-9][0-9.\- ]*[kK]?$")

_CRM_RUT_PREFIX_FRAGMENT = (
    "LOWER(REPLACE(REPLACE(REPLACE(p.rut, '.', ''), '-', ''), ' ', ''))" " LIKE %s ESCAPE '\\'"
)
_CRM_NAME_TOKEN_FRAGMENT = (
    "translate(UPPER(p.nombre_completo), '"
    + _ACCENTED_CHARS
    + "', '"
    + _UNACCENTED_CHARS
    + "') LIKE %s ESCAPE '\\'"
)

_CRM_ACTIVE_ASSIGNMENT_FRAGMENT = (
    "EXISTS ("
    "SELECT 1 FROM tpi.asignaciones a "
    "WHERE a.id_lead = l.id_lead "
    "AND a.estado_asignacion = %s "
    "AND a.id_asesor = %s"
    ")"
)


def _escape_like(value: str) -> str:
    """Escapa los comodines LIKE (\\, %, _) para que se traten como literales."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _normalize_rut_clean(value: str) -> str:
    """Reduce un termino tipo RUT a digitos y verificador opcional en minuscula."""
    return "".join(ch for ch in value if ch not in ".- ").lower()


def _normalize_name_token(value: str) -> str:
    """Mayusculas y sin tildes/diacriticos (mismo mapeo que el ``translate`` SQL)."""
    return value.upper().translate(_ACCENT_TRANSLATION)


def _crm_search_filter(search: str | None) -> tuple[str, list[Any]] | None:
    """Clausula de busqueda precisa por RUT (prefijo) o nombre (tokens AND).

    - Termino tipo RUT (solo digitos, puntos, guiones, espacios y verificador
      ``k``/``K`` final): se normaliza y busca como PREFIJO sobre el RUT
      normalizado en BD.
    - Cualquier otro termino: se divide en tokens; cada uno, insensible a
      mayusculas y tildes, debe aparecer en ``p.nombre_completo`` (AND).
    Nunca busca en email, telefono, estado, AFP ni comentarios.
    """
    if not search:
        return None
    term = search.strip()
    if not term:
        return None
    if _RUT_LIKE_RE.match(term):
        rut_limpio = _normalize_rut_clean(term)
        return _CRM_RUT_PREFIX_FRAGMENT, [f"{_escape_like(rut_limpio)}%"]
    tokens = [token for token in term.split() if token]
    if not tokens:
        return None
    clauses: list[str] = []
    params: list[Any] = []
    for token in tokens:
        normalized = _escape_like(_normalize_name_token(token))
        clauses.append(_CRM_NAME_TOKEN_FRAGMENT)
        params.append(f"%{normalized}%")
    return "(" + " AND ".join(clauses) + ")", params


def _crm_estado_lead_filter(estado_lead: str | None) -> tuple[str, list[Any]] | None:
    """Clausula de estado: alias expandidos por ``crm_state_filter_terms``."""
    if not estado_lead:
        return None
    normalized_states = crm_state_filter_terms(estado_lead)
    if not normalized_states:
        return None
    placeholders = ", ".join(["%s"] * len(normalized_states))
    return f"LOWER(TRIM(l.estado_lead)) IN ({placeholders})", list(normalized_states)


def _crm_equality_filter(column: str, value: UUID | None) -> tuple[str, list[Any]] | None:
    """Clausula de igualdad para una columna UUID (afp, genero, estado civil)."""
    if not value:
        return None
    return f"{column} = %s", [str(value)]


def _crm_date_from_filter(date_from: datetime | date | None) -> tuple[str, list[Any]] | None:
    """Cota inferior inclusiva de ``l.fecha_ingreso`` (dia completo)."""
    if not date_from:
        return None
    if isinstance(date_from, date) and not isinstance(date_from, datetime):
        date_from = datetime.combine(date_from, time.min, tzinfo=UTC)
    return "l.fecha_ingreso >= %s", [date_from]


def _crm_date_to_filter(date_to: datetime | date | None) -> tuple[str, list[Any]] | None:
    """Cota superior inclusiva de ``l.fecha_ingreso`` (fin de dia)."""
    if not date_to:
        return None
    if isinstance(date_to, date) and not isinstance(date_to, datetime):
        date_to = datetime.combine(date_to, time.max, tzinfo=UTC)
    return "l.fecha_ingreso <= %s", [date_to]


def _crm_asesor_filter(asesor_id: UUID | None) -> tuple[str, list[Any]] | None:
    """Existencia de una asignacion activa del asesor indicado."""
    if not asesor_id:
        return None
    return _CRM_ACTIVE_ASSIGNMENT_FRAGMENT, [ASSIGNMENT_ACTIVE_STATE, str(asesor_id)]


def _crm_portfolio_asesor_filter(
    portfolio_asesor_id: UUID | None,
) -> tuple[str, list[Any]] | None:
    """Alcance obligatorio de cartera del asesor autenticado (nunca desde el request)."""
    if not portfolio_asesor_id:
        return None
    return _CRM_ACTIVE_ASSIGNMENT_FRAGMENT, [ASSIGNMENT_ACTIVE_STATE, str(portfolio_asesor_id)]


def _crm_text_filter(column: str, value: str | None) -> tuple[str, list[Any]] | None:
    """Igualdad de texto sin distincion de mayusculas (origen y fuente)."""
    if not value:
        return None
    return f"LOWER(TRIM({column})) = LOWER(%s)", [value]


def _crm_sin_asignar_filter(sin_asignar: bool) -> tuple[str, list[Any]] | None:
    """Predicado compartido de leads sin asignacion activa."""
    if not sin_asignar:
        return None
    return sin_asignar_predicate("l"), sin_asignar_params()


def _crm_estancado_filter(
    estancado: bool,
    estancamiento_dias: int | None,
) -> tuple[str, list[Any]] | None:
    """Predicado compartido de leads estancados, con umbral configurable."""
    if not estancado:
        return None
    umbral = estancamiento_dias if estancamiento_dias is not None else estancamiento_dias_default()
    return estancado_predicate("l"), estancado_params(umbral)


# Queries y helpers de ``assign_lead``: una sola transaccion, ``SELECT ... FOR
# UPDATE`` para serializar escritores concurrentes, validacion del asesor y
# auditoria en la misma transaccion (un fallo retrocede la asignacion).
_ASSIGN_LOCK_QUERY = """
    SELECT estado_lead, id_persona
    FROM tpi.leads
    WHERE id_lead = %s
    FOR UPDATE
"""
_ASSIGN_ACTIVE_QUERY = """
    SELECT 1
    FROM tpi.asignaciones
    WHERE id_lead = %s
      AND estado_asignacion = %s
    ORDER BY fecha_asignacion DESC, id_asignacion DESC
    LIMIT 1
"""
_ASSIGN_ASESOR_QUERY = """
    SELECT id_asesor, rol, estado_disponibilidad
    FROM tpi.asesores
    WHERE id_asesor = %s
    LIMIT 1
"""
_ASSIGN_LEAD_UPDATE_QUERY = """
    UPDATE tpi.leads
    SET estado_lead = %s,
        updated_at = NOW()
    WHERE id_lead = %s
"""
_ASSIGN_INSERT_QUERY = """
    INSERT INTO tpi.asignaciones
        (id_lead, id_asesor, asignado_por, regla_asignacion, estado_asignacion, observacion)
    VALUES (%s, %s, %s, %s, %s, %s)
"""
_ASSIGN_TRACE_QUERY = """
    INSERT INTO tpi.auditoria
        (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
    VALUES (%s, %s, %s, %s, %s, %s)
"""


def _assign_validate_actor(assigned_by: str) -> None:
    """Valida el identificador tecnico del actor (no vacio y acotado)."""
    if not assigned_by:
        raise ValueError("El actor autenticado no posee un identificador estable")
    if len(assigned_by) > 150:
        raise ValueError("El identificador tecnico del actor excede la longitud permitida")


def _assign_validate_asesor(asesor_row: Any) -> None:
    """Rechaza asesores con rol distinto de ``asesor`` o no disponibles."""
    if str(asesor_row["rol"]).strip().casefold() != "asesor":
        raise LeadAssignmentValidationError("El asesor seleccionado no esta habilitado")
    if str(asesor_row["estado_disponibilidad"]).strip().casefold() != "activo":
        raise LeadAssignmentValidationError("El asesor seleccionado no esta habilitado")


def _assign_audit_detail(assigned_by: str, id_asesor: UUID, estado_anterior: str) -> str:
    """Serializa el detalle de auditoria ``asignacion_lead`` (JSON estable)."""
    return json.dumps(
        {
            "actor_subject": assigned_by,
            "id_asesor": str(id_asesor),
            "estado_anterior": estado_anterior,
            "estado_nuevo": "asignado",
            "estado_asignacion": ASSIGNMENT_ACTIVE_STATE,
        }
    )


def _assign_lead_tx(cur: Any, id_lead: UUID, id_asesor: UUID, assigned_by: str) -> bool:
    """Operaciones de la transaccion de asignacion (lock, validacion y escrituras)."""
    cur.execute(_ASSIGN_LOCK_QUERY, (str(id_lead),))
    current_row = cur.fetchone()
    if current_row is None:
        return False
    estado_anterior = str(current_row["estado_lead"])
    id_persona = current_row.get("id_persona")

    cur.execute(_ASSIGN_ASESOR_QUERY, (str(id_asesor),))
    asesor_row = cur.fetchone()
    if asesor_row is None:
        raise LeadAssignmentValidationError("El asesor seleccionado no existe")
    _assign_validate_asesor(asesor_row)

    cur.execute(_ASSIGN_ACTIVE_QUERY, (str(id_lead), ASSIGNMENT_ACTIVE_STATE))
    if cur.fetchone() is not None:
        raise LeadAssignmentConflictError("El lead ya tiene una asignacion activa")

    cur.execute(_ASSIGN_LEAD_UPDATE_QUERY, ("asignado", str(id_lead)))
    if cur.rowcount != 1:
        return False
    cur.execute(
        _ASSIGN_INSERT_QUERY,
        (
            str(id_lead),
            str(id_asesor),
            assigned_by,
            "manual",
            ASSIGNMENT_ACTIVE_STATE,
            None,
        ),
    )
    if cur.rowcount != 1:
        raise RuntimeError("No se pudo registrar la asignacion")
    cur.execute(
        _ASSIGN_TRACE_QUERY,
        (
            None,
            str(id_persona) if id_persona is not None else None,
            str(id_lead),
            "asignacion_lead",
            "tpi.asignaciones",
            _assign_audit_detail(assigned_by, id_asesor, estado_anterior),
        ),
    )
    if cur.rowcount != 1:
        raise RuntimeError("No se pudo registrar la auditoria de asignacion")
    return True


class SolicitudRepository:
    """Repositorio para operaciones de solicitudes en la BD."""

    # Expresion numerica del RUT: extrae los digitos de la parte base (antes del
    # guion) y ordena como numero; cae a NULL (y por tanto al final) ante
    # formatos atipicos, sin romper la consulta.
    _CRM_RUT_NUMERIC_ORDER = (
        "NULLIF(REGEXP_REPLACE(SPLIT_PART(p.rut, '-', 1), '[^0-9]', '', 'g'), '')::NUMERIC"
    )

    _CRM_SORT_COLUMNS = {
        "created_at": "l.fecha_ingreso",
        "nombre_completo": "LOWER(p.nombre_completo)",
        "rut": "p.rut",
        "edad": "p.fecha_nacimiento",
    }

    # Shared view model for the board and the executive XLSX export: both surfaces
    # project the exact same columns from the exact same joins, so the export can
    # never diverge from the listing contract (AC-3). The export builder projects
    # only its explicit allowlist subset from these rows.
    _CRM_BOARD_SELECT = """
                l.id_lead,
                l.id_persona,
                p.rut,
                p.nombre_completo,
                p.email,
                p.telefono,
                l.genero_id,
                cg.nombre AS genero,
                l.estado_civil_id,
                cec.nombre AS estado_civil,
                l.afp_id,
                ca.nombre AS afp,
                l.saldo_afp,
                l.comentarios,
                l.estado_lead,
                l.motivo_perdida,
                l.detalle_perdida,
                l.created_at,
                l.fecha_ingreso,
                ass.id_asesor,
                ass.asesor_nombre,
                CASE
                    WHEN p.fecha_nacimiento IS NULL THEN NULL
                    ELSE date_part('year', age(CURRENT_DATE, p.fecha_nacimiento))::int
                END AS edad
    """

    _CRM_BOARD_FROM = """
            FROM tpi.leads l
            INNER JOIN tpi.personas p ON l.id_persona = p.id_persona
            LEFT JOIN tpi.catalogo_genero cg ON l.genero_id = cg.id
            LEFT JOIN tpi.catalogo_estado_civil cec ON l.estado_civil_id = cec.id
            LEFT JOIN tpi.catalogo_afp ca ON l.afp_id = ca.id
            LEFT JOIN LATERAL (
                SELECT a.id_asesor, ases.nombre AS asesor_nombre, a.fecha_asignacion
                FROM tpi.asignaciones a
                LEFT JOIN tpi.asesores ases ON ases.id_asesor = a.id_asesor
                WHERE a.id_lead = l.id_lead
                ORDER BY a.fecha_asignacion DESC, a.id_asignacion DESC
                LIMIT 1
            ) ass ON TRUE
    """

    @staticmethod
    def _build_crm_query_filters(
        *,
        search: str | None = None,
        estado_lead: str | None = None,
        afp_id: UUID | None = None,
        genero_id: UUID | None = None,
        estado_civil_id: UUID | None = None,
        date_from: datetime | date | None = None,
        date_to: datetime | date | None = None,
        asesor_id: UUID | None = None,
        portfolio_asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
        estancamiento_dias: int | None = None,
    ) -> tuple[str, list[Any]]:
        """Build the CRM WHERE clause and parameters using whitelisted filters.

        ``sin_asignar`` and ``estancado`` reuse the shared predicates of
        :mod:`app.repositories.lead_activity_sql`, the same ones the executive
        dashboard counts with, so an alert and the listing it links to always
        describe the same population.
        """
        clauses: list[str] = []
        params: list[Any] = []

        filters = (
            _crm_search_filter(search),
            _crm_estado_lead_filter(estado_lead),
            _crm_equality_filter("l.afp_id", afp_id),
            _crm_equality_filter("l.genero_id", genero_id),
            _crm_equality_filter("l.estado_civil_id", estado_civil_id),
            _crm_date_from_filter(date_from),
            _crm_date_to_filter(date_to),
            _crm_asesor_filter(asesor_id),
            _crm_portfolio_asesor_filter(portfolio_asesor_id),
            _crm_text_filter("l.origen_lead", origen_lead),
            _crm_text_filter("l.fuente_actual", fuente_actual),
            _crm_sin_asignar_filter(sin_asignar),
            _crm_estancado_filter(estancado, estancamiento_dias),
        )
        for result in filters:
            if result is None:
                continue
            clause, clause_params = result
            clauses.append(clause)
            params.extend(clause_params)

        if not clauses:
            return "", params

        return "WHERE " + " AND ".join(clauses), params

    @classmethod
    def _normalize_crm_sort(
        cls,
        sort_by: str | None = None,
        sort_direction: str = "desc",
    ) -> str:
        """Devuelve la expresion ORDER BY (con direccion y NULLS) para una clave permitida.

        - ``nombre_completo``: orden case-insensitive.
        - ``rut``: orden numerico por el numero base del RUT (desempate por ``p.rut``).
        - ``edad``: descendente = mayor edad primero (fecha_nacimiento ASC NULLS LAST),
          ascendente = menor edad primero (fecha_nacimiento DESC NULLS LAST).
        - ``created_at`` (clave «Más recientes», por defecto) y cualquier otra clave
          desconocida ordenan por ``l.fecha_ingreso`` (CRM-ASISTENTE-MCP-4-ENLACES, AC-2).
        """
        key = (sort_by or "created_at").strip()
        direction = "ASC" if sort_direction.strip().lower() == "asc" else "DESC"

        if key == "nombre_completo":
            return f"LOWER(p.nombre_completo) {direction}"
        if key == "rut":
            return (
                f"{cls._CRM_RUT_NUMERIC_ORDER} {direction} NULLS LAST, "
                f"p.rut {direction} NULLS LAST"
            )
        if key == "edad":
            if direction == "ASC":
                return "p.fecha_nacimiento DESC NULLS LAST"
            return "p.fecha_nacimiento ASC NULLS LAST"
        column = cls._CRM_SORT_COLUMNS.get(key, "l.fecha_ingreso")
        return f"{column} {direction}"

    @staticmethod
    def get_persona_by_rut(rut: str) -> dict[str, Any] | None:
        """
        Obtiene una persona por su RUT.

        Args:
            rut: RUT normalizado (ej: "12345678-5")

        Returns:
            Dict con datos de persona o None si no existe
        """
        query = """
            SELECT id_persona, rut, nombre_completo, email, telefono,
                   fecha_nacimiento, created_at
            FROM tpi.personas
            WHERE rut = %s
            LIMIT 1
        """
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (rut,))
                row = cur.fetchone()
                return dict(row) if row else None

    @staticmethod
    def create_persona(persona_data: PersonaData) -> UUID:
        """
        Crea una nueva persona en la BD.

        Si la persona ya existe (por RUT), retorna su ID existente.

        Args:
            persona_data: Datos validados de la persona

        Returns:
            UUID del id_persona creado o existente

        Raises:
            Exception: Si falla la inserciÃ³n en BD
        """
        # Verificar si persona ya existe
        existing = SolicitudRepository.get_persona_by_rut(persona_data.rut)
        if existing:
            return UUID(str(existing["id_persona"]))

        # Insertar nueva persona
        query = """
            INSERT INTO tpi.personas
                (rut, nombre_completo, email, telefono, fecha_nacimiento, created_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id_persona
        """
        params = (
            persona_data.rut,
            persona_data.nombre_completo,
            persona_data.email,
            persona_data.telefono,
            persona_data.fecha_nacimiento,
            datetime.now(),
        )

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
                if row is None:
                    raise RuntimeError("PostgreSQL no retornÃ³ el ID de la persona")
                conn.commit()
                return UUID(str(row["id_persona"]))

    @staticmethod
    def create_solicitud(
        persona_data: PersonaData,
        solicitud_data: SolicitudData,
        consentimientos_data: ConsentimientosData,
    ) -> SolicitudResponse:
        """
        Crea una solicitud completa (persona + lead + consentimientos) en transacciÃ³n ÃšNICA.

        Esta operaciÃ³n es atÃ³mica: o se insertan todos los registros, o ninguno.
        Usa UNA SOLA conexiÃ³n y UNA SOLA transacciÃ³n para garantizar consistencia.
        Delega las consultas SQL parametrizadas con placeholders ``%s`` al
        helper transaccional; nunca concatena datos de la solicitud en SQL.

        Args:
            persona_data: Datos validados de persona
            solicitud_data: Datos validados de solicitud
            consentimientos_data: Datos validados de consentimientos

        Returns:
            SolicitudResponse con id_lead y datos de confirmaciÃ³n

        Raises:
            Exception: Si falla cualquier paso de la transacciÃ³n
        """
        with get_db_connection(operation="create_solicitud") as conn:
            try:
                with conn.cursor() as cur:
                    response = SolicitudRepository._create_solicitud_in_cursor(
                        cur, persona_data, solicitud_data, consentimientos_data
                    )
                conn.commit()
                return response
            except Exception:
                conn.rollback()
                raise

    @staticmethod
    def create_solicitud_idempotent(
        persona_data: PersonaData,
        solicitud_data: SolicitudData,
        consentimientos_data: ConsentimientosData,
        *,
        idempotency_key: UUID,
        payload_fingerprint: str,
        expires_at: datetime,
    ) -> IdempotentSolicitudResult:
        """Create one lead per idempotency key in the same database transaction."""
        with get_db_connection(operation="create_solicitud_idempotent") as conn:
            try:
                with conn.cursor() as cur:
                    # Opportunistic cleanup avoids a scheduler in the DEV single instance.
                    cur.execute("DELETE FROM tpi.api_idempotency WHERE expires_at <= NOW()")
                    cur.execute(
                        """
                        INSERT INTO tpi.api_idempotency
                            (idempotency_key, payload_fingerprint, expires_at)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (idempotency_key) DO NOTHING
                        RETURNING idempotency_key
                        """,
                        (str(idempotency_key), payload_fingerprint, expires_at),
                    )
                    reserved = cur.fetchone()
                    if reserved is None:
                        cur.execute(
                            """
                            SELECT payload_fingerprint, lead_id
                            FROM tpi.api_idempotency
                            WHERE idempotency_key = %s
                            FOR UPDATE
                            """,
                            (str(idempotency_key),),
                        )
                        existing = cur.fetchone()
                        if existing is None:
                            raise RuntimeError("No fue posible resolver la solicitud repetida")
                        if existing["payload_fingerprint"] != payload_fingerprint:
                            raise IdempotencyConflictError(
                                "La clave de idempotencia ya fue usada con otra solicitud"
                            )
                        if existing["lead_id"] is None:
                            raise RuntimeError("La solicitud repetida todavia esta en proceso")
                        conn.commit()
                        return IdempotentSolicitudResult(
                            lead_id=UUID(str(existing["lead_id"])), created=False
                        )

                    response = SolicitudRepository._create_solicitud_in_cursor(
                        cur, persona_data, solicitud_data, consentimientos_data
                    )
                    cur.execute(
                        """
                        UPDATE tpi.api_idempotency
                        SET lead_id = %s
                        WHERE idempotency_key = %s
                        """,
                        (str(response.id_lead), str(idempotency_key)),
                    )
                conn.commit()
                return IdempotentSolicitudResult(
                    lead_id=response.id_lead, created=True, response=response
                )
            except Exception:
                conn.rollback()
                raise

    @staticmethod
    def _create_solicitud_in_cursor(
        cur: Any,
        persona_data: PersonaData,
        solicitud_data: SolicitudData,
        consentimientos_data: ConsentimientosData,
    ) -> SolicitudResponse:
        """Persist the shared lead aggregate using the caller's transaction."""
        cur.execute(
            "SELECT id_persona FROM tpi.personas WHERE rut = %s LIMIT 1", (persona_data.rut,)
        )
        existing_row = cur.fetchone()
        if existing_row:
            id_persona = UUID(str(existing_row["id_persona"]))
        else:
            cur.execute(
                """
                INSERT INTO tpi.personas
                    (rut, nombre_completo, email, telefono, fecha_nacimiento, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id_persona
                """,
                (
                    persona_data.rut,
                    persona_data.nombre_completo,
                    persona_data.email,
                    persona_data.telefono,
                    persona_data.fecha_nacimiento,
                    datetime.now(),
                ),
            )
            row = cur.fetchone()
            if row is None:
                raise RuntimeError("No se pudo crear la persona")
            id_persona = UUID(str(row["id_persona"]))

        cur.execute(
            """
            INSERT INTO tpi.leads
                (id_persona, genero_id, estado_civil_id, afp_id, saldo_afp, comentarios,
                 estado_lead, fecha_ingreso, origen_lead, fuente_actual, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id_lead
            """,
            (
                str(id_persona),
                str(solicitud_data.genero_id),
                str(solicitud_data.estado_civil_id),
                str(solicitud_data.afp_id),
                solicitud_data.saldo_afp,
                solicitud_data.comentarios or "",
                "nuevo",
                datetime.now(),
                "formulario_streamlit",
                "backoffice",
                datetime.now(),
            ),
        )
        row = cur.fetchone()
        if row is None:
            raise RuntimeError("No se pudo crear el lead")
        id_lead = UUID(str(row["id_lead"]))

        cur.execute(
            """
            INSERT INTO tpi.consentimientos
                (id_persona, id_lead, acepta_terminos, acepta_politica_privacidad,
                 finalidad_contacto, created_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id_consentimiento
            """,
            (
                str(id_persona),
                str(id_lead),
                consentimientos_data.acepta_terminos,
                consentimientos_data.acepta_politica_privacidad,
                consentimientos_data.finalidad_contacto,
                datetime.now(),
            ),
        )
        if cur.fetchone() is None:
            raise RuntimeError("No se pudieron crear los consentimientos")

        return SolicitudResponse(
            id_lead=id_lead,
            id_persona=id_persona,
            rut=persona_data.rut,
            nombre_completo=persona_data.nombre_completo,
            fecha_creacion=datetime.now(),
            estado_lead="nuevo",
            mensaje="Solicitud registrada exitosamente",
        )

    @staticmethod
    def marcar_lead_referido(cur: Any, id_lead: UUID) -> None:
        """Fija ``origen_lead``/``fuente_actual`` del lead referido dentro de la transacción.

        El alta reutiliza ``_create_solicitud_in_cursor`` (que conserva los defaults del alta
        pública); este UPDATE parametrizado distingue el lead creado desde el Estudio de
        pensión sin alterar los defaults de otros flujos.
        """
        cur.execute(
            """
            UPDATE tpi.leads
            SET origen_lead = %s, fuente_actual = %s
            WHERE id_lead = %s
            """,
            ("referido", "estudio_pension", str(id_lead)),
        )

    @staticmethod
    def get_solicitud_by_id(id_lead: UUID) -> dict[str, Any] | None:
        """
        Obtiene una solicitud completa (con datos relacionados) por ID.

        Args:
            id_lead: UUID del lead a consultar

        Returns:
            Dict con datos de solicitud o None si no existe
        """
        query = """
            SELECT
                l.id_lead,
                l.id_persona,
                p.rut,
                p.nombre_completo,
                p.email,
                p.telefono,
                p.fecha_nacimiento,
                l.genero_id,
                cg.nombre AS genero,
                l.estado_civil_id,
                cec.nombre AS estado_civil,
                l.afp_id,
                ca.nombre AS afp,
                l.saldo_afp,
                l.comentarios,
                l.estado_lead,
                l.motivo_perdida,
                l.detalle_perdida,
                l.created_at,
                l.fecha_ingreso,
                ass.id_asesor,
                ass.asesor_nombre,
                ass.asignado_por,
                ass.estado_asignacion AS estado_nuevo,
                ass.fecha_asignacion AS asignado_en,
                c.id_consentimiento,
                c.acepta_terminos,
                c.acepta_politica_privacidad,
                c.finalidad_contacto
            FROM tpi.leads l
            INNER JOIN tpi.personas p ON l.id_persona = p.id_persona
            LEFT JOIN tpi.catalogo_genero cg ON l.genero_id = cg.id
            LEFT JOIN tpi.catalogo_estado_civil cec ON l.estado_civil_id = cec.id
            LEFT JOIN tpi.catalogo_afp ca ON l.afp_id = ca.id
            LEFT JOIN LATERAL (
                SELECT
                    a.id_asesor,
                    ases.nombre AS asesor_nombre,
                    a.asignado_por,
                    a.estado_asignacion,
                    a.fecha_asignacion
                FROM tpi.asignaciones a
                LEFT JOIN tpi.asesores ases ON ases.id_asesor = a.id_asesor
                WHERE a.id_lead = l.id_lead
                ORDER BY a.fecha_asignacion DESC, a.id_asignacion DESC
                LIMIT 1
            ) ass ON TRUE
            LEFT JOIN tpi.consentimientos c ON l.id_lead = c.id_lead
            WHERE l.id_lead = %s
            LIMIT 1
        """
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_lead),))
                row = cur.fetchone()
                return dict(row) if row else None

    @staticmethod
    def test_lead_exists(id_lead: UUID) -> bool:
        """Return whether a lead exists without exposing its contents."""
        query = "SELECT 1 FROM tpi.leads WHERE id_lead = %s"
        with get_db_connection(operation="test_lead_exists") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_lead),))
                return cur.fetchone() is not None

    @staticmethod
    def delete_test_lead(id_lead: UUID) -> bool:
        """Delete a DEV test lead and its consent records in one transaction.

        The operation intentionally does not remove personas. RDS DEV has
        additional foreign keys from operational tables that can reference a
        persona, and the application role must not receive broad DELETE access.
        """
        with get_db_connection(operation="delete_test_lead") as conn:
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT id_persona FROM tpi.leads WHERE id_lead = %s FOR UPDATE",
                        (str(id_lead),),
                    )
                    if cur.fetchone() is None:
                        return False

                    cur.execute(
                        "DELETE FROM tpi.consentimientos WHERE id_lead = %s",
                        (str(id_lead),),
                    )
                    cur.execute(
                        "DELETE FROM tpi.leads WHERE id_lead = %s RETURNING id_lead",
                        (str(id_lead),),
                    )
                    if cur.fetchone() is None:
                        raise RuntimeError("The test lead disappeared during cleanup")

                conn.commit()
                return True
            except ForeignKeyViolation as exc:
                conn.rollback()
                raise DevLeadCleanupBlockedError(
                    "Test lead has operational dependencies",
                    operation="delete_test_lead",
                ) from exc
            except Exception:
                conn.rollback()
                raise

    @staticmethod
    def get_all_solicitudes(limit: int = 100, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
        """
        Obtiene todas las solicitudes con paginaciÃ³n.

        Args:
            limit: NÃºmero mÃ¡ximo de registros
            offset: Desplazamiento para paginaciÃ³n

        Returns:
            Tupla (lista de solicitudes, total de registros)
        """
        query_count = "SELECT COUNT(*) as total FROM tpi.leads"
        query_data = """
            SELECT
                l.id_lead,
                l.id_persona,
                p.rut,
                p.nombre_completo,
                p.email,
                p.telefono,
                l.genero_id,
                cg.nombre AS genero,
                l.estado_civil_id,
                cec.nombre AS estado_civil,
                l.afp_id,
                ca.nombre AS afp,
                l.saldo_afp,
                l.estado_lead,
                l.created_at
            FROM tpi.leads l
            INNER JOIN tpi.personas p ON l.id_persona = p.id_persona
            LEFT JOIN tpi.catalogo_genero cg ON l.genero_id = cg.id
            LEFT JOIN tpi.catalogo_estado_civil cec ON l.estado_civil_id = cec.id
            LEFT JOIN tpi.catalogo_afp ca ON l.afp_id = ca.id
            ORDER BY l.created_at DESC
            LIMIT %s OFFSET %s
        """
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Obtener total
                cur.execute(query_count)
                total_row = cur.fetchone()
                total = total_row["total"] if total_row else 0

                # Obtener datos paginados
                cur.execute(query_data, (limit, offset))
                rows = cur.fetchall()
                return [dict(row) for row in rows], total

    @classmethod
    def get_crm_solicitudes(
        cls,
        limit: int = 100,
        offset: int = 0,
        *,
        search: str | None = None,
        estado_lead: str | None = None,
        afp_id: UUID | None = None,
        genero_id: UUID | None = None,
        estado_civil_id: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        sort_by: str | None = None,
        sort_direction: str = "desc",
        asesor_id: UUID | None = None,
        portfolio_asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
        estancamiento_dias: int | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        """Return a CRM-ready lead board using only the current schema."""
        where_clause, where_params = cls._build_crm_query_filters(
            search=search,
            estado_lead=estado_lead,
            afp_id=afp_id,
            genero_id=genero_id,
            estado_civil_id=estado_civil_id,
            date_from=date_from,
            date_to=date_to,
            asesor_id=asesor_id,
            portfolio_asesor_id=portfolio_asesor_id,
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
            estancamiento_dias=estancamiento_dias,
        )
        order_expression = cls._normalize_crm_sort(sort_by, sort_direction)
        query_count = sql.SQL("""
            SELECT COUNT(*) AS total
            FROM tpi.leads l
            INNER JOIN tpi.personas p ON l.id_persona = p.id_persona
            LEFT JOIN tpi.catalogo_afp ca ON l.afp_id = ca.id
            {where_clause}
        """).format(where_clause=sql.SQL(where_clause))
        query_data = sql.SQL(
            "SELECT" + cls._CRM_BOARD_SELECT + cls._CRM_BOARD_FROM + "{where_clause}"
            " ORDER BY {order_clause} LIMIT %s OFFSET %s"
        ).format(
            where_clause=sql.SQL(where_clause),
            order_clause=sql.SQL(f"{order_expression}, l.created_at DESC, l.id_lead DESC"),
        )
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query_count, where_params)
                total_row = cur.fetchone()
                total = total_row["total"] if total_row else 0

                cur.execute(query_data, [*where_params, limit, offset])
                rows = cur.fetchall()
                return [dict(row) for row in rows], total

    @classmethod
    def count_crm_solicitudes(
        cls,
        *,
        search: str | None = None,
        estado_lead: str | None = None,
        afp_id: UUID | None = None,
        genero_id: UUID | None = None,
        estado_civil_id: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        asesor_id: UUID | None = None,
        portfolio_asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
        estancamiento_dias: int | None = None,
    ) -> int:
        """Return the number of rows matching the CRM filters (pre-export count).

        Uses the exact ``_build_crm_query_filters`` of the board listing so the
        count always describes the same population the export would produce.
        """
        where_clause, where_params = cls._build_crm_query_filters(
            search=search,
            estado_lead=estado_lead,
            afp_id=afp_id,
            genero_id=genero_id,
            estado_civil_id=estado_civil_id,
            date_from=date_from,
            date_to=date_to,
            asesor_id=asesor_id,
            portfolio_asesor_id=portfolio_asesor_id,
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
            estancamiento_dias=estancamiento_dias,
        )
        query_count = sql.SQL("""
            SELECT COUNT(*) AS total
            FROM tpi.leads l
            INNER JOIN tpi.personas p ON l.id_persona = p.id_persona
            LEFT JOIN tpi.catalogo_afp ca ON l.afp_id = ca.id
            {where_clause}
        """).format(where_clause=sql.SQL(where_clause))
        with get_db_connection(operation="count_crm_solicitudes") as conn:
            with conn.cursor() as cur:
                cur.execute(query_count, where_params)
                row = cur.fetchone()
                return int(row["total"]) if row else 0

    @classmethod
    def get_crm_solicitudes_export(
        cls,
        *,
        search: str | None = None,
        estado_lead: str | None = None,
        afp_id: UUID | None = None,
        genero_id: UUID | None = None,
        estado_civil_id: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        sort_by: str | None = None,
        sort_direction: str = "desc",
        asesor_id: UUID | None = None,
        portfolio_asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
        estancamiento_dias: int | None = None,
    ) -> list[dict[str, Any]]:
        """Return the full, deterministically ordered result set (no pagination).

        Shares the board view model (``_CRM_BOARD_SELECT`` / ``_CRM_BOARD_FROM``)
        and the exact filter/sort rules of ``get_crm_solicitudes``. The caller must
        have already checked the count against ``EXPORT_MAX_ROWS``.
        """
        where_clause, where_params = cls._build_crm_query_filters(
            search=search,
            estado_lead=estado_lead,
            afp_id=afp_id,
            genero_id=genero_id,
            estado_civil_id=estado_civil_id,
            date_from=date_from,
            date_to=date_to,
            asesor_id=asesor_id,
            portfolio_asesor_id=portfolio_asesor_id,
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
            estancamiento_dias=estancamiento_dias,
        )
        order_expression = cls._normalize_crm_sort(sort_by, sort_direction)
        query_data = sql.SQL(
            "SELECT" + cls._CRM_BOARD_SELECT + cls._CRM_BOARD_FROM + "{where_clause}"
            " ORDER BY {order_clause}"
        ).format(
            where_clause=sql.SQL(where_clause),
            order_clause=sql.SQL(f"{order_expression}, l.created_at DESC, l.id_lead DESC"),
        )
        with get_db_connection(operation="get_crm_solicitudes_export") as conn:
            with conn.cursor() as cur:
                cur.execute(query_data, where_params)
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    @classmethod
    def get_crm_board_counts(
        cls,
        *,
        search: str | None = None,
        estado_lead: str | None = None,
        afp_id: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        asesor_id: UUID | None = None,
        portfolio_asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
        estancamiento_dias: int | None = None,
    ) -> dict[str, int]:
        """Per-state lead totals for the read-only Kanban board (CRM-UI-4, AC-2/AC-3).

        Reuses ``_build_crm_query_filters`` so the totals describe exactly the same
        population the listing and the export would produce. The ``estado_lead`` filter
        narrows the totals to one state when the user filtered the board (AC-6).
        """
        where_clause, where_params = cls._build_crm_query_filters(
            search=search,
            estado_lead=estado_lead,
            afp_id=afp_id,
            date_from=date_from,
            date_to=date_to,
            asesor_id=asesor_id,
            portfolio_asesor_id=portfolio_asesor_id,
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
            estancamiento_dias=estancamiento_dias,
        )
        query = sql.SQL("""
            SELECT LOWER(TRIM(l.estado_lead)) AS estado, COUNT(*) AS total
            FROM tpi.leads l
            INNER JOIN tpi.personas p ON l.id_persona = p.id_persona
            LEFT JOIN tpi.catalogo_afp ca ON l.afp_id = ca.id
            {where_clause}
            GROUP BY LOWER(TRIM(l.estado_lead))
        """).format(where_clause=sql.SQL(where_clause))
        with get_db_connection(operation="get_crm_board_counts") as conn:
            with conn.cursor() as cur:
                cur.execute(query, where_params)
                return {
                    str(row["estado"]): int(row["total"])
                    for row in cur.fetchall()
                    if row["estado"] is not None
                }

    @classmethod
    def get_crm_board_cards(
        cls,
        estado: str,
        *,
        limit: int = 20,
        offset: int = 0,
        search: str | None = None,
        afp_id: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        sort_by: str | None = None,
        sort_direction: str = "desc",
        asesor_id: UUID | None = None,
        portfolio_asesor_id: UUID | None = None,
        origen_lead: str | None = None,
        fuente_actual: str | None = None,
        sin_asignar: bool = False,
        estancado: bool = False,
        estancamiento_dias: int | None = None,
    ) -> list[dict[str, Any]]:
        """Return the paginated cards of one board column (CRM-UI-4, AC-7)."""
        where_clause, where_params = cls._build_crm_query_filters(
            search=search,
            estado_lead=estado,
            afp_id=afp_id,
            date_from=date_from,
            date_to=date_to,
            asesor_id=asesor_id,
            portfolio_asesor_id=portfolio_asesor_id,
            origen_lead=origen_lead,
            fuente_actual=fuente_actual,
            sin_asignar=sin_asignar,
            estancado=estancado,
            estancamiento_dias=estancamiento_dias,
        )
        order_expression = cls._normalize_crm_sort(sort_by, sort_direction)
        query = sql.SQL(
            "SELECT" + cls._CRM_BOARD_SELECT + cls._CRM_BOARD_FROM + "{where_clause}"
            " ORDER BY {order_clause} LIMIT %s OFFSET %s"
        ).format(
            where_clause=sql.SQL(where_clause),
            order_clause=sql.SQL(f"{order_expression}, l.created_at DESC, l.id_lead DESC"),
        )
        with get_db_connection(operation="get_crm_board_cards") as conn:
            with conn.cursor() as cur:
                cur.execute(query, [*where_params, limit, offset])
                return [dict(row) for row in cur.fetchall()]

    @staticmethod
    def record_xlsx_export_event(
        *,
        actor_subject: str,
        role: str,
        row_count: int,
        filters_summary: dict[str, Any],
    ) -> None:
        """Append the functional audit event for a successful XLSX export.

        ``detalle`` carries only sanitized, PII-free metadata: the free-text search
        term is never stored (only ``search_applied``). ``id_lead``/``id_persona``
        are ``NULL`` because the export is a bulk read, not a single-lead operation.
        ``accion='exportacion_xlsx'`` fits the existing ``VARCHAR(100)`` contract
        without any schema change (class A). The application never reads
        ``tpi.auditoria`` directly; this is the same append-only write path already
        granted to ``tpi_app`` by migration 006.
        """
        import json

        query = """
            INSERT INTO tpi.auditoria
                (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        detalle = {
            "actor_subject": actor_subject,
            "role": role,
            "row_count": row_count,
            "format": "xlsx",
            "filters": filters_summary,
        }
        with get_db_connection(operation="record_xlsx_export_event") as conn:
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        query,
                        (
                            None,
                            None,
                            None,
                            "exportacion_xlsx",
                            "tpi.leads",
                            json.dumps(detalle),
                        ),
                    )
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    @staticmethod
    def get_solicitudes_by_rut(rut: str) -> list[dict[str, Any]]:
        """
        Obtiene todas las solicitudes de una persona por RUT.

        Args:
            rut: RUT normalizado

        Returns:
            Lista de solicitudes
        """
        query = """
            SELECT
                l.id_lead,
                l.id_persona,
                p.rut,
                p.nombre_completo,
                l.estado_lead,
                l.saldo_afp,
                l.created_at
            FROM tpi.leads l
            INNER JOIN tpi.personas p ON l.id_persona = p.id_persona
            WHERE p.rut = %s
            ORDER BY l.created_at DESC
        """
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (rut,))
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    @staticmethod
    def get_active_afp() -> list[dict[str, Any]]:
        """Obtiene todos los AFP activos."""
        query = "SELECT id, nombre FROM tpi.catalogo_afp WHERE activo = TRUE ORDER BY orden_visual, nombre"
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    @staticmethod
    def get_active_genero() -> list[dict[str, Any]]:
        """Obtiene todos los gÃ©neros activos."""
        query = "SELECT id, nombre FROM tpi.catalogo_genero WHERE activo = TRUE ORDER BY orden_visual, nombre"
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    @staticmethod
    def get_active_estado_civil() -> list[dict[str, Any]]:
        """Obtiene todos los estados civiles activos."""
        query = "SELECT id, nombre FROM tpi.catalogo_estado_civil WHERE activo = TRUE ORDER BY orden_visual, nombre"
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    @staticmethod
    def get_asesores_disponibles_para_asignacion() -> list[dict[str, Any]]:
        """Return active advisors eligible for assignment."""
        query = """
            SELECT
                id_asesor,
                nombre,
                rol,
                estado_disponibilidad,
                especialidad,
                carga_activa
            FROM tpi.asesores
            WHERE rol = 'asesor'
              AND estado_disponibilidad = 'activo'
            ORDER BY nombre, id_asesor
        """
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    @staticmethod
    def get_asesor_by_id(id_asesor: UUID) -> dict[str, Any] | None:
        """Return one advisor row by identifier."""
        query = """
            SELECT
                id_asesor,
                nombre,
                email,
                rol,
                estado_disponibilidad,
                especialidad,
                carga_activa,
                created_at
            FROM tpi.asesores
            WHERE id_asesor = %s
            LIMIT 1
        """
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_asesor),))
                row = cur.fetchone()
                return dict(row) if row else None

    @staticmethod
    def get_active_advisor_by_id(id_asesor: UUID) -> dict[str, Any] | None:
        """Return one active advisor row, or ``None`` when absent/inactive/not an advisor.

        This is the server-side resolution step ``advisor_id -> registro valido/activo``
        of the portfolio chain. ``rol='asesor'`` and ``estado_disponibilidad='activo'``
        are enforced in SQL, never by presentation names.
        """
        query = """
            SELECT
                id_asesor,
                nombre,
                rol,
                estado_disponibilidad,
                especialidad,
                carga_activa
            FROM tpi.asesores
            WHERE id_asesor = %s
              AND rol = 'asesor'
              AND estado_disponibilidad = 'activo'
            LIMIT 1
        """
        with get_db_connection(operation="get_active_advisor_by_id") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_asesor),))
                row = cur.fetchone()
                return dict(row) if row else None

    @staticmethod
    def lead_active_assignment_belongs_to(id_lead: UUID, id_asesor: UUID) -> bool:
        """Return whether the lead's currently-active assignment belongs to ``id_asesor``.

        Used for the advisor detail/mutation ownership check. A lead with no active
        assignment, or whose active assignment belongs to another advisor, returns
        ``False`` (the caller must surface a 404 without revealing existence).
        """
        query = """
            SELECT 1
            FROM tpi.asignaciones
            WHERE id_lead = %s
              AND estado_asignacion = %s
              AND id_asesor = %s
            LIMIT 1
        """
        with get_db_connection(operation="lead_active_assignment_belongs_to") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    query,
                    (str(id_lead), ASSIGNMENT_ACTIVE_STATE, str(id_asesor)),
                )
                return cur.fetchone() is not None

    @staticmethod
    def lead_active_cita_responsable(id_lead: UUID, id_asesor: UUID) -> bool:
        """True si ``id_asesor`` es el responsable de la cita agendada del lead.

        CRM-PROD-AJUSTES-B-1 (AC-2): habilita el acceso contextual del Coordinador
        responsable de una cita a la ficha del lead (con PII enmascarada) aunque el
        lead este asignado a un Runner. Solo cuenta la cita en estado ``agendada``:
        una cita realizada/cancelada/no asistida no conserva el acceso.
        """
        query = """
            SELECT 1
            FROM tpi.citas
            WHERE id_lead = %s
              AND id_asesor = %s
              AND estado_cita = %s
            LIMIT 1
        """
        with get_db_connection(operation="lead_active_cita_responsable") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_lead), str(id_asesor), CITA_ESTADO_AGENDADA))
                return cur.fetchone() is not None

    @staticmethod
    def get_lead_assignment_events(id_lead: UUID) -> list[dict[str, Any]]:
        """Return assignment traceability events from the sanitized read model only.

        Reads tpi.v_asignacion_auditoria (migration 007) and joins tpi.asesores for the
        advisor name. Never reads tpi.auditoria directly from the application.
        """
        query = """
            SELECT
                v.id_auditoria,
                v.id_lead,
                v.fecha_hora,
                v.actor_subject,
                v.id_asesor,
                v.estado_anterior,
                v.estado_nuevo,
                ases.nombre AS asesor_nombre
            FROM tpi.v_asignacion_auditoria v
            LEFT JOIN tpi.asesores ases ON ases.id_asesor = v.id_asesor
            WHERE v.id_lead = %s
            ORDER BY v.fecha_hora DESC, v.id_auditoria DESC
        """
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_lead),))
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    @staticmethod
    def get_lead_state_change_events(id_lead: UUID) -> list[dict[str, Any]]:
        """Return general state-change traceability events from the sanitized read model.

        Reads tpi.v_historial_estado_lead (migration 008). Never reads tpi.auditoria
        directly from the application; the read model stays behind the least-privilege
        view, mirroring the assignment-events pattern of migration 007.
        """
        query = """
            SELECT
                v.id_auditoria,
                v.id_lead,
                v.fecha_hora,
                v.actor_subject,
                v.estado_anterior,
                v.estado_nuevo
            FROM tpi.v_historial_estado_lead v
            WHERE v.id_lead = %s
            ORDER BY v.fecha_hora DESC, v.id_auditoria DESC
        """
        with get_db_connection(operation="get_lead_state_change_events") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_lead),))
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    @staticmethod
    def get_lead_simulation_events(id_lead: UUID) -> list[dict[str, Any]]:
        """Return simulation traceability events from the sanitized read model only.

        Reads tpi.v_historial_simulaciones (migration 009). Never reads tpi.auditoria
        directly from the application; the read model stays behind the least-privilege
        view, mirroring the assignment/state-change event patterns of migrations 007/008.
        ``entradas`` and ``resultado`` are the complete JSONB payloads (no field is
        censored, per the human decision of 2026-10-19).
        """
        query = """
            SELECT
                v.id_auditoria,
                v.id_lead,
                v.fecha_hora,
                v.actor_subject,
                v.tipo_escenario,
                v.version_modelo,
                v.codigo_verificacion,
                v.entradas,
                v.resultado
            FROM tpi.v_historial_simulaciones v
            WHERE v.id_lead = %s
            ORDER BY v.fecha_hora DESC, v.id_auditoria DESC
        """
        with get_db_connection(operation="get_lead_simulation_events") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_lead),))
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    @staticmethod
    def get_crm_estado_lead_options() -> list[str]:
        """Return the canonical lead states accepted by the CRM."""
        return list(CRM_STATE_CONTRACT)

    @staticmethod
    def _validate_status_write(estado_lead: str, actor: AuthenticatedUser) -> tuple[str, str]:
        """Normaliza y valida una escritura de estado (sin I/O); lanza ``ValueError``."""
        normalized_estado = normalize_crm_state_for_write(estado_lead)
        if normalized_estado == "asignado":
            raise ValueError(
                "El estado asignado solo puede establecerse mediante una asignacion valida"
            )
        assigned_by = actor.subject.strip()
        if not assigned_by:
            raise ValueError("El actor autenticado no posee un identificador estable")
        if len(assigned_by) > 150:
            raise ValueError("El identificador tecnico del actor excede la longitud permitida")
        return normalized_estado, assigned_by

    @staticmethod
    def _ensure_expected_state_matches(estado_anterior: str, expected_state: str | None) -> None:
        """Lanza ``LeadStateConflictError`` si el estado esperado ya quedo obsoleto (AC-4).

        El ``estado_anterior`` leido de BD puede ser un codigo historico (p. ej.
        ``sin_contacto``) que la ficha ya normaliza a su equivalente canonico
        (``asignado``) antes de emitir ``expected_state``. Se comparan estados
        equivalentes para no bloquear con un falso conflicto permanente (F-4).
        """
        if expected_state is None:
            return
        normalized_expected = normalize_crm_state_for_write(expected_state)
        normalized_anterior = normalize_crm_state_for_display(estado_anterior)
        if normalized_anterior != normalized_expected:
            raise LeadStateConflictError(estado_anterior)

    @staticmethod
    def _update_lead_status_tx(
        cur: Any,
        id_lead: UUID,
        estado_lead: str,
        *,
        actor: AuthenticatedUser,
        advisor_scope: UUID | None = None,
        motivo_perdida: str | None = None,
        detalle_perdida: str | None = None,
        enforce_transition_rules: bool = False,
        expected_state: str | None = None,
    ) -> tuple[bool, str | None]:
        """Core status update on an open cursor (same transaction).

        ``enforce_transition_rules`` applies the embudo rules (AC-3/4/5/6); the agenda
        keeps its own semantics (AC-8) and passes ``False``.
        """
        normalized_estado, assigned_by = SolicitudRepository._validate_status_write(
            estado_lead, actor
        )
        # El motivo/detalle solo aplica a ``perdido`` (CHECK de la migración 014): al
        # mover a cualquier otro estado se fuerzan a NULL sin importar lo que envíe el
        # cliente (AC-6: al salir de perdido se borran; R1 del review).
        normalized_motivo = (
            normalize_motivo_perdida(motivo_perdida) if normalized_estado == "perdido" else None
        )
        normalized_detalle = (
            normalize_detalle_perdida(detalle_perdida) if normalized_estado == "perdido" else None
        )

        cur.execute(_LEAD_STATUS_LOCK_QUERY, (str(id_lead),))
        current_row = cur.fetchone()
        if current_row is None:
            return False, None

        if advisor_scope is not None:
            cur.execute(
                _LEAD_STATUS_OWNERSHIP_QUERY,
                (str(id_lead), ASSIGNMENT_ACTIVE_STATE, str(advisor_scope)),
            )
            if cur.fetchone() is None:
                return False, None

        estado_anterior = str(current_row["estado_lead"])
        if estado_anterior == normalized_estado:
            # Idempotent no-op: no UPDATE, no audit.
            return True, estado_anterior

        if expected_state is not None:
            SolicitudRepository._ensure_expected_state_matches(estado_anterior, expected_state)

        current_motivo_perdida = current_row.get("motivo_perdida")
        SolicitudRepository._validate_embudo_transition(
            actor,
            estado_anterior,
            normalized_estado,
            current_motivo_perdida,
            normalized_motivo,
            normalized_detalle,
            enforce=enforce_transition_rules,
        )

        cur.execute(
            _LEAD_STATUS_UPDATE_QUERY,
            (normalized_estado, normalized_motivo, normalized_detalle, str(id_lead)),
        )
        if cur.rowcount != 1:
            raise RuntimeError("No se pudo actualizar el estado del lead")

        id_persona = current_row.get("id_persona")
        cur.execute(
            _LEAD_STATUS_TRACE_QUERY,
            (
                None,
                str(id_persona) if id_persona is not None else None,
                str(id_lead),
                "cambio_estado_lead",
                "tpi.leads",
                json.dumps(
                    SolicitudRepository._status_audit_detail(
                        assigned_by,
                        estado_anterior,
                        normalized_estado,
                        normalized_motivo,
                        normalized_detalle,
                    )
                ),
            ),
        )
        if cur.rowcount != 1:
            raise RuntimeError("No se pudo registrar la auditoria de cambio de estado")
        return True, estado_anterior

    @staticmethod
    def _validate_embudo_transition(
        actor: AuthenticatedUser,
        estado_anterior: str,
        normalized_estado: str,
        current_motivo_perdida: str | None,
        normalized_motivo: str | None,
        normalized_detalle: str | None,
        *,
        enforce: bool,
    ) -> None:
        """Validate the per-profile transition and, for ``perdido``, the loss payload."""
        if enforce:
            validate_transition(
                actor.role,
                estado_anterior,
                normalized_estado,
                current_motivo_perdida=current_motivo_perdida,
            )
        if normalized_estado == "perdido":
            validate_perdida_payload(normalized_motivo, normalized_detalle)

    @staticmethod
    def _status_audit_detail(
        assigned_by: str,
        estado_anterior: str,
        normalized_estado: str,
        normalized_motivo: str | None,
        normalized_detalle: str | None,
    ) -> dict[str, Any]:
        """Build the ``cambio_estado_lead`` audit payload (motive included for perdido)."""
        detail: dict[str, Any] = {
            "actor_subject": assigned_by,
            "estado_anterior": estado_anterior,
            "estado_nuevo": normalized_estado,
        }
        if normalized_estado == "perdido":
            detail["motivo_perdida"] = normalized_motivo
            detail["detalle_perdida"] = normalized_detalle
        return detail

    @staticmethod
    def update_lead_status(
        id_lead: UUID,
        estado_lead: str,
        *,
        actor: AuthenticatedUser,
        advisor_scope: UUID | None = None,
        motivo_perdida: str | None = None,
        detalle_perdida: str | None = None,
        expected_state: str | None = None,
    ) -> bool:
        """Update a lead status transactionally, auditing only effective changes.

        Follows the proven ``assign_lead`` pattern: one transaction, ``SELECT ...
        FOR UPDATE`` to serialize concurrent writers, compare previous/new state,
        skip the write and the audit when there is no effective change (idempotent
        no-op), and otherwise persist ``UPDATE tpi.leads`` + ``INSERT tpi.auditoria``
        (accion ``cambio_estado_lead``) in a single commit. Any failure rolls both
        statements back. The ``asignado`` state is rejected defensively here as well
        as in the service: it is only reachable through ``assign_lead``.
        """
        # Validate before opening the connection so the domain ValueError is raised
        # as-is (not wrapped as a DatabaseAppError) — preserved for callers.
        SolicitudRepository._validate_status_write(estado_lead, actor)
        with get_db_connection(operation="update_lead_status") as conn:
            try:
                with conn.cursor() as cur:
                    ok, _ = SolicitudRepository._update_lead_status_tx(
                        cur,
                        id_lead,
                        estado_lead,
                        actor=actor,
                        advisor_scope=advisor_scope,
                        motivo_perdida=motivo_perdida,
                        detalle_perdida=detalle_perdida,
                        enforce_transition_rules=True,
                        expected_state=expected_state,
                    )
                conn.commit()
                return ok
            except Exception:
                conn.rollback()
                raise

    @staticmethod
    def assign_lead(
        id_lead: UUID,
        id_asesor: UUID,
        *,
        actor: AuthenticatedUser,
    ) -> bool:
        """Assign a lead and mark it as assigned in the same transaction."""
        assigned_by = actor.subject.strip()
        _assign_validate_actor(assigned_by)

        with get_db_connection(operation="assign_lead") as conn:
            try:
                with conn.cursor() as cur:
                    ok = _assign_lead_tx(cur, id_lead, id_asesor, assigned_by)
                conn.commit()
                return ok
            except UniqueViolation as exc:
                conn.rollback()
                raise LeadAssignmentConflictError(
                    "Una asignacion activa ya existe para este lead"
                ) from exc
            except Exception:
                conn.rollback()
                raise

    @staticmethod
    def append_lead_comment(
        id_lead: UUID,
        new_fragment: str,
        *,
        advisor_scope: UUID | None = None,
    ) -> bool:
        """Append a new follow-up note atomically to the existing comments.

        When ``advisor_scope`` is set, the ownership predicate is part of the UPDATE
        itself, so a non-owned lead yields ``rowcount == 0`` and no write happens.
        """
        ownership_sql = ""
        # Placeholder order in the statement below is: fragment (x2), id_lead, then
        # (when advisor_scope is set) estado_asignacion and id_asesor. The params list
        # must match that exact order so "activa" is never bound to a UUID column.
        params: list[Any] = [new_fragment, new_fragment, str(id_lead)]
        if advisor_scope is not None:
            ownership_sql = (
                " AND EXISTS (SELECT 1 FROM tpi.asignaciones a "
                "WHERE a.id_lead = tpi.leads.id_lead "
                "AND a.estado_asignacion = %s "
                "AND a.id_asesor = %s)"
            )
            params.extend([ASSIGNMENT_ACTIVE_STATE, str(advisor_scope)])

        query = f"""
            UPDATE tpi.leads
            SET comentarios =
                CASE
                    WHEN COALESCE(NULLIF(TRIM(comentarios), ''), '') = '' THEN %s
                    ELSE comentarios || E'\n\n' || %s
                END
            WHERE id_lead = %s{ownership_sql}
            RETURNING id_lead
        """  # noqa: S608 - {ownership_sql} es una constante fija (vacia o con marcadores %s); el texto del usuario viaja por %s
        with get_db_connection(operation="append_lead_comment") as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
                conn.commit()
                return row is not None

    def replace_attachment_mark(
        self,
        id_lead: UUID,
        old_mark: str,
        new_mark: str,
    ) -> bool:
        """Replace an exact attachment mark in ``tpi.leads.comentarios`` (AC-4).

        The ``REPLACE`` is parameterized and scoped to the lead; a ``LIKE`` guard
        makes the UPDATE a no-op (``rowcount == 0`` -> ``False``) when the exact
        mark is not present, so a concurrent edit cannot corrupt another note.
        """
        query = """
            UPDATE tpi.leads
            SET comentarios = REPLACE(comentarios, %s, %s)
            WHERE id_lead = %s
              AND comentarios LIKE %s
            RETURNING id_lead
        """
        params: list[Any] = [old_mark, new_mark, str(id_lead), f"%{old_mark}%"]
        with get_db_connection(operation="replace_attachment_mark") as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
                conn.commit()
                return row is not None
