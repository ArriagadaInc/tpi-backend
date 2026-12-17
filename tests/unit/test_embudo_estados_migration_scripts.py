"""Static contract checks for the CRM-EMBUDO-1-MIGRACION migration-014 SQL scripts.

These assertions lock the structural and security markers of the forward/rollback/preview
scripts so the contract is verifiable even without a live PostgreSQL (the full behavior is
covered by ``tests/integration/test_embudo_estados_migration.py``).
"""

from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

_FORWARD = (_REPO_ROOT / "scripts" / "sql" / "014_create_embudo_estados.sql").read_text(
    encoding="utf-8"
)
_ROLLBACK = (_REPO_ROOT / "scripts" / "sql" / "014_drop_embudo_estados.sql").read_text(
    encoding="utf-8"
)
_PREVIEW = (_REPO_ROOT / "scripts" / "sql" / "014_preview_embudo_estados.sql").read_text(
    encoding="utf-8"
)

_CONVERSIONES = (
    ("sin_contacto", "asignado"),
    ("ficha_generada", "reunion_realizada"),
    ("no_interesado", "perdido"),
    ("datos_erroneos", "perdido"),
    ("no_contactado", "perdido"),
    ("perdido", "perdido"),
)

_MOTIVOS = (
    "no le interesa",
    "datos erróneos",
    "no contestó en 14 días",
    "otro",
)

# Los seis motivos válidos del embudo (lista aprobada por el humano; resuelve R2).
_MOTIVOS_EMBUDO = (
    "no le interesa",
    "no contestó en 14 días",
    "datos erróneos",
    "se arrepintió en el trámite",
    "pidió no ser contactado",
    "otro",
)


def test_forward_y_rollback_son_transaccionales_y_empiezan_con_comentario() -> None:
    assert _FORWARD.strip().startswith("--")
    assert _ROLLBACK.strip().startswith("--")
    assert "BEGIN;" in _FORWARD
    assert "COMMIT;" in _FORWARD
    assert "BEGIN;" in _ROLLBACK
    assert "COMMIT;" in _ROLLBACK


def test_preview_es_solo_lectura() -> None:
    assert _PREVIEW.strip().startswith("--")
    # El preview no es transaccional y no escribe: solo SELECT (emitido como NOTICE).
    assert "BEGIN;" not in _PREVIEW
    assert "COMMIT;" not in _PREVIEW
    assert "INSERT" not in _PREVIEW
    assert "UPDATE" not in _PREVIEW
    assert "DELETE" not in _PREVIEW


def test_preview_detecta_la_columna_y_cubre_ambos_esquemas() -> None:
    # R1: la vista previa debe funcionar sobre el esquema previo a 014 (sin
    # motivo_perdida) y también después de aplicarla. Para eso detecta la columna y
    # separa el caso de la regla 'perdido -> perdido'.
    assert "column_name = 'motivo_perdida'" in _PREVIEW
    assert "RAISE NOTICE" in _PREVIEW
    # Rama post-014: solo los 'perdido' que siguen sin motivo.
    assert "AND motivo_perdida IS NULL" in _PREVIEW
    assert _PREVIEW.count("AND motivo_perdida IS NULL") == 1
    # Rama pre-014: la regla 'perdido -> perdido' sin depender de la columna; en total
    # la condición 'estado_lead = perdido' aparece en las dos ramas.
    assert _PREVIEW.count("WHERE estado_lead = 'perdido'") == 2


def test_forward_contiene_el_preflight_completo() -> None:
    assert "to_regnamespace('tpi')" in _FORWARD
    assert "'014 preflight failed: falta el esquema tpi'" in _FORWARD
    assert "to_regclass('tpi.leads')" in _FORWARD
    assert "'014 preflight failed: falta tpi.leads'" in _FORWARD
    assert "column_name = 'estado_lead'" in _FORWARD
    assert "'014 preflight failed: falta tpi.leads.estado_lead'" in _FORWARD
    assert "pg_roles WHERE rolname = 'tpi_app'" in _FORWARD
    assert "'014 preflight failed: falta el rol tpi_app'" in _FORWARD


def test_forward_agrega_las_dos_columnas_nuevas() -> None:
    assert "ADD COLUMN IF NOT EXISTS motivo_perdida VARCHAR(50)" in _FORWARD
    assert "ADD COLUMN IF NOT EXISTS detalle_perdida TEXT" in _FORWARD


def test_forward_convierte_los_seis_estados_legacy() -> None:
    # Cada regla de conversión está presente de forma explícita.
    assert "WHERE estado_lead = 'sin_contacto'" in _FORWARD
    assert "SET estado_lead = 'asignado'" in _FORWARD
    assert "WHERE estado_lead = 'ficha_generada'" in _FORWARD
    assert "SET estado_lead = 'reunion_realizada'" in _FORWARD
    assert "WHERE estado_lead = 'no_interesado'" in _FORWARD
    assert "WHERE estado_lead = 'datos_erroneos'" in _FORWARD
    assert "WHERE estado_lead = 'no_contactado'" in _FORWARD
    assert "WHERE estado_lead = 'perdido'" in _FORWARD
    assert "SET motivo_perdida = 'otro'" in _FORWARD
    for estado_actual, _estado_nuevo in _CONVERSIONES:
        assert f"WHERE estado_lead = '{estado_actual}'" in _FORWARD


def test_forward_asigna_los_cuatro_motivos_de_perdida() -> None:
    for motivo in _MOTIVOS:
        assert f"motivo_perdida = '{motivo}'" in _FORWARD
        assert f"'motivo_perdida', '{motivo}'" in _FORWARD


def test_forward_check_motivo_perdida_acepta_null_o_los_seis_motivos() -> None:
    # R2 resuelto: el CHECK (idempotente) fija el dominio del motivo de pérdida con los
    # seis valores aprobados por el humano, o NULL para leads que no están perdidos.
    assert "ADD CONSTRAINT leads_motivo_perdida_chk CHECK" in _FORWARD
    assert "motivo_perdida IS NULL" in _FORWARD
    for motivo in _MOTIVOS_EMBUDO:
        assert f"'{motivo}'" in _FORWARD
    # Idempotente: solo se agrega si no existe.
    assert "conname = 'leads_motivo_perdida_chk'" in _FORWARD
    assert "pg_constraint" in _FORWARD


def test_forward_audita_con_accion_propia_y_sin_cambio_estado_lead() -> None:
    assert "INSERT INTO tpi.auditoria" in _FORWARD
    assert "'actor_subject', 'migracion:embudo_estados'" in _FORWARD
    assert "'estado_anterior'" in _FORWARD
    assert "'estado_nuevo'" in _FORWARD
    # Seis conversiones, cada una con su INSERT de auditoría de acción propia sobre tpi.leads.
    assert _FORWARD.count("INSERT INTO tpi.auditoria") == 6
    assert _FORWARD.count("'migracion_embudo_estados', 'tpi.leads'") == 6
    # La acción de un movimiento hecho por una persona nunca se usa como acción del INSERT.
    assert "'cambio_estado_lead', 'tpi.leads'" not in _FORWARD


def test_forward_no_concede_privilegios_nuevos() -> None:
    # tpi_app ya tiene SELECT/UPDATE sobre tpi.leads desde 006; la migracion no agrega grants.
    assert "GRANT" not in _FORWARD
    assert "REVOKE" not in _FORWARD


def test_rollback_restaura_desde_la_auditoria_y_elimina_columnas() -> None:
    assert "UPDATE tpi.leads l" in _ROLLBACK
    assert "accion = 'migracion_embudo_estados'" in _ROLLBACK
    assert "tabla_afectada = 'tpi.leads'" in _ROLLBACK
    assert "detalle->>'estado_anterior'" in _ROLLBACK
    assert "detalle->>'estado_nuevo'" in _ROLLBACK
    assert "DROP CONSTRAINT IF EXISTS leads_motivo_perdida_chk" in _ROLLBACK
    assert "DROP COLUMN IF EXISTS motivo_perdida" in _ROLLBACK
    assert "DROP COLUMN IF EXISTS detalle_perdida" in _ROLLBACK
    # La reversa solo lee los eventos de la migración, no los de un movimiento humano, y
    # no borra la auditoría ni toca otras tablas.
    assert "accion = 'migracion_embudo_estados'" in _ROLLBACK
    assert "DELETE FROM tpi.auditoria" not in _ROLLBACK
    for forbidden in ("tpi.asignaciones", "tpi.personas", "tpi.asesores", "tpi.usuarios"):
        assert f"DROP TABLE {forbidden}" not in _ROLLBACK


def test_scripts_no_crean_el_estado_en_tramite() -> None:
    assert "en_tramite" not in _FORWARD
    assert "en_tramite" not in _ROLLBACK
    assert "en_tramite" not in _PREVIEW
