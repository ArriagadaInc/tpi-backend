"""Static contract checks for the CRM-USUARIOS-1-MIGRACION migration-013 SQL scripts.

These assertions lock the structural and security markers of the forward/rollback scripts
so the contract is verifiable even without a live PostgreSQL (the full behavior is covered
by ``tests/integration/test_usuarios_migration.py``).
"""

from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

_FORWARD = (_REPO_ROOT / "scripts" / "sql" / "013_create_usuarios.sql").read_text(encoding="utf-8")
_ROLLBACK = (_REPO_ROOT / "scripts" / "sql" / "013_drop_usuarios.sql").read_text(encoding="utf-8")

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

_ROLES = (
    "tester",
    "admin",
    "advisor",
    "coordinator",
    "executive",
    "operations",
    "readonly",
    "ceo",
    "cto",
)


def test_forward_y_rollback_son_transaccionales_y_empiezan_con_comentario() -> None:
    assert _FORWARD.strip().startswith("--")
    assert _ROLLBACK.strip().startswith("--")
    assert "BEGIN;" in _FORWARD
    assert "COMMIT;" in _FORWARD
    assert "BEGIN;" in _ROLLBACK
    assert "COMMIT;" in _ROLLBACK


def test_forward_contiene_el_preflight_completo() -> None:
    assert "to_regnamespace('tpi')" in _FORWARD
    assert "'013 preflight failed: falta el esquema tpi'" in _FORWARD
    assert "to_regclass('tpi.asesores')" in _FORWARD
    assert "'013 preflight failed: falta tpi.asesores'" in _FORWARD
    assert "pg_roles WHERE rolname = 'tpi_app'" in _FORWARD
    assert "'013 preflight failed: falta el rol tpi_app'" in _FORWARD
    assert "to_regclass('tpi.usuarios')" in _FORWARD
    assert "'013 preflight failed: tpi.usuarios ya existe'" in _FORWARD


def test_forward_crea_la_tabla_con_todas_las_columnas() -> None:
    assert "CREATE TABLE tpi.usuarios" in _FORWARD
    for columna in _COLUMNAS:
        assert columna in _FORWARD


def test_forward_declara_la_fk_opcional_a_asesores_sin_cascade() -> None:
    assert "id_asesor UUID REFERENCES tpi.asesores(id_asesor)" in _FORWARD
    assert "ON DELETE CASCADE" not in _FORWARD


def test_forward_declara_el_check_de_rol_con_todos_los_roles_de_la_app() -> None:
    assert "usuarios_rol_chk" in _FORWARD
    for rol in _ROLES:
        assert f"'{rol}'" in _FORWARD


def test_forward_crea_el_indice_unico_sin_distinguir_mayusculas() -> None:
    assert "usuarios_usuario_lower_uq" in _FORWARD
    assert "ON tpi.usuarios (lower(usuario))" in _FORWARD


def test_forward_marca_la_tabla_como_datos_sensibles() -> None:
    assert "COMMENT ON TABLE tpi.usuarios" in _FORWARD
    assert "CONTIENE DATOS SENSIBLES" in _FORWARD


def test_forward_concede_privilegios_minimos_sin_delete() -> None:
    assert "REVOKE ALL ON tpi.usuarios FROM PUBLIC" in _FORWARD
    assert "GRANT SELECT, INSERT, UPDATE ON tpi.usuarios TO tpi_app" in _FORWARD
    assert "GRANT INSERT, UPDATE ON tpi.asesores TO tpi_app" in _FORWARD
    # Los unicos GRANT son sobre tpi.usuarios y tpi.asesores, y ninguno concede DELETE.
    grant_lines = [
        line
        for line in _FORWARD.splitlines()
        if "GRANT" in line and not line.strip().startswith("--")
    ]
    assert grant_lines == [
        "GRANT SELECT, INSERT, UPDATE ON tpi.usuarios TO tpi_app;",
        "GRANT INSERT, UPDATE ON tpi.asesores TO tpi_app;",
    ]
    assert all("DELETE" not in line for line in grant_lines)


def test_rollback_revoca_privilegios_y_elimina_indice_y_tabla() -> None:
    assert "to_regclass('tpi.usuarios')" in _ROLLBACK
    assert "'013 rollback failed: tpi.usuarios tiene % filas" in _ROLLBACK
    assert "REVOKE ALL ON tpi.usuarios FROM tpi_app" in _ROLLBACK
    assert "REVOKE ALL ON tpi.usuarios FROM PUBLIC" in _ROLLBACK
    assert "REVOKE INSERT, UPDATE ON tpi.asesores FROM tpi_app" in _ROLLBACK
    assert "DROP INDEX IF EXISTS tpi.usuarios_usuario_lower_uq" in _ROLLBACK
    assert "DROP TABLE tpi.usuarios" in _ROLLBACK
    # No toca ninguna otra tabla.
    for forbidden in ("tpi.auditoria", "tpi.leads", "tpi.personas", "tpi.asesores"):
        assert f"DROP TABLE {forbidden}" not in _ROLLBACK
