"""Contrato estatico de los scripts SQL de CRM-PROD-CONFIG-1 (migracion 016).

Estas pruebas fijan los marcadores estructurales y de seguridad del forward y de la
reversa de ``tpi.vw_solicitudes_google_sheet`` para que el contrato sea verificable
sin PostgreSQL en vivo (el comportamiento completo lo cubre
``tests/integration/test_vw_solicitudes_google_sheet_migration.py``).
"""

from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

_FORWARD = (
    _REPO_ROOT / "scripts" / "sql" / "016_create_vw_solicitudes_google_sheet.sql"
).read_text(encoding="utf-8")
_ROLLBACK = (_REPO_ROOT / "scripts" / "sql" / "016_drop_vw_solicitudes_google_sheet.sql").read_text(
    encoding="utf-8"
)

_COLUMNAS = (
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
)


def test_forward_y_rollback_son_transaccionales_y_empiezan_con_comentario() -> None:
    assert _FORWARD.strip().startswith("--")
    assert _ROLLBACK.strip().startswith("--")
    assert "BEGIN;" in _FORWARD
    assert "COMMIT;" in _FORWARD
    assert "BEGIN;" in _ROLLBACK
    assert "COMMIT;" in _ROLLBACK


def test_forward_contiene_el_preflight_de_esquema_y_tablas_base() -> None:
    assert "to_regnamespace('tpi')" in _FORWARD
    assert "'016 preflight failed: falta el esquema tpi'" in _FORWARD
    assert "to_regclass('tpi.leads')" in _FORWARD
    assert "'016 preflight failed: falta tpi.leads'" in _FORWARD
    assert "to_regclass('tpi.personas')" in _FORWARD
    assert "'016 preflight failed: falta tpi.personas'" in _FORWARD
    assert "to_regclass('tpi.consentimientos')" in _FORWARD
    assert "'016 preflight failed: falta tpi.consentimientos'" in _FORWARD


def test_forward_crea_la_vista_reemplazable_con_todas_las_columnas() -> None:
    assert "CREATE OR REPLACE VIEW tpi.vw_solicitudes_google_sheet AS" in _FORWARD
    for columna in _COLUMNAS:
        assert columna in _FORWARD


def test_forward_resuelve_el_consentimiento_con_left_join_lateral() -> None:
    assert "LEFT JOIN LATERAL (" in _FORWARD
    assert "FROM tpi.consentimientos c" in _FORWARD
    assert "c.id_lead = l.id_lead" in _FORWARD


def test_forward_no_concede_select_a_ningun_rol() -> None:
    assert "REVOKE ALL ON tpi.vw_solicitudes_google_sheet FROM PUBLIC;" in _FORWARD
    assert "REVOKE ALL ON tpi.vw_solicitudes_google_sheet FROM tpi_app" in _FORWARD
    assert "REVOKE ALL ON tpi.vw_solicitudes_google_sheet FROM tpi_mcp_ro" in _FORWARD

    grant_lines = [
        line
        for line in _FORWARD.splitlines()
        if "GRANT" in line and not line.strip().startswith("--")
    ]
    assert grant_lines == []


def test_rollback_solo_elimina_la_vista_de_forma_idempotente() -> None:
    assert "DROP VIEW tpi.vw_solicitudes_google_sheet" in _ROLLBACK
    assert "pg_views" in _ROLLBACK
    assert "viewname = 'vw_solicitudes_google_sheet'" in _ROLLBACK
