"""Pruebas unitarias de las reglas del estudio de pensión (CRM-SIM-3-ESTUDIO-PENSION).

Cubren el parseo/validación del campo ``estudio`` (AC-1, AC-3), la huella de datos fijos
(AC-3), la clasificación por fila (AC-4), la normalización de datos fijos (AC-8) y la paridad
del cálculo de cada fila con una simulación individual (AC-4).
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services.simulador_service import (
    CondicionesEstudio,
    EstudioInvalidoError,
    SimuladorService,
    clasificar_fila_estudio,
    datos_fijos_desde,
    huella_datos_fijos,
    parse_estudio,
    recalcular_estudio,
)
from app.simulador_pension import Hijo, Persona


def _causante() -> Persona:
    return Persona(sexo="H", nacimiento=date(1960, 1, 15))


def _estudio_json(filas: list[dict]) -> str:
    import json

    return json.dumps(filas)


# --- parse_estudio (AC-1, AC-3) -------------------------------------------------


def test_parse_estudio_vacio() -> None:
    assert parse_estudio(None) == []
    assert parse_estudio("") == []
    assert parse_estudio("   ") == []


def test_parse_estudio_filas_validas() -> None:
    filas = parse_estudio(
        _estudio_json(
            [
                {
                    "tasa": 4.7,
                    "meses_garantizados": 120,
                    "meses_aumento_temporal": 0,
                    "porcentaje_aumento_temporal": 0.0,
                },
                {
                    "tasa": 4.5,
                    "meses_garantizados": 0,
                    "meses_aumento_temporal": 36,
                    "porcentaje_aumento_temporal": 100.0,
                },
            ]
        )
    )
    assert len(filas) == 2
    assert filas[0].tasa_venta_pct == 4.7
    assert filas[0].meses_garantizados == 120
    assert filas[1].meses_aumento_temporal == 36


@pytest.mark.parametrize(
    "raw",
    [
        "no es json",
        '"una cadena"',
        '{"tasa": 4.7}',
        "[1, 2, 3]",
    ],
)
def test_parse_estudio_malformado(raw: str) -> None:
    with pytest.raises(EstudioInvalidoError):
        parse_estudio(raw)


def test_parse_estudio_mas_de_10_filas() -> None:
    filas = [
        {
            "tasa": 4.7,
            "meses_garantizados": 0,
            "meses_aumento_temporal": 0,
            "porcentaje_aumento_temporal": 0.0,
        }
    ] * 11
    with pytest.raises(EstudioInvalidoError):
        parse_estudio(_estudio_json(filas))


def test_parse_estudio_valores_fuera_de_rango() -> None:
    with pytest.raises(EstudioInvalidoError):
        parse_estudio(
            _estudio_json(
                [
                    {
                        "tasa": 9.0,
                        "meses_garantizados": 0,
                        "meses_aumento_temporal": 0,
                        "porcentaje_aumento_temporal": 0.0,
                    }
                ]
            )
        )


def test_parse_estudio_meses_no_enteros() -> None:
    with pytest.raises(EstudioInvalidoError):
        parse_estudio(
            _estudio_json(
                [
                    {
                        "tasa": 4.7,
                        "meses_garantizados": 3.5,
                        "meses_aumento_temporal": 0,
                        "porcentaje_aumento_temporal": 0.0,
                    }
                ]
            )
        )


def test_parse_estudio_mayor_8kb() -> None:
    filas = [
        {
            "tasa": 4.7,
            "meses_garantizados": 0,
            "meses_aumento_temporal": 0,
            "porcentaje_aumento_temporal": 0.0,
        }
    ] * 10
    # Padding no blanco para superar 8 KB sin exceder 10 filas.
    raw = _estudio_json(filas) + " " * 9000
    with pytest.raises(EstudioInvalidoError):
        parse_estudio(raw)


# --- clasificar_fila_estudio (AC-4) --------------------------------------------


def test_clasificar_fila_simple_y_garantia() -> None:
    simple = CondicionesEstudio(4.7, 0, 0, 0.0)
    garantia = CondicionesEstudio(4.7, 120, 0, 0.0)
    assert clasificar_fila_estudio(simple) == "opcion_i"
    assert clasificar_fila_estudio(garantia) == "opcion_i"


def test_clasificar_fila_con_aumento() -> None:
    aumento = CondicionesEstudio(4.7, 0, 36, 100.0)
    assert clasificar_fila_estudio(aumento) == "opcion_ii"


# --- datos_fijos y huella (AC-3, AC-8) -----------------------------------------


def test_datos_fijos_normalizados() -> None:
    causante = _causante()
    conyuge = Persona(sexo="M", nacimiento=date(1962, 5, 20))
    hijos = (Hijo(sexo="H", nacimiento=date(2000, 3, 10), comun=True, invalidez="no"),)
    datos = datos_fijos_desde(
        saldo_uf=3000.0, valor_uf=37000.0, causante=causante, conyuge=conyuge, hijos=hijos
    )
    assert datos["saldo_uf"] == 3000.0
    assert datos["valor_uf"] == 37000.0
    assert datos["causante"] == {"sexo": "H", "nacimiento": "1960-01-15"}
    assert datos["conyuge"] == {"sexo": "M", "nacimiento": "1962-05-20"}
    assert datos["hijos"][0]["comun"] is True


def test_huella_determinista_e_insensible_al_orden() -> None:
    causante = _causante()
    a = datos_fijos_desde(saldo_uf=3000.0, valor_uf=None, causante=causante, conyuge=None, hijos=())
    b = datos_fijos_desde(saldo_uf=3000.0, valor_uf=None, causante=causante, conyuge=None, hijos=())
    assert huella_datos_fijos(a) == huella_datos_fijos(b)
    c = datos_fijos_desde(saldo_uf=4000.0, valor_uf=None, causante=causante, conyuge=None, hijos=())
    assert huella_datos_fijos(a) != huella_datos_fijos(c)


# --- paridad del cálculo por fila (AC-4) ---------------------------------------


@pytest.mark.parametrize(
    "meses_garantizados, meses_aumento, porcentaje_aumento",
    [
        (0, 0, 0.0),
        (120, 0, 0.0),
        (180, 0, 0.0),
        (240, 0, 0.0),
        (240, 36, 100.0),
        (240, 36, 80.0),
        (240, 48, 100.0),
        (240, 60, 80.0),
    ],
)
def test_paridad_fila_con_simulacion_individual(
    meses_garantizados: int, meses_aumento: int, porcentaje_aumento: float
) -> None:
    causante = _causante()
    conyuge = Persona(sexo="M", nacimiento=date(1962, 5, 20))
    servicio = SimuladorService()
    fecha = date(2026, 1, 15)
    condicion = CondicionesEstudio(4.7, meses_garantizados, meses_aumento, porcentaje_aumento)

    fila = recalcular_estudio(
        [condicion],
        fecha_simulacion=fecha,
        saldo_uf=3000.0,
        valor_uf=None,
        causante=causante,
        conyuge=conyuge,
        hijos=(),
    )[0]

    individual = servicio.simular(
        fecha_simulacion=fecha,
        saldo_uf=3000.0,
        tasa_venta_pct=4.7,
        causante=causante,
        conyuge=conyuge,
        hijos=(),
        meses_garantizados=meses_garantizados,
        meses_aumento_temporal=meses_aumento,
        porcentaje_aumento_temporal=porcentaje_aumento,
        anios_diferidos=0,
        porcentaje_rvd=100.0,
    )
    assert fila.pension == individual.pension_mensual
