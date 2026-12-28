"""Integration tests for CRM-PROD-CONFIG-1 migracion 016 (tpi.vw_solicitudes_google_sheet).

Aplican el forward y la reversa reales contra PostgreSQL
(``scripts/sql/016_create_vw_solicitudes_google_sheet.sql`` y
``scripts/sql/016_drop_vw_solicitudes_google_sheet.sql``) y demuestran:

  - que el forward crea la vista;
  - que repetir el forward es idempotente;
  - que el esquema de columnas coincide con el contrato;
  - que la vista no queda accesible a PUBLIC ni con grant explicito a tpi_app;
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


def test_view_has_no_public_or_app_grants() -> None:
    _apply_script(_ROLLBACK_SQL)
    try:
        _apply_script(_FORWARD_SQL)
        with get_db_connection(operation="integration.view016.privilegios") as conn:
            with conn.cursor() as cur:
                grantees = _explicit_grantees(cur)
                assert 0 not in grantees  # PUBLIC sin privilegios

                cur.execute("SELECT oid FROM pg_roles WHERE rolname = 'tpi_app'")
                tpi_app_row = cur.fetchone()
                if tpi_app_row is not None:
                    assert int(tpi_app_row["oid"]) not in grantees
    finally:
        _apply_script(_ROLLBACK_SQL)


def test_rollback_drops_the_view_cleanly() -> None:
    _apply_script(_ROLLBACK_SQL)
    _apply_script(_FORWARD_SQL)

    _apply_script(_ROLLBACK_SQL)
    with get_db_connection(operation="integration.view016.rollback") as conn:
        with conn.cursor() as cur:
            assert _view_exists(cur) is False
