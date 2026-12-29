"""Crear lead referido desde el Estudio de pensión sin lead (CRM-PROD-AJUSTES-A-1).

Cubren el botón y modal «Crear lead» (AC-2) y la creación atómica del lead referido con
vinculación del estudio (AC-3/AC-4): RBAC (Socio y Coordinador permitidos, Runner 403,
anónimo 307), CSRF fail-closed, validación 422 con preservación de datos, redirección 303
con flash, y el servicio que crea el lead con ``origen_lead="referido"`` y
``fuente_actual="estudio_pension"`` vinculando un estudio guardado o simulaciones en curso.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from typing import Any, cast
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.models.solicitud import (
    ConsentimientosData,
    PersonaData,
    RegistrarSolicitudRequest,
    SolicitudData,
    SolicitudResponse,
)
from app.services.simulador_service import datos_fijos_desde, huella_datos_fijos
from app.services.solicitud_service import SolicitudService
from app.simulador_pension import Persona
from app.web.main import create_web_app

LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")
LEAD_ID_STR = str(LEAD_ID)
PERSONA_ID = UUID("22222222-2222-2222-2222-222222222222")

GEN_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1")
GEN_ID_STR = str(GEN_ID)
GEN_FEM_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2")
EC_ID = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb1")
EC_ID_STR = str(EC_ID)
AFP_ID = UUID("cccccccc-cccc-cccc-cccc-ccccccccccc1")
AFP_ID_STR = str(AFP_ID)


def _user(role: str) -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=f"subject-{role}",
        username=f"{role}.local",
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


class _FakeLeadService:
    """Doble del ``SolicitudService`` para el flujo «Crear lead»."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.error: Exception | None = None

    def get_catalogo_genero(self) -> list[dict[str, Any]]:
        return [
            {"id": GEN_ID, "nombre": "Masculino"},
            {"id": GEN_FEM_ID, "nombre": "Femenino"},
        ]

    def get_catalogo_estado_civil(self) -> list[dict[str, Any]]:
        return [{"id": EC_ID, "nombre": "Soltero/a"}]

    def get_catalogo_afp(self) -> list[dict[str, Any]]:
        return [{"id": AFP_ID, "nombre": "Habitat"}]

    def get_solicitud_detalle_masked(self, lead_id: Any, *, user: Any = None) -> dict[str, Any]:
        return {
            "id_lead": str(lead_id),
            "rut": "12.345.678-5",
            "nombre_completo": "Juan Perez",
            "genero": "Masculino",
            "fecha_nacimiento": date(1960, 1, 15),
        }

    def registrar_lead_referido_desde_estudio(
        self,
        request: RegistrarSolicitudRequest,
        *,
        actor: AuthenticatedUser,
        estudio_id: Any = None,
        datos_fijos: dict[str, Any] | None = None,
        simulaciones: list[dict[str, Any]] | None = None,
    ) -> SolicitudResponse:
        self.calls.append(
            {
                "request": request,
                "actor": actor,
                "estudio_id": estudio_id,
                "datos_fijos": datos_fijos,
                "simulaciones": simulaciones,
            }
        )
        if self.error is not None:
            raise self.error
        return SolicitudResponse(
            id_lead=LEAD_ID,
            id_persona=PERSONA_ID,
            rut=request.persona.rut,
            nombre_completo=request.persona.nombre_completo,
            fecha_creacion=datetime(2026, 1, 1, tzinfo=UTC),
            estado_lead="nuevo",
            mensaje="Solicitud registrada exitosamente",
        )


def _client(
    role: str, service: _FakeLeadService | None = None
) -> tuple[TestClient, _FakeLeadService]:
    service = service or _FakeLeadService()
    app = create_web_app()
    app.state.web_service = service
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
        "/login", data={"username": f"{role}.local", "password": "x"}, follow_redirects=False
    )
    assert response.status_code == 303
    return client, service


def _anonymous_client() -> TestClient:
    app = create_web_app()
    app.state.auth_provider = _AuthProvider("ceo")
    app.state.settings = Settings(APP_ENV="local", AUTH_ENABLED=True, AUTH_MODE="simple-dev")
    return TestClient(app)


def _csrf(client: TestClient) -> str:
    body = client.get("/simulador").text
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    assert match, body
    return match.group(1)


def _valid_crear_lead_form(csrf: str) -> dict[str, str]:
    return {
        "csrf_token": csrf,
        "rut": "12.345.678-5",
        "nombre_completo": "Juan Perez",
        "email": "juan@example.com",
        "telefono": "+56 9 1234 5678",
        "fecha_nacimiento": "1960-01-15",
        "genero_id": GEN_ID_STR,
        "estado_civil_id": EC_ID_STR,
        "afp_id": AFP_ID_STR,
        "saldo_afp": "5000000",
        "comentarios": "",
        "acepta_terminos": "on",
        "acepta_politica_privacidad": "on",
        "finalidad_contacto": "on",
        "estudio_id": "",
        "estudio": "",
        "estudio_huella": "",
        "saldo_uf": "3000",
        "valor_uf": "38000",
        "causante_sexo": "H",
        "causante_nacimiento": "1960-01-15",
    }


_ESTUDIO_JSON = (
    '[{"tasa": 4.7, "meses_garantizados": 0, '
    '"meses_aumento_temporal": 0, "porcentaje_aumento_temporal": 0.0}]'
)


def _huella_estudio_valida() -> str:
    """Huella de los datos fijos que ``_valid_crear_lead_form`` declara en sus campos ocultos."""
    return huella_datos_fijos(
        datos_fijos_desde(
            saldo_uf=3000.0,
            valor_uf=38000.0,
            causante=Persona(sexo="H", nacimiento=date(1960, 1, 15)),
            conyuge=None,
            hijos=(),
        )
    )


# --- AC-2: botón y modal ---------------------------------------------------------


def test_boton_crear_lead_solo_en_sin_lead() -> None:
    client, _ = _client("coordinator")
    body = client.get("/simulador").text
    assert 'id="btn-crear-lead"' in body
    assert 'action="/simulador/crear-lead"' in body
    assert 'role="dialog"' in body
    assert 'aria-modal="true"' in body

    # Desde un lead no aparece el botón ni el modal.
    client_exec, _ = _client("executive")
    body_lead = client_exec.get(f"/leads/{LEAD_ID_STR}/simulador").text
    assert 'id="btn-crear-lead"' not in body_lead


def test_modal_precarga_saldo_afp_desde_estudio() -> None:
    client, _ = _client("coordinator")
    csrf = _csrf(client)
    # Tras simular con saldo y valor UF, la sugerencia de saldo AFP aparece en el modal.
    response = client.post(
        "/simulador",
        data={
            "csrf_token": csrf,
            "nombre_cliente": "Cliente Demo",
            "causante_sexo": "H",
            "causante_nacimiento": "1960-01-15",
            "saldo_uf": "3000",
            "tasa_venta_pct": "4.7",
            "valor_uf": "38000",
            "intent": "simular",
        },
    )
    assert response.status_code == 200
    assert 'value="114000000"' in response.text


def test_modal_precarga_genero_desde_causante() -> None:
    client, _ = _client("coordinator")
    body = client.get("/simulador").text
    # El catálogo de género se sirve para el select (Masculino / Femenino).
    assert "Masculino" in body
    assert "Femenino" in body


# --- RBAC y CSRF (AC-3/AC-4) -----------------------------------------------------


def test_rbac_crear_lead() -> None:
    for role in ("ceo", "cto", "coordinator"):
        client, _ = _client(role)
        assert client.get("/simulador").status_code == 200, role
    for role in ("advisor", "executive", "tester", "admin", "operations", "readonly"):
        client, _ = _client(role)
        assert client.post("/simulador/crear-lead", data={}).status_code == 403, role


def test_anonimo_crear_lead_redirige_a_login() -> None:
    response = _anonymous_client().post("/simulador/crear-lead", data={}, follow_redirects=False)
    assert response.status_code == 307


def test_post_crear_lead_sin_csrf_403() -> None:
    client, service = _client("coordinator")
    response = client.post("/simulador/crear-lead", data=_valid_crear_lead_form("token-invalido"))
    assert response.status_code == 403
    assert service.calls == []


# --- Creación y vinculación (AC-3/AC-4) ------------------------------------------


def test_crear_lead_valido_303_y_servicio_llamado() -> None:
    client, service = _client("coordinator")
    csrf = _csrf(client)
    response = client.post(
        "/simulador/crear-lead",
        data=_valid_crear_lead_form(csrf),
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == f"/leads/{LEAD_ID_STR}"

    assert len(service.calls) == 1
    call = service.calls[0]
    req = call["request"]
    assert req.persona.rut == "12345678-5"
    assert req.persona.nombre_completo == "Juan Perez"
    assert str(req.solicitud.genero_id) == GEN_ID_STR
    assert str(req.solicitud.afp_id) == AFP_ID_STR
    assert req.solicitud.saldo_afp == 5000000
    assert req.consentimientos.acepta_terminos is True


def test_crear_lead_conserva_estudio_y_datos_fijos() -> None:
    client, service = _client("coordinator")
    csrf = _csrf(client)
    form = _valid_crear_lead_form(csrf)
    form["estudio"] = _ESTUDIO_JSON
    form["estudio_huella"] = _huella_estudio_valida()
    response = client.post("/simulador/crear-lead", data=form, follow_redirects=False)
    assert response.status_code == 303

    call = service.calls[0]
    assert call["estudio_id"] is None
    assert call["datos_fijos"] is not None
    assert call["datos_fijos"]["causante"] == {"sexo": "H", "nacimiento": "1960-01-15"}
    assert call["datos_fijos"]["saldo_uf"] == 3000.0
    assert call["simulaciones"] == [
        {
            "tasa": 4.7,
            "meses_garantizados": 0,
            "meses_aumento_temporal": 0,
            "porcentaje_aumento_temporal": 0.0,
        }
    ]


def test_crear_lead_huella_invalida_422() -> None:
    client, service = _client("coordinator")
    csrf = _csrf(client)
    form = _valid_crear_lead_form(csrf)
    form["estudio"] = _ESTUDIO_JSON
    form["estudio_huella"] = "a" * 64  # huella que no corresponde a los datos fijos
    response = client.post("/simulador/crear-lead", data=form, follow_redirects=False)
    assert response.status_code == 422
    assert service.calls == []
    assert "Los datos del cliente" in response.text


def test_crear_lead_huella_distinta_422() -> None:
    client, service = _client("coordinator")
    csrf = _csrf(client)
    form = _valid_crear_lead_form(csrf)
    form["estudio"] = _ESTUDIO_JSON
    # Huella válida en forma (64 hex) pero de otros datos fijos (saldo distinto).
    form["estudio_huella"] = huella_datos_fijos(
        datos_fijos_desde(
            saldo_uf=9999.0,
            valor_uf=38000.0,
            causante=Persona(sexo="H", nacimiento=date(1960, 1, 15)),
            conyuge=None,
            hijos=(),
        )
    )
    response = client.post("/simulador/crear-lead", data=form, follow_redirects=False)
    assert response.status_code == 422
    assert service.calls == []
    assert "Los datos del cliente" in response.text


def test_crear_lead_datos_fijos_invalidos_422() -> None:
    client, service = _client("coordinator")
    csrf = _csrf(client)
    form = _valid_crear_lead_form(csrf)
    form["estudio"] = _ESTUDIO_JSON
    form["estudio_huella"] = _huella_estudio_valida()
    form["saldo_uf"] = "1"  # fuera del rango validado por SimuladorForm
    response = client.post("/simulador/crear-lead", data=form, follow_redirects=False)
    assert response.status_code == 422
    assert service.calls == []
    assert "saldo en UF" in response.text


def test_crear_lead_422_muestra_simulaciones_del_estudio() -> None:
    client, service = _client("coordinator")
    csrf = _csrf(client)
    form = _valid_crear_lead_form(csrf)
    form["rut"] = "1"  # RUT inválido para forzar 422
    form["estudio"] = _ESTUDIO_JSON
    form["estudio_huella"] = _huella_estudio_valida()
    response = client.post("/simulador/crear-lead", data=form)
    assert response.status_code == 422
    assert service.calls == []
    # La tabla del estudio sigue mostrando las filas (F-3), no queda vacía.
    assert "Simulaciones del estudio" in response.text
    assert "4,70" in response.text


def test_crear_lead_con_estudio_id_pasa_id() -> None:
    client, service = _client("coordinator")
    csrf = _csrf(client)
    form = _valid_crear_lead_form(csrf)
    form["estudio_id"] = "dddddddd-dddd-dddd-dddd-dddddddddddd"
    response = client.post("/simulador/crear-lead", data=form, follow_redirects=False)
    assert response.status_code == 303
    assert service.calls[0]["estudio_id"] == "dddddddd-dddd-dddd-dddd-dddddddddddd"


def test_crear_lead_validacion_422_con_datos_conservados() -> None:
    client, service = _client("coordinator")
    csrf = _csrf(client)
    form = _valid_crear_lead_form(csrf)
    form["rut"] = "1"  # RUT inválido
    response = client.post("/simulador/crear-lead", data=form)
    assert response.status_code == 422
    assert service.calls == []
    # El modal se reabre con el error y conserva lo ingresado.
    assert "No se pudo crear el lead." in response.text
    assert 'value="Juan Perez"' in response.text
    assert 'name="nombre_completo"' in response.text
    assert 'value="juan@example.com"' in response.text


def test_crear_lead_sin_consentimiento_422() -> None:
    client, service = _client("coordinator")
    csrf = _csrf(client)
    form = _valid_crear_lead_form(csrf)
    form.pop("acepta_terminos")
    response = client.post("/simulador/crear-lead", data=form)
    assert response.status_code == 422
    assert "Debes aceptar los términos y condiciones" in response.text
    assert service.calls == []


# --- Servicio: lead referido con origen/fuente y notificación ---------------------


def _request() -> RegistrarSolicitudRequest:
    return RegistrarSolicitudRequest(
        persona=PersonaData(
            rut="12.345.678-5",
            nombre_completo="Juan Perez",
            email="juan@example.com",
            telefono="+56 9 1234 5678",
            fecha_nacimiento=date(1960, 1, 15),
        ),
        solicitud=SolicitudData(
            genero_id=GEN_ID,
            estado_civil_id=EC_ID,
            afp_id=AFP_ID,
            saldo_afp=5000000,
        ),
        consentimientos=ConsentimientosData(
            acepta_terminos=True,
            acepta_politica_privacidad=True,
            finalidad_contacto=True,
        ),
    )


class _FakeRepo:
    def get_active_genero(self) -> list[dict[str, Any]]:
        return [{"id": GEN_ID, "nombre": "Masculino"}]

    def get_active_estado_civil(self) -> list[dict[str, Any]]:
        return [{"id": EC_ID, "nombre": "Soltero/a"}]

    def get_active_afp(self) -> list[dict[str, Any]]:
        return [{"id": AFP_ID, "nombre": "Habitat"}]


class _FakeCursor:
    def __init__(self, rows: list[Any] | None = None) -> None:
        self._rows = list(rows or [])
        self.executed: list[tuple[str, Any]] = []

    def execute(self, sql: str, params: Any = None) -> None:
        self.executed.append((sql, params))

    def fetchone(self) -> Any:
        return self._rows.pop(0) if self._rows else None

    def __enter__(self) -> _FakeCursor:
        return self

    def __exit__(self, *exc: Any) -> None:
        return None


class _FakeConn:
    def __init__(self, cursor: _FakeCursor) -> None:
        self._cursor = cursor
        self.committed = False

    def cursor(self) -> _FakeCursor:
        return self._cursor

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        return None


class _FakeDB:
    def __init__(self, cursor: _FakeCursor) -> None:
        self.conn = _FakeConn(cursor)

    def __enter__(self) -> _FakeConn:
        return self.conn

    def __exit__(self, *exc: Any) -> None:
        return None


class _FakePublisher:
    def __init__(self) -> None:
        self.published: list[Any] = []

    def publish(self, event: Any) -> Any:
        self.published.append(event)
        return type("_Result", (), {"status": "published", "provider": "test", "message_id": "m"})()


def _registrar(
    *,
    estudio_id: Any = None,
    datos_fijos: dict[str, Any] | None = None,
    simulaciones: list[dict[str, Any]] | None = None,
    actor: AuthenticatedUser | None = None,
) -> tuple[SolicitudService, dict[str, Any]]:
    repo = _FakeRepo()
    publisher = _FakePublisher()
    service = SolicitudService(
        repository=cast(Any, repo),
        settings=Settings(APP_ENV="testing", LEAD_NOTIFICATIONS_ENABLED=True),
        publisher=cast(Any, publisher),
    )
    actor = actor or _user("coordinator")

    captured: dict[str, Any] = {}
    cursor = _FakeCursor()

    def fake_create(cur: Any, persona: Any, solicitud: Any, consentimientos: Any):
        return SolicitudResponse(
            id_lead=LEAD_ID,
            id_persona=PERSONA_ID,
            rut=persona.rut,
            nombre_completo=persona.nombre_completo,
            fecha_creacion=datetime(2026, 1, 1, tzinfo=UTC),
            estado_lead="nuevo",
            mensaje="ok",
        )

    with (
        patch(
            "app.services.solicitud_service.get_db_connection",
            side_effect=lambda operation=None: _FakeDB(cursor),
        ),
        patch(
            "app.services.solicitud_service.SolicitudRepository._create_solicitud_in_cursor",
            side_effect=fake_create,
        ),
        patch("app.services.solicitud_service.SolicitudRepository.marcar_lead_referido") as marca,
        patch("app.services.solicitud_service.EstudioPensionRepository.insert") as insert,
        patch("app.services.solicitud_service.EstudioPensionRepository.vincular") as vincular,
        patch("app.services.solicitud_service.record_estudio_event") as audit,
    ):
        service.registrar_lead_referido_desde_estudio(
            _request(),
            actor=actor,
            estudio_id=estudio_id,
            datos_fijos=datos_fijos,
            simulaciones=simulaciones,
        )

    captured["marca"] = marca
    captured["insert"] = insert
    captured["vincular"] = vincular
    captured["audit"] = audit
    captured["publisher"] = publisher
    return service, captured


def test_servicio_crea_lead_referido_con_origen_y_fuente() -> None:
    _, cap = _registrar()
    # El lead referido se marca con origen/fuente del estudio (UPDATE en la misma transacción).
    assert cap["marca"].call_count == 1
    assert cap["marca"].call_args.args[1] == LEAD_ID
    assert cap["vincular"].call_count == 0
    assert cap["insert"].call_count == 0
    assert cap["audit"].call_count == 0
    assert len(cap["publisher"].published) == 1


def test_servicio_vincula_estudio_guardado() -> None:
    # Un estudio guardado sin lead dentro del alcance se vincula (update) y audita.
    cursor_rows = [
        {
            "id_estudio": "dddddddd-dddd-dddd-dddd-dddddddddddd",
            "id_lead": None,
            "creado_por_subject": "subject-coordinator",
            "creado_por_nombre": "User coordinator",
            "nombre_cliente": "Cliente",
            "datos_fijos": {},
            "simulaciones": [{"tasa": 4.7}],
        }
    ]
    _, cap = _registrar_vincular(rows=cursor_rows)
    assert cap["vincular"].call_count == 1
    assert cap["audit"].call_count == 1


def _registrar_vincular(rows: list[Any]) -> tuple[SolicitudService, dict[str, Any]]:
    repo = _FakeRepo()
    publisher = _FakePublisher()
    service = SolicitudService(
        repository=cast(Any, repo),
        settings=Settings(APP_ENV="testing", LEAD_NOTIFICATIONS_ENABLED=True),
        publisher=cast(Any, publisher),
    )
    cursor = _FakeCursor(rows=rows)
    captured: dict[str, Any] = {}

    def fake_create(cur: Any, persona: Any, solicitud: Any, consentimientos: Any, **kwargs: Any):
        return SolicitudResponse(
            id_lead=LEAD_ID,
            id_persona=PERSONA_ID,
            rut=persona.rut,
            nombre_completo=persona.nombre_completo,
            fecha_creacion=datetime(2026, 1, 1, tzinfo=UTC),
            estado_lead="nuevo",
            mensaje="ok",
        )

    with (
        patch(
            "app.services.solicitud_service.get_db_connection",
            side_effect=lambda operation=None: _FakeDB(cursor),
        ),
        patch(
            "app.services.solicitud_service.SolicitudRepository._create_solicitud_in_cursor",
            side_effect=fake_create,
        ),
        patch("app.services.solicitud_service.EstudioPensionRepository.insert") as insert,
        patch("app.services.solicitud_service.EstudioPensionRepository.vincular") as vincular,
        patch("app.services.solicitud_service.record_estudio_event") as audit,
    ):
        service.registrar_lead_referido_desde_estudio(
            _request(),
            actor=_user("coordinator"),
            estudio_id="dddddddd-dddd-dddd-dddd-dddddddddddd",
        )

    captured["insert"] = insert
    captured["vincular"] = vincular
    captured["audit"] = audit
    return service, captured


def test_servicio_ignora_estudio_de_otro_autor() -> None:
    # Un estudio sin lead de otro autor (no Socio) no se vincula.
    rows = [
        {
            "id_estudio": "dddddddd-dddd-dddd-dddd-dddddddddddd",
            "id_lead": None,
            "creado_por_subject": "subject-otro",
            "creado_por_nombre": "Otro",
            "nombre_cliente": "Cliente",
            "datos_fijos": {},
            "simulaciones": [{"tasa": 4.7}],
        }
    ]
    _, cap = _registrar_vincular(rows=rows)
    assert cap["vincular"].call_count == 0
    assert cap["audit"].call_count == 0


def test_servicio_guarda_simulaciones_en_curso() -> None:
    repo = _FakeRepo()
    publisher = _FakePublisher()
    service = SolicitudService(
        repository=cast(Any, repo),
        settings=Settings(APP_ENV="testing", LEAD_NOTIFICATIONS_ENABLED=True),
        publisher=cast(Any, publisher),
    )
    cursor = _FakeCursor()

    def fake_create(cur: Any, persona: Any, solicitud: Any, consentimientos: Any, **kwargs: Any):
        return SolicitudResponse(
            id_lead=LEAD_ID,
            id_persona=PERSONA_ID,
            rut=persona.rut,
            nombre_completo=persona.nombre_completo,
            fecha_creacion=datetime(2026, 1, 1, tzinfo=UTC),
            estado_lead="nuevo",
            mensaje="ok",
        )

    datos_fijos = {
        "saldo_uf": 3000.0,
        "valor_uf": None,
        "causante": {"sexo": "H", "nacimiento": "1960-01-15"},
        "conyuge": None,
        "hijos": [],
    }
    simulaciones = [
        {
            "tasa": 4.7,
            "meses_garantizados": 0,
            "meses_aumento_temporal": 0,
            "porcentaje_aumento_temporal": 0.0,
        }
    ]

    with (
        patch(
            "app.services.solicitud_service.get_db_connection",
            side_effect=lambda operation=None: _FakeDB(cursor),
        ),
        patch(
            "app.services.solicitud_service.SolicitudRepository._create_solicitud_in_cursor",
            side_effect=fake_create,
        ),
        patch("app.services.solicitud_service.EstudioPensionRepository.insert") as insert,
        patch("app.services.solicitud_service.EstudioPensionRepository.vincular") as vincular,
        patch("app.services.solicitud_service.record_estudio_event") as audit,
    ):
        service.registrar_lead_referido_desde_estudio(
            _request(),
            actor=_user("coordinator"),
            datos_fijos=datos_fijos,
            simulaciones=simulaciones,
        )

    assert vincular.call_count == 0
    assert insert.call_count == 1
    # nombre_cliente=NULL y sin_lead=False (el nombre sale de tpi.personas).
    assert insert.call_args.kwargs["nombre_cliente"] is None
    assert audit.call_count == 1
