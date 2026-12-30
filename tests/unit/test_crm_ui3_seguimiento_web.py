"""Pruebas web del Seguimiento con estudios guardados (CRM-UI-3-SEGUIMIENTO-Y-CACHE, AC-1..AC-3).

El detalle del lead integra los estudios guardados en la línea de tiempo «Seguimiento y
Notas Internas» usando la misma lectura (``EstudioPensionService.listar_por_lead``) que la
tarjeta «Estudios de pensión»; nunca lee ``tpi.auditoria``. Solo quien ya ve la tarjeta ve
las entradas y un fallo de lectura deja la tarjeta con su aviso y el resto del Seguimiento
intacto.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.database.errors import DatabaseAppError
from app.models.crm_states import CRM_STATE_CONTRACT
from app.services.agenda_service import AgendaService
from app.services.solicitud_service import SolicitudService
from app.web.main import create_web_app

LEAD = UUID("11111111-1111-1111-1111-111111111111")
ESTUDIO = UUID("22222222-2222-2222-2222-222222222222")
RUNNER = UUID("dddddddd-dddd-dddd-dddd-dddddddddddd")


def _lead() -> dict[str, Any]:
    return {
        "id_lead": str(LEAD),
        "rut": "12.345.678-5",
        "nombre_completo": "Juan Perez",
        "email": "juan@example.com",
        "telefono": "+56 9 1234 5678",
        "fecha_nacimiento": None,
        "genero": None,
        "estado_civil": None,
        "afp": "Habitat",
        "saldo_afp": 1000000,
        "asesor_nombre": "Runner",
        "id_asesor": str(RUNNER),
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


class FakeEstudioService:
    def __init__(self, *, studies: list[dict[str, Any]] | None = None, fail: bool = False):
        self.studies = list(studies or [])
        self.fail = fail

    def listar_por_lead(self, id_lead):
        if self.fail:
            raise DatabaseAppError("no disponible", operation="estudio.list")
        return list(self.studies)


def _estudio(
    *,
    nombre_cliente: str = "Cliente Secreto",
    creado_por_nombre: str = "Socio Demo",
    n_simulaciones: int = 3,
) -> dict[str, Any]:
    return {
        "id_estudio": str(ESTUDIO),
        "updated_at": datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        "creado_por_subject": "subject-ceo",
        "creado_por_nombre": creado_por_nombre,
        "nombre_cliente": nombre_cliente,
        "n_simulaciones": n_simulaciones,
    }


class FakeSolicitudRepo:
    def get_active_advisor_by_id(self, id_asesor: UUID) -> dict[str, Any] | None:
        if id_asesor == RUNNER:
            return {"id_asesor": str(id_asesor), "rol": "asesor", "estado_disponibilidad": "activo"}
        return None

    def lead_active_assignment_belongs_to(self, id_lead: UUID, id_asesor: UUID) -> bool:
        return True

    def lead_active_cita_responsable(self, id_lead: UUID, id_asesor: UUID) -> bool:
        return False


class FakeAgendaRepo:
    def get_responsables(self) -> list[dict[str, Any]]:
        return []

    def get_responsable_by_id(self, id_asesor: UUID) -> dict[str, Any] | None:
        return None

    def get_cita_by_id(self, id_cita: UUID) -> dict[str, Any] | None:
        return None

    def get_cita_for_lead(self, id_lead: UUID) -> dict[str, Any] | None:
        return None

    def list_citas(self, *args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        return []

    def lead_active_assignment_owner(self, id_lead: UUID) -> UUID | None:
        return None

    def get_lead_agenda_events(self, id_lead: UUID) -> list[dict[str, Any]]:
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
    role: str,
    *,
    estudio_service: FakeEstudioService | None = None,
    lead: dict[str, Any] | None = None,
) -> tuple[TestClient, FakeEstudioService]:
    estudio_service = estudio_service or FakeEstudioService()
    solicitudes = SolicitudService(repository=cast(Any, FakeSolicitudRepo()))
    app = create_web_app()
    app.state.web_service = FakeWebService(lead)
    app.state.estudio_pension_service = estudio_service
    app.state.agenda_service = AgendaService(
        repository=cast(Any, FakeAgendaRepo()), solicitudes=solicitudes
    )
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
    return client, estudio_service


# --- AC-1: el estudio aparece en el Seguimiento con autor, conteo y «Abrir» ----------


def test_detail_renders_study_in_timeline_with_author_count_and_link() -> None:
    client, _ = _client("executive", estudio_service=FakeEstudioService(studies=[_estudio()]))

    body = client.get(f"/leads/{LEAD}").text

    assert "Estudio de pensión guardado · 3 simulaciones" in body
    assert 'class="timeline-study-link"' in body
    assert f"/leads/{LEAD}/simulador?estudio={ESTUDIO}" in body
    # El autor sale de la misma lectura de estudios, no de tpi.auditoria.
    assert "Socio Demo" in body


def test_detail_renders_one_entry_per_saved_study() -> None:
    estudios = [
        _estudio(n_simulaciones=1),
        {**_estudio(n_simulaciones=2), "id_estudio": "33333333-3333-3333-3333-333333333333"},
    ]
    client, _ = _client("executive", estudio_service=FakeEstudioService(studies=estudios))

    body = client.get(f"/leads/{LEAD}").text

    assert body.count("Estudio de pensión guardado") == 2
    assert "1 simulación" in body
    assert "2 simulaciones" in body


# --- AC-2: sin datos del cliente y solo para quien ve la tarjeta ----------------------


def test_study_timeline_entry_does_not_leak_client_name() -> None:
    client, _ = _client(
        "executive",
        estudio_service=FakeEstudioService(studies=[_estudio(nombre_cliente="Cliente Secreto")]),
    )

    body = client.get(f"/leads/{LEAD}").text

    assert "Estudio de pensión guardado" in body
    assert "Cliente Secreto" not in body


def test_non_simulate_role_does_not_see_study_timeline_entries() -> None:
    client, _ = _client("tester", estudio_service=FakeEstudioService(studies=[_estudio()]))

    body = client.get(f"/leads/{LEAD}").text

    assert "Estudio de pensión guardado" not in body


# --- AC-3: un fallo de lectura deja la tarjeta con su aviso y el resto intacto --------


def test_study_read_failure_keeps_card_notice_and_rest_of_timeline() -> None:
    lead = _lead()
    lead["comentarios"] = "Solicitud original.\n\n[05/09/2026 10:00] Alvaro\nNota de seguimiento"
    client, _ = _client("executive", estudio_service=FakeEstudioService(fail=True), lead=lead)

    body = client.get(f"/leads/{LEAD}").text

    # La tarjeta conserva su aviso de error (AC-3).
    assert "No pudimos cargar los estudios guardados." in body
    # La línea de tiempo no muestra entradas de estudio.
    assert "Estudio de pensión guardado" not in body
    # El resto del Seguimiento (la nota humana) sigue intacto.
    assert "Nota de seguimiento" in body
    assert "Seguimiento y Notas Internas" in body
