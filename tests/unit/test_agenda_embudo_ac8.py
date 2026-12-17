"""AC-8: un lead en ``en_tramite`` conserva ``en_tramite`` a través de la agenda."""

from __future__ import annotations

from datetime import datetime
from typing import Any, cast
from unittest.mock import patch
from uuid import UUID

from app.auth.models import AuthenticatedUser, UserRole
from app.models.agenda import CITA_ESTADO_AGENDADA
from app.repositories.agenda_repository import AgendaRepository

LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")
CITA_ID = UUID("22222222-2222-2222-2222-222222222222")
RESPONSABLE_ID = UUID("33333333-3333-3333-3333-333333333333")


def _actor() -> AuthenticatedUser:
    return AuthenticatedUser(
        subject="subject-coordinator",
        username="coordinator@example.com",
        display_name="Coordinador",
        role=cast(UserRole, "coordinator"),
    )


def test_lead_en_tramite_conserva_en_tramite_en_cualquier_operacion() -> None:
    for default_target in ("reunion_agendada", "reunion_realizada", "en_seguimiento"):
        assert (
            AgendaRepository._lead_estado_tras_agenda("en_tramite", default_target) == "en_tramite"
        )


def test_otros_estados_conservan_el_comportamiento_actual() -> None:
    assert (
        AgendaRepository._lead_estado_tras_agenda("asignado", "reunion_agendada")
        == "reunion_agendada"
    )
    assert (
        AgendaRepository._lead_estado_tras_agenda("en_seguimiento", "reunion_agendada")
        == "reunion_agendada"
    )
    assert (
        AgendaRepository._lead_estado_tras_agenda("reunion_agendada", "reunion_realizada")
        == "reunion_realizada"
    )
    assert (
        AgendaRepository._lead_estado_tras_agenda("reunion_agendada", "en_seguimiento")
        == "en_seguimiento"
    )


class _AgendaCursor:
    """Cursor falso para ``create_cita``: lock de lead, insert de cita y su auditoría."""

    def __init__(self, *, lead_state: str) -> None:
        self._lead_state = lead_state
        self.calls: list[tuple[str, Any]] = []
        self.rowcount = 0

    def execute(self, sql: str, params: Any = None) -> None:
        self.calls.append((sql, params))
        self.rowcount = 1

    def fetchone(self) -> dict[str, Any] | None:
        sql = " ".join(self.calls[-1][0].split()) if self.calls else ""
        if "FROM tpi.leads" in sql:
            return {"estado_lead": self._lead_state, "id_persona": "persona-1"}
        if "RETURNING id_cita" in sql:
            return {"id_cita": str(CITA_ID)}
        return None

    def __enter__(self) -> _AgendaCursor:
        return self

    def __exit__(self, *exc: Any) -> None:
        return None


class _AgendaConn:
    def __init__(self, cur: _AgendaCursor) -> None:
        self._cur = cur
        self.committed = False
        self.rolled_back = False

    def cursor(self) -> _AgendaCursor:
        return self._cur

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        self.rolled_back = True

    def __enter__(self) -> _AgendaConn:
        return self

    def __exit__(self, *exc: Any) -> None:
        return None


def _db(cur: _AgendaCursor) -> _AgendaConn:
    return _AgendaConn(cur)


def test_create_cita_en_tramite_conserva_en_tramite_en_el_repositorio() -> None:
    """AC-8: agendar un lead en_tramite llama al cambio de estado con ``en_tramite``.

    Si se quita la llamada a ``_lead_estado_tras_agenda`` en ``create_cita`` y se
    fija ``reunion_agendada`` directamente, esta prueba falla.
    """
    cur = _AgendaCursor(lead_state="en_tramite")
    repo = AgendaRepository()
    with (
        patch(
            "app.repositories.agenda_repository.get_db_connection",
            side_effect=lambda operation=None: _db(cur),
        ),
        patch(
            "app.repositories.agenda_repository.SolicitudRepository._update_lead_status_tx",
            return_value=(True, "en_tramite"),
        ) as tx,
    ):
        repo.create_cita(
            lead_id=LEAD_ID,
            responsable_id=RESPONSABLE_ID,
            inicio=datetime(2026, 12, 20, 10, 0),
            fin=datetime(2026, 12, 20, 10, 30),
            modalidad="Presencial",
            link=None,
            nota=None,
            actor=_actor(),
        )

    tx.assert_called_once()
    assert tx.call_args.args[2] == "en_tramite"
    # La cita sí se registra como agendada aunque el lead no cambie de estado.
    insert_cita = next(
        (params for sql, params in cur.calls if "INSERT INTO tpi.citas" in sql), None
    )
    assert insert_cita is not None
    assert insert_cita[7] == CITA_ESTADO_AGENDADA
