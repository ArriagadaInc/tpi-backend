"""Integration tests for CRM-PROD-CONFIG-1 migracion 016 (tpi.vw_solicitudes_google_sheet).

Aplican el forward y la reversa reales contra PostgreSQL
(``scripts/sql/016_create_vw_solicitudes_google_sheet.sql`` y
``scripts/sql/016_drop_vw_solicitudes_google_sheet.sql``) y demuestran:

  - que el forward crea la vista;
  - que repetir el forward es idempotente;
  - que el esquema de columnas coincide con el contrato;
  - que el forward revoca SELECT a PUBLIC y a los roles de aplicacion/lectura no
    duenos (tpi_app y tpi_mcp_ro), incluido el caso de drift (un grant previo sobre la
    vista se elimina al repetir el forward);
  - que la reversa elimina la vista de forma limpia.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from psycopg import connect

from app.config import get_settings
from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_FORWARD_SQL = (
    _REPO_ROOT / "scripts" / "sql" / "016_create_vw_solicitudes_google_sheet.sql"
).read_text(encoding="utf-8")
_ROLLBACK_SQL = (
    _REPO_ROOT / "scripts" / "sql" / "016_drop_vw_solicitudes_google_sheet.sql"
).read_text(encoding="utf-8")

_VIEW_NAME = "tpi.vw_solicitudes_google_sheet"

# Roles NOLOGIN no-superusuarios que la prueba crea para verificar el aislamiento.
# tpi_app_probe representa a la aplicacion (tpi_app) pero NO es el usuario de conexion
# de CI, de modo que has_table_privilege mide el grant real y no el acceso de
# superusuario/dueno que tpi_app tiene en el contenedor de tests.
_APP_PROBE_ROLE = "tpi_app_probe"
_MCP_READONLY_ROLE = "tpi_mcp_ro"

_EXPECTED_COLUMNS = [
    "fecha_registro",
    "nombre_completo",
    "rut",
    "correo_electronico",
    "telefono",
    "fecha_nacimiento",
    "genero",
    "estado_civil",
    "afp_actual",
    "saldo_acumulado_afp",
    "comentarios_adicionales",
    "acepta_terminos_y_privacidad",
    "autoriza_contacto",
    "id_solicitud",
    "estado_lead",
    "origen_lead",
]


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integracion")


def _apply_script(sql: str) -> None:
    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.execute(sql)


def _view_exists(cur) -> bool:
    cur.execute("SELECT to_regclass(%s) IS NOT NULL AS existe", (_VIEW_NAME,))
    return bool(cur.fetchone()["existe"])


def _view_columns(cur) -> list[str]:
    cur.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'tpi' AND table_name = 'vw_solicitudes_google_sheet'
        ORDER BY ordinal_position
        """)
    return [str(row["column_name"]) for row in cur.fetchall()]


def _explicit_grantees(cur) -> set[int]:
    """Devuelve los oid de los roles con grant explicito (entrada en relacl)."""
    cur.execute(
        """
        SELECT a.grantee::bigint AS grantee_oid
        FROM pg_class c
        CROSS JOIN LATERAL aclexplode(c.relacl) AS a
        WHERE c.oid = %s::regclass
        """,
        (_VIEW_NAME,),
    )
    return {int(row["grantee_oid"]) for row in cur.fetchall()}


def _role_exists(cur, role: str) -> bool:
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
    return cur.fetchone() is not None


def _ensure_role(cur, role: str) -> bool:
    """Crea el rol NOLOGIN no-superusuario si no existe. Devuelve True si lo creo."""
    if _role_exists(cur, role):
        return False
    cur.execute(f"CREATE ROLE {role} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT")
    return True


def _drop_created_roles(roles: list[str]) -> None:
    if not roles:
        return
    with get_db_connection(operation="integration.view016.cleanup_roles") as conn:
        with conn.cursor() as cur:
            for role in roles:
                cur.execute(f"DROP ROLE IF EXISTS {role}")
        conn.commit()


def _has_select(cur, role: str) -> bool:
    cur.execute(
        "SELECT has_table_privilege(%s, %s, 'SELECT') AS ok",
        (role, _VIEW_NAME),
    )
    return bool(cur.fetchone()["ok"])


def test_forward_creates_the_view() -> None:
    _apply_script(_ROLLBACK_SQL)
    try:
        _apply_script(_FORWARD_SQL)
        with get_db_connection(operation="integration.view016.crea") as conn:
            with conn.cursor() as cur:
                assert _view_exists(cur)
    finally:
        _apply_script(_ROLLBACK_SQL)


def test_forward_is_idempotent() -> None:
    _apply_script(_ROLLBACK_SQL)
    try:
        _apply_script(_FORWARD_SQL)
        _apply_script(_FORWARD_SQL)  # segunda corrida no debe fallar
        with get_db_connection(operation="integration.view016.idempotente") as conn:
            with conn.cursor() as cur:
                assert _view_exists(cur)
    finally:
        _apply_script(_ROLLBACK_SQL)


def test_view_column_schema_matches_contract() -> None:
    _apply_script(_ROLLBACK_SQL)
    try:
        _apply_script(_FORWARD_SQL)
        with get_db_connection(operation="integration.view016.columnas") as conn:
            with conn.cursor() as cur:
                assert _view_columns(cur) == _EXPECTED_COLUMNS
    finally:
        _apply_script(_ROLLBACK_SQL)


def test_view_revokes_public_app_and_mcp_grants() -> None:
    _apply_script(_ROLLBACK_SQL)
    created_roles: list[str] = []
    try:
        _apply_script(_FORWARD_SQL)

        with get_db_connection(operation="integration.view016.privilegios_setup") as conn:
            with conn.cursor() as cur:
                # Roles NOLOGIN no-superusuarios: tpi_mcp_ro y un rol equivalente a la
                # app que no es el usuario de conexion de CI.
                for role in (_APP_PROBE_ROLE, _MCP_READONLY_ROLE):
                    if _ensure_role(cur, role):
                        created_roles.append(role)
                # Drift: privilegios previos que el forward debe revocar al repetirse.
                cur.execute(
                    f"GRANT SELECT ON {_VIEW_NAME} TO PUBLIC, "
                    f"{_APP_PROBE_ROLE}, {_MCP_READONLY_ROLE}"
                )
            conn.commit()

        # Repetir el forward: debe revocar el drift de PUBLIC y de los roles no duenos.
        _apply_script(_FORWARD_SQL)

        with get_db_connection(operation="integration.view016.privilegios_verify") as conn:
            with conn.cursor() as cur:
                assert _has_select(cur, _APP_PROBE_ROLE) is False
                assert _has_select(cur, _MCP_READONLY_ROLE) is False
                # relacl sin grants residuales: ni PUBLIC (oid 0) ni ningun rol
                # distinto del dueno (el dueno no aparece en relacl).
                assert _explicit_grantees(cur) == set()
    finally:
        _apply_script(_ROLLBACK_SQL)
        _drop_created_roles(created_roles)


def test_rollback_drops_the_view_cleanly() -> None:
    _apply_script(_ROLLBACK_SQL)
    _apply_script(_FORWARD_SQL)

    _apply_script(_ROLLBACK_SQL)
    with get_db_connection(operation="integration.view016.rollback") as conn:
        with conn.cursor() as cur:
            assert _view_exists(cur) is False
