"""Caracterizacion previa al refactor de CRM-CALIDAD-4-REFACTOR-LEADS (AC-1).

Estas pruebas fijan el comportamiento observado de origin/main ANTES de partir
``lead_comment_append``, ``_resolve_board_data`` y ``build_timeline_items``. Los
valores esperados salen del codigo actual, no de una especificacion: si el
refactor cambia alguno, la prueba correspondiente falla.

Tres bloques:

1. ``lead_comment_append``: las ramas observables que aun no tenian una prueba
   dedicada en ``test_attachments_web.py`` / ``test_web_app.py`` (sin sesion,
   rol sin permiso, nota vacia, nota demasiado larga). Las demas ramas ya estan
   caracterizadas en esos archivos.
2. ``_resolve_board_data``: filtros, orden y paginacion con varias combinaciones.
3. ``build_timeline_items``: el orden estable con una mezcla de las cinco fuentes
   y un empate exacto entre varias de ellas.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult
from app.config import Settings
from app.web.main import create_web_app
from app.web.presentation import (
    FollowUpNote,
    build_study_timeline_items,
    build_timeline_items,
    merge_timeline_items,
)

_TZ = ZoneInfo("America/Santiago")
_LEAD_ID = "11111111-1111-1111-1111-111111111111"
_ADVISOR_ID = "44444444-4444-4444-4444-444444444441"


# --------------------------------------------------------------------------- #
# 1. lead_comment_append: ramas observables que faltaban
# --------------------------------------------------------------------------- #


def test_comment_append_without_session_redirects_to_login() -> None:
    app = create_web_app()
    client = TestClient(app)
    response = client.post(
        f"/leads/{_LEAD_ID}/comments",
        data={"new_comment": "Nota sin sesion"},
        follow_redirects=False,
    )
    assert response.status_code == 307
    assert response.headers["location"] == "/login"


def test_comment_append_by_readonly_role_is_403_without_writing() -> None:
    from tests.unit.test_attachments_web import _client, _FakeRepo

    repo = _FakeRepo()
    client, _, _storage, _audit = _client("readonly", repo=repo)
    response = client.post(
        f"/leads/{_LEAD_ID}/comments",
        data={"csrf_token": "irrelevante", "new_comment": "Nota"},
        follow_redirects=False,
    )
    assert response.status_code == 403
    assert repo.comments == []


def test_comment_append_empty_note_is_400() -> None:
    from tests.unit.test_attachments_web import _client, _csrf

    client, repo, _storage, _audit = _client("ceo")
    csrf = _csrf(client)
    response = client.post(
        f"/leads/{_LEAD_ID}/comments",
        data={"csrf_token": csrf, "new_comment": "   "},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "Debes ingresar una nota de seguimiento" in response.text
    assert repo.comments == []


def test_comment_append_too_long_note_is_400_without_writing() -> None:
    from tests.unit.test_attachments_web import _client, _csrf

    client, repo, _storage, _audit = _client("ceo")
    csrf = _csrf(client)
    response = client.post(
        f"/leads/{_LEAD_ID}/comments",
        data={"csrf_token": csrf, "new_comment": "a" * 1001},
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert "La nota de seguimiento no es valida" in response.text
    assert repo.comments == []


# --------------------------------------------------------------------------- #
# 2. _resolve_board_data: filtros, orden y paginacion
# --------------------------------------------------------------------------- #


class _BoardSpyService:
    """Servicio espia que captura los kwargs de ``get_crm_bandeja`` y devuelve un tablero fijo."""

    def __init__(self, board: dict) -> None:
        self.board = board
        self.board_kwargs: dict | None = None

    def can_view_full_pii(self, user: AuthenticatedUser) -> bool:
        return user.role in ("ceo", "cto")

    def get_crm_bandeja(self, **kwargs) -> dict:
        self.board_kwargs = dict(kwargs)
        return dict(self.board)

    def get_catalogo_afp(self) -> list:
        return [{"id": "afp-1", "nombre": "Habitat"}]

    def get_crm_estado_lead_options(self) -> list:
        return ["nuevo", "cerrado"]


class _BoardAuthProvider:
    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        return AuthenticationResult(
            status="authenticated",
            user=AuthenticatedUser(
                subject="ceo-subject",
                username=username,
                display_name="Ceo Demo",
                role="ceo",  # type: ignore[arg-type]
            ),
        )


def _solicitud(id_lead: str, nombre: str, saldo: int) -> dict:
    """Fila del tablero con todos los campos que renderizan leads.html y leads_board.html."""
    return {
        "id_lead": id_lead,
        "nombre_completo": nombre,
        "created_at": None,
        "edad": None,
        "afp": "Habitat",
        "estado_lead": "nuevo",
        "saldo_afp": saldo,
    }


def _board(*, page: int = 2, total_pages: int = 3, solicitudes: list | None = None) -> dict:
    return {
        "solicitudes": (
            solicitudes
            if solicitudes is not None
            else [
                _solicitud(_LEAD_ID, "Juan Perez", 1000000),
                _solicitud("22222222-2222-2222-2222-222222222222", "Maria Lopez", 2000000),
            ]
        ),
        "total": 30,
        "page": page,
        "page_size": 10,
        "total_pages": total_pages,
    }


def _board_client(service: _BoardSpyService) -> TestClient:
    app = create_web_app()
    app.state.web_service = service
    app.state.auth_provider = _BoardAuthProvider()
    app.state.settings = Settings(APP_ENV="local", AUTH_ENABLED=True, AUTH_MODE="simple-dev")
    client = TestClient(app)
    response = client.post(
        "/login", data={"username": "ceo.local", "password": "x"}, follow_redirects=False
    )
    assert response.status_code == 303
    return client


@pytest.mark.parametrize(
    ("query", "key", "expected"),
    [
        ("search=juan", "search", "juan"),
        ("afp_id=afp-1", "afp_id", "afp-1"),
        ("estado_lead=en_seguimiento", "estado_lead", "en_seguimiento"),
        ("estado_lead=pendiente", "estado_lead", "nuevo"),
        ("sort_by=created_at", "sort_by", "created_at"),
        ("sort_direction=asc", "sort_direction", "asc"),
        ("asesor=" + _ADVISOR_ID, "asesor_id", UUID(_ADVISOR_ID)),
        ("origen=formulario_web", "origen_lead", "formulario_web"),
        ("fuente=organico", "fuente_actual", "organico"),
        ("sin_asignar=1", "sin_asignar", True),
        ("estancado=1", "estancado", True),
    ],
)
def test_board_filter_reaches_the_service(query: str, key: str, expected: object) -> None:
    service = _BoardSpyService(_board())
    client = _board_client(service)
    assert client.get(f"/leads?{query}").status_code == 200
    assert service.board_kwargs is not None
    assert service.board_kwargs[key] == expected


def test_board_defaults_are_created_at_desc_page_1() -> None:
    service = _BoardSpyService(_board(page=1, total_pages=1))
    client = _board_client(service)
    client.get("/leads")
    assert service.board_kwargs is not None
    assert service.board_kwargs["sort_by"] == "created_at"
    assert service.board_kwargs["sort_direction"] == "desc"
    assert service.board_kwargs["page"] == 1
    assert service.board_kwargs["page_size"] == 10
    assert service.board_kwargs["masked"] is True


def test_board_middle_page_has_both_prev_and_next_links() -> None:
    service = _BoardSpyService(_board(total_pages=3))
    client = _board_client(service)
    body = client.get("/leads/board?page=2").text
    assert 'href="/leads?sort_by=created_at&amp;sort_direction=desc&amp;page=1"' in body
    assert 'href="/leads?sort_by=created_at&amp;sort_direction=desc&amp;page=3"' in body


def test_board_first_page_has_no_prev_link() -> None:
    service = _BoardSpyService(_board(total_pages=3))
    client = _board_client(service)
    body = client.get("/leads/board?page=1").text
    assert 'href="/leads?sort_by=created_at&amp;sort_direction=desc&amp;page=1"' not in body
    assert 'href="/leads?sort_by=created_at&amp;sort_direction=desc&amp;page=2"' in body


def test_board_last_page_has_no_next_link() -> None:
    service = _BoardSpyService(_board(total_pages=3))
    client = _board_client(service)
    body = client.get("/leads/board?page=3").text
    assert 'href="/leads?sort_by=created_at&amp;sort_direction=desc&amp;page=2"' in body
    assert 'href="/leads?sort_by=created_at&amp;sort_direction=desc&amp;page=4"' not in body


def test_board_pagination_links_preserve_the_active_filters() -> None:
    service = _BoardSpyService(_board(total_pages=3))
    client = _board_client(service)
    body = client.get("/leads/board?sin_asignar=1&estado_lead=nuevo&page=2").text
    assert "sin_asignar=1" in body
    assert "estado_lead=nuevo" in body
    assert "&amp;page=1" in body


def test_board_renders_each_solicitud_with_its_detail_link() -> None:
    service = _BoardSpyService(_board())
    client = _board_client(service)
    body = client.get("/leads/board").text
    assert "/leads/11111111-1111-1111-1111-111111111111" in body
    assert "/leads/22222222-2222-2222-2222-222222222222" in body


# --------------------------------------------------------------------------- #
# 3. build_timeline_items: orden estable con mezcla completa y empate exacto
# --------------------------------------------------------------------------- #


def _note(timestamp: str) -> FollowUpNote:
    return FollowUpNote(timestamp=timestamp, author="Alvaro", text="Nota")


def test_build_timeline_items_mixes_all_sources_with_exact_tie() -> None:
    """Con empate exacto, el orden es event < simulation < state_change < agenda < note."""
    momento = datetime(2026, 9, 5, 10, 0, tzinfo=_TZ)
    items = build_timeline_items(
        events=[{"fecha_hora": momento, "actor_subject": "s1"}],
        notes=[_note("05/09/2026 10:00")],
        state_changes=[{"fecha_hora": momento, "actor_subject": "s3"}],
        simulations=[{"fecha_hora": momento, "actor_subject": "s2"}],
        agenda_events=[
            {
                "fecha_hora": momento,
                "actor_subject": "s4",
                "accion": "cita_agendada",
                "fecha_hora_nueva": momento,
                "fecha_hora_anterior": None,
            }
        ],
    )

    assert [item["kind"] for item in items] == [
        "event",
        "simulation",
        "state_change",
        "agenda",
        "note",
    ]


def test_build_timeline_items_sorts_chronologically_across_sources() -> None:
    """Con marcas distintas prevalece el orden cronologico descendente, no la fuente."""
    t1 = datetime(2026, 9, 5, 9, 0, tzinfo=_TZ)
    t2 = datetime(2026, 9, 5, 10, 0, tzinfo=_TZ)
    items = build_timeline_items(
        events=[{"fecha_hora": t1, "actor_subject": "s1"}],
        notes=[_note("05/09/2026 11:00")],
        state_changes=[{"fecha_hora": t2, "actor_subject": "s3"}],
    )

    assert [item["kind"] for item in items] == ["note", "state_change", "event"]


def test_build_timeline_items_preserves_repository_order_within_a_source_on_tie() -> None:
    """Dos eventos de la misma fuente con el mismo instante conservan su orden de llegada."""
    momento = datetime(2026, 9, 5, 10, 0, tzinfo=_TZ)
    items = build_timeline_items(
        events=[
            {"fecha_hora": momento, "actor_subject": "primero"},
            {"fecha_hora": momento, "actor_subject": "segundo"},
        ],
        notes=[],
    )

    assert [item["actor"] for item in items] == ["primero", "segundo"]


def _estudio(updated_at: datetime) -> dict:
    return {
        "id_estudio": "11111111-1111-1111-1111-111111111111",
        "updated_at": updated_at,
        "creado_por_subject": "subject-ceo",
        "creado_por_nombre": "Socio Demo",
        "n_simulaciones": 3,
    }


def test_full_timeline_with_study_ranks_study_between_simulation_and_state_change() -> None:
    """Con empate exacto, el tipo `study` entra entre `simulation` y `state_change`.

    El estudio se agrega con ``merge_timeline_items`` (el mismo sort estable que el
    resto de fuentes), asi que un empate exacto de las seis fuentes queda:
    event < simulation < study < state_change < agenda < note.
    """
    momento = datetime(2026, 9, 5, 10, 0, tzinfo=_TZ)
    base = build_timeline_items(
        events=[{"fecha_hora": momento, "actor_subject": "s1"}],
        notes=[_note("05/09/2026 10:00")],
        state_changes=[{"fecha_hora": momento, "actor_subject": "s3"}],
        simulations=[{"fecha_hora": momento, "actor_subject": "s2"}],
        agenda_events=[
            {
                "fecha_hora": momento,
                "actor_subject": "s4",
                "accion": "cita_agendada",
                "fecha_hora_nueva": momento,
                "fecha_hora_anterior": None,
            }
        ],
    )
    study_items = build_study_timeline_items([_estudio(momento)])
    merged = merge_timeline_items(base, study_items)

    assert [item["kind"] for item in merged] == [
        "event",
        "simulation",
        "study",
        "state_change",
        "agenda",
        "note",
    ]
