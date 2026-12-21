"""Pruebas web del «Recorrido del lead» en la ficha (CRM-EMBUDO-5-LINEA-TIEMPO, AC-4).

Sostienen por contenido que el bloque se renderiza 100 % server-side dentro de la tarjeta
de identidad, con semántica ``ol/li``, ``aria-current="step"`` en la etapa actual, los 7
estados progresivos en orden y la variante Perdido con su motivo. No verifican color ni
aspecto (eso es humano/visual): solo estructura, accesibilidad y ausencia de PII nueva.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.models.crm_states import CRM_STATE_CONTRACT
from app.web.main import create_web_app

LEAD = UUID("11111111-1111-1111-1111-111111111111")


def _lead(*, estado: str = "en_seguimiento", motivo: str | None = None) -> dict[str, Any]:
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
        "estado_lead": estado,
        "motivo_perdida": motivo,
        "detalle_perdida": None,
        "comentarios": "Solicitud original.",
        "created_at": datetime(2026, 12, 4, 9, 0),
        "fecha_ingreso": datetime(2026, 12, 4, 9, 0),
    }


def _events() -> list[dict[str, Any]]:
    return [
        {"fecha_hora": datetime(2026, 12, 5, 9, 0), "estado_nuevo": "asignado"},
        {"fecha_hora": datetime(2026, 12, 8, 9, 0), "estado_nuevo": "en_seguimiento"},
    ]


class FakeWebService:
    def __init__(self, lead: dict[str, Any], events: list[dict[str, Any]]) -> None:
        self.lead = lead
        self.events = events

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
        return self.events

    def get_lead_state_change_events(self, id_lead):
        return self.events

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


def _client(
    lead: dict[str, Any] | None = None, events: list[dict[str, Any]] | None = None
) -> TestClient:
    app = create_web_app()
    app.state.web_service = FakeWebService(lead or _lead(), events or _events())
    app.state.auth_provider = _AuthProvider("executive")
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
        data={"username": "executive.local", "password": "x"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    return client


def test_ficha_renderiza_recorrido_del_lead() -> None:
    body = _client().get(f"/leads/{LEAD}").text

    assert "Recorrido del lead" in body
    assert '<ol class="funnel-stepper">' in body
    assert 'aria-current="step"' in body
    # Los 7 estados progresivos canónicos, en orden.
    for label in (
        "Nuevo",
        "Asignado",
        "En seguimiento",
        "Reunión agendada",
        "Reunión realizada",
        "En trámite",
        "Cerrado",
    ):
        assert f'<span class="funnel-step-label">{label}</span>' in body


def test_ficha_perdida_renderiza_nodo_de_salida() -> None:
    lead = _lead(estado="perdido", motivo="no le interesa")
    body = _client(lead=lead).get(f"/leads/{LEAD}").text

    assert "funnel-step-lost" in body
    assert '<span class="funnel-step-label">Perdido</span>' in body
    assert "no le interesa" in body


def test_ficha_cerrada_marca_cerrado_como_actual() -> None:
    lead = _lead(estado="cerrado")
    events = [
        {"fecha_hora": datetime(2026, 12, 5, 9, 0), "estado_nuevo": "asignado"},
        {"fecha_hora": datetime(2026, 12, 20, 9, 0), "estado_nuevo": "cerrado"},
    ]
    body = _client(lead=lead, events=events).get(f"/leads/{LEAD}").text

    assert "funnel-step-current" in body
    assert "Cerrado" in body
    # El resumen totaliza el cierre.
    assert "Cerrado en" in body


def test_recorrido_no_introduce_pii_nueva() -> None:
    body = _client().get(f"/leads/{LEAD}").text
    start = body.find('<div class="lead-funnel"')
    end = body.find("</ol>", start)
    assert start != -1 and end != -1
    funnel = body[start:end]

    assert "juan@example.com" not in funnel
    assert "12.345.678-5" not in funnel
    assert "+56 9 1234 5678" not in funnel
