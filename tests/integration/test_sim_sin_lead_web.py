"""Integración (PostgreSQL real) de la calculadora sin lead: auditoría con ``id_lead`` NULL.

Verifica que un PDF generado desde ``/simulador`` inserta exactamente un evento append-only con
``id_lead`` NULL (sin violar la columna opcional del esquema), con la misma acción, tabla y
estructura de detalle de siempre y sin el nombre del cliente, y que esa fila no aparece en el
historial de simulaciones de ningún lead (``v_historial_simulaciones`` filtrada por lead).
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.config import Settings
from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check
from app.repositories import SolicitudRepository
from app.web.main import create_web_app

pytestmark = pytest.mark.integration


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integración")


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


def _client(role: str) -> TestClient:
    app = create_web_app()
    app.state.auth_provider = _AuthProvider(role)
    app.state.settings = Settings(APP_ENV="local", AUTH_ENABLED=True, AUTH_MODE="simple-dev")
    client = TestClient(app)
    response = client.post(
        "/login", data={"username": f"{role}.local", "password": "x"}, follow_redirects=False
    )
    assert response.status_code == 303
    return client


def _csrf_sin(client: TestClient) -> str:
    body = client.get("/simulador").text
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    assert match, body
    return match.group(1)


def _valid_sin_form(csrf: str, nombre: str = "") -> dict[str, str]:
    return {
        "csrf_token": csrf,
        "nombre_cliente": nombre,
        "causante_sexo": "H",
        "causante_nacimiento": "1960-01-15",
        "saldo_uf": "3000",
        "tasa_venta_pct": "4.7",
        "meses_garantizados": "0",
        "meses_aumento_temporal": "0",
        "porcentaje_aumento_temporal": "0",
        "anios_diferidos": "0",
        "porcentaje_rvd": "100",
    }


def test_simulador_sin_lead_audita_con_id_lead_null_y_fuera_del_historial() -> None:
    suffix = uuid4().hex[:8]
    rut = f"7{int(uuid4().hex[:8], 16) % 90000000 + 10000000}-1"
    nombre_cliente = f'Cliente <Sin> & "{suffix}" <script>alert(1)</script>'

    with get_db_connection(operation="sim_sin_lead_world_setup") as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tpi.personas (rut, nombre_completo, fecha_nacimiento, created_at) "
                "VALUES (%s, %s, %s, now()) RETURNING id_persona",
                (rut, "Sin Lead Integration", date(1960, 1, 15)),
            )
            persona_id = cur.fetchone()["id_persona"]
            cur.execute("SELECT id FROM tpi.catalogo_genero WHERE nombre = 'Masculino' LIMIT 1")
            genero = cur.fetchone()
            genero_id = genero["id"] if genero else None
            cur.execute(
                "INSERT INTO tpi.leads "
                "(id_persona, fecha_ingreso, genero_id, estado_lead, created_at) "
                "VALUES (%s, now(), %s, 'en_seguimiento', now()) RETURNING id_lead",
                (str(persona_id), str(genero_id) if genero_id else None),
            )
            lead_id = str(cur.fetchone()["id_lead"])
        conn.commit()

    auditoria_id: Any = None
    try:
        client = _client("coordinator")
        csrf = _csrf_sin(client)
        response = client.post(
            "/simulador",
            data={**_valid_sin_form(csrf, nombre_cliente), "intent": "descargar_pdf"},
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")

        with get_db_connection(operation="sim_sin_lead_read_auditoria") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id_auditoria, accion, tabla_afectada, id_lead, detalle "
                    "FROM tpi.auditoria "
                    "WHERE id_lead IS NULL AND accion = 'simulacion_renta_vitalicia'"
                )
                filas = [dict(row) for row in cur.fetchall()]
        assert len(filas) == 1
        evento = filas[0]
        auditoria_id = evento["id_auditoria"]
        assert evento["accion"] == "simulacion_renta_vitalicia"
        assert evento["tabla_afectada"] == "tpi.leads"
        assert evento["id_lead"] is None

        detalle = evento["detalle"]
        assert isinstance(detalle, dict)
        assert set(detalle.keys()) == {
            "schema_version",
            "actor_subject",
            "role",
            "tipo_escenario",
            "version_modelo",
            "codigo_verificacion",
            "entradas",
            "resultado",
        }
        assert detalle["role"] == "coordinator"
        serialized = json.dumps(detalle, ensure_ascii=False)
        # El nombre del cliente (con marcado) no aparece en la auditoría.
        assert "Cliente" not in serialized
        assert "<Sin>" not in serialized
        assert suffix not in serialized
        assert "<script>" not in serialized

        # La fila con id_lead NULL no aparece en el historial de simulaciones de ningún lead.
        eventos_lead = SolicitudRepository.get_lead_simulation_events(UUID(lead_id))
        assert eventos_lead == []
    finally:
        with get_db_connection(operation="sim_sin_lead_cleanup") as conn:
            with conn.cursor() as cur:
                if auditoria_id is not None:
                    cur.execute(
                        "DELETE FROM tpi.auditoria WHERE id_auditoria = %s", (auditoria_id,)
                    )
                cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (lead_id,))
                cur.execute("DELETE FROM tpi.personas WHERE id_persona = %s", (persona_id,))
            conn.commit()
