"""Pruebas unitarias del buscador y ordenamiento de leads (CRM-LEADS-BUSCADOR-1).

Cubren la busqueda precisa por RUT (prefijo normalizado) o nombre (tokens,
insensible a tildes y mayusculas), el escape de comodines LIKE, la retirada de
columnas (email, telefono, comentarios, estado, AFP) y el orden numerico de RUT
y por Edad con NULLS LAST.
"""

from __future__ import annotations

import pytest

from app.repositories.solicitud_repository import (
    _ACCENTED_CHARS,
    _UNACCENTED_CHARS,
    SolicitudRepository,
    _crm_search_filter,
    _escape_like,
    _normalize_name_token,
    _normalize_rut_clean,
)

_RUT_NUMERIC = SolicitudRepository._CRM_RUT_NUMERIC_ORDER


# --------------------------------------------------------------------------- #
# Busqueda: deteccion de modo RUT vs nombre
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("search", "expected_param"),
    [
        ("14", "14%"),
        ("14.017", "14017%"),
        ("14017", "14017%"),
        ("14.017.892-3", "140178923%"),
        ("14 017 892-3", "140178923%"),
        ("9.999.999-K", "9999999k%"),
        ("9.999.999-k", "9999999k%"),
    ],
)
def test_search_rut_prefix_normalized(search: str, expected_param: str) -> None:
    clause, params = _crm_search_filter(search)
    assert params == [expected_param]
    assert "p.rut" in clause
    assert "nombre_completo" not in clause


@pytest.mark.parametrize(
    "search",
    [
        "alvaro",
        "\u00c1lvaro",
        "Perez",
        "Mar\u00eda Rojas",
        "Juan Carlos P\u00e9rez",
        "Calle 14",
        "100%",
    ],
)
def test_search_name_mode_uses_only_nombre_completo(search: str) -> None:
    clause, params = _crm_search_filter(search)
    assert "nombre_completo" in clause
    assert "p.rut" not in clause
    assert "p.email" not in clause
    assert "p.telefono" not in clause
    assert "l.comentarios" not in clause
    assert "l.estado_lead" not in clause
    assert "ca.nombre" not in clause
    assert params


def test_search_name_normalizes_accents_and_case() -> None:
    assert _normalize_name_token("\u00c1lvaro") == "ALVARO"
    assert _normalize_name_token("\u00e1lvaro") == "ALVARO"
    assert _normalize_name_token("P\u00e9rez") == "PEREZ"
    assert _normalize_name_token("MAR\u00cdA") == "MARIA"


def test_search_name_fragment_translates_both_accent_cases() -> None:
    # F-3: el mapeo de tildes incluye mayusculas Y minusculas para no depender
    # del ctype de la BD (UPPER() no convierte minusculas acentuadas con ctype C).
    assert "\u00c1" in _ACCENTED_CHARS and "\u00e1" in _ACCENTED_CHARS
    assert "\u00d1" in _ACCENTED_CHARS and "\u00f1" in _ACCENTED_CHARS
    assert len(_ACCENTED_CHARS) == len(_UNACCENTED_CHARS)

    clause, params = _crm_search_filter("\u00e1lvaro")
    assert "\u00e1" in clause
    assert "\u00c1" in clause
    assert params == ["%ALVARO%"]


def test_search_name_multitoken_is_order_insensitive() -> None:
    clause_a, params_a = _crm_search_filter("Juan P\u00e9rez")
    clause_b, params_b = _crm_search_filter("P\u00e9rez Juan")
    assert params_a == ["%JUAN%", "%PEREZ%"]
    assert params_b == ["%PEREZ%", "%JUAN%"]
    assert clause_a.count("LIKE %s") == 2
    assert clause_b.count("LIKE %s") == 2


def test_search_escapes_like_wildcards() -> None:
    assert _escape_like("100%") == "100\\%"
    assert _escape_like("a_b") == "a\\_b"
    assert _escape_like("a\\b") == "a\\\\b"

    _, params = _crm_search_filter("100%")
    assert params == ["%100\\%%"]

    _, params = _crm_search_filter("a_b")
    assert params == ["%A\\_B%"]


def test_normalize_rut_clean() -> None:
    assert _normalize_rut_clean("14.017.892-3") == "140178923"
    assert _normalize_rut_clean("9.999.999-K") == "9999999k"
    assert _normalize_rut_clean("14 017") == "14017"


# --------------------------------------------------------------------------- #
# Ordenamiento: RUT numerico y Edad con NULLS LAST
# --------------------------------------------------------------------------- #


def test_sort_rut_orders_by_numeric_base_with_tiebreak() -> None:
    assert (
        SolicitudRepository._normalize_crm_sort("rut", "asc")
        == f"{_RUT_NUMERIC} ASC NULLS LAST, p.rut ASC NULLS LAST"
    )
    assert (
        SolicitudRepository._normalize_crm_sort("rut", "desc")
        == f"{_RUT_NUMERIC} DESC NULLS LAST, p.rut DESC NULLS LAST"
    )


def test_sort_edad_direction_semantics_with_nulls_last() -> None:
    # Descendente = mayor edad primero = fecha_nacimiento ASC NULLS LAST.
    assert SolicitudRepository._normalize_crm_sort("edad", "desc") == (
        "p.fecha_nacimiento ASC NULLS LAST"
    )
    # Ascendente = menor edad primero = fecha_nacimiento DESC NULLS LAST.
    assert SolicitudRepository._normalize_crm_sort("edad", "asc") == (
        "p.fecha_nacimiento DESC NULLS LAST"
    )


def test_sort_nombre_is_case_insensitive() -> None:
    assert SolicitudRepository._normalize_crm_sort("nombre_completo", "asc") == (
        "LOWER(p.nombre_completo) ASC"
    )


def test_build_crm_query_filters_search_only_rut_and_nombre() -> None:
    where, _ = SolicitudRepository._build_crm_query_filters(search="alvaro")
    assert "nombre_completo" in where
    assert "p.rut" not in where
    assert "p.email" not in where
    assert "p.telefono" not in where
    assert "comentarios" not in where
    assert "ca.nombre" not in where
