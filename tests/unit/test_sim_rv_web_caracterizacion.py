"""Caracterización de la ruta del simulador (CRM-CALIDAD-3, AC-1).

Fija el comportamiento actual de los intents ``simular`` y ``descargar_pdf`` (desde un lead y sin
lead) ANTES del refactor de ``_simulador_accion``: estado HTTP, mensajes de error de validación,
fragmentos clave de la respuesta y argumentos de la auditoría. El refactor posterior debe pasar
estas pruebas sin cambios.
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


def _csrf_lead(client: TestClient) -> str:
    body = client.get(f"/leads/{LEAD_ID_STR}/simulador").text
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    assert match, body
    return match.group(1)


def _csrf_sin(client: TestClient) -> str:
    body = client.get("/simulador").text
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    assert match, body
    return match.group(1)


def _valid_form_lead(csrf: str) -> dict[str, str]:
    return {
        "csrf_token": csrf,
        "saldo_uf": "3000",
        "tasa_venta_pct": "4.7",
        "valor_uf": "",
        "meses_garantizados": "0",
        "meses_aumento_temporal": "0",
        "porcentaje_aumento_temporal": "0",
        "anios_diferidos": "0",
        "porcentaje_rvd": "100",
    }


def _valid_form_sin(csrf: str) -> dict[str, str]:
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


# --- Desde un lead ---------------------------------------------------------


def test_lead_simular_muestra_resultado_sin_auditar() -> None:
    client = _client("executive")
    csrf = _csrf_lead(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data={**_valid_form_lead(csrf), "intent": "simular"},
        )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Pensión mensual estimada" in response.text
    assert 'name="saldo_uf" value="3000"' in response.text
    audit.assert_not_called()


def test_lead_descargar_pdf_audita_y_entrega_pdf() -> None:
    client = _client("executive")
    csrf = _csrf_lead(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post(f"/leads/{LEAD_ID_STR}/simulador", data=_valid_form_lead(csrf))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"%PDF")
    audit.assert_called_once()
    kwargs = audit.call_args.kwargs
    assert kwargs["id_lead"] == LEAD_ID_STR
    assert kwargs["tipo_escenario"] == "renta_inmediata_causante"
    assert kwargs["saldo_uf"] == 3000.0
    assert kwargs["tasa_venta_pct"] == 4.7
    assert kwargs["valor_uf"] is None
    assert kwargs["causante"].sexo == "H"
    assert kwargs["causante"].nacimiento == date(1960, 1, 15)
    assert kwargs["conyuge"] is None
    assert kwargs["hijos"] == ()
    assert kwargs["resultado"].pension_mensual > 0


def test_lead_intent_desconocido_se_trata_como_simular() -> None:
    client = _client("executive")
    csrf = _csrf_lead(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data={**_valid_form_lead(csrf), "intent": "continuar"},
        )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Pensión mensual estimada" in response.text
    audit.assert_not_called()


def test_lead_saldo_invalido_422_con_mensaje() -> None:
    client = _client("executive")
    csrf = _csrf_lead(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post(
            f"/leads/{LEAD_ID_STR}/simulador",
            data={**_valid_form_lead(csrf), "saldo_uf": "0"},
        )
    assert response.status_code == 422
    assert "El saldo en UF debe estar entre 500 y 100.000." in response.text
    audit.assert_not_called()


def test_lead_edad_fuera_de_rango_422_con_mensaje() -> None:
    repo = _Repo()
    repo.row["fecha_nacimiento"] = date(1990, 1, 1)
    client = _client("executive", repo)
    csrf = _csrf_lead(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post(f"/leads/{LEAD_ID_STR}/simulador", data=_valid_form_lead(csrf))
    assert response.status_code == 422
    assert "fuera del rango validado" in response.text
    audit.assert_not_called()


def test_lead_pdf_audita_conyuge_e_hijos() -> None:
    client = _client("executive")
    csrf = _csrf_lead(client)
    form = {
        **_valid_form_lead(csrf),
        "conyuge_sexo": "M",
        "conyuge_nacimiento": "1962-05-20",
        "hijo_sexo_1": "H",
        "hijo_nacimiento_1": "2000-03-10",
        "hijo_comun_1": "on",
        "hijo_invalidez_1": "no",
    }
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post(f"/leads/{LEAD_ID_STR}/simulador", data=form)
    assert response.status_code == 200
    kwargs = audit.call_args.kwargs
    assert kwargs["tipo_escenario"] == "renta_inmediata_familia"
    assert kwargs["conyuge"].sexo == "M"
    assert kwargs["conyuge"].nacimiento == date(1962, 5, 20)
    assert len(kwargs["hijos"]) == 1
    assert kwargs["hijos"][0].comun is True
    assert kwargs["hijos"][0].invalidez == "no"


# --- Sin lead --------------------------------------------------------------


def test_sin_lead_simular_muestra_resultado_sin_auditar() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post("/simulador", data={**_valid_form_sin(csrf), "intent": "simular"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Pensión mensual estimada" in response.text
    assert 'name="nombre_cliente"' in response.text
    assert 'value="Cliente Demo"' in response.text
    audit.assert_not_called()


def test_sin_lead_descargar_pdf_audita_con_id_null() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post("/simulador", data=_valid_form_sin(csrf))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    audit.assert_called_once()
    kwargs = audit.call_args.kwargs
    assert kwargs["id_lead"] is None
    assert kwargs["tipo_escenario"] == "renta_inmediata_causante"
    assert kwargs["causante"].sexo == "H"
    assert kwargs["causante"].nacimiento == date(1960, 1, 15)
    assert kwargs["resultado"].pension_mensual > 0


def test_sin_lead_sin_sexo_422_con_mensaje() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    form = _valid_form_sin(csrf)
    form.pop("causante_sexo")
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post("/simulador", data={**form, "intent": "simular"})
    assert response.status_code == 422
    assert "Debes indicar el sexo del cliente (H o M)." in response.text
    audit.assert_not_called()


def test_sin_lead_sin_fecha_422_con_mensaje() -> None:
    client = _client("ceo")
    csrf = _csrf_sin(client)
    form = _valid_form_sin(csrf)
    form["causante_nacimiento"] = ""
    with patch("app.services.simulador_service.record_simulacion_event") as audit:
        response = client.post("/simulador", data={**form, "intent": "simular"})
    assert response.status_code == 422
    assert "Debes indicar la fecha de nacimiento del cliente." in response.text
    audit.assert_not_called()
