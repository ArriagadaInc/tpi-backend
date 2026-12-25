"""Integration tests for CRM-BD-AMBIENTE-NUEVO-1 migracion 015 (tpi.ux_asesores_nombre).

El bootstrap ``scripts/init_test_database.py`` crea ``tpi.asesores`` con el indice unico
``ux_asesores_nombre`` sobre ``lower(nombre)``. Estas pruebas aplican el forward y la
reversa reales contra PostgreSQL (``scripts/sql/015_create_asesores_nombre_unico.sql`` y
``scripts/sql/015_drop_asesores_nombre_unico.sql``) y demuestran:

  - que el forward crea el indice unico canonico si no existe;
  - que repetir el forward es idempotente (no falla ni duplica);
  - que aborta si hay nombres de asesor repetidos sin distinguir mayusculas;
  - que no crea un duplicado si ya existe un indice unico equivalente con otro nombre;
  - que aborta si ``ux_asesores_nombre`` existe con otra definicion;
  - que la reversa elimina solo ``ux_asesores_nombre``.
"""

from __future__ import annotations

from pathlib import Path

import psycopg
import pytest
from psycopg import connect

from app.config import get_settings
from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_FORWARD_SQL = (_REPO_ROOT / "scripts" / "sql" / "015_create_asesores_nombre_unico.sql").read_text(
    encoding="utf-8"
)
_ROLLBACK_SQL = (_REPO_ROOT / "scripts" / "sql" / "015_drop_asesores_nombre_unico.sql").read_text(
    encoding="utf-8"
)

_MARCA_EMAIL = "integration-015"


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integracion")


def _apply_script(sql: str) -> None:
    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.execute(sql)


def _dropear_indice(cur, nombre: str) -> None:
    cur.execute(f"DROP INDEX IF EXISTS tpi.{nombre}")


def _vaciar_asesores_prueba() -> None:
    with get_db_connection(operation="integration.asesores015.vaciar") as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM tpi.asesores WHERE email LIKE %s", (f"{_MARCA_EMAIL}%",))
        conn.commit()


def _insertar_asesor(cur, nombre: str, email: str | None = None) -> None:
    cur.execute(
        "INSERT INTO tpi.asesores (nombre, email, rol, estado_disponibilidad) "
        "VALUES (%s, %s, %s, %s)",
        (nombre, email, "asesor", "activo"),
    )


def _index_existe(cur, nombre: str) -> bool:
    cur.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_indexes WHERE schemaname = 'tpi' AND indexname = %s) "
        "AS existe",
        (nombre,),
    )
    return bool(cur.fetchone()["existe"])


def _count_indices_unicos_lower_nombre(cur) -> int:
    cur.execute("""
        SELECT count(*) AS n
        FROM pg_index i
        JOIN pg_class c ON c.oid = i.indexrelid
        WHERE i.indrelid = 'tpi.asesores'::regclass
          AND i.indisunique
          AND i.indnatts = 1
          AND i.indkey[0] = 0
          AND pg_get_expr(i.indexprs, i.indrelid) = 'lower((nombre)::text)'
          AND i.indpred IS NULL
          AND c.relam = (SELECT oid FROM pg_am WHERE amname = 'btree')
        """)
    return int(cur.fetchone()["n"])


def test_forward_crea_el_indice_si_no_existe() -> None:
    _vaciar_asesores_prueba()
    with get_db_connection(operation="integration.asesores015.crea") as conn:
        with conn.cursor() as cur:
            _dropear_indice(cur, "ux_asesores_nombre")
        conn.commit()

    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.asesores015.crea_verify") as conn:
        with conn.cursor() as cur:
            assert _index_existe(cur, "ux_asesores_nombre")
            assert _count_indices_unicos_lower_nombre(cur) == 1
        conn.commit()


def test_forward_es_idempotente() -> None:
    # La segunda corrida no falla y no crea un segundo indice.
    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.asesores015.idempotente") as conn:
        with conn.cursor() as cur:
            assert _index_existe(cur, "ux_asesores_nombre")
            assert _count_indices_unicos_lower_nombre(cur) == 1
        conn.commit()


def test_forward_aborta_si_hay_nombres_repetidos() -> None:
    _vaciar_asesores_prueba()
    with get_db_connection(operation="integration.asesores015.dup.setup") as conn:
        with conn.cursor() as cur:
            _dropear_indice(cur, "ux_asesores_nombre")
            _insertar_asesor(cur, "Asesor Repetido", f"{_MARCA_EMAIL}-a@example.com")
            _insertar_asesor(cur, "asesor repetido", f"{_MARCA_EMAIL}-b@example.com")
        conn.commit()

    with pytest.raises(psycopg.errors.RaiseException, match="repetido"):
        _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.asesores015.dup.verify") as conn:
        with conn.cursor() as cur:
            # El indice no se creo porque el preflight aborto.
            assert _index_existe(cur, "ux_asesores_nombre") is False
        conn.commit()

    _vaciar_asesores_prueba()
    _apply_script(_FORWARD_SQL)  # restaurar el estado final


def test_forward_no_crea_duplicado_si_hay_equivalente() -> None:
    _vaciar_asesores_prueba()
    with get_db_connection(operation="integration.asesores015.equiv.setup") as conn:
        with conn.cursor() as cur:
            _dropear_indice(cur, "ux_asesores_nombre")
            cur.execute(
                "CREATE UNIQUE INDEX asesores_nombre_lower_uq ON tpi.asesores (lower(nombre))"
            )
        conn.commit()

    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.asesores015.equiv.verify") as conn:
        with conn.cursor() as cur:
            # No crea un duplicado: ux_asesores_nombre no aparece, pero el equivalente queda.
            assert _index_existe(cur, "ux_asesores_nombre") is False
            assert _count_indices_unicos_lower_nombre(cur) == 1
        conn.commit()

    with get_db_connection(operation="integration.asesores015.equiv.cleanup") as conn:
        with conn.cursor() as cur:
            _dropear_indice(cur, "asesores_nombre_lower_uq")
        conn.commit()
    _apply_script(_FORWARD_SQL)  # restaurar el estado final


def test_forward_aborta_si_ux_asesores_nombre_tiene_otra_definicion() -> None:
    _vaciar_asesores_prueba()
    with get_db_connection(operation="integration.asesores015.otra_def.setup") as conn:
        with conn.cursor() as cur:
            _dropear_indice(cur, "ux_asesores_nombre")
            cur.execute("CREATE UNIQUE INDEX ux_asesores_nombre ON tpi.asesores (email)")
        conn.commit()

    with pytest.raises(psycopg.errors.RaiseException, match="otra definicion"):
        _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.asesores015.otra_def.cleanup") as conn:
        with conn.cursor() as cur:
            _dropear_indice(cur, "ux_asesores_nombre")
        conn.commit()
    _apply_script(_FORWARD_SQL)  # restaurar el estado final


def test_forward_aborta_si_ux_asesores_nombre_no_es_indice() -> None:
    # Si el nombre ux_asesores_nombre existe pero no es un indice (p. ej. una tabla),
    # el preflight debe abortar en lugar de terminar sin avisar.
    _vaciar_asesores_prueba()
    with get_db_connection(operation="integration.asesores015.no_indice.setup") as conn:
        with conn.cursor() as cur:
            _dropear_indice(cur, "ux_asesores_nombre")
            cur.execute("CREATE TABLE tpi.ux_asesores_nombre (x integer)")
        conn.commit()

    with pytest.raises(psycopg.errors.RaiseException, match="otra definicion"):
        _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.asesores015.no_indice.cleanup") as conn:
        with conn.cursor() as cur:
            cur.execute("DROP TABLE tpi.ux_asesores_nombre")
        conn.commit()
    _apply_script(_FORWARD_SQL)  # restaurar el estado final


def test_rollback_elimina_solo_ese_indice() -> None:
    _apply_script(_FORWARD_SQL)
    _apply_script(_ROLLBACK_SQL)

    with get_db_connection(operation="integration.asesores015.rollback_verify") as conn:
        with conn.cursor() as cur:
            assert _index_existe(cur, "ux_asesores_nombre") is False
        conn.commit()

    _apply_script(_FORWARD_SQL)  # restaurar el estado final
