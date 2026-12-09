"""Static contract checks for the CRM-SIM-3-ESTUDIO-MIGRACION migration-012 SQL scripts.

These assertions lock the structural and security markers of the forward/rollback scripts
so the contract is verifiable even without a live PostgreSQL (the full behavior is covered
by ``tests/integration/test_estudios_pension_migration.py``).
"""

from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

_FORWARD = (_REPO_ROOT / "scripts" / "sql" / "012_create_estudios_pension.sql").read_text(
    encoding="utf-8"
)
_ROLLBACK = (_REPO_ROOT / "scripts" / "sql" / "012_drop_estudios_pension.sql").read_text(
    encoding="utf-8"
)

_COLUMNAS = (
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
    assert "'012 preflight failed: falta el esquema tpi'" in _FORWARD
    assert "to_regclass('tpi.leads')" in _FORWARD
    assert "'012 preflight failed: falta tpi.leads'" in _FORWARD
    assert "pg_roles WHERE rolname = 'tpi_app'" in _FORWARD
    assert "'012 preflight failed: falta el rol tpi_app'" in _FORWARD
    assert "to_regclass('tpi.estudios_pension')" in _FORWARD
    assert "'012 preflight failed: tpi.estudios_pension ya existe'" in _FORWARD


def test_forward_crea_la_tabla_con_todas_las_columnas() -> None:
    assert "CREATE TABLE tpi.estudios_pension" in _FORWARD
    for columna in _COLUMNAS:
        assert columna in _FORWARD


def test_forward_declara_la_fk_cascade_y_la_columna_lead_opcional() -> None:
    assert "id_lead UUID REFERENCES tpi.leads(id_lead) ON DELETE CASCADE" in _FORWARD
    assert "ON DELETE CASCADE" in _FORWARD


def test_forward_declara_los_checks_de_texto_y_nombre_solo_sin_lead() -> None:
    assert "estudios_pension_creado_por_subject_chk" in _FORWARD
    assert "char_length(creado_por_subject) BETWEEN 1 AND 150" in _FORWARD
    assert "estudios_pension_creado_por_nombre_chk" in _FORWARD
    assert "estudios_pension_nombre_solo_sin_lead_chk" in _FORWARD
    assert "id_lead IS NULL OR nombre_cliente IS NULL" in _FORWARD


def test_forward_declara_los_checks_de_jsonb_forma_y_tamano() -> None:
    assert "estudios_pension_datos_fijos_chk" in _FORWARD
    assert "jsonb_typeof(datos_fijos) = 'object'" in _FORWARD
    assert "octet_length(datos_fijos::text) <= 8192" in _FORWARD
    assert "estudios_pension_simulaciones_chk" in _FORWARD
    assert "jsonb_typeof(simulaciones) = 'array'" in _FORWARD
    assert "jsonb_array_length(simulaciones) BETWEEN 1 AND 10" in _FORWARD
    assert "octet_length(simulaciones::text) <= 8192" in _FORWARD
    # El CHECK evalua jsonb_array_length solo cuando el valor es un arreglo (CASE).
    assert "ELSE FALSE" in _FORWARD


def test_forward_crea_los_dos_indices_parciales() -> None:
    assert "estudios_pension_id_lead_updated_at_idx" in _FORWARD
    assert "ON tpi.estudios_pension (id_lead, updated_at DESC)" in _FORWARD
    assert "WHERE id_lead IS NOT NULL" in _FORWARD
    assert "estudios_pension_creado_por_sin_lead_idx" in _FORWARD
    assert "ON tpi.estudios_pension (creado_por_subject, updated_at DESC)" in _FORWARD
    assert "WHERE id_lead IS NULL" in _FORWARD


def test_forward_marca_la_tabla_como_datos_personales() -> None:
    assert "COMMENT ON TABLE tpi.estudios_pension" in _FORWARD
    assert "CONTIENE DATOS PERSONALES" in _FORWARD


def test_forward_concede_privilegios_minimos_solo_sobre_la_tabla() -> None:
    assert "REVOKE ALL ON tpi.estudios_pension FROM PUBLIC" in _FORWARD
    assert "GRANT SELECT, INSERT, UPDATE, DELETE ON tpi.estudios_pension TO tpi_app" in _FORWARD
    # No se introduce ningun GRANT sobre otra tabla.
    grant_lines = [
        line
        for line in _FORWARD.splitlines()
        if "GRANT" in line and not line.strip().startswith("--")
    ]
    assert grant_lines == [
        "GRANT SELECT, INSERT, UPDATE, DELETE ON tpi.estudios_pension TO tpi_app;"
    ]


def test_rollback_revoca_privilegios_y_elimina_indices_y_tabla() -> None:
    assert "to_regclass('tpi.estudios_pension')" in _ROLLBACK
    assert "'012 rollback failed: tpi.estudios_pension tiene % filas" in _ROLLBACK
    assert "REVOKE ALL ON tpi.estudios_pension FROM tpi_app" in _ROLLBACK
    assert "REVOKE ALL ON tpi.estudios_pension FROM PUBLIC" in _ROLLBACK
    assert "DROP INDEX IF EXISTS tpi.estudios_pension_id_lead_updated_at_idx" in _ROLLBACK
    assert "DROP INDEX IF EXISTS tpi.estudios_pension_creado_por_sin_lead_idx" in _ROLLBACK
    assert "DROP TABLE tpi.estudios_pension" in _ROLLBACK
    # No toca ninguna otra tabla.
    for forbidden in ("tpi.auditoria", "tpi.leads", "tpi.personas"):
        assert f"DROP TABLE {forbidden}" not in _ROLLBACK
