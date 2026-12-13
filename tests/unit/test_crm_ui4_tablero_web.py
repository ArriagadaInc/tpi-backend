"""Web route tests for the read-only Kanban board (CRM-UI-4-TABLERO-LECTURA)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, cast
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.services.agenda_service import AgendaService
from app.web.main import create_web_app

CRM_TZ = ZoneInfo("America/Santiago")


class _NoAgendaRepo:
    """Agenda repository fake sin reuniones vigentes (el tablero no depende de la DB)."""

    def get_lead_ids_with_agendada_cita(self, lead_ids: list[Any]) -> set[str]:
        return set()


def _card(nombre: str = "Juan Perez") -> dict[str, Any]:
    return {
        "id_lead": "11111111-1111-1111-1111-111111111111",
        "nombre_completo": nombre,
        "edad": 36,
        "afp": "Habitat",
        "saldo_afp": 1000000,
        "estado_lead": "nuevo",
        "fecha_ingreso": datetime(2026, 12, 1, 10, 0, tzinfo=CRM_TZ),
        "fecha_ingreso_display": "01/12/2026",
        "dias_en_cartera": 11,
        "antiguedad_bucket": "8-15",
        "cartera_tone": "cartera-8-15",
    }


def _column(
    estado: str,
    label: str,
    *,
    total: int = 0,
    cards: list[dict[str, Any]] | None = None,
    inactive: bool = False,
    has_more: bool = False,
) -> dict[str, Any]:
    return {
        "estado": estado,
        "label": label,
        "total": total,
        "cards": cards or [],
        "has_more": has_more,
        "inactive": inactive,
    }


class _FakeBoardService:
    def __init__(self, columns: list[dict[str, Any]] | None = None) -> None:
        self.columns = columns or []
        self.column_cards: dict[str, list[dict[str, Any]]] = {}
        self.tablero_kwargs: dict[str, Any] = {}
        self.columna_calls: list[tuple[str, int]] = []
        self.columna_kwargs: dict[str, Any] = {}

    def get_crm_tablero(self, **kwargs: Any) -> dict[str, Any]:
        self.tablero_kwargs = kwargs
        return {"columns": self.columns}

    def get_crm_tablero_columna(self, estado: str, **kwargs: Any) -> dict[str, Any]:
        offset = int(kwargs.get("offset", 0))
        self.columna_calls.append((estado, offset))
        self.columna_kwargs = kwargs
        cards = self.column_cards.get(estado, [])
        return {
            "estado": estado,
            "cards": cards,
            "has_more": False,
            "next_offset": offset + len(cards),
        }

    # Minimal list methods used by /leads so the toggle button can be asserted.
    def get_crm_bandeja(self, **kwargs: Any) -> dict[str, Any]:
        return {"solicitudes": [], "total": 0, "page": 1, "page_size": 10, "total_pages": 0}

    def get_catalogo_afp(self) -> list[dict[str, Any]]:
        return []

    def get_crm_estado_lead_options(self) -> list[str]:
        return ["nuevo", "cerrado"]

    def get_crm_estado_lead_options_for_update(self, actor=None) -> list[str]:
        return ["nuevo", "cerrado"]

    def can_view_full_pii(self, user: AuthenticatedUser) -> bool:
        return user.role in ("ceo", "cto")


class _AuthProvider:
    def __init__(self, role: str) -> None:
        self._role = role

    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        return AuthenticationResult(
            status="authenticated",
            user=AuthenticatedUser(
                subject=f"subject-{self._role}",
                username=username,
                display_name=f"User {self._role}",
                role=cast(UserRole, self._role),
            ),
        )


def _client(service: _FakeBoardService, role: str = "ceo") -> TestClient:
    app = create_web_app()
    app.state.web_service = service
    app.state.auth_provider = _AuthProvider(role)
    app.state.agenda_service = AgendaService(repository=cast(Any, _NoAgendaRepo()))
    app.state.settings = Settings(
        APP_ENV="local",
        AUTH_ENABLED=True,
        AUTH_MODE="simple-dev",
        AUTH_USERS_JSON='{"users":[]}',
        WEB_MASK_PII=True,
    )
    client = TestClient(app)
    response = client.post(
        "/login",
        data={"username": f"{role}.local", "password": "x"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    return client


def test_leads_page_renders_board_toggle_button() -> None:
    client = _client(_FakeBoardService())
    body = client.get("/leads").text
    assert "data-board-toggle" in body
    assert 'aria-label="Cambiar entre lista y tablero de leads"' in body
    assert 'id="tablero-fragment"' in body


def test_leads_tablero_renders_columns_and_collapses_inactive() -> None:
    columns = [
        _column("nuevo", "Nuevo", total=2, cards=[_card()], has_more=True),
        _column("perdido", "Perdido", total=0, inactive=True),
    ]
    client = _client(_FakeBoardService(columns))
    body = client.get("/leads/tablero").text

    assert "Nuevo" in body
    assert "board-col-collapsed" in body
    assert "Sin leads" in body
    assert (
        'hx-get="/leads/tablero/columna?sort_by=created_at&amp;sort_direction=desc&amp;estado=nuevo&amp;offset=1"'
        in body
    )
    # The card renders the accessible days text and the date.
    assert "11 días en la cartera" in body
    assert "01/12/2026" in body


def test_leads_tablero_requires_login() -> None:
    app = create_web_app()
    app.state.web_service = _FakeBoardService()
    client = TestClient(app)
    response = client.get("/leads/tablero", follow_redirects=False)
    assert response.status_code == 307


def test_leads_tablero_columna_renders_cards_and_more_button() -> None:
    service = _FakeBoardService()
    service.column_cards["nuevo"] = [_card(), _card("Maria Lopez")]
    client = _client(service)

    body = client.get("/leads/tablero/columna?estado=nuevo&offset=20").text
    assert "Juan Perez" in body
    assert "Maria Lopez" in body


def test_leads_tablero_columna_rejects_invalid_estado() -> None:
    client = _client(_FakeBoardService())
    response = client.get("/leads/tablero/columna?estado=no_existe&offset=0")
    assert response.status_code == 400


def test_leads_tablero_passes_filters_to_service() -> None:
    service = _FakeBoardService()
    client = _client(service)
    client.get("/leads/tablero?search=alvaro&estado_lead=nuevo&sin_asignar=1")
    kwargs = service.tablero_kwargs
    assert kwargs["search"] == "alvaro"
    assert kwargs["estado_lead"] == "nuevo"
    assert kwargs["sin_asignar"] is True


def test_leads_tablero_columna_passes_filters_to_service() -> None:
    service = _FakeBoardService()
    client = _client(service)
    client.get(
        "/leads/tablero/columna?estado=nuevo&offset=20&search=alvaro&sort_by=nombre_completo"
    )
    assert service.columna_kwargs["search"] == "alvaro"
    assert service.columna_kwargs["sort_by"] == "nombre_completo"
    assert service.columna_kwargs["offset"] == 20
    assert service.columna_calls == [("nuevo", 20)]
