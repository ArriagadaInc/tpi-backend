"""Pruebas web del movimiento de tarjetas del tablero (CRM-UI-5-TABLERO-MOVER).

AC-1: la ruta nueva ``POST /leads/tablero/{lead_id}/mover`` responde JSON y reutiliza
``SolicitudService.update_lead_status`` (mismos permisos, validaciones y auditoria que la
ficha); la ruta de la ficha no cambia.

AC-7: pruebas automaticas de la ruta por perfil (Runner, Coordinador, Socio, solo lectura):
permisos, rechazo de ``asignado`` y de estados invalidos, lead inexistente, alcance de
cartera y token CSRF invalido.

Sin datos personales reales: los fixtures usan datos ficticios.
"""

from __future__ import annotations

import re
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.models.crm_states import CRM_STATE_CONTRACT
from app.services.agenda_service import AgendaService
from app.services.solicitud_service import SolicitudService
from app.web.main import create_web_app

ADVISOR_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
COORDINATOR_ID = UUID("cccccccc-cccc-cccc-cccc-cccccccccccc")
LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")
FOREIGN_LEAD_ID = UUID("99999999-9999-9999-9999-999999999999")
MISSING_LEAD_ID = UUID("88888888-8888-8888-8888-888888888888")

RUNNER_FORBIDDEN_STATES = {"reunion_realizada", "ficha_generada", "cerrado"}


def _lead(lead_id: UUID = LEAD_ID) -> dict[str, Any]:
    return {
        "id_lead": str(lead_id),
        "rut": "12.345.678-5",
        "nombre_completo": "Juan Perez",
        "email": "juan@example.com",
        "telefono": "+56 9 1234 5678",
        "fecha_nacimiento": None,
        "genero": "Masculino",
        "estado_civil": None,
        "afp": "Habitat",
        "saldo_afp": 1000000,
        "estado_lead": "en_seguimiento",
        "comentarios": "Solicitud original.",
    }


def _user(role: str, advisor_id: UUID | None = None) -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=f"subject-{role}",
        username=f"{role}@example.com",
        display_name=f"User {role}",
        role=cast(UserRole, role),
        advisor_id=advisor_id,
    )


class _Repo:
    """Repositorio falso que ejercita el alcance de cartera del servicio real."""

    def __init__(self) -> None:
        self.leads: dict[str, dict[str, Any]] = {str(LEAD_ID): _lead()}
        self.ownership: dict[UUID, set[UUID]] = {
            ADVISOR_ID: {LEAD_ID},
            COORDINATOR_ID: {LEAD_ID},
        }
        self.status_calls: list[dict[str, Any]] = []

    def _owned(self, id_asesor: UUID) -> set[str]:
        return {str(x) for x in self.ownership.get(id_asesor, set())}

    def get_active_advisor_by_id(self, id_asesor: UUID) -> dict[str, Any] | None:
        if id_asesor in self.ownership:
            return {
                "id_asesor": str(id_asesor),
                "rol": "asesor",
                "estado_disponibilidad": "activo",
            }
        return None

    def lead_active_assignment_belongs_to(self, id_lead: UUID, id_asesor: UUID) -> bool:
        return str(id_lead) in self._owned(id_asesor)

    def lead_active_cita_responsable(self, id_lead: UUID, id_asesor: UUID) -> bool:
        return False

    def get_solicitud_by_id(self, id_lead: UUID) -> dict[str, Any] | None:
        return dict(self.leads[str(id_lead)]) if str(id_lead) in self.leads else None

    def get_crm_estado_lead_options(self) -> list[str]:
        return list(CRM_STATE_CONTRACT)

    def get_active_afp(self) -> list[dict[str, Any]]:
        return [{"id": "afp-1", "nombre": "Habitat"}]

    def get_catalogo_afp(self) -> list[dict[str, Any]]:
        return [{"id": "afp-1", "nombre": "Habitat"}]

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
        self.status_calls.append(
            {
                "id_lead": id_lead,
                "estado_lead": estado_lead,
                "advisor_scope": advisor_scope,
                "motivo_perdida": motivo_perdida,
                "detalle_perdida": detalle_perdida,
            }
        )
        if advisor_scope is not None and str(id_lead) not in self._owned(advisor_scope):
            return False
        lead = self.leads.get(str(id_lead))
        if lead is None:
            return False
        lead["estado_lead"] = estado_lead
        lead["motivo_perdida"] = motivo_perdida if estado_lead == "perdido" else None
        return True


def _service(repo: _Repo | None = None) -> tuple[SolicitudService, _Repo]:
    repository = repo or _Repo()
    return SolicitudService(repository=cast(Any, repository)), repository


class _AuthProvider:
    def __init__(self, role: str, advisor_id: UUID | None = None) -> None:
        self._role = role
        self._advisor_id = advisor_id

    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        return AuthenticationResult(
            status="authenticated",
            user=AuthenticatedUser(
                subject=f"subject-{self._role}",
                username=username,
                display_name=f"User {self._role}",
                role=cast(UserRole, self._role),
                advisor_id=self._advisor_id,
            ),
        )


class _NoAgendaRepo:
    """Agenda repository fake sin reuniones vigentes (el tablero no depende de la DB)."""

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


def _client(role: str, repo: _Repo, advisor_id: UUID | None = None) -> TestClient:
    service, _ = _service(repo)
    app = create_web_app()
    app.state.web_service = service
    app.state.auth_provider = _AuthProvider(role, advisor_id)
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


def _csrf_from_detail(client: TestClient, lead_id: UUID) -> str:
    body = client.get(f"/leads/{lead_id}").text
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    assert match is not None, "no se encontro el token csrf en la ficha"
    return match.group(1)


def _move(client: TestClient, lead_id: UUID, *, estado: str, csrf: str | None) -> Any:
    return client.post(
        f"/leads/tablero/{lead_id}/mover",
        data={"csrf_token": csrf or "", "estado_lead": estado},
        follow_redirects=False,
    )


# ---------------------------------------------------------------------------
# AC-7: ruta por perfil
# ---------------------------------------------------------------------------


def test_move_requires_login() -> None:
    app = create_web_app()
    app.state.web_service, _ = _service()
    client = TestClient(app)
    response = client.post(f"/leads/tablero/{LEAD_ID}/mover", data={})
    assert response.status_code == 401
    assert response.json()["ok"] is False


def test_move_readonly_is_403_and_does_not_call_service() -> None:
    repo = _Repo()
    client = _client("readonly", repo)
    # La ruta rechaza el rol antes de validar CSRF; no es necesario un token valido.
    response = _move(client, LEAD_ID, estado="en_seguimiento", csrf="cualquiera")
    assert response.status_code == 403
    assert response.json() == {
        "ok": False,
        "error": "Esta accion no esta disponible para este usuario.",
    }
    assert repo.status_calls == []


def test_move_invalid_csrf_is_403() -> None:
    repo = _Repo()
    client = _client("ceo", repo)
    response = _move(client, LEAD_ID, estado="en_seguimiento", csrf="token-invalido")
    assert response.status_code == 403
    assert "ok" in response.json() and response.json()["ok"] is False
    assert repo.status_calls == []


def test_move_missing_estado_is_400() -> None:
    repo = _Repo()
    client = _client("ceo", repo)
    csrf = _csrf_from_detail(client, LEAD_ID)
    response = _move(client, LEAD_ID, estado="", csrf=csrf)
    assert response.status_code == 400
    assert response.json() == {"ok": False, "error": "Debes seleccionar un estado valido."}
    assert repo.status_calls == []


def test_move_runner_allowed_state_is_200() -> None:
    repo = _Repo()
    client = _client("advisor", repo, advisor_id=ADVISOR_ID)
    csrf = _csrf_from_detail(client, LEAD_ID)
    response = _move(client, LEAD_ID, estado="en_seguimiento", csrf=csrf)
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert repo.status_calls[-1]["advisor_scope"] == ADVISOR_ID


def test_move_runner_forbidden_state_is_403() -> None:
    repo = _Repo()
    client = _client("advisor", repo, advisor_id=ADVISOR_ID)
    csrf = _csrf_from_detail(client, LEAD_ID)
    response = _move(client, LEAD_ID, estado="cerrado", csrf=csrf)
    assert response.status_code == 403
    assert response.json() == {
        "ok": False,
        "error": "Este perfil no puede fijar el estado seleccionado.",
    }


def test_move_asignado_is_400_for_every_role() -> None:
    for role, advisor_id in (
        ("advisor", ADVISOR_ID),
        ("coordinator", COORDINATOR_ID),
        ("ceo", None),
    ):
        repo = _Repo()
        client = _client(role, repo, advisor_id=advisor_id)
        csrf = _csrf_from_detail(client, LEAD_ID)
        response = _move(client, LEAD_ID, estado="asignado", csrf=csrf)
        assert response.status_code == 400, role
        assert response.json()["ok"] is False


def test_move_invalid_state_is_400() -> None:
    repo = _Repo()
    client = _client("ceo", repo)
    csrf = _csrf_from_detail(client, LEAD_ID)
    response = _move(client, LEAD_ID, estado="no_existe", csrf=csrf)
    assert response.status_code == 400
    assert response.json()["ok"] is False


def test_move_runner_foreign_lead_is_404() -> None:
    repo = _Repo()
    client = _client("advisor", repo, advisor_id=ADVISOR_ID)
    # El token CSRF sale de la ficha del lead propio; el movimiento es sobre un lead ajeno.
    csrf = _csrf_from_detail(client, LEAD_ID)
    response = _move(client, FOREIGN_LEAD_ID, estado="en_seguimiento", csrf=csrf)
    assert response.status_code == 404
    assert response.json() == {"ok": False, "error": "No encontramos el lead solicitado."}


def test_move_lead_not_found_is_404() -> None:
    repo = _Repo()
    client = _client("ceo", repo)
    csrf = _csrf_from_detail(client, LEAD_ID)
    response = _move(client, MISSING_LEAD_ID, estado="en_seguimiento", csrf=csrf)
    assert response.status_code == 404
    assert response.json() == {"ok": False, "error": "No encontramos el lead solicitado."}


def test_move_coordinator_targets_are_role_aware() -> None:
    repo = _Repo()
    client = _client("coordinator", repo, advisor_id=COORDINATOR_ID)
    csrf = _csrf_from_detail(client, LEAD_ID)

    # Destinos que el Coordinador nunca puede fijar.
    assert _move(client, LEAD_ID, estado="asignado", csrf=csrf).status_code == 400
    assert _move(client, LEAD_ID, estado="nuevo", csrf=csrf).status_code == 403

    # Pasar a perdido sin motivo da un error claro (400).
    sin_motivo = client.post(
        f"/leads/tablero/{LEAD_ID}/mover",
        data={"csrf_token": csrf, "estado_lead": "perdido"},
        follow_redirects=False,
    )
    assert sin_motivo.status_code == 400
    assert sin_motivo.json()["ok"] is False

    # Pasar a perdido con motivo sí funciona.
    con_motivo = client.post(
        f"/leads/tablero/{LEAD_ID}/mover",
        data={"csrf_token": csrf, "estado_lead": "perdido", "motivo_perdida": "otro"},
        follow_redirects=False,
    )
    assert con_motivo.status_code == 200
    assert con_motivo.json()["ok"] is True

    # El resto de destinos válidos del Coordinador responde 200.
    for state in (
        "en_seguimiento",
        "reunion_agendada",
        "reunion_realizada",
        "en_tramite",
        "cerrado",
    ):
        response = _move(client, LEAD_ID, estado=state, csrf=csrf)
        assert response.status_code == 200, state
        assert response.json()["ok"] is True


def test_move_socio_targets_are_role_aware() -> None:
    repo = _Repo()
    client = _client("ceo", repo)
    csrf = _csrf_from_detail(client, LEAD_ID)

    assert _move(client, LEAD_ID, estado="asignado", csrf=csrf).status_code == 400
    # «nuevo» no es destino para ningún perfil, tampoco para el Socio (AC-4).
    assert _move(client, LEAD_ID, estado="nuevo", csrf=csrf).status_code == 403

    # Pasar a perdido sin motivo da un error claro (400).
    sin_motivo = client.post(
        f"/leads/tablero/{LEAD_ID}/mover",
        data={"csrf_token": csrf, "estado_lead": "perdido"},
        follow_redirects=False,
    )
    assert sin_motivo.status_code == 400

    # El resto de destinos responde 200.
    for state in CRM_STATE_CONTRACT:
        if state in ("asignado", "nuevo", "perdido"):
            continue
        response = _move(client, LEAD_ID, estado=state, csrf=csrf)
        assert response.status_code == 200, state
        assert response.json()["ok"] is True


# ---------------------------------------------------------------------------
# Render del tablero con controles de movimiento
# ---------------------------------------------------------------------------


def _board_card() -> dict[str, Any]:
    return {
        "id_lead": str(LEAD_ID),
        "nombre_completo": "Juan Perez",
        "edad": 36,
        "afp": "Habitat",
        "saldo_afp": 1000000,
        "estado_lead": "en_seguimiento",
        "fecha_ingreso_display": "01/09/2026",
        "dias_en_cartera": 12,
        "cartera_tone": "cartera-8-15",
    }


class _FakeBoardService:
    def __init__(self, move_states: list[str] | None = None) -> None:
        # Rol socio por defecto: todo salvo «asignado» (solo por asignación).
        self.move_states = move_states or [
            "nuevo",
            "en_seguimiento",
            "reunion_agendada",
            "reunion_realizada",
            "en_tramite",
            "cerrado",
            "perdido",
        ]

    def get_crm_tablero(self, **kwargs: Any) -> dict[str, Any]:
        columns = []
        for estado in CRM_STATE_CONTRACT:
            columns.append(
                {
                    "estado": estado,
                    "label": estado,
                    "total": 1 if estado == "en_seguimiento" else 0,
                    "cards": [_board_card()] if estado == "en_seguimiento" else [],
                    "has_more": False,
                    "inactive": False,
                }
            )
        return {"columns": columns}

    def get_crm_estado_lead_options_for_update(self, actor=None) -> list[str]:
        return list(self.move_states)

    def can_view_full_pii(self, user: AuthenticatedUser) -> bool:
        return user.role in ("ceo", "cto")


def _board_client(service: _FakeBoardService, role: str = "ceo") -> TestClient:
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


def test_tablero_writer_renders_move_controls() -> None:
    client = _board_client(_FakeBoardService())
    body = client.get("/leads/tablero").text

    assert 'data-can-move="true"' in body
    assert 'data-csrf="' in body
    assert "Mover a…" in body
    assert 'draggable="true"' in body
    # La tarjeta (socio, «en_seguimiento») lleva sus destinos permitidos renderizados
    # por el servidor; nunca incluye «asignado», «nuevo» ni el estado actual.
    assert (
        'data-move-targets="reunion_agendada,reunion_realizada,en_tramite,cerrado,perdido"' in body
    )


def test_tablero_asignado_column_is_not_droppable() -> None:
    client = _board_client(_FakeBoardService())
    body = client.get("/leads/tablero").text

    # «asignado» nunca es destino: su columna se marca como bloqueada y la tarjeta
    # no lo lleva entre sus destinos.
    assert re.search(r'<div class="[^"]*board-col-blocked[^"]*" data-estado="asignado"', body)
    assert 'data-move-to="asignado"' not in body


def test_tablero_readonly_has_no_move_controls() -> None:
    client = _board_client(_FakeBoardService(), role="readonly")
    body = client.get("/leads/tablero").text

    assert 'data-can-move="false"' in body
    assert "Mover a…" not in body
    assert 'draggable="true"' not in body
    assert "data-move-targets=" not in body


# ---------------------------------------------------------------------------
# AC-5: «Reunión agendada» abre el formulario de agendar (no cambia el estado)
# ---------------------------------------------------------------------------


class _FakeAgendaRepo:
    def get_responsables(self) -> list[dict[str, Any]]:
        return [{"id_asesor": str(ADVISOR_ID), "nombre": "Socio A", "rol": "socio"}]

    def get_cita_for_lead(self, lead_id: UUID) -> dict[str, Any] | None:
        return None

    def get_lead_agenda_events(self, lead_id: UUID) -> list[dict[str, Any]]:
        return []

    def lead_active_assignment_owner(self, lead_id: UUID) -> UUID | None:
        return None


def test_detail_opens_agenda_form_when_requested_from_board() -> None:
    repo = _Repo()
    web_service = SolicitudService(repository=cast(Any, repo))
    app = create_web_app()
    app.state.web_service = web_service
    app.state.agenda_service = AgendaService(
        repository=cast(Any, _FakeAgendaRepo()),
        solicitudes=web_service,
    )
    app.state.auth_provider = _AuthProvider("ceo")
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
        data={"username": "ceo.local", "password": "x"},
        follow_redirects=False,
    )
    assert response.status_code == 303

    body = client.get(f"/leads/{LEAD_ID}?agendar=1").text
    assert '<details class="agenda-form-details" id="agendar-form" open>' in body

    body_sin_flag = client.get(f"/leads/{LEAD_ID}").text
    assert '<details class="agenda-form-details" id="agendar-form" open>' not in body_sin_flag
