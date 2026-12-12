"""Unit tests for the read-only Kanban board service (CRM-UI-4-TABLERO-LECTURA)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, cast
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from app.auth.models import AuthenticatedUser, UserRole
from app.models.crm_states import CRM_STATE_CONTRACT
from app.services.solicitud_service import (
    CRM_BOARD_INACTIVE_STATES,
    SolicitudService,
)

CRM_TZ = ZoneInfo("America/Santiago")

LEAD = "11111111-1111-1111-1111-111111111111"
ASESOR = UUID("22222222-2222-2222-2222-222222222222")


def _card(estado: str, nombre: str = "Juan Perez") -> dict[str, Any]:
    return {
        "id_lead": LEAD,
        "nombre_completo": nombre,
        "edad": 36,
        "afp": "Habitat",
        "saldo_afp": 1000000,
        "estado_lead": estado,
        "rut": "12.345.678-5",
        "email": "juan@example.com",
        "telefono": "+56 9 1234 5678",
        "fecha_ingreso": datetime(2026, 12, 1, 10, 0, tzinfo=CRM_TZ),
        "created_at": datetime(2026, 12, 1, 10, 0, tzinfo=CRM_TZ),
    }


class _BoardRepositoryStub:
    def __init__(
        self,
        counts: dict[str, int] | None = None,
        cards_by_state: dict[str, list[dict[str, Any]]] | None = None,
        *,
        advisor_active: bool = False,
    ) -> None:
        self.counts = counts or {}
        self.cards_by_state = cards_by_state or {}
        self.advisor_active = advisor_active
        self.card_calls: list[tuple[str, dict[str, Any]]] = []

    def get_crm_board_counts(self, **kwargs: Any) -> dict[str, int]:
        return dict(self.counts)

    def get_crm_board_cards(self, estado: str, **kwargs: Any) -> list[dict[str, Any]]:
        self.card_calls.append((estado, kwargs))
        cards = [dict(card) for card in self.cards_by_state.get(estado, [])]
        limit = int(kwargs.get("limit", 20))
        offset = int(kwargs.get("offset", 0))
        return cards[offset : offset + limit]

    def count_crm_solicitudes(self, **kwargs: Any) -> int:
        estado = kwargs.get("estado_lead")
        return len(self.cards_by_state.get(estado, []))

    def get_active_advisor_by_id(self, id_asesor: UUID) -> dict[str, Any] | None:
        if self.advisor_active:
            return {"id_asesor": str(id_asesor)}
        return None


def _user(role: str = "ceo", advisor_id: UUID | None = None) -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=f"subject-{role}",
        username=f"{role}.local",
        display_name=f"User {role}",
        role=cast(UserRole, role),
        advisor_id=advisor_id,
    )


def test_get_crm_tablero_returns_columns_in_contract_order_with_inactive_flag() -> None:
    service = SolicitudService(repository=cast(Any, _BoardRepositoryStub()))
    result = service.get_crm_tablero(user=_user("ceo"))

    columns = result["columns"]
    assert [column["estado"] for column in columns] == list(CRM_STATE_CONTRACT)
    assert [column["label"] for column in columns] == [
        "Nuevo",
        "Asignado",
        "Sin contacto",
        "En seguimiento",
        "Reunión agendada",
        "Reunión realizada",
        "Ficha generada",
        "Cerrado",
        "No interesado",
        "Datos erróneos",
        "No contactado",
        "Perdido",
    ]
    inactive = [column["estado"] for column in columns if column["inactive"]]
    assert inactive == list(CRM_STATE_CONTRACT[-5:])
    assert set(inactive) == set(CRM_BOARD_INACTIVE_STATES)


def test_get_crm_tablero_uses_counts_and_has_more() -> None:
    cards = [_card("nuevo") for _ in range(25)]
    repo = _BoardRepositoryStub(counts={"nuevo": 25}, cards_by_state={"nuevo": cards})
    service = SolicitudService(repository=cast(Any, repo))

    result = service.get_crm_tablero(user=_user("ceo"), per_column_limit=20)
    nuevo = next(column for column in result["columns"] if column["estado"] == "nuevo")
    assert nuevo["total"] == 25
    assert len(nuevo["cards"]) == 20
    assert nuevo["has_more"] is True
    # The other columns render with zero totals and no cards.
    for column in result["columns"]:
        if column["estado"] != "nuevo":
            assert column["total"] == 0
            assert column["cards"] == []
            assert column["has_more"] is False


def test_get_crm_tablero_masks_cards_for_non_superuser() -> None:
    cards = [_card("nuevo")]
    repo = _BoardRepositoryStub(counts={"nuevo": 1}, cards_by_state={"nuevo": cards})
    service = SolicitudService(repository=cast(Any, repo))

    result = service.get_crm_tablero(user=_user("executive"))
    nuevo = next(column for column in result["columns"] if column["estado"] == "nuevo")
    card = nuevo["cards"][0]
    assert card["rut"] != "12.345.678-5"
    assert card["email"] != "juan@example.com"
    assert card["telefono"] != "+56 9 1234 5678"


def test_get_crm_tablero_enriches_cards_with_days_and_tones() -> None:
    cards = [_card("nuevo")]
    repo = _BoardRepositoryStub(counts={"nuevo": 1}, cards_by_state={"nuevo": cards})
    service = SolicitudService(repository=cast(Any, repo))

    result = service.get_crm_tablero(user=_user("ceo"))
    nuevo = next(column for column in result["columns"] if column["estado"] == "nuevo")
    card = nuevo["cards"][0]
    assert card["fecha_ingreso_display"] == "01/12/2026"
    assert card["dias_en_cartera"] >= 0
    assert card["antiguedad_bucket"] in {"0-2", "3-7", "8-15", "16-30", "+30"}
    assert card["cartera_tone"] == "cartera-" + card["antiguedad_bucket"].replace("+", "plus")


def test_get_crm_tablero_inactive_column_uses_neutral_tone() -> None:
    cards = [_card("perdido")]
    repo = _BoardRepositoryStub(counts={"perdido": 1}, cards_by_state={"perdido": cards})
    service = SolicitudService(repository=cast(Any, repo))

    result = service.get_crm_tablero(user=_user("ceo"))
    perdido = next(column for column in result["columns"] if column["estado"] == "perdido")
    assert perdido["cards"][0]["cartera_tone"] == "cartera-neutral"


def test_get_crm_tablero_portfolio_role_without_scope_is_empty() -> None:
    repo = _BoardRepositoryStub(counts={"nuevo": 3}, cards_by_state={"nuevo": [_card("nuevo")]})
    service = SolicitudService(repository=cast(Any, repo))

    result = service.get_crm_tablero(user=_user("advisor", advisor_id=ASESOR))
    assert all(column["total"] == 0 for column in result["columns"])
    assert all(column["cards"] == [] for column in result["columns"])


def test_get_crm_tablero_estado_filter_narrows_to_one_column() -> None:
    cards = [_card("nuevo"), _card("cerrado")]
    repo = _BoardRepositoryStub(
        counts={"nuevo": 1, "cerrado": 1},
        cards_by_state={"nuevo": [cards[0]], "cerrado": [cards[1]]},
    )
    service = SolicitudService(repository=cast(Any, repo))

    result = service.get_crm_tablero(user=_user("ceo"), estado_lead="nuevo")
    nuevo = next(column for column in result["columns"] if column["estado"] == "nuevo")
    cerrado = next(column for column in result["columns"] if column["estado"] == "cerrado")
    assert len(nuevo["cards"]) == 1
    assert cerrado["cards"] == []
    # Only the filtered column is queried for cards.
    assert {estado for estado, _ in repo.card_calls} == {"nuevo"}


def test_get_crm_tablero_columna_paginates_and_reports_has_more() -> None:
    cards = [_card("nuevo") for _ in range(5)]
    repo = _BoardRepositoryStub(cards_by_state={"nuevo": cards})
    service = SolicitudService(repository=cast(Any, repo))

    first = service.get_crm_tablero_columna("nuevo", offset=0, limit=2, user=_user("ceo"))
    assert len(first["cards"]) == 2
    assert first["has_more"] is True
    assert first["next_offset"] == 2

    last = service.get_crm_tablero_columna("nuevo", offset=4, limit=2, user=_user("ceo"))
    assert len(last["cards"]) == 1
    assert last["has_more"] is False
    assert last["next_offset"] == 5


def test_dias_en_cartera_and_bucket() -> None:
    service = SolicitudService(repository=cast(Any, _BoardRepositoryStub()))
    hoy = datetime(2026, 12, 12, 9, 0, tzinfo=CRM_TZ)

    assert service._dias_en_cartera(datetime(2026, 12, 12, 0, 0, tzinfo=CRM_TZ), today=hoy) == 0
    assert service._dias_en_cartera(datetime(2026, 12, 10, 0, 0, tzinfo=CRM_TZ), today=hoy) == 2

    assert service._antiguedad_bucket(0) == "0-2"
    assert service._antiguedad_bucket(2) == "0-2"
    assert service._antiguedad_bucket(3) == "3-7"
    assert service._antiguedad_bucket(8) == "8-15"
    assert service._antiguedad_bucket(16) == "16-30"
    assert service._antiguedad_bucket(31) == "+30"
    assert service._antiguedad_bucket(None) is None


def test_get_crm_tablero_rejects_inverted_dates() -> None:
    service = SolicitudService(repository=cast(Any, _BoardRepositoryStub()))
    with pytest.raises(ValueError, match="date_from cannot be greater than date_to"):
        service.get_crm_tablero(
            user=_user("ceo"),
            date_from=datetime(2026, 8, 20, tzinfo=CRM_TZ),
            date_to=datetime(2026, 8, 19, tzinfo=CRM_TZ),
        )
