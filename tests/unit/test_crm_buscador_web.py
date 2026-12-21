"""Pruebas web de la preservacion de ``sort_by=edad`` (CRM-LEADS-BUSCADOR-1, F-2).

Verifican, sin base de datos, que la clave de orden «Edad» sobrevive en los tres
flujos que comparten el filtro de la bandeja:

- el selector de ``/leads`` marca «Edad» como seleccionada y los enlaces de
  paginacion conservan ``sort_by=edad`` y ``sort_direction``;
- el ``hx-get`` de ``/leads/tablero/columna`` (boton «Ver mas» del tablero)
  conserva ``sort_by=edad``;
- la llamada a ``/leads/export.xlsx`` conserva ``sort_by=edad``.
"""

from __future__ import annotations

from typing import Any, cast

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.services.agenda_service import AgendaService
from app.web.main import create_web_app


class _NoAgendaRepo:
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
        "fecha_ingreso": None,
        "fecha_ingreso_display": "01/12/2026",
        "dias_en_cartera": 11,
        "antiguedad_bucket": "8-15",
        "cartera_tone": "cartera-8-15",
    }


def _column(
    estado: str,
    label: str,
    *,
    cards: list[dict[str, Any]] | None = None,
    has_more: bool = False,
) -> dict[str, Any]:
    return {
        "estado": estado,
        "label": label,
        "total": 0,
        "cards": cards or [],
        "has_more": has_more,
        "inactive": False,
    }


class _FakeCrmService:
    """Servicio espia que captura los kwargs de la bandeja, tablero y export."""

    def __init__(
        self,
        *,
        rows: list[dict[str, Any]] | None = None,
        total_pages: int = 1,
        columns: list[dict[str, Any]] | None = None,
    ) -> None:
        self._rows = rows or []
        self._total_pages = total_pages
        self._columns = columns or []
        self.bandeja_kwargs: dict[str, Any] = {}
        self.tablero_kwargs: dict[str, Any] = {}
        self.columna_kwargs: dict[str, Any] = {}
        self.export_kwargs: dict[str, Any] = {}

    def can_view_full_pii(self, user: AuthenticatedUser) -> bool:
        return user.role in ("ceo", "cto")

    def get_crm_bandeja(self, **kwargs: Any) -> dict[str, Any]:
        self.bandeja_kwargs = kwargs
        page = int(kwargs.get("page", 1))
        page_size = int(kwargs.get("page_size", 10))
        return {
            "solicitudes": self._rows,
            "total": len(self._rows),
            "page": page,
            "page_size": page_size,
            "total_pages": self._total_pages,
        }

    def get_catalogo_afp(self) -> list[dict[str, Any]]:
        return []

    def get_crm_estado_lead_options(self) -> list[str]:
        return ["nuevo", "cerrado"]

    def get_crm_estado_lead_options_for_update(self, actor=None) -> list[str]:
        return ["nuevo", "cerrado"]

    def get_crm_tablero(self, **kwargs: Any) -> dict[str, Any]:
        self.tablero_kwargs = kwargs
        return {"columns": self._columns}

    def get_crm_tablero_columna(self, estado: str, **kwargs: Any) -> dict[str, Any]:
        self.columna_kwargs = kwargs
        return {"estado": estado, "cards": [], "has_more": False, "next_offset": 0}

    def export_leads_xlsx(self, user: AuthenticatedUser, **kwargs: Any) -> bytes:
        self.export_kwargs = kwargs
        return b"PK\x03\x04"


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


def _client(service: _FakeCrmService, role: str = "ceo") -> TestClient:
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


def test_leads_page_marks_edad_selected_and_pagination_preserves_sort() -> None:
    service = _FakeCrmService(total_pages=2)
    client = _client(service)

    body = client.get(
        "/leads",
        params={"sort_by": "edad", "sort_direction": "asc", "page": "2"},
    ).text

    assert service.bandeja_kwargs["sort_by"] == "edad"
    assert service.bandeja_kwargs["sort_direction"] == "asc"

    # El selector marca «Edad» como seleccionada.
    assert 'value="edad" selected' in body
    # El enlace de paginacion (pagina anterior) conserva sort_by/sort_direction.
    assert "sort_by=edad&amp;sort_direction=asc&amp;page=1" in body


def test_leads_tablero_more_url_preserves_sort_by_edad() -> None:
    columns = [_column("nuevo", "Nuevo", cards=[_card()], has_more=True)]
    service = _FakeCrmService(columns=columns)
    client = _client(service)

    body = client.get("/leads/tablero", params={"sort_by": "edad", "sort_direction": "asc"}).text

    assert service.tablero_kwargs["sort_by"] == "edad"
    assert service.tablero_kwargs["sort_direction"] == "asc"
    assert (
        'hx-get="/leads/tablero/columna?sort_by=edad&amp;sort_direction=asc'
        '&amp;estado=nuevo&amp;offset=1"'
    ) in body


def test_leads_tablero_columna_passes_sort_by_edad_to_service() -> None:
    service = _FakeCrmService()
    client = _client(service)

    client.get("/leads/tablero/columna?estado=nuevo&offset=20&sort_by=edad&sort_direction=desc")

    assert service.columna_kwargs["sort_by"] == "edad"
    assert service.columna_kwargs["sort_direction"] == "desc"
    assert service.columna_kwargs["offset"] == 20


def test_export_xlsx_preserves_sort_by_edad() -> None:
    service = _FakeCrmService()
    client = _client(service)

    response = client.get(
        "/leads/export.xlsx", params={"sort_by": "edad", "sort_direction": "desc"}
    )

    assert response.status_code == 200
    assert response.content[:2] == b"PK"
    assert service.export_kwargs["sort_by"] == "edad"
    assert service.export_kwargs["sort_direction"] == "desc"
