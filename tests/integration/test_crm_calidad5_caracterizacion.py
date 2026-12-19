"""Caracterizacion previa al refactor de CRM-CALIDAD-5-REFACTOR-DATOS (AC-1).

Fija el comportamiento observado de ``SolicitudRepository.assign_lead`` contra
PostgreSQL ANTES de partirlo. Los valores esperados salen del codigo actual, no
de una especificacion: si el refactor cambia transacciones, bloqueos, orden de
operaciones o la auditoria, una de estas pruebas falla. Se omiten sin base de
datos (la suite de integracion corre en CI).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from typing import Any, cast
from uuid import UUID, uuid4

import pytest

from app.auth.models import AuthenticatedUser, UserRole
from app.database.connection import get_db_connection
from app.database.errors import DatabaseAppError
from app.database.healthcheck import full_health_check
from app.models.lead_assignment import (
    LeadAssignmentConflictError,
    LeadAssignmentValidationError,
)
from app.repositories.solicitud_repository import SolicitudRepository

pytestmark = pytest.mark.integration


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integracion")


@pytest.fixture(scope="session", autouse=True)
def ensure_assignment_schema_contract() -> None:
    """El indice unico parcial respalda el invariante de una sola asignacion activa."""
    with get_db_connection(operation="integration.calidad5.schema_bootstrap") as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS asignaciones_one_active_per_lead_uq
                    ON tpi.asignaciones (id_lead)
                    WHERE estado_asignacion = 'activa'
                """)
        conn.commit()


def _actor(subject: str = "calidad5-actor-001") -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=subject,
        username=f"{subject}@example.com",
        display_name="Calidad5 Actor",
        role=cast(UserRole, "ceo"),
    )


def _make_asesor(cur: Any, nombre: str, rol: str = "asesor", estado: str = "activo") -> str:
    cur.execute(
        "INSERT INTO tpi.asesores (nombre, rol, estado_disponibilidad) "
        "VALUES (%s, %s, %s) RETURNING id_asesor",
        (nombre, rol, estado),
    )
    return str(cur.fetchone()["id_asesor"])


def _make_lead(cur: Any, rut: str, estado: str = "nuevo") -> tuple[str, str]:
    cur.execute(
        "INSERT INTO tpi.personas (rut, nombre_completo, email, telefono) "
        "VALUES (%s, %s, %s, %s) RETURNING id_persona",
        (rut, f"Lead {rut}", f"{rut}@example.com", "+56912345678"),
    )
    persona_id = str(cur.fetchone()["id_persona"])
    cur.execute(
        "INSERT INTO tpi.leads (id_persona, fecha_ingreso, estado_lead, origen_lead, fuente_actual) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id_lead",
        (persona_id, datetime.now(UTC), estado, "integration", "integration"),
    )
    return str(cur.fetchone()["id_lead"]), persona_id


def _new_lead(estado: str = "nuevo") -> tuple[str, str]:
    with get_db_connection(operation="integration.calidad5.seed_lead") as conn:
        with conn.cursor() as cur:
            lead_id, persona_id = _make_lead(cur, uuid4().hex[:11], estado=estado)
        conn.commit()
    return lead_id, persona_id


def _new_asesor(rol: str = "asesor", estado: str = "activo") -> str:
    with get_db_connection(operation="integration.calidad5.seed_asesor") as conn:
        with conn.cursor() as cur:
            asesor_id = _make_asesor(cur, f"Calidad5 {uuid4().hex[:6]}", rol=rol, estado=estado)
        conn.commit()
    return asesor_id


def _cleanup(lead_id: str | None, persona_id: str | None, asesor_ids: list[str]) -> None:
    with get_db_connection(operation="integration.calidad5.cleanup") as conn:
        with conn.cursor() as cur:
            if lead_id is not None:
                cur.execute("DELETE FROM tpi.auditoria WHERE id_lead = %s", (lead_id,))
                cur.execute("DELETE FROM tpi.asignaciones WHERE id_lead = %s", (lead_id,))
                cur.execute("DELETE FROM tpi.consentimientos WHERE id_lead = %s", (lead_id,))
                cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (lead_id,))
            if persona_id is not None:
                cur.execute("DELETE FROM tpi.personas WHERE id_persona = %s", (persona_id,))
            for asesor_id in asesor_ids:
                cur.execute("DELETE FROM tpi.asesores WHERE id_asesor = %s", (asesor_id,))
        conn.commit()


def _assignment_rows(lead_id: str) -> int:
    with get_db_connection(operation="integration.calidad5.read_assignments") as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS total FROM tpi.asignaciones WHERE id_lead = %s",
                (lead_id,),
            )
            return int(cur.fetchone()["total"])


def _audit_rows(lead_id: str) -> int:
    with get_db_connection(operation="integration.calidad5.read_audit") as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS total FROM tpi.auditoria "
                "WHERE id_lead = %s AND accion = 'asignacion_lead'",
                (lead_id,),
            )
            return int(cur.fetchone()["total"])


def _lead_state(lead_id: str) -> str:
    with get_db_connection(operation="integration.calidad5.read_lead") as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT estado_lead FROM tpi.leads WHERE id_lead = %s", (lead_id,))
            return str(cur.fetchone()["estado_lead"])


# --------------------------------------------------------------------------- #
# 1. Asignacion normal: actualiza el lead, inserta la asignacion y audita
# --------------------------------------------------------------------------- #


def test_assign_lead_normal_asigna_y_audita_en_la_misma_transaccion() -> None:
    lead_id, persona_id = _new_lead(estado="nuevo")
    asesor_id = _new_asesor(rol="asesor", estado="activo")
    try:
        assigned = SolicitudRepository.assign_lead(UUID(lead_id), UUID(asesor_id), actor=_actor())
        assert assigned is True
        assert _lead_state(lead_id) == "asignado"
        assert _assignment_rows(lead_id) == 1
        assert _audit_rows(lead_id) == 1
    finally:
        _cleanup(lead_id, persona_id, [asesor_id])


# --------------------------------------------------------------------------- #
# 2. Lead que ya tiene una asignacion activa
# --------------------------------------------------------------------------- #


def test_assign_lead_rechaza_segunda_asignacion_activa() -> None:
    lead_id, persona_id = _new_lead(estado="nuevo")
    asesor_a = _new_asesor(rol="asesor")
    asesor_b = _new_asesor(rol="asesor")
    try:
        assert (
            SolicitudRepository.assign_lead(UUID(lead_id), UUID(asesor_a), actor=_actor()) is True
        )

        with pytest.raises(LeadAssignmentConflictError):
            SolicitudRepository.assign_lead(UUID(lead_id), UUID(asesor_b), actor=_actor())

        assert _assignment_rows(lead_id) == 1
        assert _lead_state(lead_id) == "asignado"
    finally:
        _cleanup(lead_id, persona_id, [asesor_a, asesor_b])


# --------------------------------------------------------------------------- #
# 3. Asesor invalido: inexistente y con rol distinto de asesor
# --------------------------------------------------------------------------- #


def test_assign_lead_rechaza_asesor_inexistente() -> None:
    lead_id, persona_id = _new_lead(estado="nuevo")
    try:
        with pytest.raises(LeadAssignmentValidationError, match="no existe"):
            SolicitudRepository.assign_lead(UUID(lead_id), uuid4(), actor=_actor())
        assert _assignment_rows(lead_id) == 0
        assert _lead_state(lead_id) == "nuevo"
    finally:
        _cleanup(lead_id, persona_id, [])


def test_assign_lead_rechaza_asesor_que_no_es_asesor() -> None:
    lead_id, persona_id = _new_lead(estado="nuevo")
    socio = _new_asesor(rol="socio")
    try:
        with pytest.raises(LeadAssignmentValidationError, match="habilitado"):
            SolicitudRepository.assign_lead(UUID(lead_id), UUID(socio), actor=_actor())
        assert _assignment_rows(lead_id) == 0
        assert _lead_state(lead_id) == "nuevo"
    finally:
        _cleanup(lead_id, persona_id, [socio])


# --------------------------------------------------------------------------- #
# 4. Lead inexistente: retorna False sin escribir nada
# --------------------------------------------------------------------------- #


def test_assign_lead_lead_inexistente_retorna_false() -> None:
    asesor_id = _new_asesor(rol="asesor")
    try:
        result = SolicitudRepository.assign_lead(uuid4(), UUID(asesor_id), actor=_actor())
        assert result is False
    finally:
        _cleanup(None, None, [asesor_id])


# --------------------------------------------------------------------------- #
# 5. Dos solicitudes simultaneas por el mismo lead: una sola gana
# --------------------------------------------------------------------------- #


def test_assign_lead_concurrencia_una_sola_gana() -> None:
    lead_id, persona_id = _new_lead(estado="nuevo")
    asesor_a = _new_asesor(rol="asesor")
    asesor_b = _new_asesor(rol="asesor")
    barrier = Barrier(2)

    def _attempt(asesor_id: str) -> str:
        barrier.wait()
        try:
            return (
                "ok"
                if SolicitudRepository.assign_lead(UUID(lead_id), UUID(asesor_id), actor=_actor())
                else "not_found"
            )
        except LeadAssignmentConflictError:
            return "conflict"

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(_attempt, (asesor_a, asesor_b)))

        assert results.count("ok") == 1
        assert results.count("conflict") == 1
        assert _assignment_rows(lead_id) == 1
        assert _lead_state(lead_id) == "asignado"
    finally:
        _cleanup(lead_id, persona_id, [asesor_a, asesor_b])


# --------------------------------------------------------------------------- #
# 6. La auditoria se escribe en la misma transaccion: si falla, no queda asignacion
# --------------------------------------------------------------------------- #


def test_assign_lead_fallo_de_auditoria_retrocede_la_asignacion() -> None:
    lead_id, persona_id = _new_lead(estado="nuevo")
    asesor_id = _new_asesor(rol="asesor")
    try:
        with get_db_connection(operation="integration.calidad5.audit_failure_on") as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE FUNCTION _force_audit_failure_calidad5() RETURNS trigger AS $$
                    BEGIN
                        RAISE EXCEPTION 'forced audit failure calidad5';
                    END
                    $$ LANGUAGE plpgsql
                    """)
                cur.execute("""
                    CREATE TRIGGER _force_audit_failure_calidad5_trigger
                    BEFORE INSERT ON tpi.auditoria
                    FOR EACH ROW EXECUTE FUNCTION _force_audit_failure_calidad5()
                    """)
            conn.commit()

        with pytest.raises(DatabaseAppError):
            SolicitudRepository.assign_lead(UUID(lead_id), UUID(asesor_id), actor=_actor())

        # La transaccion retrocede completa: sin asignacion, sin cambio de estado,
        # sin auditoria.
        assert _assignment_rows(lead_id) == 0
        assert _lead_state(lead_id) == "nuevo"
        assert _audit_rows(lead_id) == 0
    finally:
        with get_db_connection(operation="integration.calidad5.audit_failure_off") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DROP TRIGGER IF EXISTS _force_audit_failure_calidad5_trigger "
                    "ON tpi.auditoria"
                )
                cur.execute("DROP FUNCTION IF EXISTS _force_audit_failure_calidad5()")
            conn.commit()
        _cleanup(lead_id, persona_id, [asesor_id])
