"""Calculadora de pensión sin lead (CRM-SIM-2): autorización, barra, formulario y paridad.

Pruebas web sin base de datos de ``/simulador``. Verifican que solo ``ceo``/``cto``/``coordinator``
acceden, que el enlace de la barra usa la regla única de ``SimuladorService``, que el formulario
viene vacío con los campos del cliente, que el cálculo es paridad exacta con el flujo desde un
lead y que el PDF efímero registra un evento de auditoría con ``id_lead`` NULL y sin el nombre.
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
from app.services.simulador_service import SimuladorService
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
        self.calls: list[str] = []

    def get_solicitud_by_id(self, id_lead: Any) -> dict[str, Any] | None:
        self.calls.append("get_solicitud_by_id")
        return dict(self.row) if self.row is not None else None

    def get_crm_estado_lead_options(self) -> list[str]:
        self.calls.append("get_crm_estado_lead_options")
        return ["nuevo", "en_seguimiento", "cerrado", "asignado"]

    def get_lead_assignment_events(self, id_lead: Any) -> list[dict[str, Any]]:
        self.calls.append("get_lead_assignment_events")
        return []

    def get_lead_state_change_events(self, id_lead: Any) -> list[dict[str, Any]]:
        self.calls.append("get_lead_state_change_events")
        return []

    def get_lead_simulation_events(self, id_lead: Any) -> list[dict[str, Any]]:
        self.calls.append("get_lead_simulation_events")
        return []

    def get_asesores_disponibles_para_asignacion(self) -> list[dict[str, Any]]:
        self.calls.append("get_asesores_disponibles_para_asignacion")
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


def _user(role: str) -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=f"subject-{role}",
        username=f"{role}.local",
        display_name=f"User {role}",
        role=cast(UserRole, role),
    )


def _client(role: str, repo: _Repo | None = None) -> TestClient:
    service = SolicitudService(repository=cast(Any, repo or _Repo()))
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
    return client


def _anonymous_client() -> TestClient:
    app = create_web_app()
    app.state.auth_provider = _AuthProvider("ceo")
    app.state.settings = Settings(APP_ENV="local", AUTH_ENABLED=True, AUTH_MODE="simple-dev")
    return TestClient(app)


def _csrf_sin(client: TestClient) -> str:
    body = client.get("/simulador").text
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    assert match, body
    return match.group(1)


def _valid_sin_form(csrf: str) -> dict[str, str]:
    return {
        "csrf_token": csrf,
        "nombre_cliente": "Cliente Demo",
        "causante_sexo": "H",
        "causante_nacimiento": "1960-01-15",
        "saldo_uf": "3000",
        "tasa_venta_pct": "4.7",
        "valor_uf": "",
        "meses_garantizados": "0",
        "meses_aumento_temporal": "0",
        "porcentaje_aumento_temporal": "0",
        "anios_diferidos": "0",
        "porcentaje_rvd": "100",
    }


# --- AC-1: regla única y autorización ------------------------------------------


def test_regla_acceso_sin_lead_es_unica_en_servicio() -> None:
    for role in ("ceo", "cto", "coordinator"):
        assert SimuladorService.can_simulate_sin_lead(_user(role)) is True, role
    for role in ("advisor", "executive", "tester", "admin", "operations", "readonly"):
        assert SimuladorService.can_simulate_sin_lead(_user(role)) is False, role
    assert SimuladorService.can_simulate_sin_lead(None) is False


def test_get_simulador_autorizacion() -> None:
    for role in ("ceo", "cto", "coordinator"):
        assert _client(role).get("/simulador").status_code == 200, role
    for role in ("advisor", "executive", "tester", "admin", "operations", "readonly"):
        assert _client(role).get("/simulador").status_code == 403, role


def test_post_simulador_autorizacion() -> None:
    for role in ("advisor", "executive", "tester", "admin", "operations", "readonly"):
        assert _client(role).post("/simulador", data={}).status_code == 403, role


def test_anonimo_redirige_a_login() -> None:
    assert _anonymous_client().get("/simulador", follow_redirects=False).status_code == 307


def test_post_sin_csrf_valido_403() -> None:
    client = _client("ceo")
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post("/simulador", data=_valid_sin_form("token-invalido"))
    assert response.status_code == 403
    audit.assert_not_called()


def test_executive_conserva_simulador_desde_lead() -> None:
    # El executive sigue pudiendo simular desde un lead (no desde /simulador).
    client = _client("executive")
    assert client.get(f"/leads/{LEAD_ID_STR}/simulador").status_code == 200
    assert client.get("/simulador").status_code == 403


# --- AC-2: enlace de la barra ---------------------------------------------------


def test_barra_muestra_enlace_simulador_solo_a_socios_y_coordinador() -> None:
    for role in ("ceo", "cto", "coordinator"):
        body = _client(role).get("/simulador").text
        assert 'href="/simulador"' in body, role
        assert 'aria-current="page"' in body, role
    for role in ("advisor", "executive", "tester", "admin", "operations", "readonly"):
        body = _client(role).get(f"/leads/{LEAD_ID_STR}").text
        assert 'href="/simulador"' not in body, role


# --- AC-3: formulario sin lead ---------------------------------------------------


def test_formulario_sin_lead_vacio_y_sin_volver() -> None:
    repo = _Repo()
    client = _client("ceo", repo)
    repo.calls.clear()
    body = client.get("/simulador").text
    assert 'name="nombre_cliente"' in body
    assert 'name="causante_sexo"' in body
    assert 'name="causante_nacimiento"' in body
    assert 'action="/simulador"' in body
    assert "Volver al lead" not in body
    # Sin datos de ningún lead.
    assert "Juan Perez" not in body
    # Ni GET consulta el servicio de solicitudes.
    assert repo.calls == []


def test_post_simulador_no_consulta_leads() -> None:
    repo = _Repo()
    client = _client("ceo", repo)
    csrf = _csrf_sin(client)
    repo.calls.clear()
    with patch("app.services.simulador_service.record_simulacion_event"):
        response = client.post("/simulador", data={**_valid_sin_form(csrf), "intent": "simular"})
    assert response.status_code == 200
    assert repo.calls == []


# --- AC-4: cálculo y validación --------------------------------------------------


def test_simular_muestra_resultado_conservando_cliente() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post("/simulador", data={**_valid_sin_form(csrf), "intent": "simular"})
    assert response.status_code == 200
    assert "Pensión mensual estimada" in response.text
    assert 'name="nombre_cliente"' in response.text
    assert 'value="Cliente Demo"' in response.text
    assert 'name="causante_nacimiento" value="1960-01-15"' in response.text
    # La fila Causante refleja el sexo, la fecha (dd/mm/aaaa) y la edad ingresados.
    assert "15/01/1960" in response.text
    assert "Masculino" in response.text
    audit.assert_not_called()


def test_simular_sin_sexo_422() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    form = _valid_sin_form(csrf)
    form.pop("causante_sexo")
    response = client.post("/simulador", data={**form, "intent": "simular"})
    assert response.status_code == 422
    assert "Debes indicar el sexo del cliente (H o M)." in response.text
    assert 'name="causante_nacimiento" value="1960-01-15"' in response.text


def test_simular_sin_fecha_422() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    form = _valid_sin_form(csrf)
    form["causante_nacimiento"] = ""
    response = client.post("/simulador", data={**form, "intent": "simular"})
    assert response.status_code == 422
    assert "Debes indicar la fecha de nacimiento del cliente." in response.text


def test_simular_sexo_invalido_422() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    response = client.post(
        "/simulador", data={**_valid_sin_form(csrf), "causante_sexo": "X", "intent": "simular"}
    )
    assert response.status_code == 422
    assert "Debes indicar el sexo del cliente (H o M)." in response.text


def test_simular_nombre_muy_largo_422() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    response = client.post(
        "/simulador",
        data={**_valid_sin_form(csrf), "nombre_cliente": "a" * 121, "intent": "simular"},
    )
    assert response.status_code == 422
    assert "El nombre del cliente no puede superar 120 caracteres." in response.text
    assert "Pensión mensual estimada" not in response.text


def test_simular_edad_fuera_de_rango_422() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    response = client.post(
        "/simulador",
        data={**_valid_sin_form(csrf), "causante_nacimiento": "1990-01-01", "intent": "simular"},
    )
    assert response.status_code == 422
    assert "fuera del rango validado" in response.text
    assert "Pensión mensual estimada" not in response.text


def test_intent_desconocido_se_trata_como_simular() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post("/simulador", data={**_valid_sin_form(csrf), "intent": "otra-cosa"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Pensión mensual estimada" in response.text
    audit.assert_not_called()


def test_paridad_con_flujo_desde_lead() -> None:
    """Mismas entradas => misma pensión, saldo, tasa, renta temporal y código de verificación."""
    lead_client = _client("executive")
    lead_csrf = re.search(
        r'name="csrf_token" value="([^"]+)"',
        lead_client.get(f"/leads/{LEAD_ID_STR}/simulador").text,
    )
    assert lead_csrf
    lead_form = {
        "csrf_token": lead_csrf.group(1),
        "saldo_uf": "3000",
        "tasa_venta_pct": "4.7",
        "valor_uf": "",
        "meses_garantizados": "0",
        "meses_aumento_temporal": "0",
        "porcentaje_aumento_temporal": "0",
        "anios_diferidos": "0",
        "porcentaje_rvd": "100",
        "intent": "descargar_pdf",
    }

    sin_client = _client("ceo")
    sin_csrf = _csrf_sin(sin_client)
    sin_form = {
        **_valid_sin_form(sin_csrf),
        "intent": "descargar_pdf",
    }

    with patch("app.services.simulador_service.record_simulacion_event") as audit_lead:
        assert (
            lead_client.post(f"/leads/{LEAD_ID_STR}/simulador", data=lead_form).status_code == 200
        )
    with patch("app.services.simulador_service.record_simulacion_event") as audit_sin:
        assert sin_client.post("/simulador", data=sin_form).status_code == 200

    lead_kwargs = audit_lead.call_args.kwargs
    sin_kwargs = audit_sin.call_args.kwargs
    assert lead_kwargs["saldo_uf"] == sin_kwargs["saldo_uf"]
    assert lead_kwargs["tasa_venta_pct"] == sin_kwargs["tasa_venta_pct"]
    assert lead_kwargs["codigo_verificacion"] == sin_kwargs["codigo_verificacion"]
    assert lead_kwargs["resultado"].pension_mensual == sin_kwargs["resultado"].pension_mensual
    assert (
        lead_kwargs["resultado"].renta_temporal_mensual
        == sin_kwargs["resultado"].renta_temporal_mensual
    )


# --- AC-5: PDF y auditoría --------------------------------------------------------


def test_descargar_pdf_sin_lead_audita_con_id_lead_null() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post(
            "/simulador", data={**_valid_sin_form(csrf), "intent": "descargar_pdf"}
        )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    disposition = response.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="simulacion_rv_')
    assert response.content.startswith(b"%PDF")
    audit.assert_called_once()
    kwargs = audit.call_args.kwargs
    assert kwargs["id_lead"] is None
    assert kwargs["causante"].sexo == "H"
    assert kwargs["causante"].nacimiento == date(1960, 1, 15)
    # El nombre del cliente no se pasa a la auditoría (ni siquiera como parámetro).
    assert "nombre_cliente" not in kwargs
    assert "Cliente Demo" not in str(kwargs)


def test_post_sin_intent_genera_pdf_y_audita() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post("/simulador", data=_valid_sin_form(csrf))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    audit.assert_called_once()


def test_auditoria_falla_no_entrega_pdf() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    with patch(
        "app.services.simulador_service.record_simulacion_event",
        side_effect=RuntimeError("db down"),
    ):
        response = client.post(
            "/simulador", data={**_valid_sin_form(csrf), "intent": "descargar_pdf"}
        )
    assert response.status_code == 500
    assert response.headers["content-type"].startswith("text/plain")


def test_nombre_con_marcado_sale_como_texto_en_la_pagina() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    response = client.post(
        "/simulador",
        data={
            **_valid_sin_form(csrf),
            "nombre_cliente": "Juan <Pérez> & Cía",
            "intent": "simular",
        },
    )
    assert response.status_code == 200
    # Jinja escapa el nombre: el marcado no se interpreta como HTML.
    assert "&lt;Pérez&gt;" in response.text
    assert "&amp;" in response.text
