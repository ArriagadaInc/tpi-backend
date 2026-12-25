"""Static contract checks for the CRM-BD-AMBIENTE-NUEVO-1 bootstrap role script (001).

These assertions lock the structural markers of ``scripts/sql/001_create_tpi_app_role.sql``
so the fix to the two reproduced failures is verifiable even without a live PostgreSQL:

  - psql does not substitute ``:'app_role'`` inside a ``DO $$`` block, so the role name is
    passed server-side through a custom GUC (``set_config`` + ``current_setting``);
  - ``ALTER ROLE`` must not mention ``SUPERUSER``/``NOSUPERUSER``, which only a superuser
    may set (the previous second run failed with "permission denied to alter role").

The full runtime behavior is covered by ``tests/integration/test_bootstrap_role_migration.py``.
"""

from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

_FORWARD = (_REPO_ROOT / "scripts" / "sql" / "001_create_tpi_app_role.sql").read_text(
    encoding="utf-8"
)


def test_empieza_con_comentario_y_es_bootstrap_sin_transaccion() -> None:
    assert _FORWARD.strip().startswith("--")
    # El 001 es un bootstrap de psql, no una migracion transaccional.
    assert "BEGIN;" not in _FORWARD
    assert "COMMIT;" not in _FORWARD


def test_el_nombre_del_rol_es_parametrizable_con_default() -> None:
    assert "\\if :{?app_role}" in _FORWARD
    assert "\\set app_role tpi_app" in _FORWARD
    # El nombre se pasa al servidor fuera del bloque DO y se lee con current_setting.
    assert "set_config('tpi.migration.app_role'" in _FORWARD
    assert "current_setting('tpi.migration.app_role')" in _FORWARD


def test_create_role_mantiene_nosuperuser_y_alter_role_no_lo_menciona() -> None:
    assert "'CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT'" in _FORWARD
    # La segunda corrida no debe mencionar NOSUPERUSER (solo lo puede fijar un superusuario).
    assert "'ALTER ROLE %I LOGIN NOCREATEDB NOCREATEROLE NOINHERIT'" in _FORWARD
    assert "ALTER ROLE %I LOGIN NOSUPERUSER" not in _FORWARD


def test_aborta_si_el_rol_ya_existe_y_es_superusuario() -> None:
    assert "001 preflight failed: el rol % ya existe y es superusuario" in _FORWARD
    assert "rolsuper" in _FORWARD


def test_conecta_y_asigna_search_path_a_la_base_conectada() -> None:
    # La base se resuelve con current_database(), nunca con un nombre fijo.
    assert "GRANT CONNECT ON DATABASE %I TO %I" in _FORWARD
    assert "current_database()" in _FORWARD
    # search_path es una lista de dos esquemas (identificadores separados), nunca
    # un unico literal entre comillas ('tpi, public' seria un esquema inexistente).
    assert "SET search_path = %I, %I" in _FORWARD
    assert "'tpi'" in _FORWARD
    assert "'public'" in _FORWARD


def test_entrega_los_privilegios_minimos_sin_delete() -> None:
    assert 'GRANT USAGE ON SCHEMA tpi TO :"app_role"' in _FORWARD

    assert "GRANT SELECT ON TABLE" in _FORWARD
    for tabla in (
        "tpi.catalogo_afp",
        "tpi.catalogo_genero",
        "tpi.catalogo_estado_civil",
        "tpi.asesores",
    ):
        assert tabla in _FORWARD

    assert "GRANT SELECT, INSERT, UPDATE ON TABLE" in _FORWARD
    for tabla in ("tpi.personas", "tpi.leads", "tpi.consentimientos"):
        assert tabla in _FORWARD

    assert "GRANT SELECT, INSERT ON TABLE" in _FORWARD
    assert "tpi.asignaciones" in _FORWARD

    assert "GRANT INSERT ON TABLE" in _FORWARD
    assert "tpi.auditoria" in _FORWARD

    # Ningun GRANT concede DELETE (el comentario final lo documenta, pero no hay GRANT).
    grant_lines = [
        line
        for line in _FORWARD.splitlines()
        if "GRANT" in line and not line.strip().startswith("--")
    ]
    assert all("DELETE" not in line for line in grant_lines)
