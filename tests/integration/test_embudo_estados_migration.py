"""Integration tests for CRM-EMBUDO-1-MIGRACION (motivo de pérdida y conversión de estados).

El bootstrap ``scripts/init_test_database.py`` crea ``tpi.leads`` con las columnas
``motivo_perdida`` y ``detalle_perdida`` en su forma final (post-014). Estas pruebas aplican
el forward y la reversa reales contra PostgreSQL (``scripts/sql/014_create_embudo_estados.sql``
y ``scripts/sql/014_drop_embudo_estados.sql``) y demuestran:

  - la conversión de los seis estados legacy (sin_contacto, ficha_generada, no_interesado,
    datos_erroneos, no_contactado y perdido) con su estado y motivo correctos;
  - que los estados que ya son del embudo no se tocan;
  - que cada conversión queda en tpi.auditoria con accion propia (migracion_embudo_estados);
  - que repetir el forward no cambia nada más (idempotente);
  - que la reversa restaura los estados desde la auditoría y elimina las columnas.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from psycopg import connect

from app.config import get_settings
from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_FORWARD_SQL = (_REPO_ROOT / "scripts" / "sql" / "014_create_embudo_estados.sql").read_text(
    encoding="utf-8"
)
_ROLLBACK_SQL = (_REPO_ROOT / "scripts" / "sql" / "014_drop_embudo_estados.sql").read_text(
    encoding="utf-8"
)

# fuente_actual distintiva para poder limpiar solo los leads de estas pruebas.
_MARCA = "embudo-integration"

# estado actual -> (estado esperado, motivo esperado)
_CONVERSIONES = {
    "sin_contacto": ("asignado", None),
    "ficha_generada": ("reunion_realizada", None),
    "no_interesado": ("perdido", "no le interesa"),
    "datos_erroneos": ("perdido", "datos erróneos"),
    "no_contactado": ("perdido", "no contestó en 14 días"),
    "perdido": ("perdido", "otro"),
}

# Estados que ya son del embudo: deben quedar intactos.
_ESTADOS_INTACTOS = ("nuevo", "asignado", "en_seguimiento", "reunion_agendada", "cerrado")


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integración")


@pytest.fixture(scope="session", autouse=True)
def ensure_tpi_app_role() -> None:
    with get_db_connection(operation="integration.embudo.ensure_tpi_app_role") as conn:
        with conn.cursor() as cur:
            cur.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tpi_app') THEN
                        CREATE ROLE tpi_app NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
                    END IF;
                END
                $$;
                """)
        conn.commit()


def _apply_script(sql: str) -> None:
    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.execute(sql)


def _columna_existe(cur, columna: str) -> bool:
    cur.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM information_schema.columns "
        "  WHERE table_schema = 'tpi' AND table_name = 'leads' AND column_name = %s"
        ") AS existe",
        (columna,),
    )
    return bool(cur.fetchone()["existe"])


def _make_lead(cur, estado_lead: str) -> str:
    rut = uuid4().hex[:12]
    cur.execute(
        "INSERT INTO tpi.personas (rut, nombre_completo, email, telefono) "
        "VALUES (%s, %s, %s, %s) RETURNING id_persona",
        (rut, "Embudo Integration", f"{rut}@example.com", "+56912345678"),
    )
    persona_id = str(cur.fetchone()["id_persona"])
    cur.execute(
        "INSERT INTO tpi.leads (id_persona, fecha_ingreso, estado_lead, origen_lead, fuente_actual) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id_lead",
        (persona_id, datetime.now(UTC), estado_lead, "integration", _MARCA),
    )
    return str(cur.fetchone()["id_lead"])


def _seed(cur) -> dict[str, str]:
    """Crea un lead por cada estado legacy y uno por cada estado ya-del-embudo."""
    ids: dict[str, str] = {}
    for estado in list(_CONVERSIONES) + list(_ESTADOS_INTACTOS):
        ids[estado] = _make_lead(cur, estado)
    return ids


def _cleanup_leads() -> None:
    with get_db_connection(operation="integration.embudo.cleanup") as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM tpi.auditoria WHERE id_lead IN "
                "(SELECT id_lead FROM tpi.leads WHERE fuente_actual = %s)",
                (_MARCA,),
            )
            cur.execute(
                "SELECT id_persona FROM tpi.leads WHERE fuente_actual = %s",
                (_MARCA,),
            )
            personas = [str(row["id_persona"]) for row in cur.fetchall()]
            cur.execute("DELETE FROM tpi.leads WHERE fuente_actual = %s", (_MARCA,))
            for persona_id in personas:
                cur.execute("DELETE FROM tpi.personas WHERE id_persona = %s", (persona_id,))
        conn.commit()


def _lead_state(cur, lead_id: str) -> tuple[str, str | None]:
    cur.execute(
        "SELECT estado_lead, motivo_perdida FROM tpi.leads WHERE id_lead = %s",
        (lead_id,),
    )
    row = cur.fetchone()
    return str(row["estado_lead"]), (str(row["motivo_perdida"]) if row["motivo_perdida"] else None)


def _audit_count(cur) -> int:
    cur.execute(
        "SELECT count(*) AS n FROM tpi.auditoria a "
        "JOIN tpi.leads l ON l.id_lead = a.id_lead "
        "WHERE a.accion = 'migracion_embudo_estados' AND a.tabla_afectada = 'tpi.leads' "
        "AND l.fuente_actual = %s",
        (_MARCA,),
    )
    return int(cur.fetchone()["n"])


def test_forward_convierte_los_estados_legacy_y_audita() -> None:
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)  # asegura las columnas (idempotente si ya existen)

    with get_db_connection(operation="integration.embudo.forward.seed") as conn:
        with conn.cursor() as cur:
            ids = _seed(cur)
        conn.commit()

    try:
        _apply_script(_FORWARD_SQL)

        with get_db_connection(operation="integration.embudo.forward.verify") as conn:
            with conn.cursor() as cur:
                assert _columna_existe(cur, "motivo_perdida")
                assert _columna_existe(cur, "detalle_perdida")

                for estado, (esperado, motivo) in _CONVERSIONES.items():
                    actual, motivo_actual = _lead_state(cur, ids[estado])
                    assert actual == esperado, f"{estado}: {actual} != {esperado}"
                    assert motivo_actual == motivo, f"{estado}: motivo {motivo_actual} != {motivo}"

                for estado in _ESTADOS_INTACTOS:
                    actual, motivo_actual = _lead_state(cur, ids[estado])
                    assert actual == estado, f"{estado} intacto: {actual}"
                    assert motivo_actual is None

                # Una auditoría por conversión (6 conversiones).
                assert _audit_count(cur) == 6
            conn.commit()
    finally:
        _cleanup_leads()


def test_forward_es_idempotente() -> None:
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.embudo.idem.seed") as conn:
        with conn.cursor() as cur:
            ids = _seed(cur)
        conn.commit()

    try:
        _apply_script(_FORWARD_SQL)
        with get_db_connection(operation="integration.embudo.idem.count1") as conn:
            with conn.cursor() as cur:
                primera = _audit_count(cur)
                primera_estados = {
                    estado: _lead_state(cur, lead_id) for estado, lead_id in ids.items()
                }
            conn.commit()

        _apply_script(_FORWARD_SQL)  # segunda corrida: no debe cambiar nada más

        with get_db_connection(operation="integration.embudo.idem.count2") as conn:
            with conn.cursor() as cur:
                assert _audit_count(cur) == primera
                for estado, lead_id in ids.items():
                    assert _lead_state(cur, lead_id) == primera_estados[estado]
            conn.commit()
    finally:
        _cleanup_leads()


def test_rollback_restaura_desde_la_auditoria_y_elimina_columnas() -> None:
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.embudo.rollback.seed") as conn:
        with conn.cursor() as cur:
            ids = _seed(cur)
        conn.commit()

    try:
        _apply_script(_FORWARD_SQL)
        _apply_script(_ROLLBACK_SQL)

        with get_db_connection(operation="integration.embudo.rollback.verify") as conn:
            with conn.cursor() as cur:
                # Columnas eliminadas.
                assert _columna_existe(cur, "motivo_perdida") is False
                assert _columna_existe(cur, "detalle_perdida") is False

                # Estados restaurados a su valor legacy (sin tocar motivo_perdida, ya
                # eliminada por la reversa).
                cur.execute(
                    "SELECT id_lead, estado_lead FROM tpi.leads WHERE fuente_actual = %s",
                    (_MARCA,),
                )
                estados_actuales = {
                    str(row["id_lead"]): str(row["estado_lead"]) for row in cur.fetchall()
                }
                for estado in _CONVERSIONES:
                    assert (
                        estados_actuales[ids[estado]] == estado
                    ), f"{estado} no restaurado: {estados_actuales[ids[estado]]}"
            conn.commit()
    finally:
        _cleanup_leads()
        # Dejar el esquema en su forma final para el resto de la suite.
        _apply_script(_FORWARD_SQL)


def test_rollback_es_idempotente() -> None:
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)
    _apply_script(_ROLLBACK_SQL)
    # La segunda reversa no falla aunque las columnas ya no existan.
    _apply_script(_ROLLBACK_SQL)
    # Restaurar la forma final.
    _apply_script(_FORWARD_SQL)
