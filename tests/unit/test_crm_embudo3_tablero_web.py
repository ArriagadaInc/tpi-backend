"""Pruebas web de la pantalla del embudo de 8 estados (CRM-EMBUDO-3-TABLERO).

Sostienen por contenido las reglas de pantalla que se pueden probar sin navegador:

- AC-2/AC-6: el menú «Mover a…» ofrece solo los destinos permitidos para el perfil,
  el estado de la tarjeta y su motivo; un lead perdido con «pidió no ser contactado»
  no se mueve y muestra el aviso.
- AC-4/AC-5: el tablero renderiza el diálogo del motivo de pérdida con los seis
  motivos y el botón de confirmar deshabilitado.
- AC-7: la ficha ofrece solo los destinos permitidos del lead, muestra motivo y
  detalle de un lead perdido y omite el formulario con «pidió no ser contactado».
- La ruta de movimiento devuelve los nuevos destinos para actualizar la tarjeta.

Los destinos salen de ``app.models.crm_transitions`` (unica fuente); los fixtures
usan datos ficticios, sin datos personales reales.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.models.crm_states import CRM_STATE_CONTRACT
from app.services.agenda_service import AgendaService
from app.services.solicitud_service import SolicitudService
from app.web.main import create_web_app

LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")
NO_RECONTACTAR = "pidió no ser contactado"


def _user(role: str) -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=f"subject-{role}",
        username=f"{role}@example.com",
        display_name=f"User {role}",
        role=cast(UserRole, role),
    )


class _AuthProvider:
    def __init__(self, role: str) -> None:
        self._role = role

    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        return AuthenticationResult(
            status="authenticated",
            user=_user(self._role),
        )


class _NoAgendaRepo:
    def get_lead_ids_with_agendada_cita(self, lead_ids: list[Any]) -> set[str]:
        return set()

    def get_cita_for_lead(self, lead_id: UUID) -> dict[str, Any] | None:
        return None

    def get_responsables(self) -> list[dict[str, Any]]:
        return []

    def get_lead_agenda_events(self, lead_id: UUID) -> list[dict[str, Any]]:
        return []

    def lead_active_assignment_owner(self, lead_id: UUID) -> UUID | None:
        return None


class _NoEstudios:
    def listar_por_lead(self, lead_id: Any) -> list[dict[str, Any]]:
        return []


def _board_card(estado: str, *, motivo: str | None = None) -> dict[str, Any]:
    return {
        "id_lead": str(LEAD_ID),
        "nombre_completo": "Juan Perez",
        "edad": 36,
        "afp": "Habitat",
        "saldo_afp": 1000000,
        "estado_lead": estado,
        "motivo_perdida": motivo,
        "fecha_ingreso_display": "01/09/2026",
        "dias_en_cartera": 12,
        "cartera_tone": "cartera-8-15",
    }


class _FakeBoardService:
    """Tablero con una única tarjeta en una columna; el resto de columnas vacías."""

    def __init__(self, card: dict[str, Any]) -> None:
        self.card = card

    def get_crm_tablero(self, **kwargs: Any) -> dict[str, Any]:
        columns = []
        for estado in CRM_STATE_CONTRACT:
            columns.append(
                {
                    "estado": estado,
                    "label": estado,
                    "total": 1 if estado == self.card["estado_lead"] else 0,
                    "cards": [dict(self.card)] if estado == self.card["estado_lead"] else [],
                    "has_more": False,
                    "inactive": False,
                }
            )
        return {"columns": columns}

    def get_crm_estado_lead_options_for_update(self, actor=None) -> list[str]:
        return [estado for estado in CRM_STATE_CONTRACT if estado != "asignado"]

    def can_view_full_pii(self, user: AuthenticatedUser) -> bool:
        return user.role in ("ceo", "cto")


def _board_client(service: _FakeBoardService, role: str = "ceo") -> TestClient:
    app = create_web_app()
    app.state.web_service = service
    app.state.auth_provider = _AuthProvider(role)
    app.state.agenda_service = AgendaService(repository=cast(Any, _NoAgendaRepo()))
    app.state.estudio_pension_service = _NoEstudios()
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


# ---------------------------------------------------------------------------
# AC-2/AC-6: menú por perfil, estado y motivo
# ---------------------------------------------------------------------------


def test_tablero_runner_solo_ofrece_sus_destinos() -> None:
    client = _board_client(_FakeBoardService(_board_card("asignado")), role="advisor")
    body = client.get("/leads/tablero").text

    assert 'data-move-to="en_seguimiento"' in body
    assert 'data-move-to="reunion_agendada"' in body
    assert 'data-move-to="perdido"' in body
    assert 'data-move-to="reunion_realizada"' not in body
    assert 'data-move-to="cerrado"' not in body
    assert 'data-move-to="nuevo"' not in body


def test_tablero_coordinador_desde_en_tramite_solo_cerrado_y_perdido() -> None:
    client = _board_client(_FakeBoardService(_board_card("en_tramite")), role="coordinator")
    body = client.get("/leads/tablero").text

    assert 'data-move-to="cerrado"' in body
    assert 'data-move-to="perdido"' in body
    assert 'data-move-to="en_seguimiento"' not in body


def test_tablero_runner_lead_cerrado_no_tiene_menu_ni_draggable() -> None:
    client = _board_client(_FakeBoardService(_board_card("cerrado")), role="advisor")
    body = client.get("/leads/tablero").text

    assert "Mover a…" not in body
    assert 'draggable="true"' not in body


def test_tablero_perdido_no_contactar_muestra_motivo_y_no_se_mueve() -> None:
    card = _board_card("perdido", motivo=NO_RECONTACTAR)
    client = _board_client(_FakeBoardService(card), role="ceo")
    body = client.get("/leads/tablero").text

    assert NO_RECONTACTAR in body
    assert "No se vuelve a abrir" in body
    assert "Mover a…" not in body
    assert 'draggable="true"' not in body


def test_tablero_perdido_reabre_solo_a_en_seguimiento() -> None:
    card = _board_card("perdido", motivo="otro")
    client = _board_client(_FakeBoardService(card), role="ceo")
    body = client.get("/leads/tablero").text

    assert 'data-move-to="en_seguimiento"' in body
    assert 'data-move-to="cerrado"' not in body
    assert 'data-move-to="perdido"' not in body


# ---------------------------------------------------------------------------
# AC-4/AC-5: diálogo del motivo de pérdida
# ---------------------------------------------------------------------------


def test_tablero_renderiza_dialogo_de_perdida_con_seis_motivos() -> None:
    client = _board_client(_FakeBoardService(_board_card("en_seguimiento")), role="ceo")
    body = client.get("/leads/tablero").text

    assert 'id="perdida-dialog"' in body
    assert 'name="motivo_perdida"' in body
    assert 'id="perdida-confirm" disabled' in body
    for motivo in (
        "no le interesa",
        "no contestó en 14 días",
        "datos erróneos",
        "se arrepintió en el trámite",
        NO_RECONTACTAR,
        "otro",
    ):
        assert f'value="{motivo}"' in body


# ---------------------------------------------------------------------------
# AC-7: ficha por lead, motivo y detalle, sin JavaScript
# ---------------------------------------------------------------------------


class _DetailRepo:
    def __init__(self, lead: dict[str, Any]) -> None:
        self.lead = lead

    def get_solicitud_by_id(self, id_lead: UUID) -> dict[str, Any] | None:
        if str(id_lead) == str(self.lead["id_lead"]):
            return dict(self.lead)
        return None

    def get_asesores_disponibles_para_asignacion(self) -> list[dict[str, Any]]:
        return []

    def get_lead_assignment_events(self, id_lead: UUID) -> list[dict[str, Any]]:
        return []

    def get_lead_state_change_events(self, id_lead: UUID) -> list[dict[str, Any]]:
        return []

    def get_lead_simulation_events(self, id_lead: UUID) -> list[dict[str, Any]]:
        return []

    def update_lead_status(
        self,
        id_lead: UUID,
        estado_lead: str,
        *,
        actor: AuthenticatedUser,
        advisor_scope: UUID | None = None,
        motivo_perdida: str | None = None,
        detalle_perdida: str | None = None,
        expected_state: str | None = None,
    ) -> bool:
        if str(id_lead) != str(self.lead["id_lead"]):
            return False
        self.lead["estado_lead"] = estado_lead
        if estado_lead == "perdido":
            self.lead["motivo_perdida"] = motivo_perdida
            self.lead["detalle_perdida"] = detalle_perdida
        else:
            self.lead["motivo_perdida"] = None
            self.lead["detalle_perdida"] = None
        return True


def _lead_detail(
    estado: str, *, motivo: str | None = None, detalle: str | None = None
) -> dict[str, Any]:
    return {
        "id_lead": str(LEAD_ID),
        "nombre_completo": "Juan Perez",
        "rut": "12.345.678-5",
        "email": "juan@example.com",
        "telefono": "+56 9 1234 5678",
        "estado_lead": estado,
        "motivo_perdida": motivo,
        "detalle_perdida": detalle,
        "created_at": datetime(2026, 8, 21, 9, 45),
        "afp": "Habitat",
        "saldo_afp": 1000000,
        "comentarios": "Solicitud original.",
        "fecha_nacimiento": None,
        "genero": None,
        "estado_civil": None,
        "asesor_nombre": None,
    }


def _detail_client(lead: dict[str, Any], role: str = "ceo") -> TestClient:
    service = SolicitudService(repository=cast(Any, _DetailRepo(lead)))
    app = create_web_app()
    app.state.web_service = service
    app.state.auth_provider = _AuthProvider(role)
    app.state.agenda_service = AgendaService(repository=cast(Any, _NoAgendaRepo()))
    app.state.estudio_pension_service = _NoEstudios()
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


def test_ficha_ofrece_solo_los_destinos_del_lead() -> None:
    client = _detail_client(_lead_detail("en_tramite"), role="ceo")
    body = client.get(f"/leads/{LEAD_ID}").text

    assert '<option value="cerrado">' in body
    assert '<option value="perdido">' in body
    assert '<option value="asignado">' not in body
    assert '<option value="en_tramite">' not in body
    # Perdido es un destino posible: la ficha pide el motivo sin JavaScript.
    assert 'name="motivo_perdida"' in body
    # El motivo y el detalle se agrupan para la mejora progresiva (AC-3).
    assert "data-state-perdida-fields" in body
    assert 'id="detalle_perdida"' in body
    # La opción por defecto es un placeholder sin valor (el estado actual), no un
    # destino real: guardar sin elegir no mueve el lead (R1).
    assert 'value="" selected' in body
    assert "Estado actual: En trámite" in body


def test_ficha_perdido_muestra_motivo_y_detalle() -> None:
    lead = _lead_detail("perdido", motivo="otro", detalle="Prefiere una segunda opinión.")
    client = _detail_client(lead, role="ceo")
    body = client.get(f"/leads/{LEAD_ID}").text

    assert "Motivo de pérdida" in body
    assert "otro" in body
    assert "Prefiere una segunda opinión." in body
    # Un lead perdido solo se reabre a en_seguimiento.
    assert 'value="en_seguimiento"' in body
    assert 'value="cerrado"' not in body


def test_ficha_perdido_no_contactar_no_tiene_formulario() -> None:
    lead = _lead_detail("perdido", motivo=NO_RECONTACTAR)
    client = _detail_client(lead, role="ceo")
    body = client.get(f"/leads/{LEAD_ID}").text

    assert "No se vuelve a abrir" in body
    assert "Guardar estado" not in body
    assert 'name="estado_lead"' not in body


# ---------------------------------------------------------------------------
# La ruta de movimiento devuelve los nuevos destinos para actualizar la tarjeta
# ---------------------------------------------------------------------------


def test_move_route_returns_new_move_targets() -> None:
    repo = _DetailRepo(_lead_detail("en_seguimiento"))
    service = SolicitudService(repository=cast(Any, repo))
    app = create_web_app()
    app.state.web_service = service
    app.state.auth_provider = _AuthProvider("ceo")
    app.state.agenda_service = AgendaService(repository=cast(Any, _NoAgendaRepo()))
    app.state.estudio_pension_service = _NoEstudios()
    app.state.settings = Settings(
        APP_ENV="local",
        AUTH_ENABLED=True,
        AUTH_MODE="simple-dev",
        AUTH_USERS_JSON='{"users":[]}',
        WEB_MASK_PII=True,
    )
    client = TestClient(app)
    client.post("/login", data={"username": "ceo.local", "password": "x"}, follow_redirects=False)

    detail = client.get(f"/leads/{LEAD_ID}")
    match = re.search(r'name="csrf_token" value="([^"]+)"', detail.text)
    assert match is not None

    response = client.post(
        f"/leads/tablero/{LEAD_ID}/mover",
        data={"csrf_token": match.group(1), "estado_lead": "en_tramite"},
        follow_redirects=False,
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert payload["estado_lead"] == "en_tramite"
    # Desde «en_tramite» el socio puede fijar todo salvo asignado, nuevo y el actual.
    assert payload["move_targets"] == [
        "en_seguimiento",
        "reunion_agendada",
        "reunion_realizada",
        "cerrado",
        "perdido",
    ]
