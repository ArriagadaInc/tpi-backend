"""Integration tests for CRM-EMBUDO-1-MIGRACION (motivo de pérdida y conversión de estados).

El bootstrap ``scripts/init_test_database.py`` crea ``tpi.leads`` con las columnas
``motivo_perdida`` y ``detalle_perdida`` en su forma final (post-014). Estas pruebas aplican
el forward y la reversa reales contra PostgreSQL (``scripts/sql/014_create_embudo_estados.sql``
y ``scripts/sql/014_drop_embudo_estados.sql``) y demuestran:

  - la conversión de los seis estados legacy (sin_contacto, ficha_generada, no_interesado,
    datos_erroneos, no_contactado y perdido) con su estado y motivo correctos;
  - que los estados que ya son del embudo no se tocan;
  - que cada conversión queda en tpi.auditoria con accion propia (migracion_embudo_estados);
  - que repetir el forward no cambia nada más (idempotente);
  - que la reversa restaura los estados desde la auditoría y elimina las columnas.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from psycopg import connect
from psycopg.errors import CheckViolation

from app.config import get_settings
from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check

pytestmark = pytest.mark.integration

_REPO_ROOT = Path(__file__).resolve().parents[2]
_FORWARD_SQL = (_REPO_ROOT / "scripts" / "sql" / "014_create_embudo_estados.sql").read_text(
    encoding="utf-8"
)
_ROLLBACK_SQL = (_REPO_ROOT / "scripts" / "sql" / "014_drop_embudo_estados.sql").read_text(
    encoding="utf-8"
)
_PREVIEW_SQL = (_REPO_ROOT / "scripts" / "sql" / "014_preview_embudo_estados.sql").read_text(
    encoding="utf-8"
)

# fuente_actual distintiva para poder limpiar solo los leads de estas pruebas.
_MARCA = "embudo-integration"

# estado actual -> (estado esperado, motivo esperado)
_CONVERSIONES = {
    "sin_contacto": ("asignado", None),
    "ficha_generada": ("reunion_realizada", None),
    "no_interesado": ("perdido", "no le interesa"),
    "datos_erroneos": ("perdido", "datos erróneos"),
    "no_contactado": ("perdido", "no contestó en 14 días"),
    "perdido": ("perdido", "otro"),
}

# Estados que ya son del embudo: deben quedar intactos.
_ESTADOS_INTACTOS = ("nuevo", "asignado", "en_seguimiento", "reunion_agendada", "cerrado")

# Los seis motivos válidos del embudo (lista aprobada por el humano; resuelve R2).
_MOTIVOS_VALIDOS = (
    "no le interesa",
    "no contestó en 14 días",
    "datos erróneos",
    "se arrepintió en el trámite",
    "pidió no ser contactado",
    "otro",
)


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integración")


@pytest.fixture(scope="session", autouse=True)
def ensure_tpi_app_role() -> None:
    with get_db_connection(operation="integration.embudo.ensure_tpi_app_role") as conn:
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


def _run_preview() -> dict[tuple[str, str, str | None], int]:
    """Ejecuta la vista previa y devuelve {(estado_actual, estado_nuevo, motivo): leads}.

    La vista previa emite cada conversión como un NOTICE con la forma
    ``conversion|estado_actual|estado_nuevo|motivo|leads``.
    """
    notices: list[str] = []
    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.add_notice_handler(lambda diag: notices.append(diag.message_primary))
        conn.execute(_PREVIEW_SQL)
    counts: dict[tuple[str, str, str | None], int] = {}
    for line in notices:
        conversion, estado_actual, estado_nuevo, motivo, leads = line.split("|")
        assert conversion
        counts[(estado_actual, estado_nuevo, motivo or None)] = int(leads)
    return counts


def _drop_embudo_columns() -> None:
    """Simula el esquema previo a 014 eliminando las columnas que agrega la migración."""
    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.execute(
            "ALTER TABLE tpi.leads "
            "DROP COLUMN IF EXISTS motivo_perdida, "
            "DROP COLUMN IF EXISTS detalle_perdida"
        )


def _columna_existe(cur, columna: str) -> bool:
    cur.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM information_schema.columns "
        "  WHERE table_schema = 'tpi' AND table_name = 'leads' AND column_name = %s"
        ") AS existe",
        (columna,),
    )
    return bool(cur.fetchone()["existe"])


def _constraint_existe(cur, name: str) -> bool:
    cur.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM pg_constraint "
        "  WHERE conname = %s AND conrelid = 'tpi.leads'::regclass"
        ") AS existe",
        (name,),
    )
    return bool(cur.fetchone()["existe"])


def _make_lead(cur, estado_lead: str) -> str:
    rut = uuid4().hex[:12]
    cur.execute(
        "INSERT INTO tpi.personas (rut, nombre_completo, email, telefono) "
        "VALUES (%s, %s, %s, %s) RETURNING id_persona",
        (rut, "Embudo Integration", f"{rut}@example.com", "+56912345678"),
    )
    persona_id = str(cur.fetchone()["id_persona"])
    cur.execute(
        "INSERT INTO tpi.leads (id_persona, fecha_ingreso, estado_lead, origen_lead, fuente_actual) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id_lead",
        (persona_id, datetime.now(UTC), estado_lead, "integration", _MARCA),
    )
    return str(cur.fetchone()["id_lead"])


def _make_lead_perdido(cur, motivo_perdida: str) -> str:
    """Inserta un lead en estado 'perdido' con el motivo dado (para probar el CHECK)."""
    rut = uuid4().hex[:12]
    cur.execute(
        "INSERT INTO tpi.personas (rut, nombre_completo, email, telefono) "
        "VALUES (%s, %s, %s, %s) RETURNING id_persona",
        (rut, "Embudo Integration", f"{rut}@example.com", "+56912345678"),
    )
    persona_id = str(cur.fetchone()["id_persona"])
    cur.execute(
        "INSERT INTO tpi.leads (id_persona, fecha_ingreso, estado_lead, motivo_perdida, origen_lead, fuente_actual) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id_lead",
        (persona_id, datetime.now(UTC), "perdido", motivo_perdida, "integration", _MARCA),
    )
    return str(cur.fetchone()["id_lead"])


def _seed(cur) -> dict[str, str]:
    """Crea un lead por cada estado legacy y uno por cada estado ya-del-embudo."""
    ids: dict[str, str] = {}
    for estado in list(_CONVERSIONES) + list(_ESTADOS_INTACTOS):
        ids[estado] = _make_lead(cur, estado)
    return ids


def _cleanup_leads() -> None:
    with get_db_connection(operation="integration.embudo.cleanup") as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM tpi.auditoria WHERE id_lead IN "
                "(SELECT id_lead FROM tpi.leads WHERE fuente_actual = %s)",
                (_MARCA,),
            )
            cur.execute(
                "SELECT id_persona FROM tpi.leads WHERE fuente_actual = %s",
                (_MARCA,),
            )
            personas = [str(row["id_persona"]) for row in cur.fetchall()]
            cur.execute("DELETE FROM tpi.leads WHERE fuente_actual = %s", (_MARCA,))
            for persona_id in personas:
                cur.execute("DELETE FROM tpi.personas WHERE id_persona = %s", (persona_id,))
        conn.commit()


def _lead_state(cur, lead_id: str) -> tuple[str, str | None]:
    cur.execute(
        "SELECT estado_lead, motivo_perdida FROM tpi.leads WHERE id_lead = %s",
        (lead_id,),
    )
    row = cur.fetchone()
    return str(row["estado_lead"]), (str(row["motivo_perdida"]) if row["motivo_perdida"] else None)


def _audit_count(cur) -> int:
    cur.execute(
        "SELECT count(*) AS n FROM tpi.auditoria a "
        "JOIN tpi.leads l ON l.id_lead = a.id_lead "
        "WHERE a.accion = 'migracion_embudo_estados' AND a.tabla_afectada = 'tpi.leads' "
        "AND l.fuente_actual = %s",
        (_MARCA,),
    )
    return int(cur.fetchone()["n"])


def test_forward_convierte_los_estados_legacy_y_audita() -> None:
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)  # asegura las columnas (idempotente si ya existen)

    with get_db_connection(operation="integration.embudo.forward.seed") as conn:
        with conn.cursor() as cur:
            ids = _seed(cur)
        conn.commit()

    try:
        _apply_script(_FORWARD_SQL)

        with get_db_connection(operation="integration.embudo.forward.verify") as conn:
            with conn.cursor() as cur:
                assert _columna_existe(cur, "motivo_perdida")
                assert _columna_existe(cur, "detalle_perdida")

                for estado, (esperado, motivo) in _CONVERSIONES.items():
                    actual, motivo_actual = _lead_state(cur, ids[estado])
                    assert actual == esperado, f"{estado}: {actual} != {esperado}"
                    assert motivo_actual == motivo, f"{estado}: motivo {motivo_actual} != {motivo}"

                for estado in _ESTADOS_INTACTOS:
                    actual, motivo_actual = _lead_state(cur, ids[estado])
                    assert actual == estado, f"{estado} intacto: {actual}"
                    assert motivo_actual is None

                # Una auditoría por conversión (6 conversiones).
                assert _audit_count(cur) == 6
            conn.commit()
    finally:
        _cleanup_leads()


def test_forward_es_idempotente() -> None:
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.embudo.idem.seed") as conn:
        with conn.cursor() as cur:
            ids = _seed(cur)
        conn.commit()

    try:
        _apply_script(_FORWARD_SQL)
        with get_db_connection(operation="integration.embudo.idem.count1") as conn:
            with conn.cursor() as cur:
                primera = _audit_count(cur)
                primera_estados = {
                    estado: _lead_state(cur, lead_id) for estado, lead_id in ids.items()
                }
            conn.commit()

        _apply_script(_FORWARD_SQL)  # segunda corrida: no debe cambiar nada más

        with get_db_connection(operation="integration.embudo.idem.count2") as conn:
            with conn.cursor() as cur:
                assert _audit_count(cur) == primera
                for estado, lead_id in ids.items():
                    assert _lead_state(cur, lead_id) == primera_estados[estado]
            conn.commit()
    finally:
        _cleanup_leads()


def test_rollback_restaura_desde_la_auditoria_y_elimina_columnas() -> None:
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.embudo.rollback.seed") as conn:
        with conn.cursor() as cur:
            ids = _seed(cur)
        conn.commit()

    try:
        _apply_script(_FORWARD_SQL)
        _apply_script(_ROLLBACK_SQL)

        with get_db_connection(operation="integration.embudo.rollback.verify") as conn:
            with conn.cursor() as cur:
                # Columnas eliminadas.
                assert _columna_existe(cur, "motivo_perdida") is False
                assert _columna_existe(cur, "detalle_perdida") is False

                # Estados restaurados a su valor legacy (sin tocar motivo_perdida, ya
                # eliminada por la reversa).
                cur.execute(
                    "SELECT id_lead, estado_lead FROM tpi.leads WHERE fuente_actual = %s",
                    (_MARCA,),
                )
                estados_actuales = {
                    str(row["id_lead"]): str(row["estado_lead"]) for row in cur.fetchall()
                }
                for estado in _CONVERSIONES:
                    assert (
                        estados_actuales[ids[estado]] == estado
                    ), f"{estado} no restaurado: {estados_actuales[ids[estado]]}"
            conn.commit()
    finally:
        _cleanup_leads()
        # Dejar el esquema en su forma final para el resto de la suite.
        _apply_script(_FORWARD_SQL)


def test_rollback_es_idempotente() -> None:
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)
    _apply_script(_ROLLBACK_SQL)
    # La segunda reversa no falla aunque las columnas ya no existan.
    _apply_script(_ROLLBACK_SQL)
    # Restaurar la forma final.
    _apply_script(_FORWARD_SQL)


def test_preview_sin_motivo_perdida_cuenta_lo_esperado() -> None:
    """R1: la vista previa funciona sobre el esquema previo a 014 (sin motivo_perdida)."""
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)  # asegura las columnas (y la forma final)

    try:
        _drop_embudo_columns()  # esquema previo a 014

        # Conteo base (por si la base compartida tiene otros leads legacy).
        base = _run_preview()

        # Un lead nuevo por cada estado legacy.
        with get_db_connection(operation="integration.embudo.preview.seed") as conn:
            with conn.cursor() as cur:
                _seed(cur)
            conn.commit()

        counts = _run_preview()

        expected = {
            ("sin_contacto", "asignado", None): 1,
            ("ficha_generada", "reunion_realizada", None): 1,
            ("no_interesado", "perdido", "no le interesa"): 1,
            ("datos_erroneos", "perdido", "datos erróneos"): 1,
            ("no_contactado", "perdido", "no contestó en 14 días"): 1,
            # Sin la columna, todos los 'perdido' reciben 'otro'.
            ("perdido", "perdido", "otro"): 1,
        }
        for key, esperado in expected.items():
            assert counts.get(key, 0) - base.get(key, 0) == esperado, key

        # Los estados ya-del-embudo nunca aparecen como estado a convertir.
        for estado in _ESTADOS_INTACTOS:
            assert not any(estado_actual == estado for estado_actual, _, _ in counts)
    finally:
        _cleanup_leads()
        _apply_script(_FORWARD_SQL)  # restaurar la forma final


def test_preview_con_motivo_perdida_solo_cuenta_perdido_sin_motivo() -> None:
    """R1 (recorrida): tras 014, solo los 'perdido' que siguen sin motivo reciben 'otro'."""
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)

    with get_db_connection(operation="integration.embudo.preview2.seed") as conn:
        with conn.cursor() as cur:
            _seed(cur)  # un lead por estado legacy + intactos
        conn.commit()

    try:
        _apply_script(_FORWARD_SQL)  # convierte los legacy y deja las columnas

        # Los leads ya migrados a 'perdido' quedan con motivo (no NULL): no se cuentan.
        base = _run_preview().get(("perdido", "perdido", "otro"), 0)

        # Un lead nuevo en 'perdido' (motivo NULL, como los que crea la app actual).
        with get_db_connection(operation="integration.embudo.preview2.add") as conn:
            with conn.cursor() as cur:
                _make_lead(cur, "perdido")
            conn.commit()

        despues = _run_preview().get(("perdido", "perdido", "otro"), 0)
        assert despues - base == 1
    finally:
        _cleanup_leads()
        _apply_script(_FORWARD_SQL)


def test_check_motivo_perdida_acepta_los_seis_y_rechaza_invalido() -> None:
    """R2 resuelto: el CHECK acepta NULL o los seis motivos y rechaza un valor fuera de la lista."""
    _cleanup_leads()
    _apply_script(_FORWARD_SQL)

    try:
        # El CHECK existe tras el forward.
        with get_db_connection(operation="integration.embudo.check.existe") as conn:
            with conn.cursor() as cur:
                assert _constraint_existe(cur, "leads_motivo_perdida_chk")
            conn.commit()

        # Cada uno de los seis motivos válidos es aceptado (lead en estado 'perdido').
        with get_db_connection(operation="integration.embudo.check.seis") as conn:
            with conn.cursor() as cur:
                for motivo in _MOTIVOS_VALIDOS:
                    _make_lead_perdido(cur, motivo)
            conn.commit()

        # NULL es aceptado (lead que no está perdido).
        with get_db_connection(operation="integration.embudo.check.null") as conn:
            with conn.cursor() as cur:
                _make_lead(cur, "nuevo")
            conn.commit()

        # Un valor fuera de la lista se rechaza por el CHECK.
        with get_db_connection(operation="integration.embudo.check.invalido") as conn:
            with conn.cursor() as cur:
                with pytest.raises(CheckViolation):
                    _make_lead_perdido(cur, "motivo inventado")

        # La reversa elimina el CHECK (junto con las columnas).
        _apply_script(_ROLLBACK_SQL)
        with get_db_connection(operation="integration.embudo.check.rollback") as conn:
            with conn.cursor() as cur:
                assert _constraint_existe(cur, "leads_motivo_perdida_chk") is False
            conn.commit()
    finally:
        _cleanup_leads()
        _apply_script(_FORWARD_SQL)
