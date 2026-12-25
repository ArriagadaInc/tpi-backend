"""Integration tests for CRM-BD-AMBIENTE-NUEVO-1 script 001 (rol de aplicacion).

Ejecuta ``scripts/sql/001_create_tpi_app_role.sql`` con psql real como un administrador
con CREATEROLE y sin superusuario, dos veces, con un rol de prueba, y comprueba la lista
exacta de privilegios y atributos. Tambien verifica que aborta si el rol ya existe y es
superusuario, y que nunca modifica el superusuario del servicio de CI (tpi_app).

Para replicar a ``tpi_admin`` en RDS (dueno de la base y con CREATEROLE, sin superusuario),
la prueba crea una base de datos dedicada de la que el rol administrador de prueba es dueno,
y ahi crea el esquema minimo que el script 001 referencia. Las claves de prueba se generan
dentro de la prueba (``secrets.token_hex``) y se pasan a psql por ``PGPASSWORD``; nunca se
imprimen ni se guardan.
"""

from __future__ import annotations

import os
import secrets
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from psycopg import connect
from psycopg.rows import dict_row

from app.config import get_settings
from app.database.healthcheck import full_health_check

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_FORWARD_SQL = _REPO_ROOT / "scripts" / "sql" / "001_create_tpi_app_role.sql"

_ADMIN_ROLE = "tpi_admin_test_001"
_APP_ROLE = "tpi_app_test_001"
_SUPER_ROLE = "tpi_super_test_001"
_DB_NAME = "tpi_role_test_001"

_TABLAS_SELECT = ("catalogo_afp", "catalogo_genero", "catalogo_estado_civil", "asesores")
_TABLAS_SELECT_INSERT_UPDATE = ("personas", "leads", "consentimientos")
_TABLAS_TODAS = _TABLAS_SELECT + _TABLAS_SELECT_INSERT_UPDATE + ("asignaciones", "auditoria")

_SCHEMA_MINIMO = """
CREATE SCHEMA IF NOT EXISTS tpi;
CREATE TABLE IF NOT EXISTS tpi.catalogo_afp (id integer);
CREATE TABLE IF NOT EXISTS tpi.catalogo_genero (id integer);
CREATE TABLE IF NOT EXISTS tpi.catalogo_estado_civil (id integer);
CREATE TABLE IF NOT EXISTS tpi.asesores (id integer);
CREATE TABLE IF NOT EXISTS tpi.personas (id integer);
CREATE TABLE IF NOT EXISTS tpi.leads (id integer);
CREATE TABLE IF NOT EXISTS tpi.consentimientos (id integer);
CREATE TABLE IF NOT EXISTS tpi.asignaciones (id integer);
CREATE TABLE IF NOT EXISTS tpi.auditoria (id integer);
"""


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integracion")


def _psql_bin() -> str:
    psql = shutil.which("psql")
    if psql is None:
        pytest.fail("psql no esta disponible; la prueba del 001 no puede ejecutarse")
    return psql


def _admin_connect(admin_role: str, admin_password: str) -> Any:
    cfg = get_settings().database_config
    return connect(
        host=cfg.host,
        port=cfg.port,
        dbname=_DB_NAME,
        user=admin_role,
        password=admin_password,
        autocommit=True,
        row_factory=dict_row,
    )


@pytest.fixture(scope="module")
def role_env() -> Iterator[tuple[str, str, str, str]]:
    """Crea la base dedicada y el rol administrador; devuelve (admin_role, admin_password, app_role, db_name)."""
    admin_password = secrets.token_hex(16)

    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {_DB_NAME} WITH (FORCE)")
        conn.execute(f"DROP ROLE IF EXISTS {_SUPER_ROLE}")
        conn.execute(f"DROP ROLE IF EXISTS {_APP_ROLE}")
        conn.execute(f"DROP ROLE IF EXISTS {_ADMIN_ROLE}")
        conn.execute(
            f"CREATE ROLE {_ADMIN_ROLE} LOGIN CREATEROLE NOSUPERUSER PASSWORD '{admin_password}'"
        )
        conn.execute(f"CREATE DATABASE {_DB_NAME} OWNER {_ADMIN_ROLE}")

    with _admin_connect(_ADMIN_ROLE, admin_password) as conn:
        conn.execute(_SCHEMA_MINIMO)

    yield (_ADMIN_ROLE, admin_password, _APP_ROLE, _DB_NAME)

    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {_DB_NAME} WITH (FORCE)")
        conn.execute(f"DROP ROLE IF EXISTS {_SUPER_ROLE}")
        conn.execute(f"DROP ROLE IF EXISTS {_APP_ROLE}")
        conn.execute(f"DROP ROLE IF EXISTS {_ADMIN_ROLE}")


def _run_script(
    admin_role: str, admin_password: str, app_role: str
) -> subprocess.CompletedProcess[str]:
    cfg = get_settings().database_config
    cmd = [
        _psql_bin(),
        "-h",
        str(cfg.host),
        "-p",
        str(cfg.port),
        "-U",
        admin_role,
        "-d",
        _DB_NAME,
        "-v",
        "ON_ERROR_STOP=1",
        "-v",
        f"app_role={app_role}",
        "-f",
        str(_FORWARD_SQL),
    ]
    env = {**os.environ, "PGPASSWORD": admin_password}
    return subprocess.run(cmd, env=env, capture_output=True, text=True)


def _atributos_rol(cur, rolname: str) -> tuple[bool, bool, bool, bool, bool]:
    cur.execute(
        "SELECT rolsuper, rolcreaterole, rolcreatedb, rolinherit, rolcanlogin "
        "FROM pg_roles WHERE rolname = %s",
        (rolname,),
    )
    row = cur.fetchone()
    assert row is not None, f"rol {rolname} no existe"
    return (
        bool(row["rolsuper"]),
        bool(row["rolcreaterole"]),
        bool(row["rolcreatedb"]),
        bool(row["rolinherit"]),
        bool(row["rolcanlogin"]),
    )


def test_script_001_corre_dos_veces_y_entrega_los_privilegios_exactos(role_env) -> None:
    admin_role, admin_password, app_role, _db_name = role_env
    ci_user = get_settings().database_config.user

    with _admin_connect(admin_role, admin_password) as conn:
        with conn.cursor() as cur:
            ci_before = _atributos_rol(cur, ci_user)

    # Primera corrida (crea el rol) y segunda corrida (idempotente): ambas sin error.
    primera = _run_script(admin_role, admin_password, app_role)
    assert primera.returncode == 0, primera.stderr
    segunda = _run_script(admin_role, admin_password, app_role)
    assert segunda.returncode == 0, segunda.stderr

    with _admin_connect(admin_role, admin_password) as conn:
        with conn.cursor() as cur:
            # Atributos del rol de aplicacion.
            assert _atributos_rol(cur, app_role) == (False, False, False, False, True)

            # CONNECT sobre la base conectada y USAGE sobre el esquema.
            cur.execute(
                "SELECT has_database_privilege(%s, current_database(), 'CONNECT') AS ok",
                (app_role,),
            )
            assert cur.fetchone()["ok"] is True, "CONNECT"
            cur.execute("SELECT has_schema_privilege(%s, 'tpi', 'USAGE') AS ok", (app_role,))
            assert cur.fetchone()["ok"] is True, "USAGE"

            # SELECT en catalogos y asesores.
            for tabla in _TABLAS_SELECT:
                cur.execute(
                    "SELECT has_table_privilege(%s, %s, 'SELECT') AS ok",
                    (app_role, f"tpi.{tabla}"),
                )
                assert cur.fetchone()["ok"] is True, tabla

            # SELECT, INSERT, UPDATE en personas, leads y consentimientos.
            for tabla in _TABLAS_SELECT_INSERT_UPDATE:
                for privilegio in ("SELECT", "INSERT", "UPDATE"):
                    cur.execute(
                        "SELECT has_table_privilege(%s, %s, %s) AS ok",
                        (app_role, f"tpi.{tabla}", privilegio),
                    )
                    assert cur.fetchone()["ok"] is True, (tabla, privilegio)

            # SELECT, INSERT en asignaciones e INSERT en auditoria.
            for privilegio in ("SELECT", "INSERT"):
                cur.execute(
                    "SELECT has_table_privilege(%s, 'tpi.asignaciones', %s) AS ok",
                    (app_role, privilegio),
                )
                assert cur.fetchone()["ok"] is True, privilegio
            cur.execute(
                "SELECT has_table_privilege(%s, 'tpi.auditoria', 'INSERT') AS ok",
                (app_role,),
            )
            assert cur.fetchone()["ok"] is True, "INSERT auditoria"

            # Sin DELETE en ninguna tabla.
            for tabla in _TABLAS_TODAS:
                cur.execute(
                    "SELECT has_table_privilege(%s, %s, 'DELETE') AS ok",
                    (app_role, f"tpi.{tabla}"),
                )
                assert cur.fetchone()["ok"] is False, tabla

            # search_path = tpi, public para la base conectada.
            cur.execute(
                "SELECT array_to_string(setconfig, ';') AS cfg "
                "FROM pg_db_role_setting "
                "WHERE setrole = %s::regrole "
                "  AND setdatabase = (SELECT oid FROM pg_database WHERE datname = current_database())",
                (app_role,),
            )
            cfg_row = cur.fetchone()
            assert cfg_row is not None, "sin pg_db_role_setting para el rol"
            assert "search_path" in cfg_row["cfg"] and "tpi" in cfg_row["cfg"], cfg_row["cfg"]

            # El superusuario del servicio de CI no fue modificado.
            assert _atributos_rol(cur, ci_user) == ci_before


def test_script_001_aborta_si_el_rol_ya_existe_y_es_superusuario(role_env) -> None:
    admin_role, admin_password, _app_role, _db_name = role_env
    super_password = secrets.token_hex(16)

    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.execute(f"DROP ROLE IF EXISTS {_SUPER_ROLE}")
        conn.execute(f"CREATE ROLE {_SUPER_ROLE} LOGIN SUPERUSER PASSWORD '{super_password}'")

    try:
        result = _run_script(admin_role, admin_password, _SUPER_ROLE)
        assert result.returncode != 0
        assert "superusuario" in result.stderr
    finally:
        with connect(get_settings().get_database_url(), autocommit=True) as conn:
            conn.execute(f"DROP ROLE IF EXISTS {_SUPER_ROLE}")
