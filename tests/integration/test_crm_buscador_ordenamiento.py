"""Pruebas de integracion del buscador y ordenamiento de leads (CRM-LEADS-BUSCADOR-1).

Ejecutan contra PostgreSQL real el contrato que las pruebas unitarias solo fijan
como texto SQL: la insensibilidad a tildes y mayusculas, el modo nombre AND por
tokens (en cualquier orden), la retirada de columnas (email/telefono/comentarios
no se buscan), el escape de comodines LIKE, el orden numerico de RUT y el orden
por Edad con NULLS LAST. Cada prueba siembra su propio mundo con un sufijo unico y
lo limpia al terminar; se omite si no hay base de datos disponible (la suite de
integracion corre en CI).
"""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import uuid4

import pytest

from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check
from app.services.solicitud_service import SolicitudService

pytestmark = pytest.mark.integration


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integracion")


@pytest.fixture
def service() -> SolicitudService:
    return SolicitudService()


def _unique_suffix() -> str:
    """Token unico con prefijo alfabetico (cae en modo nombre, nunca en modo RUT)."""
    return "z" + uuid4().hex[:7]


def _unique_rut_base() -> str:
    """Numero base de RUT de 8 digitos, unico por corrida (suficiente para un prefijo)."""
    return str(10_000_000 + int(uuid4().hex[:7], 16) % 89_999_999)


def _seed_lead(
    *,
    rut: str,
    nombre: str,
    email: str | None = None,
    telefono: str | None = None,
    fecha_nacimiento: date | None = None,
    comentarios: str | None = None,
    estado: str = "nuevo",
) -> tuple[str, str]:
    """Siembra persona + lead y devuelve (id_lead, id_persona) como texto."""
    with get_db_connection(operation="integration.buscador.seed_lead") as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tpi.personas "
                "(rut, nombre_completo, email, telefono, fecha_nacimiento) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id_persona",
                (rut, nombre, email, telefono, fecha_nacimiento),
            )
            persona_id = str(cur.fetchone()["id_persona"])
            cur.execute(
                "INSERT INTO tpi.leads "
                "(id_persona, fecha_ingreso, estado_lead, comentarios) "
                "VALUES (%s, now(), %s, %s) RETURNING id_lead",
                (persona_id, estado, comentarios),
            )
            lead_id = str(cur.fetchone()["id_lead"])
        conn.commit()
    return lead_id, persona_id


def _cleanup(records: list[tuple[str, str]]) -> None:
    with get_db_connection(operation="integration.buscador.cleanup") as conn:
        with conn.cursor() as cur:
            for lead_id, persona_id in records:
                cur.execute("DELETE FROM tpi.consentimientos WHERE id_lead = %s", (lead_id,))
                cur.execute("DELETE FROM tpi.asignaciones WHERE id_lead = %s", (lead_id,))
                cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (lead_id,))
                cur.execute("DELETE FROM tpi.personas WHERE id_persona = %s", (persona_id,))
        conn.commit()


def _ids(result: dict[str, Any]) -> set[str]:
    return {str(row["id_lead"]) for row in result["solicitudes"]}


def test_search_name_is_tilde_insensitive_and_multiword_order_insensitive(service):
    suffix = _unique_suffix()
    alvaro_name = f"\u00c1lvaro P\u00e9rez {suffix}"
    maria_name = f"Mar\u00eda Rojas {suffix}x"
    recs: list[tuple[str, str]] = []
    try:
        recs.append(_seed_lead(rut=f"{_unique_rut_base()}-3", nombre=alvaro_name))
        recs.append(_seed_lead(rut=f"{_unique_rut_base()}-4", nombre=maria_name))

        # "alvaro" sin tilde ni mayuscula encuentra "Álvaro".
        alvaro = _ids(
            service.get_crm_bandeja(page=1, page_size=50, masked=False, search=f"alvaro {suffix}")
        )
        assert recs[0][0] in alvaro
        assert recs[1][0] not in alvaro

        # Multi-palabra en distinto orden sigue coincidiendo (AND por token).
        shuffled = _ids(
            service.get_crm_bandeja(
                page=1, page_size=50, masked=False, search=f"{suffix} perez alvaro"
            )
        )
        assert recs[0][0] in shuffled

        # "maria rojas" sin tilde encuentra "María Rojas".
        maria = _ids(
            service.get_crm_bandeja(
                page=1, page_size=50, masked=False, search=f"maria rojas {suffix}x"
            )
        )
        assert recs[1][0] in maria
    finally:
        _cleanup(recs)


def test_search_rut_prefix_ignores_email_phone_and_comments(service):
    prefix = _unique_rut_base()
    rut_a = f"{prefix}-3"
    rut_b = f"{_unique_rut_base()}-4"
    recs: list[tuple[str, str]] = []
    try:
        lead_a, persona_a = _seed_lead(rut=rut_a, nombre=f"Noise A {_unique_suffix()}")
        recs.append((lead_a, persona_a))
        # El prefijo numerico aparece en email y comentarios de OTRO lead cuyo RUT
        # no parte por ese prefijo: la busqueda por RUT no debe devolverlo.
        lead_b, persona_b = _seed_lead(
            rut=rut_b,
            nombre=f"Noise B {_unique_suffix()}",
            email=f"{prefix}@example.com",
            telefono="+56950002345",
            comentarios=f"referencia {prefix} en comentarios",
        )
        recs.append((lead_b, persona_b))

        found = _ids(service.get_crm_bandeja(page=1, page_size=50, masked=False, search=prefix))
        assert lead_a in found
        assert lead_b not in found
    finally:
        _cleanup(recs)


def test_search_treats_like_wildcards_as_literals(service):
    suffix = _unique_suffix()
    nombre = f"Comodin {suffix} 100%_ok"
    recs: list[tuple[str, str]] = []
    try:
        lead_id, persona_id = _seed_lead(rut=f"{_unique_rut_base()}-3", nombre=nombre)
        recs.append((lead_id, persona_id))

        found = _ids(
            service.get_crm_bandeja(page=1, page_size=50, masked=False, search=f"{suffix} 100%_ok")
        )
        assert lead_id in found

        # Si % o _ fueran comodines, "100Xok" matchearia "100%_ok"; no debe.
        noise = _ids(
            service.get_crm_bandeja(page=1, page_size=50, masked=False, search=f"{suffix} 100Xok")
        )
        assert lead_id not in noise
    finally:
        _cleanup(recs)


def test_sort_rut_numeric_orders_7_digit_base_before_8_digit(service):
    suffix = _unique_suffix()
    base7 = str(1_000_000 + int(uuid4().hex[:6], 16) % 8_999_999)
    base8 = str(10_000_000 + int(uuid4().hex[:7], 16) % 89_999_999)
    rut_7 = f"{base7}-K"
    rut_8 = f"{base8}-1"
    recs: list[tuple[str, str]] = []
    try:
        recs.append(_seed_lead(rut=rut_7, nombre=f"RUT Sort {suffix} seven"))
        recs.append(_seed_lead(rut=rut_8, nombre=f"RUT Sort {suffix} eight"))

        result = service.get_crm_bandeja(
            page=1, page_size=50, masked=False, search=suffix, sort_by="rut", sort_direction="asc"
        )
        ruts = [row["rut"] for row in result["solicitudes"]]
        assert ruts.index(rut_7) < ruts.index(rut_8)
    finally:
        _cleanup(recs)


def test_sort_edad_orders_by_age_with_null_last(service):
    suffix = _unique_suffix()
    recs: list[tuple[str, str]] = []
    try:
        old, old_persona = _seed_lead(
            rut=f"{_unique_rut_base()}-3",
            nombre=f"Edad {suffix} old",
            fecha_nacimiento=date(1950, 1, 1),
        )
        young, young_persona = _seed_lead(
            rut=f"{_unique_rut_base()}-4",
            nombre=f"Edad {suffix} young",
            fecha_nacimiento=date(2000, 1, 1),
        )
        null, null_persona = _seed_lead(
            rut=f"{_unique_rut_base()}-5",
            nombre=f"Edad {suffix} null",
            fecha_nacimiento=None,
        )
        recs = [(old, old_persona), (young, young_persona), (null, null_persona)]

        # Descendente = mayor edad primero (fecha_nacimiento ASC), NULL al final.
        desc = service.get_crm_bandeja(
            page=1, page_size=50, masked=False, search=suffix, sort_by="edad", sort_direction="desc"
        )
        order_desc = [str(row["id_lead"]) for row in desc["solicitudes"]]
        assert order_desc.index(old) < order_desc.index(young)
        assert order_desc[-1] == null

        # Ascendente = menor edad primero (fecha_nacimiento DESC), NULL al final.
        asc = service.get_crm_bandeja(
            page=1, page_size=50, masked=False, search=suffix, sort_by="edad", sort_direction="asc"
        )
        order_asc = [str(row["id_lead"]) for row in asc["solicitudes"]]
        assert order_asc.index(young) < order_asc.index(old)
        assert order_asc[-1] == null
    finally:
        _cleanup(recs)
