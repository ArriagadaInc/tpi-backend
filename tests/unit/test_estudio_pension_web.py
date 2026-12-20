"""Pruebas web (sin base de datos) del estudio de pensión (CRM-SIM-3-ESTUDIO-PENSION).

Verifican los intents nuevos (agregar, eliminar, limpiar, guardar), la huella de datos fijos
(AC-3), el límite de 10 filas y el rechazo de duplicados (AC-1), la renta temporal diferida
(AC-1) y el PDF del estudio con varias filas (AC-6). El guardado usa un servicio falso.
"""

from __future__ import annotations

import html
import json
import re
from datetime import UTC, date, datetime
from typing import Any, cast
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.services.solicitud_service import SolicitudService
from app.web.main import create_web_app

LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")
LEAD_ID_STR = str(LEAD_ID)


def _row() -> dict[str, Any]:
    return {
        "id_lead": LEAD_ID_STR,
        "rut": "12.345.678-5",
        "nombre_completo": "Juan Perez",
        "email": "juan@example.com",
        "telefono": "+56 9 1234 5678",
        "fecha_nacimiento": date(1960, 1, 15),
        "genero": "Masculino",
        "estado_civil": "Casado",
        "afp": "Habitat",
        "saldo_afp": 1000000,
        "comentarios": "Solicitud original.",
        "estado_lead": "en_seguimiento",
        "created_at": datetime(2026, 9, 1, 10, 0, tzinfo=UTC),
        "id_asesor": None,
        "asesor_nombre": None,
    }


class _Repo:
    def __init__(self) -> None:
        self.row: dict[str, Any] | None = _row()

    def get_solicitud_by_id(self, id_lead: Any) -> dict[str, Any] | None:
        return dict(self.row) if self.row is not None else None

    def get_crm_estado_lead_options(self) -> list[str]:
        return ["nuevo", "en_seguimiento", "cerrado", "asignado"]

    def get_lead_assignment_events(self, id_lead: Any) -> list[dict[str, Any]]:
        return []

    def get_lead_state_change_events(self, id_lead: Any) -> list[dict[str, Any]]:
        return []

    def get_lead_simulation_events(self, id_lead: Any) -> list[dict[str, Any]]:
        return []

    def get_asesores_disponibles_para_asignacion(self) -> list[dict[str, Any]]:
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


class _FakeEstudioService:
    def __init__(self) -> None:
        self.saved: list[dict[str, Any]] = []
        self.studies: dict[str, dict[str, Any]] = {}

    def listar_por_lead(self, id_lead: Any) -> list[dict[str, Any]]:
        return [
            {
                "id_estudio": eid,
                "creado_por_subject": "subject-ceo",
                "creado_por_nombre": "Socio Demo",
                "updated_at": datetime(2026, 12, 1, 10, 0),
                "n_simulaciones": 1,
            }
            for eid in self.studies
        ]

    def listar_sin_lead(self, *, autor_subject=None, incluir_todos=False) -> list[dict[str, Any]]:
        return [
            {
                "id_estudio": eid,
                "creado_por_subject": "subject-ceo",
                "creado_por_nombre": "Socio Demo",
                "nombre_cliente": "Cliente Uno",
                "updated_at": datetime(2026, 12, 1, 10, 0),
                "n_simulaciones": 1,
            }
            for eid in self.studies
        ]

    def obtener(self, id_estudio: Any) -> dict[str, Any] | None:
        return self.studies.get(str(id_estudio))

    def guardar(self, **kwargs: Any) -> tuple[dict[str, Any], str | None]:
        self.saved.append(kwargs)
        eid = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        self.studies[eid] = {
            "id_estudio": eid,
            "id_lead": kwargs.get("id_lead"),
            "creado_por_subject": kwargs["actor"].subject,
            "creado_por_nombre": kwargs["actor"].display_name,
            "nombre_cliente": kwargs.get("nombre_cliente"),
            "datos_fijos": kwargs["datos_fijos"],
            "simulaciones": kwargs["simulaciones"],
            "updated_at": datetime(2026, 12, 1, 10, 0),
        }
        return self.studies[eid], None

    def eliminar(self, id_estudio: Any) -> None:
        self.studies.pop(str(id_estudio), None)


def _client(role: str = "executive") -> tuple[TestClient, _FakeEstudioService]:
    service = SolicitudService(repository=cast(Any, _Repo()))
    estudio_service = _FakeEstudioService()
    app = create_web_app()
    app.state.web_service = service
    app.state.estudio_pension_service = estudio_service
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
    return client, estudio_service


def _csrf(client: TestClient) -> str:
    body = client.get(f"/leads/{LEAD_ID_STR}/simulador").text
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    assert match, body
    return match.group(1)


def _csrf_sin(client: TestClient) -> str:
    body = client.get("/simulador").text
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    assert match, body
    return match.group(1)


def _form(csrf: str, **kwargs: Any) -> dict[str, str]:
    data: dict[str, str] = {
        "csrf_token": csrf,
        "saldo_uf": "3000",
        "tasa_venta_pct": "4.7",
        "valor_uf": "",
        "meses_garantizados": "0",
        "meses_aumento_temporal": "0",
        "porcentaje_aumento_temporal": "0",
        "anios_diferidos": "0",
        "porcentaje_rvd": "100",
        "estudio": "[]",
        "estudio_huella": "",
        "estudio_id": "",
    }
    data.update(kwargs)
    return data


def _huella(client: TestClient, csrf: str, **kwargs: Any) -> str:
    """Obtiene la huella que emite el servidor tras un «agregar» válido."""
    body = client.post(
        f"/leads/{LEAD_ID_STR}/simulador", data=_form(csrf, intent="agregar", **kwargs)
    ).text
    match = re.search(r'name="estudio_huella" value="([^"]+)"', body)
    assert match, body
    return match.group(1)


def _estudio_json(client: TestClient, csrf: str, **kwargs: Any) -> str:
    body = client.post(
        f"/leads/{LEAD_ID_STR}/simulador", data=_form(csrf, intent="agregar", **kwargs)
    ).text
    match = re.search(r'name="estudio" value="([^"]*)"', body)
    assert match, body
    return html.unescape(match.group(1))


# --- Agregar (AC-1) -------------------------------------------------------------


def test_agregar_muestra_fila_y_resultado() -> None:
    client, _ = _client()
    csrf = _csrf(client)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador", data=_form(csrf, intent="agregar")
        )
    assert response.status_code == 200
    assert "Opción I" in response.text
    assert "Simulaciones del estudio" in response.text
    assert "Agregar al estudio de pensión" in response.text


def test_agregar_duplicada_422() -> None:
    client, _ = _client()
    csrf = _csrf(client)
    estudio = _estudio_json(client, csrf)
    huella = _huella(client, csrf)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(csrf, intent="agregar", estudio=estudio, estudio_huella=huella),
        )
    assert response.status_code == 422
    assert "ya está en el estudio" in response.text


def test_agregar_undecima_422() -> None:
    client, _ = _client()
    csrf = _csrf(client)
    # 10 filas con tasas distintas.
    filas = [
        {
            "tasa": 3.0 + i * 0.4,
            "meses_garantizados": 0,
            "meses_aumento_temporal": 0,
            "porcentaje_aumento_temporal": 0.0,
        }
        for i in range(10)
    ]
    estudio = json.dumps(filas)
    huella = _huella(client, csrf)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(
                csrf,
                intent="agregar",
                tasa_venta_pct="7.0",
                estudio=estudio,
                estudio_huella=huella,
            ),
        )
    assert response.status_code == 422
    assert "hasta 10 simulaciones" in response.text


def test_agregar_rvd_422() -> None:
    client, _ = _client()
    csrf = _csrf(client)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(csrf, intent="agregar", anios_diferidos="1", saldo_uf="2000"),
        )
    assert response.status_code == 422
    assert "no se puede agregar al estudio" in response.text


# --- Eliminar / limpiar (AC-2) ---------------------------------------------------


def test_eliminar_y_limpiar() -> None:
    client, _ = _client()
    csrf = _csrf(client)
    estudio = _estudio_json(client, csrf)
    huella = _huella(client, csrf)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(csrf, intent="eliminar", fila="1", estudio=estudio, estudio_huella=huella),
        )
    assert response.status_code == 200
    assert "Simulaciones del estudio" not in response.text

    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(csrf, intent="limpiar", estudio=estudio, estudio_huella=huella),
        )
    assert response.status_code == 200
    assert "Simulaciones del estudio" not in response.text


def test_eliminar_fila_inexistente_422() -> None:
    client, _ = _client()
    csrf = _csrf(client)
    estudio = _estudio_json(client, csrf)
    huella = _huella(client, csrf)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(csrf, intent="eliminar", fila="5", estudio=estudio, estudio_huella=huella),
        )
    assert response.status_code == 422
    assert "no existe en el estudio" in response.text


# --- Datos fijos y huella (AC-3) -------------------------------------------------


def test_cambio_datos_fijos_422() -> None:
    client, _ = _client()
    csrf = _csrf(client)
    estudio = _estudio_json(client, csrf)
    huella = _huella(client, csrf)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(
                csrf, intent="agregar", saldo_uf="4000", estudio=estudio, estudio_huella=huella
            ),
        )
    assert response.status_code == 422
    assert "no se pueden cambiar con un estudio en curso" in response.text


def test_estudio_malformado_422() -> None:
    client, _ = _client()
    csrf = _csrf(client)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(csrf, intent="agregar", estudio="no es json"),
        )
    assert response.status_code == 422
    assert "El estudio de pensión no es válido" in response.text


# --- Guardar (AC-8) ---------------------------------------------------------------


def test_guardar_con_filas() -> None:
    client, estudio_service = _client()
    csrf = _csrf(client)
    estudio = _estudio_json(client, csrf)
    huella = _huella(client, csrf)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(csrf, intent="guardar", estudio=estudio, estudio_huella=huella),
        )
    assert response.status_code == 200
    assert "Estudio de pensión guardado." in response.text
    assert len(estudio_service.saved) == 1
    assert estudio_service.saved[0]["id_lead"] == LEAD_ID_STR


def test_guardar_estudio_vacio_422() -> None:
    client, estudio_service = _client()
    csrf = _csrf(client)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador", data=_form(csrf, intent="guardar")
        )
    assert response.status_code == 422
    assert "Agrega al menos una simulación" in response.text
    assert estudio_service.saved == []


# --- PDF del estudio (AC-6, AC-7) -------------------------------------------------


def test_descargar_estudio_pdf_varias_filas() -> None:
    client, _ = _client()
    csrf = _csrf(client)
    estudio = _estudio_json(client, csrf)
    huella = _huella(client, csrf)
    # Agregar una segunda fila con garantía.
    filas = json.loads(estudio)
    filas.append(
        {
            "tasa": 4.7,
            "meses_garantizados": 120,
            "meses_aumento_temporal": 0,
            "porcentaje_aumento_temporal": 0.0,
        }
    )
    estudio = json.dumps(filas)
    with patch("app.services.simulador_service.record_simulacion_events_multi") as audit:
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(csrf, intent="descargar_pdf", estudio=estudio, estudio_huella=huella),
        )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    audit.assert_called_once()


def test_csrf_invalido_403() -> None:
    client, _ = _client()
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador", data=_form("token-invalido", intent="agregar")
        )
    assert response.status_code == 403


# --- Abrir estudio (AC-9) --------------------------------------------------------


def _estudio_guardado(estudio_service: _FakeEstudioService) -> str:
    eid = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
    estudio_service.studies[eid] = {
        "id_estudio": eid,
        "id_lead": LEAD_ID_STR,
        "creado_por_subject": "subject-ceo",
        "creado_por_nombre": "Socio Demo",
        "nombre_cliente": None,
        "datos_fijos": {
            "saldo_uf": 3000.0,
            "valor_uf": None,
            "causante": {"sexo": "H", "nacimiento": "1960-01-15"},
            "conyuge": None,
            "hijos": [],
        },
        "simulaciones": [
            {
                "tasa": 4.7,
                "meses_garantizados": 0,
                "meses_aumento_temporal": 0,
                "porcentaje_aumento_temporal": 0.0,
            }
        ],
        "updated_at": datetime(2026, 12, 1, 10, 0),
    }
    return eid


def test_abrir_estudio_precarga_y_muestra_filas() -> None:
    client, estudio_service = _client()
    eid = _estudio_guardado(estudio_service)
    response = client.get(f"/leads/{LEAD_ID_STR}/simulador?estudio={eid}")
    assert response.status_code == 200
    assert "Simulaciones del estudio" in response.text
    assert 'name="estudio_id" value="' + eid + '"' in response.text


def test_abrir_estudio_inexistente_404() -> None:
    client, _ = _client()
    response = client.get(
        f"/leads/{LEAD_ID_STR}/simulador?estudio=cccccccc-cccc-cccc-cccc-cccccccccccc"
    )
    assert response.status_code == 404
    assert "No encontramos el estudio de pensión solicitado." in response.text


def test_abrir_estudio_de_otro_lead_404() -> None:
    client, estudio_service = _client()
    eid = _estudio_guardado(estudio_service)
    estudio_service.studies[eid]["id_lead"] = str(UUID("99999999-9999-9999-9999-999999999999"))
    response = client.get(f"/leads/{LEAD_ID_STR}/simulador?estudio={eid}")
    assert response.status_code == 404


def test_eliminar_estudio_no_autor_403() -> None:
    client, estudio_service = _client("executive")
    eid = _estudio_guardado(estudio_service)
    estudio_service.studies[eid]["creado_por_subject"] = "subject-ceo"
    csrf = _csrf(client)
    response = client.post(
        f"/leads/{LEAD_ID_STR}/simulador/estudios/{eid}/eliminar",
        data={"csrf_token": csrf},
    )
    assert response.status_code == 403
    assert eid in estudio_service.studies


def test_eliminar_estudio_de_otro_lead_404() -> None:
    # Visibilidad primero: un estudio de otro lead no es visible y responde 404 (no 403),
    # sin revelar que el id existe (AC-9/AC-10, R2).
    client, estudio_service = _client("executive")
    eid = _estudio_guardado(estudio_service)
    estudio_service.studies[eid]["id_lead"] = str(UUID("99999999-9999-9999-9999-999999999999"))
    csrf = _csrf(client)
    response = client.post(
        f"/leads/{LEAD_ID_STR}/simulador/estudios/{eid}/eliminar",
        data={"csrf_token": csrf},
    )
    assert response.status_code == 404
    assert eid in estudio_service.studies


def test_eliminar_estudio_sin_lead_ajeno_404() -> None:
    # Un Coordinador (no Socio) que no es autor de un estudio sin lead ajeno recibe 404,
    # no 403 (visibilidad antes que permiso, R2).
    client, estudio_service = _client("coordinator")
    eid = _estudio_guardado(estudio_service)
    estudio_service.studies[eid]["id_lead"] = None
    estudio_service.studies[eid]["creado_por_subject"] = "subject-ceo"
    csrf = _csrf_sin(client)
    response = client.post(
        f"/simulador/estudios/{eid}/eliminar",
        data={"csrf_token": csrf},
    )
    assert response.status_code == 404
    assert eid in estudio_service.studies


def test_eliminar_estudio_lead_fuera_de_alcance_404() -> None:
    # Desde un lead, eliminar aplica el mismo alcance que abrir/listar/guardar: un lead
    # fuera de la cartera responde 404 sin tocar el estudio (AC-11, R3).
    client, estudio_service = _client("executive")
    eid = _estudio_guardado(estudio_service)
    csrf = _csrf(client)
    with patch.object(SolicitudService, "get_solicitud_detalle_masked", return_value=None):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador/estudios/{eid}/eliminar",
            data={"csrf_token": csrf},
        )
    assert response.status_code == 404
    assert eid in estudio_service.studies


# --- Lista y eliminar (AC-9, AC-10) ----------------------------------------------


def test_estudios_guardados_lista() -> None:
    client, estudio_service = _client("ceo")
    _estudio_guardado(estudio_service)
    response = client.get("/simulador/estudios")
    assert response.status_code == 200
    assert "Estudios de pensión" in response.text


def test_estudios_guardados_barra_superior_segun_rol() -> None:
    # AC-6 (CRM-UI-2): «Estudios guardados» muestra la misma barra superior que el resto:
    # «Dashboard Ejecutivo» solo para quien tiene acceso (ceo) y el distintivo del ambiente
    # siempre. El coordinador puede abrir la página pero no ve el enlace del dashboard.
    ceo, estudio_service = _client("ceo")
    _estudio_guardado(estudio_service)
    body = ceo.get("/simulador/estudios").text
    assert 'href="/dashboard"' in body
    assert "Dashboard Ejecutivo" in body
    assert "Ambiente Pruebas" in body

    coordinador, estudio_service = _client("coordinator")
    _estudio_guardado(estudio_service)
    body = coordinador.get("/simulador/estudios").text
    assert 'href="/dashboard"' not in body
    assert "Dashboard Ejecutivo" not in body
    assert "Ambiente Pruebas" in body


def test_eliminar_estudio_guardado() -> None:
    client, estudio_service = _client("ceo")
    eid = _estudio_guardado(estudio_service)
    csrf = _csrf(client)
    response = client.post(
        f"/leads/{LEAD_ID_STR}/simulador/estudios/{eid}/eliminar",
        data={"csrf_token": csrf},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert eid not in estudio_service.studies


# --- Rework AC-15 (hallazgos F1, F3, F4, F5, F6) -------------------------------


def _campos_estudio(body: str) -> dict[str, str]:
    """Extrae los campos ocultos del estudio desde el HTML renderizado."""
    campos: dict[str, str] = {}
    for campo in ("estudio", "estudio_huella", "estudio_id"):
        match = re.search(rf'name="{campo}" value="([^"]*)"', body)
        campos[campo] = html.unescape(match.group(1)) if match else ""
    return campos


def test_limpiar_con_datos_fijos_cambiados_200() -> None:
    # F1: «Limpiar estudio» no valida la huella de datos fijos: vacía el estudio y conserva
    # lo escrito en el formulario (saldo cambiado incluido).
    client, _ = _client()
    csrf = _csrf(client)
    estudio = _estudio_json(client, csrf)
    huella = _huella(client, csrf)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(
                csrf, intent="limpiar", saldo_uf="4000", estudio=estudio, estudio_huella=huella
            ),
        )
    assert response.status_code == 200
    assert "Simulaciones del estudio" not in response.text
    assert 'name="saldo_uf" value="4000"' in response.text


def test_intents_de_estudio_con_tasa_vacia() -> None:
    # F5: la tasa de venta no es dato fijo; con un estudio en curso, eliminar, limpiar,
    # guardar y descargar_pdf no la exigen (recalculan por fila).
    client, estudio_service = _client()
    csrf = _csrf(client)
    for intent, extra in [
        ("eliminar", {"fila": "1"}),
        ("limpiar", {}),
        ("guardar", {}),
        ("descargar_pdf", {}),
    ]:
        estudio = _estudio_json(client, csrf)
        huella = _huella(client, csrf)
        with patch("app.services.simulador_service.record_simulacion_event"):
            with patch("app.services.simulador_service.record_simulacion_events_multi"):
                response = client.post(
                    f"/leads/{LEAD_ID_STR}/simulador",
                    data=_form(
                        csrf,
                        intent=intent,
                        tasa_venta_pct="",
                        estudio=estudio,
                        estudio_huella=huella,
                        **extra,
                    ),
                )
        assert response.status_code == 200, f"{intent} con tasa vacía debe responder 200"
    assert len(estudio_service.saved) == 1


def test_simular_y_agregar_exigen_tasa() -> None:
    # F5 (contraprueba): «simular» y «agregar» siguen exigiendo la tasa.
    client, _ = _client()
    csrf = _csrf(client)
    for intent in ("simular", "agregar"):
        with patch("app.services.simulador_service.record_simulacion_event"):
            response = client.post(
                f"/leads/{LEAD_ID_STR}/simulador",
                data=_form(csrf, intent=intent, tasa_venta_pct=""),
            )
        assert response.status_code == 422, f"{intent} sin tasa debe responder 422"


def test_agregar_sobre_estudio_guardado_marca_no_guardado() -> None:
    # F3: al abrir un estudio guardado el aviso de salida está apagado; al agregar una fila
    # sobre ese estudio se enciende (hay cambios sin guardar).
    client, estudio_service = _client()
    eid = _estudio_guardado(estudio_service)
    body = client.get(f"/leads/{LEAD_ID_STR}/simulador?estudio={eid}").text
    assert 'data-estudio-no-guardado="1"' not in body
    campos = _campos_estudio(body)
    assert campos["estudio_id"] == eid
    csrf = _csrf(client)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(
                csrf,
                intent="agregar",
                tasa_venta_pct="5.0",
                estudio=campos["estudio"],
                estudio_huella=campos["estudio_huella"],
                estudio_id=eid,
            ),
        )
    assert response.status_code == 200
    assert 'data-estudio-no-guardado="1"' in response.text


def test_guardar_apaga_no_guardado() -> None:
    # F3: tras guardar, el estudio queda vinculado y el aviso de salida se apaga.
    client, _ = _client()
    csrf = _csrf(client)
    estudio = _estudio_json(client, csrf)
    huella = _huella(client, csrf)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(csrf, intent="guardar", estudio=estudio, estudio_huella=huella),
        )
    assert response.status_code == 200
    assert 'data-estudio-no-guardado="1"' not in response.text
    assert 'name="estudio_id" value="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"' in response.text


def test_encabezado_sin_lead_enlaza_estudios_guardados() -> None:
    # F4: el encabezado del estudio sin lead enlaza a «Estudios guardados».
    client, _ = _client("coordinator")
    response = client.get("/simulador")
    assert response.status_code == 200
    assert 'href="/simulador/estudios"' in response.text
    assert "Estudios guardados" in response.text


def test_encabezado_desde_lead_no_enlaza_estudios_guardados() -> None:
    # F4 (contraprueba): desde un lead no aparece el enlace sin lead.
    client, _ = _client()
    response = client.get(f"/leads/{LEAD_ID_STR}/simulador")
    assert response.status_code == 200
    assert 'href="/simulador/estudios"' not in response.text


def test_error_422_muestra_filas_y_boton_editable() -> None:
    # F6: un 422 con estudio en curso muestra sus filas (no una tabla vacía) y el botón de
    # guardar respeta si el autor puede actualizar (no dice «Guardar como copia mía»).
    client, estudio_service = _client("ceo")
    eid = _estudio_guardado(estudio_service)
    body = client.get(f"/leads/{LEAD_ID_STR}/simulador?estudio={eid}").text
    campos = _campos_estudio(body)
    csrf = _csrf(client)
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data=_form(
                csrf,
                intent="agregar",
                saldo_uf="4000",
                estudio=campos["estudio"],
                estudio_huella=campos["estudio_huella"],
                estudio_id=eid,
            ),
        )
    assert response.status_code == 422
    assert "no se pueden cambiar con un estudio en curso" in response.text
    assert "Simulaciones del estudio" in response.text
    assert "Opción I" in response.text
    assert "Guardar como copia mía" not in response.text
    assert "Guardar estudio" in response.text
