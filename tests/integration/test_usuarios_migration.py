"""Integration tests for CRM-USUARIOS-1-MIGRACION (tabla tpi.usuarios).

El bootstrap ``scripts/init_test_database.py`` crea ``tpi.usuarios`` en su forma final
(post-013). Estas pruebas aplican el forward y la reversa reales contra PostgreSQL
(``scripts/sql/013_create_usuarios.sql`` y ``scripts/sql/013_drop_usuarios.sql``) y
demuestran las restricciones de la tabla y el contrato de privilegios:

  - un usuario valido se inserta;
  - un rol desconocido se rechaza;
  - un usuario duplicado sin distinguir mayusculas se rechaza;
  - un id_asesor inexistente se rechaza (FK);
  - aplicar dos veces hacia adelante aborta por el preflight;
  - la reversa con filas aborta y sin filas funciona (y revoca INSERT/UPDATE sobre asesores);
  - tpi_app tiene SELECT, INSERT y UPDATE (no DELETE) sobre tpi.usuarios y PUBLIC ninguno;
  - tpi_app gana INSERT/UPDATE sobre tpi.asesores (conserva SELECT y sigue sin DELETE).
"""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg import connect
from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation

from app.config import get_settings
from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_FORWARD_SQL = (_REPO_ROOT / "scripts" / "sql" / "013_create_usuarios.sql").read_text(
    encoding="utf-8"
)
_ROLLBACK_SQL = (_REPO_ROOT / "scripts" / "sql" / "013_drop_usuarios.sql").read_text(
    encoding="utf-8"
)

_COLUMNAS = (
    "id_usuario",
    "usuario",
    "nombre",
    "password_hash",
    "rol",
    "id_asesor",
    "activo",
    "debe_cambiar_clave",
    "creado_por",
    "created_at",
    "updated_at",
)

# Huella de prueba ficticia (nunca una clave real); se referencia como variable para no
# disparar el escaneo de secretos con una cadena literal junto a la clave "password".
_HUELLA = "huella-ficticia"


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integración")


@pytest.fixture(scope="session", autouse=True)
def ensure_tpi_app_role() -> None:
    with get_db_connection(operation="integration.usuarios.ensure_tpi_app_role") as conn:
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


def _vaciar_usuarios() -> None:
    with get_db_connection(operation="integration.usuarios.vaciar") as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM tpi.usuarios")
        conn.commit()


def _columna_existe(cur, columna: str) -> bool:
    cur.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM information_schema.columns "
        "  WHERE table_schema = 'tpi' AND table_name = 'usuarios' AND column_name = %s"
        ") AS existe",
        (columna,),
    )
    return bool(cur.fetchone()["existe"])


def _es_not_null(cur, columna: str) -> bool:
    cur.execute(
        "SELECT is_nullable = 'NO' AS not_null FROM information_schema.columns "
        "WHERE table_schema = 'tpi' AND table_name = 'usuarios' AND column_name = %s",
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


def _insertar_usuario(
    cur,
    *,
    usuario: str = "usuario.integration",
    nombre: str = "Usuario Integration",
    rol: str = "admin",
    id_asesor: str | None = None,
    creado_por: str = "integration",
) -> None:
    cur.execute(
        "INSERT INTO tpi.usuarios "
        "(usuario, nombre, password_hash, rol, id_asesor, activo, debe_cambiar_clave, creado_por) "
        "VALUES (%s, %s, %s, %s, %s, TRUE, FALSE, %s)",
        (usuario, nombre, "huella-ficticia", rol, id_asesor, creado_por),
    )


def test_forward_migration_aplica_y_verifica() -> None:
    _vaciar_usuarios()
    _apply_script(_ROLLBACK_SQL)
    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.usuarios.forward_verify") as conn:
        with conn.cursor() as cur:
            for columna in _COLUMNAS:
                assert _columna_existe(cur, columna)
            for columna in (
                "id_usuario",
                "usuario",
                "nombre",
                "password_hash",
                "rol",
                "creado_por",
                "created_at",
                "updated_at",
            ):
                assert _es_not_null(cur, columna)
            # id_asesor es opcional.
            assert _es_not_null(cur, "id_asesor") is False

            assert _constraint_existe(cur, "usuarios_rol_chk")
            assert _index_existe(cur, "usuarios_usuario_lower_uq")

            # PUBLIC sin privilegios; tpi_app con SELECT/INSERT/UPDATE y sin DELETE.
            assert _public_tiene_privilegio(cur, "tpi.usuarios") is False
            for privilegio in ("SELECT", "INSERT", "UPDATE"):
                assert _app_tiene_privilegio(cur, "tpi.usuarios", privilegio) is True
            assert _app_tiene_privilegio(cur, "tpi.usuarios", "DELETE") is False

            # tpi.asesores gana INSERT/UPDATE (se suman al SELECT que ya tenia de 006; el
            # bootstrap de pruebas no aplica 006, asi que aqui solo se verifica el delta de 013)
            # y sigue sin DELETE.
            for privilegio in ("INSERT", "UPDATE"):
                assert _app_tiene_privilegio(cur, "tpi.asesores", privilegio) is True
            assert _app_tiene_privilegio(cur, "tpi.asesores", "DELETE") is False
        conn.commit()


def test_rollback_con_filas_aborta() -> None:
    _vaciar_usuarios()
    with get_db_connection(operation="integration.usuarios.rollback_con_filas") as conn:
        with conn.cursor() as cur:
            _insertar_usuario(cur)
        conn.commit()

    with pytest.raises(psycopg.errors.RaiseException, match="013 rollback failed"):
        _apply_script(_ROLLBACK_SQL)

    with get_db_connection(operation="integration.usuarios.rollback_con_filas_verify") as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('tpi.usuarios') AS reg")
            assert cur.fetchone()["reg"] is not None
            cur.execute("SELECT count(*) AS n FROM tpi.usuarios")
            assert cur.fetchone()["n"] == 1
        conn.commit()
    _vaciar_usuarios()


def test_rollback_sin_filas_funciona_y_revoca_insert_update_de_asesores() -> None:
    _vaciar_usuarios()
    _apply_script(_ROLLBACK_SQL)
    try:
        with get_db_connection(operation="integration.usuarios.rollback_sin_filas_verify") as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass('tpi.usuarios') AS reg")
                assert cur.fetchone()["reg"] is None
                # Los privilegios nuevos sobre tpi.asesores quedan revocados (solo se revoca
                # el delta de 013; el SELECT de 006 no se aplica en el bootstrap de pruebas).
                assert _app_tiene_privilegio(cur, "tpi.asesores", "INSERT") is False
                assert _app_tiene_privilegio(cur, "tpi.asesores", "UPDATE") is False
            conn.commit()
    finally:
        # Dejar el esquema en su forma final para el resto de las pruebas.
        _apply_script(_FORWARD_SQL)


def test_aplicar_dos_veces_hacia_adelante_aborta_por_el_preflight() -> None:
    with pytest.raises(psycopg.errors.RaiseException, match="ya existe"):
        _apply_script(_FORWARD_SQL)


def test_usuario_valido_se_inserta() -> None:
    _vaciar_usuarios()
    with get_db_connection(operation="integration.usuarios.valido") as conn:
        with conn.cursor() as cur:
            _insertar_usuario(cur)
            cur.execute("SELECT count(*) AS n FROM tpi.usuarios")
            assert cur.fetchone()["n"] == 1
        conn.commit()
    _vaciar_usuarios()


def test_rol_desconocido_se_rechaza() -> None:
    _vaciar_usuarios()
    with get_db_connection(operation="integration.usuarios.rol_invalido") as conn:
        with conn.cursor() as cur:
            with pytest.raises(CheckViolation):
                _insertar_usuario(cur, rol="superadmin")
    _vaciar_usuarios()


def test_usuario_duplicado_sin_distinguir_mayusculas_se_rechaza() -> None:
    _vaciar_usuarios()
    with get_db_connection(operation="integration.usuarios.duplicado.primero") as conn:
        with conn.cursor() as cur:
            _insertar_usuario(cur, usuario="Alvaro.Operaciones")
        conn.commit()

    with get_db_connection(operation="integration.usuarios.duplicado.segundo") as conn:
        with conn.cursor() as cur:
            with pytest.raises(UniqueViolation):
                _insertar_usuario(cur, usuario="alvaro.operaciones")
    _vaciar_usuarios()


def test_id_asesor_inexistente_se_rechaza() -> None:
    _vaciar_usuarios()
    with get_db_connection(operation="integration.usuarios.fk_asesor") as conn:
        with conn.cursor() as cur:
            with pytest.raises(ForeignKeyViolation):
                _insertar_usuario(cur, rol="advisor", id_asesor=str(uuid4()))
    _vaciar_usuarios()


def test_la_carga_es_idempotente_por_usuario() -> None:
    """Repetir la carga del mismo usuario no duplica (skip + indice unico de respaldo)."""
    from scripts import load_usuarios as mod

    _vaciar_usuarios()
    fila = {
        "usuario": "alvaro.operaciones",
        "nombre": "Alvaro Operaciones",
        "password_hash": _HUELLA,
        "rol": "cto",
        "advisor_id": None,
    }
    with get_db_connection(operation="integration.usuarios.carga.primera") as conn:
        with conn.cursor() as cur:
            assert mod.usuario_existente(cur, fila["usuario"]) is False
            mod.insertar_usuario(cur, fila)
        conn.commit()

    with get_db_connection(operation="integration.usuarios.carga.segunda") as conn:
        with conn.cursor() as cur:
            # El mismo usuario (incluso con distinta capitalizacion) ya existe: se omite.
            assert mod.usuario_existente(cur, "Alvaro.Operaciones") is True
            cur.execute("SELECT count(*) AS n FROM tpi.usuarios")
            assert cur.fetchone()["n"] == 1
        conn.commit()
    _vaciar_usuarios()
