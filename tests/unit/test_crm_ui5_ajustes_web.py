"""Pruebas web de los ajustes de uso del tablero (CRM-UI-5-AJUSTES).

Sostienen por contenido los arreglos de la aceptación que se pueden probar sin
navegador, sobre las plantillas renderizadas y sobre ``app/web/static/js/board.js``:

- AC-2: las columnas que el perfil no puede usar como destino se marcan con la clase
  ``board-col-blocked`` y una nota visible «No disponible como destino».
- AC-4: el menú «Mover a…» no ofrece el estado que la tarjeta ya tiene (el filtro se
  hace en la plantilla, con ``card.estado_lead``).
- AC-1 y AC-3 y AC-4 (lado cliente): ``board.js`` deja de recargar el tablero tras
  mover (``handleMove`` no llama a ``loadBoard``), devuelve la tarjeta a su columna si
  el servidor rechaza, avisa en lugar de navegar cuando el lead no permite agendar y
  no hace nada al soltar en la propia columna.

Sin datos personales reales: los fixtures usan datos ficticios.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.models.crm_states import CRM_STATE_CONTRACT
from app.services.agenda_service import AgendaService
from app.web.main import create_web_app

REPO_ROOT = Path(__file__).resolve().parents[2]
BOARD_JS = REPO_ROOT / "app" / "web" / "static" / "js" / "board.js"

LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")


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


class _FakeAgendaRepo:
    """Agenda repository fake: controla qué leads tienen una reunión vigente."""

    def __init__(self, active_ids: set[str] | None = None) -> None:
        self.active_ids = active_ids or set()

    def get_lead_ids_with_agendada_cita(self, lead_ids: list[Any]) -> set[str]:
        return set(self.active_ids)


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


def _board_client(
    service: _FakeBoardService,
    role: str = "ceo",
    agenda_repo: _FakeAgendaRepo | None = None,
) -> TestClient:
    app = create_web_app()
    app.state.web_service = service
    app.state.auth_provider = _AuthProvider(role)
    app.state.agenda_service = AgendaService(repository=cast(Any, agenda_repo or _FakeAgendaRepo()))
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
# AC-4: «Mover a…» no ofrece el estado que la tarjeta ya tiene
# ---------------------------------------------------------------------------


def test_tablero_move_menu_no_ofrece_el_estado_actual() -> None:
    # move_states incluye «en_seguimiento», que es el estado actual de la tarjeta.
    service = _FakeBoardService(move_states=["en_seguimiento", "cerrado"])
    client = _board_client(service)
    body = client.get("/leads/tablero").text

    assert 'data-move-to="en_seguimiento"' not in body
    assert 'data-move-to="nuevo"' not in body
    assert 'data-move-to="cerrado"' in body


# ---------------------------------------------------------------------------
# AC-2: columnas bloqueadas marcadas y con nota visible
# ---------------------------------------------------------------------------


def test_tablero_columnas_bloqueadas_tienen_marca_y_nota() -> None:
    service = _FakeBoardService(move_states=["nuevo"])
    client = _board_client(service)
    body = client.get("/leads/tablero").text

    assert "board-col-blocked" in body
    assert "No disponible como destino" in body
    # «asignado» nunca es destino: su columna queda marcada como bloqueada.
    assert re.search(
        r'<div class="[^"]*board-col-blocked[^"]*" data-estado="asignado"', body
    ), "la columna asignado debe renderizarse como bloqueada"
    # «nuevo» y «asignado» nunca son destino de la tarjeta; un destino válido sí
    # aparece en el menú (socio desde «en_seguimiento»).
    assert 'data-move-to="nuevo"' not in body
    assert 'data-move-to="cerrado"' in body


def test_tablero_solo_lectura_no_marca_columnas_bloqueadas() -> None:
    # Sin movimiento no hay columnas «bloqueadas»: el tablero no ofrece mover.
    service = _FakeBoardService(move_states=["nuevo"])
    client = _board_client(service, role="readonly")
    body = client.get("/leads/tablero").text

    assert "board-col-blocked" not in body
    assert "No disponible como destino" not in body


# ---------------------------------------------------------------------------
# board.js: AC-1 (sin recarga y reversión), AC-3 (aviso al agendar) y AC-4 (no-op)
# ---------------------------------------------------------------------------


def _func_body(js: str, name: str) -> str:
    marker = f"function {name}("
    start = js.index(marker)
    brace = js.index("{", start)
    depth = 0
    index = brace
    while index < len(js):
        if js[index] == "{":
            depth += 1
        elif js[index] == "}":
            depth -= 1
            if depth == 0:
                return js[brace : index + 1]
        index += 1
    raise AssertionError(f"la funcion {name} no cierra sus llaves")


def _handle_move_body() -> str:
    return _func_body(BOARD_JS.read_text(encoding="utf-8"), "handleMove")


def test_board_js_handle_move_no_recarga_el_tablero() -> None:
    """AC-1: el movimiento no vuelve a pedir el fragmento (se pierde la posición)."""
    assert "loadBoard" not in _handle_move_body()


def test_board_js_handle_move_revierte_al_rechazar() -> None:
    """AC-1: si el servidor rechaza, la tarjeta vuelve a su columna de origen."""
    body = _handle_move_body()
    assert "moveCardInto(card, source)" in body
    assert "updateColumnTotal(source, 1)" in body
    assert "updateColumnTotal(target, -1)" in body


def test_board_js_handle_move_avisa_si_no_se_puede_agendar() -> None:
    """AC-3: en estados que no permiten agendar, avisa en lugar de navegar."""
    body = _handle_move_body()
    assert "NO_AGENDA_STATES" in body
    assert "NO_AGENDA_WARNING" in body
    assert "openAgendaForm(card)" in body


def test_board_js_handle_move_no_hace_nada_en_su_propia_columna() -> None:
    """AC-4: soltar en la propia columna no avisa ni llama al servidor."""
    body = _handle_move_body()
    assert "estado === sourceEstado" in body
    # La rama de «misma columna» retorna antes de moveLead.
    assert body.index("estado === sourceEstado") < body.index("moveLead(")


# ---------------------------------------------------------------------------
# Retrabajo tras el rechazo humano (F-2, F-3 y F-4)
# ---------------------------------------------------------------------------


def _func_named(name: str) -> str:
    return _func_body(BOARD_JS.read_text(encoding="utf-8"), name)


def test_board_js_rebuild_card_move_menu_usa_los_destinos_del_servidor() -> None:
    """El menú se reconstruye con los destinos que devuelve el servidor tras mover."""
    body = _func_named("rebuildCardMoveMenu")
    assert 'setAttribute("data-move-targets"' in body
    assert "lead-board-card-move-option" in body
    assert "columnTitle(column)" in body


def test_board_js_handle_move_avisa_si_hay_reunion_vigente() -> None:
    """F-3: con una reunión vigente avisa y no navega a una ficha sin formulario."""
    body = _handle_move_body()
    assert "data-tiene-reunion-vigente" in body
    assert "ACTIVE_MEETING_WARNING" in body


def test_board_js_open_agenda_form_baja_hasta_el_formulario() -> None:
    """F-3: cuando se puede agendar, la ficha se abre con el formulario a la vista."""
    body = _func_named("openAgendaForm")
    assert "#agendar-form" in body


def test_board_js_handle_move_actualiza_offset_de_ver_mas() -> None:
    """F-4: «Ver más» no salta ni repite tarjetas tras mover sin recargar."""
    body = _handle_move_body()
    assert "setColumnMoreOffset(source)" in body
    assert "setColumnMoreOffset(target)" in body


def test_board_js_set_column_more_offset_reprocesa_htmx() -> None:
    """F-1: tras actualizar hx-get, se reprocesa el botón con htmx.process.

    htmx 1.9.12 fija la ruta del verbo al procesar el nodo; cambiar solo el
    atributo ``hx-get`` con ``setAttribute`` no modifica la petición. Sin
    ``htmx.process(more)``, «Ver más» seguiría pidiendo el offset viejo.
    """
    body = _func_named("setColumnMoreOffset")
    assert 'setAttribute("hx-get"' in body
    assert "htmx.process(more)" in body


def test_tablero_marca_tarjeta_con_reunion_vigente() -> None:
    """F-3: el servidor marca con data-tiene-reunion-vigente la tarjeta con cita."""
    service = _FakeBoardService()
    client = _board_client(service, agenda_repo=_FakeAgendaRepo({str(LEAD_ID)}))
    body = client.get("/leads/tablero").text
    assert 'data-tiene-reunion-vigente="true"' in body


def test_tablero_no_marca_tarjeta_sin_reunion_vigente() -> None:
    """F-3: sin reunión vigente la tarjeta no lleva la marca."""
    service = _FakeBoardService()
    client = _board_client(service, agenda_repo=_FakeAgendaRepo())
    body = client.get("/leads/tablero").text
    assert 'data-tiene-reunion-vigente="true"' not in body


# ---------------------------------------------------------------------------
# Retrabajo tras el rechazo del reviewer (R2, R3 y R4)
# ---------------------------------------------------------------------------


def test_board_js_handle_move_actualiza_motivo_de_perdida() -> None:
    """R2: al mover sin recargar se actualiza o retira el bloque de motivo."""
    body = _handle_move_body()
    assert "updateCardPerdida(card" in body


def test_board_js_confirm_perdida_actualiza_motivo_y_devuelve_el_foco() -> None:
    """R2/R3: al confirmar se actualiza el motivo y el foco va a la tarjeta movida."""
    body = _func_named("confirmPerdida")
    assert "updateCardPerdida(card" in body
    assert "focusCard(card)" in body


def test_board_js_update_card_perdida_muestra_aviso_de_no_recontactar() -> None:
    """R2: el bloque recreado incluye «No se vuelve a abrir» con ese motivo."""
    body = _func_named("updateCardPerdida")
    assert "lead-board-card-perdida" in body
    assert "lead-board-card-perdida-alerta" in body
    assert "No se vuelve a abrir" in body
    assert "NO_RECONTACTAR_MOTIVO" in body


def test_board_js_focus_card_hace_enfocable_la_tarjeta() -> None:
    """R3: la tarjeta movida recibe tabindex=-1 y focus()."""
    body = _func_named("focusCard")
    assert 'setAttribute("tabindex", "-1")' in body
    assert "focus()" in body


def test_board_js_dialog_cancel_y_close_se_escuchan_en_captura() -> None:
    """R4: cancel/close de <dialog> no burbujean, deben escucharse en captura."""
    js = BOARD_JS.read_text(encoding="utf-8")
    assert re.search(r'addEventListener\("cancel", function \(event\)[\s\S]*?\}, true\);', js)
    assert re.search(r'addEventListener\("close", function \(event\)[\s\S]*?\}, true\);', js)
