"""Pruebas de integración del estudio de pensión contra PostgreSQL (CRM-SIM-3-ESTUDIO-PENSION).

Cubren el guardado, listado, apertura, actualización y eliminación en ``tpi.estudios_pension``
(AC-8, AC-9, AC-10) y la atomicidad de la escritura del estudio y su evento de auditoría
(AC-12): si falla el evento, no queda la fila.
"""

from __future__ import annotations

from typing import Any, cast
from unittest.mock import patch

import pytest
from psycopg import connect

from app.auth.models import AuthenticatedUser, UserRole
from app.config import get_settings
from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check
from app.services.estudio_pension_service import EstudioPensionService

pytestmark = pytest.mark.integration


@pytest.fixture(scope="session", autouse=True)
def _verify_db() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integración")


def _actor(subject: str = "subject-ceo") -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=subject, username="ceo.local", display_name="Socio Demo", role=cast(UserRole, "ceo")
    )


def _datos_fijos() -> dict[str, Any]:
    return {
        "saldo_uf": 3000.0,
        "valor_uf": None,
        "causante": {"sexo": "H", "nacimiento": "1960-01-15"},
        "conyuge": None,
        "hijos": [],
    }


def _simulaciones() -> list[dict[str, Any]]:
    return [
        {
            "tasa": 4.7,
            "meses_garantizados": 0,
            "meses_aumento_temporal": 0,
            "porcentaje_aumento_temporal": 0.0,
        }
    ]


def _contar_eventos(id_estudio: Any, accion: str) -> int:
    with connect(get_settings().get_database_url()) as conn:
        cur = conn.execute(
            "SELECT count(*) AS n FROM tpi.auditoria "
            "WHERE accion = %s AND detalle->>'id_estudio' = %s",
            (accion, str(id_estudio)),
        )
        return int(cur.fetchone()["n"])


def _limpiar() -> None:
    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.execute("DELETE FROM tpi.estudios_pension")
        conn.execute("DELETE FROM tpi.auditoria WHERE accion LIKE 'estudio_pension_%'")


def test_guardar_listar_abrir_actualizar_eliminar() -> None:
    _limpiar()
    servicio = EstudioPensionService()
    actor = _actor()

    row, aviso = servicio.guardar(
        id_lead=None,
        nombre_cliente="Cliente Uno",
        datos_fijos=_datos_fijos(),
        simulaciones=_simulaciones(),
        actor=actor,
    )
    assert aviso is None
    id_estudio = row["id_estudio"]
    assert _contar_eventos(id_estudio, "estudio_pension_guardado") == 1

    lista = servicio.listar_sin_lead(autor_subject=actor.subject, incluir_todos=False)
    assert any(e["id_estudio"] == id_estudio for e in lista)

    abierto = servicio.obtener(id_estudio)
    assert abierto is not None
    assert abierto["nombre_cliente"] == "Cliente Uno"
    assert len(abierto["simulaciones"]) == 1

    # Actualizar (mismo autor): agrega una fila y actualiza el evento.
    row2, _ = servicio.guardar(
        id_lead=None,
        nombre_cliente="Cliente Uno",
        datos_fijos=_datos_fijos(),
        simulaciones=_simulaciones() + _simulaciones(),
        actor=actor,
        estudio_id=id_estudio,
    )
    assert row2["id_estudio"] == id_estudio
    assert _contar_eventos(id_estudio, "estudio_pension_actualizado") == 1

    # Eliminar.
    servicio.eliminar(id_estudio)
    assert servicio.obtener(id_estudio) is None
    assert _contar_eventos(id_estudio, "estudio_pension_eliminado") == 1


def test_guardar_atomico_si_falla_el_evento() -> None:
    _limpiar()
    servicio = EstudioPensionService()
    actor = _actor()

    with patch(
        "app.services.estudio_pension_service.record_estudio_event",
        side_effect=RuntimeError("falla forzada"),
    ):
        with pytest.raises(RuntimeError):
            servicio.guardar(
                id_lead=None,
                nombre_cliente="Cliente Dos",
                datos_fijos=_datos_fijos(),
                simulaciones=_simulaciones(),
                actor=actor,
            )

    # Nada quedó a medias: ni la fila ni el evento.
    with get_db_connection(operation="integration.estudio.count") as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) AS n FROM tpi.estudios_pension")
            assert int(cur.fetchone()["n"]) == 0
