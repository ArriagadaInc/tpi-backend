"""Pruebas web de los ajustes del tablero (CRM-UI-4-AJUSTES, AC-2).

El alternador Lista/Tablero debe aparecer solo en la bandeja ``/leads``. La ficha del lead
y su estudio de pensión comparten ``active_nav == 'leads'`` para marcar el menú, pero no
deben mostrar el botón. Estas pruebas sostienen por contenido que el botón está ausente en
esas dos vistas y que la opción «Leads» del menú sigue marcada (``aria-current="page"``).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.models.crm_states import CRM_STATE_CONTRACT
from app.web.main import create_web_app

LEAD = UUID("11111111-1111-1111-1111-111111111111")


def _lead() -> dict[str, Any]:
    return {
        "id_lead": str(LEAD),
        "rut": "12.345.678-5",
        "nombre_completo": "Juan Perez",
        "email": "juan@example.com",
        "telefono": "+56 9 1234 5678",
        "fecha_nacimiento": None,
        "genero": "Masculino",
        "estado_civil": None,
        "afp": "Habitat",
        "saldo_afp": 1000000,
        "asesor_nombre": None,
        "id_asesor": None,
        "estado_lead": "en_seguimiento",
        "comentarios": "Solicitud original.",
        "created_at": datetime(2026, 8, 21, 9, 45, tzinfo=UTC),
    }


class FakeWebService:
    def __init__(self, lead: dict[str, Any] | None = None) -> None:
        self.lead = lead if lead is not None else _lead()

    def get_solicitud_detalle_masked(self, id_lead, *, user=None):
        return dict(self.lead)

    def get_crm_estado_lead_options_for_update(self, actor=None):
        return list(CRM_STATE_CONTRACT)

    def can_assign_lead(self, user):
        return False

    def can_view_full_pii(self, user):
        return getattr(user, "role", None) in ("ceo", "cto")

    def get_asesores_disponibles_para_asignacion(self):
        return []

    def get_lead_assignment_events(self, id_lead):
        return []

    def get_lead_state_change_events(self, id_lead):
        return []

    def get_lead_simulation_events(self, id_lead):
        return []

    def get_lead_agenda_events(self, id_lead):
        return []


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


def _client(role: str = "executive") -> TestClient:
    app = create_web_app()
    app.state.web_service = FakeWebService()
    app.state.auth_provider = _AuthProvider(role)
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


def test_ficha_del_lead_no_renderiza_alternador() -> None:
    client = _client()
    body = client.get(f"/leads/{LEAD}").text

    assert "data-board-toggle" not in body
    # El menú sigue marcando «Leads» (active_nav == 'leads' no cambia).
    assert '<a href="/leads" aria-current="page">Leads</a>' in body


def test_estudio_de_pension_del_lead_no_renderiza_alternador() -> None:
    client = _client()
    body = client.get(f"/leads/{LEAD}/simulador").text

    assert "data-board-toggle" not in body
    assert '<a href="/leads" aria-current="page">Leads</a>' in body
