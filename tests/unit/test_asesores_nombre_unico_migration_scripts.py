"""Static contract checks for the CRM-BD-AMBIENTE-NUEVO-1 migration-015 SQL scripts.

These assertions lock the structural markers of the forward/rollback scripts so the
contract is verifiable even without a live PostgreSQL (the full behavior is covered by
``tests/integration/test_asesores_nombre_unico_migration.py``).
"""

from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

_FORWARD = (_REPO_ROOT / "scripts" / "sql" / "015_create_asesores_nombre_unico.sql").read_text(
    encoding="utf-8"
)
_ROLLBACK = (_REPO_ROOT / "scripts" / "sql" / "015_drop_asesores_nombre_unico.sql").read_text(
    encoding="utf-8"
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
    assert "'015 preflight failed: falta el esquema tpi'" in _FORWARD
    assert "to_regclass('tpi.asesores')" in _FORWARD
    assert "'015 preflight failed: falta tpi.asesores'" in _FORWARD
    assert "'015 preflight failed: tpi.ux_asesores_nombre existe con otra definicion'" in _FORWARD
    assert "'015 preflight failed: hay % nombre(s) de asesor repetido(s)" in _FORWARD


def test_forward_crea_el_indice_unico_canonico() -> None:
    assert "CREATE UNIQUE INDEX ux_asesores_nombre" in _FORWARD
    assert "ON tpi.asesores (lower(nombre))" in _FORWARD


def test_forward_es_idempotente_y_no_crea_duplicado_equivalente() -> None:
    assert "RETURN" in _FORWARD
    assert "ya existe un indice unico equivalente sobre lower(nombre)" in _FORWARD
    # Detecta unicidad sobre la expresion lower(nombre) (indice de una sola expresion).
    assert "indisunique" in _FORWARD
    assert "indkey[0] = 0" in _FORWARD
    assert "pg_get_expr" in _FORWARD


def test_rollback_elimina_solo_ese_indice_y_advierte_del_dev() -> None:
    assert "to_regclass('tpi.ux_asesores_nombre')" in _ROLLBACK
    assert "DROP INDEX tpi.ux_asesores_nombre" in _ROLLBACK
    assert "en DEV este indice existia antes de la 015" in _ROLLBACK
    # No toca ninguna tabla.
    for forbidden in ("tpi.auditoria", "tpi.leads", "tpi.personas", "tpi.asignaciones"):
        assert f"DROP TABLE {forbidden}" not in _ROLLBACK
    assert "DROP TABLE" not in _ROLLBACK
