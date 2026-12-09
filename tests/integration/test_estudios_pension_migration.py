"""Integration tests for CRM-SIM-3-ESTUDIO-MIGRACION (tabla tpi.estudios_pension).

El bootstrap ``scripts/init_test_database.py`` crea ``tpi.estudios_pension`` en su forma
final (post-012). Estas pruebas aplican el forward y la reversa reales contra PostgreSQL
(``scripts/sql/012_create_estudios_pension.sql`` y ``scripts/sql/012_drop_estudios_pension.sql``)
y demuestran las restricciones de la tabla:

  - un estudio valido se inserta;
  - 0 simulaciones y 11 simulaciones se rechazan;
  - simulaciones que no es arreglo y datos_fijos que no es objeto se rechazan;
  - un JSON de mas de 8192 bytes se rechaza;
  - nombre_cliente con id_lead se rechaza y sin id_lead se acepta;
  - un id_lead inexistente se rechaza (FK);
  - borrar el lead borra sus estudios (CASCADE) y no toca los estudios sin lead;
  - aplicar dos veces hacia adelante aborta por el preflight;
  - la reversa con filas aborta y sin filas funciona;
  - tpi_app tiene SELECT, INSERT, UPDATE y DELETE sobre la tabla y PUBLIC ninguno.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg import connect
from psycopg.errors import CheckViolation, ForeignKeyViolation

from app.config import get_settings
from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_FORWARD_SQL = (_REPO_ROOT / "scripts" / "sql" / "012_create_estudios_pension.sql").read_text(
    encoding="utf-8"
)
_ROLLBACK_SQL = (_REPO_ROOT / "scripts" / "sql" / "012_drop_estudios_pension.sql").read_text(
    encoding="utf-8"
)


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integración")


@pytest.fixture(scope="session", autouse=True)
def ensure_tpi_app_role() -> None:
    with get_db_connection(operation="integration.estudios.ensure_tpi_app_role") as conn:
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


def _vaciar_estudios() -> None:
    with get_db_connection(operation="integration.estudios.vaciar") as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM tpi.estudios_pension")
        conn.commit()


def _columna_existe(cur, columna: str) -> bool:
    cur.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM information_schema.columns "
        "  WHERE table_schema = 'tpi' AND table_name = 'estudios_pension' AND column_name = %s"
        ") AS existe",
        (columna,),
    )
    return bool(cur.fetchone()["existe"])


def _es_not_null(cur, columna: str) -> bool:
    cur.execute(
        "SELECT is_nullable = 'NO' AS not_null FROM information_schema.columns "
        "WHERE table_schema = 'tpi' AND table_name = 'estudios_pension' AND column_name = %s",
        (columna,),
    )
    return bool(cur.fetchone()["not_null"])


def _constraint_existe(cur, nombre: str) -> bool:
    cur.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = %s) AS existe",
        (nombre,),
    )
    return bool(cur.fetchone()["existe"])


def _index_existe(cur, nombre: str) -> bool:
    cur.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM pg_indexes WHERE schemaname = 'tpi' AND indexname = %s"
        ") AS existe",
        (nombre,),
    )
    return bool(cur.fetchone()["existe"])


def _public_tiene_privilegio(cur, tabla: str) -> bool:
    cur.execute(
        "SELECT COALESCE((SELECT bool_or(grantee = 0) FROM aclexplode(relacl)), false) "
        "AS public_any FROM pg_class WHERE oid = %s::regclass",
        (tabla,),
    )
    return bool(cur.fetchone()["public_any"])


def _app_tiene_privilegio(cur, tabla: str, privilegio: str) -> bool:
    cur.execute(
        "SELECT has_table_privilege('tpi_app', %s, %s) AS tiene",
        (tabla, privilegio),
    )
    return bool(cur.fetchone()["tiene"])


def _make_lead(cur, rut: str) -> str:
    cur.execute(
        "INSERT INTO tpi.personas (rut, nombre_completo, email, telefono) "
        "VALUES (%s, %s, %s, %s) RETURNING id_persona",
        (rut, "Estudios Integration", f"{rut}@example.com", "+56912345678"),
    )
    persona_id = str(cur.fetchone()["id_persona"])
    cur.execute(
        "INSERT INTO tpi.leads (id_persona, fecha_ingreso, estado_lead, origen_lead, fuente_actual) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id_lead",
        (persona_id, datetime.now(UTC), "nuevo", "integration", "integration"),
    )
    return str(cur.fetchone()["id_lead"])


def _insertar_estudio(
    cur,
    *,
    id_lead: str | None = None,
    creado_por_subject: str = "estudios-integration",
    creado_por_nombre: str | None = "Estudios Integration",
    nombre_cliente: str | None = None,
    datos_fijos: str = '{"edad": 65}',
    simulaciones: str = '[{"tasa": 5}]',
) -> None:
    cur.execute(
        "INSERT INTO tpi.estudios_pension "
        "(id_lead, creado_por_subject, creado_por_nombre, nombre_cliente, datos_fijos, simulaciones) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (id_lead, creado_por_subject, creado_por_nombre, nombre_cliente, datos_fijos, simulaciones),
    )


def test_forward_migration_aplica_y_verifica() -> None:
    _vaciar_estudios()
    # El bootstrap deja la tabla en su forma final; la reversa la elimina y el forward
    # la vuelve a crear con los grants reales.
    _apply_script(_ROLLBACK_SQL)
    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.estudios.forward_verify") as conn:
        with conn.cursor() as cur:
            for columna in (
                "id_estudio",
                "id_lead",
                "creado_por_subject",
                "creado_por_nombre",
                "actualizado_por_subject",
                "nombre_cliente",
                "datos_fijos",
                "simulaciones",
                "version_esquema",
                "created_at",
                "updated_at",
            ):
                assert _columna_existe(cur, columna)
            assert _es_not_null(cur, "id_estudio")
            assert _es_not_null(cur, "creado_por_subject")
            assert _es_not_null(cur, "datos_fijos")
            assert _es_not_null(cur, "simulaciones")
            assert _es_not_null(cur, "version_esquema")
            assert _es_not_null(cur, "created_at")
            assert _es_not_null(cur, "updated_at")
            # id_lead y nombre_cliente son opcionales.
            assert _es_not_null(cur, "id_lead") is False
            assert _es_not_null(cur, "nombre_cliente") is False

            for constraint in (
                "estudios_pension_creado_por_subject_chk",
                "estudios_pension_creado_por_nombre_chk",
                "estudios_pension_nombre_solo_sin_lead_chk",
                "estudios_pension_datos_fijos_chk",
                "estudios_pension_simulaciones_chk",
            ):
                assert _constraint_existe(cur, constraint)

            assert _index_existe(cur, "estudios_pension_id_lead_updated_at_idx")
            assert _index_existe(cur, "estudios_pension_creado_por_sin_lead_idx")

            # PUBLIC sin privilegios; tpi_app con los cuatro del contrato (el conjunto
            # exacto lo fija tests/unit/test_estudios_pension_migration_scripts.py).
            assert _public_tiene_privilegio(cur, "tpi.estudios_pension") is False
            for privilegio in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                assert _app_tiene_privilegio(cur, "tpi.estudios_pension", privilegio) is True
        conn.commit()


def test_rollback_con_filas_aborta() -> None:
    _vaciar_estudios()
    with get_db_connection(operation="integration.estudios.rollback_con_filas") as conn:
        with conn.cursor() as cur:
            _insertar_estudio(cur, id_lead=None, nombre_cliente="Cliente Sin Lead")
        conn.commit()

    with pytest.raises(psycopg.errors.RaiseException, match="012 rollback failed"):
        _apply_script(_ROLLBACK_SQL)

    with get_db_connection(operation="integration.estudios.rollback_con_filas_verify") as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('tpi.estudios_pension') AS reg")
            assert cur.fetchone()["reg"] is not None
            cur.execute("SELECT count(*) AS n FROM tpi.estudios_pension")
            assert cur.fetchone()["n"] == 1
        conn.commit()
    _vaciar_estudios()


def test_rollback_sin_filas_funciona() -> None:
    _vaciar_estudios()
    _apply_script(_ROLLBACK_SQL)
    try:
        with get_db_connection(operation="integration.estudios.rollback_sin_filas_verify") as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass('tpi.estudios_pension') AS reg")
                assert cur.fetchone()["reg"] is None
            conn.commit()
    finally:
        # Dejar el esquema en su forma final para el resto de las pruebas.
        _apply_script(_FORWARD_SQL)


def test_aplicar_dos_veces_hacia_adelante_aborta_por_el_preflight() -> None:
    # La tabla ya existe (la deja test_rollback_sin_filas_funciona en su finally).
    with pytest.raises(psycopg.errors.RaiseException, match="ya existe"):
        _apply_script(_FORWARD_SQL)


def test_estudio_valido_se_inserta() -> None:
    _vaciar_estudios()
    with get_db_connection(operation="integration.estudios.valido") as conn:
        with conn.cursor() as cur:
            _insertar_estudio(cur, id_lead=None, nombre_cliente="Cliente Sin Lead")
            cur.execute("SELECT count(*) AS n FROM tpi.estudios_pension")
            assert cur.fetchone()["n"] == 1
        conn.commit()


def test_cero_y_once_simulaciones_se_rechazan() -> None:
    _vaciar_estudios()
    # Cada CHECK se prueba en su propia conexion: tras un CheckViolation la transaccion
    # queda abortada y un segundo INSERT en la misma conexion fallaria por 25P02.
    with get_db_connection(operation="integration.estudios.simulaciones_cero") as conn:
        with conn.cursor() as cur:
            with pytest.raises(CheckViolation):
                _insertar_estudio(cur, simulaciones="[]")
    with get_db_connection(operation="integration.estudios.simulaciones_once") as conn:
        with conn.cursor() as cur:
            with pytest.raises(CheckViolation):
                _insertar_estudio(cur, simulaciones=json.dumps([{"tasa": i} for i in range(11)]))


def test_simulaciones_no_arreglo_y_datos_fijos_no_objeto_se_rechazan() -> None:
    _vaciar_estudios()
    with get_db_connection(operation="integration.estudios.simulaciones_no_arreglo") as conn:
        with conn.cursor() as cur:
            with pytest.raises(CheckViolation):
                _insertar_estudio(cur, simulaciones='{"a": 1}')
    with get_db_connection(operation="integration.estudios.datos_fijos_no_objeto") as conn:
        with conn.cursor() as cur:
            with pytest.raises(CheckViolation):
                _insertar_estudio(cur, datos_fijos="[]")


def test_json_de_mas_de_8192_bytes_se_rechaza() -> None:
    _vaciar_estudios()
    with get_db_connection(operation="integration.estudios.jsonb_tamano") as conn:
        with conn.cursor() as cur:
            with pytest.raises(CheckViolation):
                _insertar_estudio(cur, datos_fijos=json.dumps({"campo": "a" * 9000}))


def test_nombre_cliente_con_lead_se_rechaza_y_sin_lead_se_acepta() -> None:
    _vaciar_estudios()
    # El lead debe existir para llegar al CHECK (que se evalua antes que la FK).
    with get_db_connection(operation="integration.estudios.nombre_cliente.lead") as conn:
        with conn.cursor() as cur:
            id_lead = _make_lead(cur, uuid4().hex[:11])
        conn.commit()

    with get_db_connection(operation="integration.estudios.nombre_cliente.rechazo") as conn:
        with conn.cursor() as cur:
            with pytest.raises(CheckViolation):
                _insertar_estudio(cur, id_lead=id_lead, nombre_cliente="Cliente Con Lead")

    # Sin lead, el nombre es valido.
    with get_db_connection(operation="integration.estudios.nombre_cliente.acepta") as conn:
        with conn.cursor() as cur:
            _insertar_estudio(cur, id_lead=None, nombre_cliente="Cliente Sin Lead")
            cur.execute("SELECT count(*) AS n FROM tpi.estudios_pension")
            assert cur.fetchone()["n"] == 1
        conn.commit()


def test_id_lead_inexistente_se_rechaza() -> None:
    _vaciar_estudios()
    with get_db_connection(operation="integration.estudios.fk_lead") as conn:
        with conn.cursor() as cur:
            with pytest.raises(ForeignKeyViolation):
                _insertar_estudio(cur, id_lead=str(uuid4()))


def test_borrar_lead_borra_sus_estudios_y_no_los_sin_lead() -> None:
    _vaciar_estudios()
    with get_db_connection(operation="integration.estudios.cascade") as conn:
        with conn.cursor() as cur:
            id_lead = _make_lead(cur, uuid4().hex[:11])
            _insertar_estudio(cur, id_lead=id_lead)
            _insertar_estudio(cur, id_lead=None, nombre_cliente="Cliente Sin Lead")

            cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (id_lead,))

            cur.execute(
                "SELECT count(*) AS n FROM tpi.estudios_pension WHERE id_lead = %s",
                (id_lead,),
            )
            assert cur.fetchone()["n"] == 0
            cur.execute("SELECT count(*) AS n FROM tpi.estudios_pension WHERE id_lead IS NULL")
            assert cur.fetchone()["n"] == 1
        conn.commit()
