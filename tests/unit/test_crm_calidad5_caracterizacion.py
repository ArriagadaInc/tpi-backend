"""Caracterizacion previa al refactor de CRM-CALIDAD-5-REFACTOR-DATOS (AC-1).

Estas pruebas fijan el comportamiento observado de origin/main ANTES de partir
``assign_lead`` (por integracion, en ``test_crm_calidad5_caracterizacion.py`` de
``tests/integration/``), ``_build_crm_query_filters``, ``_build_snapshot`` y
``executive_dashboard``. Los valores esperados salen del codigo actual, no de una
especificacion: si el refactor cambia alguno, la prueba correspondiente falla.

Tres bloques:

1. ``_build_crm_query_filters``: el SQL y los parametros exactos para 14
   combinaciones de filtros (busqueda, estado, AFP, genero, estado civil, fechas,
   asesor, portfolio, origen/fuente, sin asignar, estancado, combinadas y vacio),
   mas ``_normalize_crm_sort`` con la lista blanca y su valor por defecto.
2. ``_build_snapshot``: el snapshot para 4 combinaciones de filtros y la
   degradacion por seccion fallida (fallback, nunca un cero falso).
3. ``executive_dashboard``: la respuesta para 4 combinaciones de filtros y rol.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult
from app.config import Settings
from app.models.executive_dashboard import DashboardFilters
from app.models.lead_assignment import ASSIGNMENT_ACTIVE_STATE
from app.repositories.lead_activity_sql import (
    estancado_params,
    estancado_predicate,
    sin_asignar_params,
    sin_asignar_predicate,
)
from app.repositories.solicitud_repository import SolicitudRepository
from app.services.executive_dashboard_service import ExecutiveDashboardService
from app.web.main import create_web_app

AFP_ID = "55555555-5555-5555-5555-555555555551"
GENERO_ID = "66666666-6666-6666-6666-666666666661"
ESTADO_CIVIL_ID = "77777777-7777-7777-7777-777777777771"
ASESOR_ID = "44444444-4444-4444-4444-444444444441"

# Fragmentos de busqueda tal como los emite el codigo (CRM-LEADS-BUSCADOR-1):
# un marcador %s por prefijo de RUT o por token de nombre. La busqueda ya no
# toca email, telefono, estado, AFP ni comentarios.
_SEARCH_NAME_FRAGMENT = (
    "translate(UPPER(p.nombre_completo), '"
    "\u00c1\u00c9\u00cd\u00d3\u00da\u00dc\u00d1\u00e1\u00e9\u00ed\u00f3\u00fa\u00fc\u00f1', "
    "'AEIOUUNAEIOUUN') LIKE %s ESCAPE '\\'"
)
_SEARCH_RUT_FRAGMENT = (
    "LOWER(REPLACE(REPLACE(REPLACE(p.rut, '.', ''), '-', ''), ' ', ''))" " LIKE %s ESCAPE '\\'"
)

_EXISTS_ASESOR_FRAGMENT = (
    "EXISTS (SELECT 1 FROM tpi.asignaciones a "
    "WHERE a.id_lead = l.id_lead "
    "AND a.estado_asignacion = %s "
    "AND a.id_asesor = %s)"
)


def _d(day: int) -> date:
    return date(2026, 9, day)


# --------------------------------------------------------------------------- #
# 1. _build_crm_query_filters: SQL y parametros exactos
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("kwargs", "expected_where", "expected_params"),
    [
        pytest.param(
            {"search": "juan"},
            "WHERE (" + _SEARCH_NAME_FRAGMENT + ")",
            ["%JUAN%"],
            id="busqueda_nombre",
        ),
        pytest.param(
            {"search": "14.017.892-3"},
            "WHERE " + _SEARCH_RUT_FRAGMENT,
            ["140178923%"],
            id="busqueda_rut_con_puntos",
        ),
        pytest.param(
            {"search": "14"},
            "WHERE " + _SEARCH_RUT_FRAGMENT,
            ["14%"],
            id="busqueda_rut_prefijo",
        ),
        pytest.param(
            {"search": "juan perez"},
            "WHERE (" + _SEARCH_NAME_FRAGMENT + " AND " + _SEARCH_NAME_FRAGMENT + ")",
            ["%JUAN%", "%PEREZ%"],
            id="busqueda_nombre_multitoken",
        ),
        pytest.param(
            {"estado_lead": "nuevo"},
            "WHERE LOWER(TRIM(l.estado_lead)) IN (%s, %s)",
            ["nuevo", "pendiente"],
            id="estado_con_alias",
        ),
        pytest.param(
            {"afp_id": UUID(AFP_ID)},
            "WHERE l.afp_id = %s",
            [AFP_ID],
            id="afp",
        ),
        pytest.param(
            {"genero_id": UUID(GENERO_ID)},
            "WHERE l.genero_id = %s",
            [GENERO_ID],
            id="genero",
        ),
        pytest.param(
            {"estado_civil_id": UUID(ESTADO_CIVIL_ID)},
            "WHERE l.estado_civil_id = %s",
            [ESTADO_CIVIL_ID],
            id="estado_civil",
        ),
        pytest.param(
            {"date_from": _d(1), "date_to": _d(30)},
            "WHERE l.fecha_ingreso >= %s AND l.fecha_ingreso <= %s",
            [
                datetime.combine(_d(1), time.min, tzinfo=UTC),
                datetime.combine(_d(30), time.max, tzinfo=UTC),
            ],
            id="rango_fechas",
        ),
        pytest.param(
            {"asesor_id": UUID(ASESOR_ID)},
            "WHERE " + _EXISTS_ASESOR_FRAGMENT,
            [ASSIGNMENT_ACTIVE_STATE, ASESOR_ID],
            id="asesor",
        ),
        pytest.param(
            {"portfolio_asesor_id": UUID(ASESOR_ID)},
            "WHERE " + _EXISTS_ASESOR_FRAGMENT,
            [ASSIGNMENT_ACTIVE_STATE, ASESOR_ID],
            id="portfolio_asesor",
        ),
        pytest.param(
            {"origen_lead": "formulario_web", "fuente_actual": "organico"},
            "WHERE LOWER(TRIM(l.origen_lead)) = LOWER(%s) "
            "AND LOWER(TRIM(l.fuente_actual)) = LOWER(%s)",
            ["formulario_web", "organico"],
            id="origen_y_fuente",
        ),
        pytest.param(
            {"sin_asignar": True},
            "WHERE " + sin_asignar_predicate("l"),
            sin_asignar_params(),
            id="sin_asignar",
        ),
        pytest.param(
            {"estancado": True},
            "WHERE " + estancado_predicate("l"),
            estancado_params(5),
            id="estancado_default",
        ),
        pytest.param(
            {"estancado": True, "estancamiento_dias": 9},
            "WHERE " + estancado_predicate("l"),
            estancado_params(9),
            id="estancado_umbral_custom",
        ),
        pytest.param(
            {},
            "",
            [],
            id="sin_filtros",
        ),
    ],
)
def test_build_crm_query_filters_sql_y_parametros(
    kwargs: dict,
    expected_where: str,
    expected_params: list,
) -> None:
    where, params = SolicitudRepository._build_crm_query_filters(**kwargs)
    assert where == expected_where
    assert params == expected_params


def test_build_crm_query_filters_combina_todos_los_filtros_en_orden() -> None:
    where, params = SolicitudRepository._build_crm_query_filters(
        search="juan",
        estado_lead="nuevo",
        afp_id=UUID(AFP_ID),
        genero_id=UUID(GENERO_ID),
        estado_civil_id=UUID(ESTADO_CIVIL_ID),
        date_from=_d(1),
        date_to=_d(30),
        asesor_id=UUID(ASESOR_ID),
        origen_lead="formulario_web",
        fuente_actual="organico",
        sin_asignar=True,
        estancado=True,
    )

    # El orden de los fragmentos es parte del contrato observable.
    ordered_fragments = [
        "(" + _SEARCH_NAME_FRAGMENT + ")",
        "LOWER(TRIM(l.estado_lead)) IN (%s, %s)",
        "l.afp_id = %s",
        "l.genero_id = %s",
        "l.estado_civil_id = %s",
        "l.fecha_ingreso >= %s",
        "l.fecha_ingreso <= %s",
        _EXISTS_ASESOR_FRAGMENT,
        "LOWER(TRIM(l.origen_lead)) = LOWER(%s)",
        "LOWER(TRIM(l.fuente_actual)) = LOWER(%s)",
        sin_asignar_predicate("l"),
        estancado_predicate("l"),
    ]
    assert where == "WHERE " + " AND ".join(ordered_fragments)

    assert params == [
        "%JUAN%",
        "nuevo",
        "pendiente",
        AFP_ID,
        GENERO_ID,
        ESTADO_CIVIL_ID,
        datetime.combine(_d(1), time.min, tzinfo=UTC),
        datetime.combine(_d(30), time.max, tzinfo=UTC),
        ASSIGNMENT_ACTIVE_STATE,
        ASESOR_ID,
        "formulario_web",
        "organico",
        ASSIGNMENT_ACTIVE_STATE,
        estancado_params(5)[0],
        estancado_params(5)[1],
    ]


def _rut_order(direction: str) -> str:
    """Expresion ORDER BY numerica del RUT con desempate por ``p.rut``."""
    numeric = SolicitudRepository._CRM_RUT_NUMERIC_ORDER
    return f"{numeric} {direction} NULLS LAST, p.rut {direction} NULLS LAST"


@pytest.mark.parametrize(
    ("sort_by", "direction", "expected"),
    [
        pytest.param(None, "desc", "l.fecha_ingreso DESC", id="default_completo"),
        pytest.param("", "desc", "l.fecha_ingreso DESC", id="vacio_cae_a_default"),
        pytest.param("created_at", "desc", "l.fecha_ingreso DESC", id="created_at"),
        pytest.param("rut", "asc", _rut_order("ASC"), id="rut_asc"),
        pytest.param("rut", "ASC", _rut_order("ASC"), id="rut_asc_mayusculas"),
        pytest.param("rut", "bogus", _rut_order("DESC"), id="direccion_invalida_desc"),
        pytest.param("nombre_completo", "asc", "LOWER(p.nombre_completo) ASC", id="nombre"),
        pytest.param("edad", "desc", "p.fecha_nacimiento ASC NULLS LAST", id="edad_desc"),
        pytest.param("edad", "asc", "p.fecha_nacimiento DESC NULLS LAST", id="edad_asc"),
        pytest.param("columna_inexistente", "asc", "l.fecha_ingreso ASC", id="desconocida"),
    ],
)
def test_normalize_crm_sort_lista_blanca_y_default(
    sort_by: str | None,
    direction: str,
    expected: str,
) -> None:
    assert SolicitudRepository._normalize_crm_sort(sort_by, direction) == expected


# --------------------------------------------------------------------------- #
# 2. _build_snapshot: el snapshot para 4 combinaciones de filtros
# --------------------------------------------------------------------------- #


class _RecordingSnapshotRepository:
    """Repositorio doble con datos fijos que registra los filtros recibidos."""

    def __init__(self) -> None:
        self.seen: list[object] = []

    def get_kpi_snapshot(self, filters):
        self.seen.append(filters)
        return {"total_leads": 10, "cartera_activa": 7, "sin_asignar": 3}

    def get_estancados(self, filters, threshold_days=5):
        return 2

    def get_casos_por_estado(self, filters):
        return [{"estado": "nuevo", "n": 5}, {"estado": "cerrado", "n": 3}]

    def get_antiguedad(self, filters):
        return [{"bucket": "0-2", "n": 4}, {"bucket": "+30", "n": 3}]

    def get_estancados_por_antiguedad(self, filters, threshold_days=5):
        return [{"bucket": "+30", "n": 2}]

    def get_cartera_por_asesor(self, filters):
        return [
            {"id_asesor": None, "nombre": None, "cartera_total": 3, "cartera_activa": 3},
            {
                "id_asesor": ASESOR_ID,
                "nombre": "Asesor A",
                "cartera_total": 7,
                "cartera_activa": 4,
            },
        ]

    def get_metricas_operacionales_por_asesor(self, filters, threshold_days, cutover):
        return []

    def get_casos_por_estado_y_asesor(self, filters):
        return [
            {
                "id_asesor": ASESOR_ID,
                "nombre": "Asesor A",
                "estado": "nuevo",
                "n": 4,
            }
        ]

    def get_distribucion_afp(self, filters):
        return [{"categoria": "Habitat", "n": 6}]

    def get_distribucion_origen(self, filters):
        return [{"categoria": "formulario_web", "n": 8}]

    def get_distribucion_fuente(self, filters):
        return [{"categoria": "backoffice", "n": 9}]

    def get_motivos_perdida(self, filters):
        return []


def _snapshot_service() -> tuple[ExecutiveDashboardService, _RecordingSnapshotRepository]:
    repo = _RecordingSnapshotRepository()
    service = ExecutiveDashboardService(repository=repo, settings=Settings(APP_ENV="testing"))
    return service, repo


@pytest.mark.parametrize(
    "filters",
    [
        pytest.param(DashboardFilters.from_raw(), id="sin_filtros"),
        pytest.param(DashboardFilters.from_raw(estado="nuevo"), id="estado"),
        pytest.param(
            DashboardFilters.from_raw(asesor=ASESOR_ID),
            id="asesor",
        ),
        pytest.param(
            DashboardFilters.from_raw(
                fecha_desde="2026-09-01",
                fecha_hasta="2026-09-30",
                estado="en_seguimiento",
                afp=AFP_ID,
            ),
            id="rango_estado_afp",
        ),
    ],
)
def test_build_snapshot_mapea_y_propaga_filtros(filters: DashboardFilters) -> None:
    service, repo = _snapshot_service()
    snapshot = service._build_snapshot(filters, [])

    # El mapeo del snapshot es identico para cualquier combinacion de filtros.
    assert snapshot.total_leads == 10
    assert snapshot.cartera_activa == 7
    assert snapshot.sin_asignar == 3
    assert snapshot.estancados == 2
    assert [b.estado for b in snapshot.casos_por_estado] == [
        "nuevo",
        "asignado",
        "en_seguimiento",
        "reunion_agendada",
        "reunion_realizada",
        "en_tramite",
        "cerrado",
        "perdido",
    ]
    assert snapshot.casos_por_estado[0].n == 5
    assert snapshot.casos_por_estado[0].denominador == 10
    assert snapshot.casos_por_estado[0].percentage == 0.5
    # El sexto estado (cerrado) conserva su conteo y el resto queda en cero.
    assert snapshot.casos_por_estado[6].estado == "cerrado"
    assert snapshot.casos_por_estado[6].n == 3
    # Sin leads perdidos el servicio devuelve la lista vacía (no 6 filas 0/0):
    # la tarjeta de motivos de pérdida muestra el estado vacío (F-2).
    assert snapshot.motivos_perdida == []
    assert [b.bucket for b in snapshot.antiguedad] == ["0-2", "+30"]
    assert snapshot.antiguedad[0].denominador == 7
    assert [b.categoria for b in snapshot.distribucion_afp] == ["Habitat"]
    assert [b.categoria for b in snapshot.distribucion_origen] == ["formulario_web"]
    assert [b.categoria for b in snapshot.distribucion_fuente] == ["backoffice"]
    assert [row.id_asesor for row in snapshot.cartera_por_asesor] == [None, ASESOR_ID]
    assert [cell.id_asesor for cell in snapshot.casos_por_estado_y_asesor] == [ASESOR_ID]

    # El repositorio recibe exactamente los filtros de la llamada.
    assert repo.seen == [filters]


def test_build_snapshot_degradacion_de_seccion_no_produce_cero_falso() -> None:
    class _FailingRepo(_RecordingSnapshotRepository):
        def get_distribucion_fuente(self, filters):
            raise RuntimeError("fuente no disponible")

    service = ExecutiveDashboardService(
        repository=_FailingRepo(), settings=Settings(APP_ENV="testing")
    )
    failed: list[str] = []
    snapshot = service._build_snapshot(DashboardFilters.from_raw(), failed)

    # ``categorias`` es una sola seccion que produce las tres distribuciones a la
    # vez; si una de ellas falla, la seccion entera cae a listas vacias (nunca un
    # cero falso) y se registra en ``failed``. El resto del snapshot sigue.
    assert snapshot.distribucion_afp == []
    assert snapshot.distribucion_origen == []
    assert snapshot.distribucion_fuente == []
    assert failed == ["categorias"]
    assert snapshot.total_leads == 10


# --------------------------------------------------------------------------- #
# 3. executive_dashboard: la respuesta para 4 combinaciones de filtros y rol
# --------------------------------------------------------------------------- #


class _FakeAuthProvider:
    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        roles = {"ceo.local": "ceo", "cto.local": "cto", "advisor.local": "advisor"}
        role = roles.get(username)
        if role is None:
            return AuthenticationResult(status="invalid")
        return AuthenticationResult(
            status="authenticated",
            user=AuthenticatedUser(
                subject=f"{role}-subject",
                username=username,
                display_name=f"{role.title()} Demo",
                role=role,  # type: ignore[arg-type]
            ),
        )


class _SpyDashboardService(ExecutiveDashboardService):
    def __init__(self) -> None:
        super().__init__(repository=object(), settings=Settings(APP_ENV="testing"))  # type: ignore[arg-type]
        self.received: list[DashboardFilters] = []
        self.option_calls = 0

    def build_executive_dashboard(self, filters: DashboardFilters):
        from app.models.executive_dashboard import (
            CurrentSnapshot,
            ExecutiveDashboard,
            PeriodActivity,
        )

        self.received.append(filters)
        return ExecutiveDashboard(
            filters=filters,
            current_snapshot=CurrentSnapshot(),
            period_activity=PeriodActivity(),
            alerts=[],
        )

    def get_filter_options(self) -> dict[str, list[object]]:
        self.option_calls += 1
        return {"estados": [], "asesores": [], "afps": [], "origenes": [], "fuentes": []}


def _route_client(service: ExecutiveDashboardService) -> TestClient:
    app = create_web_app()
    app.state.executive_dashboard_service = service
    app.state.auth_provider = _FakeAuthProvider()
    app.state.settings = Settings(APP_ENV="local", AUTH_ENABLED=True, AUTH_MODE="simple-dev")
    return TestClient(app)


def _login(client: TestClient, username: str) -> None:
    response = client.post(
        "/login", data={"username": username, "password": "x"}, follow_redirects=False
    )
    assert response.status_code == 303


@pytest.mark.parametrize(
    ("username", "query", "expected_status", "expected_filters"),
    [
        pytest.param(
            "ceo.local",
            "",
            200,
            DashboardFilters.from_raw(),
            id="ceo_sin_filtros",
        ),
        pytest.param(
            "cto.local",
            "?estado=nuevo",
            200,
            DashboardFilters.from_raw(estado="nuevo"),
            id="cto_estado",
        ),
        pytest.param(
            "ceo.local",
            f"?fecha_desde=2026-09-01&fecha_hasta=2026-09-30&asesor={ASESOR_ID}&afp={AFP_ID}",
            200,
            DashboardFilters.from_raw(
                fecha_desde="2026-09-01",
                fecha_hasta="2026-09-30",
                asesor=ASESOR_ID,
                afp=AFP_ID,
            ),
            id="ceo_rango_asesor_afp",
        ),
        pytest.param(
            "advisor.local",
            "",
            403,
            None,
            id="asesor_403",
        ),
    ],
)
def test_executive_dashboard_respuesta_por_filtros_y_rol(
    username: str,
    query: str,
    expected_status: int,
    expected_filters: DashboardFilters | None,
) -> None:
    service = _SpyDashboardService()
    client = _route_client(service)
    _login(client, username)
    response = client.get(f"/dashboard{query}")
    assert response.status_code == expected_status

    if expected_status == 403:
        assert service.received == []
        return

    assert response.status_code == 200
    assert service.received == [expected_filters]
    assert "Dashboard Ejecutivo" in response.text
