"""Pruebas unitarias de ``SolicitudRepository._update_lead_status_tx`` (CRM-EMBUDO-2).

Sostienen las reglas del embudo a nivel de transacción con un cursor falso que captura
los SQL reales:

- R1: al mover a un estado distinto de ``perdido``, ``motivo_perdida`` y
  ``detalle_perdida`` se fuerzan a NULL en el UPDATE sin importar lo que envíe el
  cliente (AC-6: al salir de perdido se borran; también al mover un lead no perdido
  con motivo en el formulario).
- R2/AC-7: el evento ``cambio_estado_lead`` hacia ``perdido`` lleva motivo y detalle en
  la fila de ``tpi.auditoria``; hacia otro estado no los lleva.
"""

from __future__ import annotations

import json
from typing import Any, cast
from uuid import UUID

from app.auth.models import AuthenticatedUser, UserRole
from app.repositories.solicitud_repository import SolicitudRepository

LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")
PERSONA_ID = "22222222-2222-2222-2222-222222222222"


def _actor(role: str) -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=f"subject-{role}",
        username=f"{role}@example.com",
        display_name=f"User {role}",
        role=cast(UserRole, role),
    )


class _StatusCursor:
    """Cursor falso que resuelve las consultas de ``_update_lead_status_tx``."""

    def __init__(
        self,
        *,
        estado_lead: str,
        motivo_perdida: str | None = None,
        id_persona: str | None = PERSONA_ID,
        owner_matches: bool = True,
    ) -> None:
        self._lock_row: dict[str, Any] = {
            "estado_lead": estado_lead,
            "motivo_perdida": motivo_perdida,
            "id_persona": id_persona,
        }
        self._owner_matches = owner_matches
        self.calls: list[tuple[str, Any]] = []
        self.rowcount = 0
        self._next_fetch: dict[str, Any] | None = None

    def execute(self, sql: str, params: Any = None) -> None:
        self.calls.append((sql, params))
        self.rowcount = 0
        normalized = " ".join(sql.split())
        if "FROM tpi.leads" in normalized and "FOR UPDATE" in normalized:
            self._next_fetch = self._lock_row
        elif "FROM tpi.asignaciones" in normalized:
            self._next_fetch = {"owner": 1} if self._owner_matches else None
        elif normalized.startswith("UPDATE ") or normalized.startswith("INSERT "):
            self.rowcount = 1
            self._next_fetch = None
        else:
            self._next_fetch = None

    def fetchone(self) -> dict[str, Any] | None:
        row = self._next_fetch
        self._next_fetch = None
        return row


def _call(calls: list[tuple[str, Any]], fragment: str) -> tuple[str, Any] | None:
    for sql, params in calls:
        if fragment in sql:
            return (sql, params)
    return None


def test_reabrir_perdido_limpia_motivo_y_detalle_del_cliente() -> None:
    """R1: al salir de perdido, el UPDATE fuerza motivo/detalle a NULL (AC-6)."""
    cur = _StatusCursor(estado_lead="perdido", motivo_perdida="otro")
    ok, prev = SolicitudRepository._update_lead_status_tx(
        cur,
        LEAD_ID,
        "en_seguimiento",
        actor=_actor("ceo"),
        motivo_perdida="pidió no ser contactado",
        detalle_perdida="x" * 500,
        enforce_transition_rules=True,
    )
    assert ok is True
    assert prev == "perdido"

    update = _call(cur.calls, "UPDATE tpi.leads")
    assert update is not None
    assert update[1] == ("en_seguimiento", None, None, str(LEAD_ID))


def test_mover_no_perdido_con_motivo_en_formulario_lo_descarta() -> None:
    """R1: cualquier destino distinto de perdido ignora el motivo del formulario."""
    cur = _StatusCursor(estado_lead="asignado")
    ok, prev = SolicitudRepository._update_lead_status_tx(
        cur,
        LEAD_ID,
        "en_seguimiento",
        actor=_actor("ceo"),
        motivo_perdida="otro",
        detalle_perdida="detalle que no corresponde",
        enforce_transition_rules=True,
    )
    assert ok is True
    assert prev == "asignado"

    update = _call(cur.calls, "UPDATE tpi.leads")
    assert update is not None
    assert update[1] == ("en_seguimiento", None, None, str(LEAD_ID))


def test_auditoria_hacia_perdido_incluye_motivo_y_detalle() -> None:
    """R2/AC-7: cambio_estado_lead hacia perdido lleva motivo y detalle en tpi.auditoria."""
    cur = _StatusCursor(estado_lead="en_seguimiento")
    ok, prev = SolicitudRepository._update_lead_status_tx(
        cur,
        LEAD_ID,
        "perdido",
        actor=_actor("ceo"),
        motivo_perdida="otro",
        detalle_perdida="detalle de pérdida",
        enforce_transition_rules=True,
    )
    assert ok is True
    assert prev == "en_seguimiento"

    trace = _call(cur.calls, "INSERT INTO tpi.auditoria")
    assert trace is not None
    # Params: (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
    assert trace[1][3] == "cambio_estado_lead"
    detail = json.loads(trace[1][5])
    assert detail["estado_anterior"] == "en_seguimiento"
    assert detail["estado_nuevo"] == "perdido"
    assert detail["motivo_perdida"] == "otro"
    assert detail["detalle_perdida"] == "detalle de pérdida"


def test_auditoria_fuera_de_perdido_no_lleva_motivo_ni_detalle() -> None:
    """R2/AC-7: hacia otro estado, el evento no incluye motivo ni detalle."""
    cur = _StatusCursor(estado_lead="en_seguimiento")
    ok, prev = SolicitudRepository._update_lead_status_tx(
        cur,
        LEAD_ID,
        "reunion_realizada",
        actor=_actor("ceo"),
        motivo_perdida="otro",
        detalle_perdida="ignorado",
        enforce_transition_rules=True,
    )
    assert ok is True
    assert prev == "en_seguimiento"

    trace = _call(cur.calls, "INSERT INTO tpi.auditoria")
    assert trace is not None
    detail = json.loads(trace[1][5])
    assert "motivo_perdida" not in detail
    assert "detalle_perdida" not in detail


def test_pasar_a_perdido_guarda_motivo_y_detalle_en_el_update() -> None:
    """AC-4: al pasar a perdido, el UPDATE persiste el motivo y el detalle válidos."""
    cur = _StatusCursor(estado_lead="en_seguimiento")
    ok, prev = SolicitudRepository._update_lead_status_tx(
        cur,
        LEAD_ID,
        "perdido",
        actor=_actor("ceo"),
        motivo_perdida="otro",
        detalle_perdida="  detalle  ",
        enforce_transition_rules=True,
    )
    assert ok is True
    assert prev == "en_seguimiento"

    update = _call(cur.calls, "UPDATE tpi.leads")
    assert update is not None
    assert update[1] == ("perdido", "otro", "detalle", str(LEAD_ID))
