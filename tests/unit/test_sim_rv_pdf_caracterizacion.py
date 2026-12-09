"""Caracterización del PDF «Estudio de pensión» (CRM-CALIDAD-3, AC-1).

Fija el comportamiento actual de ``generar_pdf`` ANTES del refactor: para cada combinación de
entradas (garantía, aumento temporal, cónyuge, valor UF y nombre) compara el texto extraído de
cada página (con el mismo método de descompresión ASCII85+Flate de las pruebas del PDF), la
cantidad de páginas y los metadatos, usando fechas y nombres sintéticos.

Los valores esperados se generaron con el código de ``origin/main`` antes de tocar el generador y
viven en ``tests/unit/fixtures/simulador_pdf_caracterizacion.json``. El refactor posterior debe
pasar estas pruebas sin cambios.
"""

from __future__ import annotations

import base64
import json
import re
import zlib
from datetime import date, datetime
from pathlib import Path
from typing import Any

from app.services.simulador_service import Escenario, generar_pdf
from app.simulador_pension import Resultado

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "simulador_pdf_caracterizacion.json"

_FECHA_HORA = datetime(2026, 10, 14, 12, 0, 0)
_EJECUTIVO = "Ejecutiva Demo"


def _resultado(pension: float = 150.25, **kwargs: object) -> Resultado:
    base: dict[str, object] = {
        "pension_mensual": pension,
        "pension_exacta": pension,
        "prima_uf": 3000.0,
        "prima_neta_afp_uf": 0.0,
        "cnu": 20.0,
    }
    base.update(kwargs)
    return Resultado(**base)  # type: ignore[arg-type]


# Combinaciones que cubren las dimensiones pedidas por AC-1. Cada entrada es
# (nombre, kwargs extra de generar_pdf). La base común va en ``_kwargs_base``.
_ESCENARIOS: list[tuple[str, dict[str, Any]]] = [
    ("simple", {}),
    ("garantia_10_anios", {"meses_garantizados": 120}),
    ("garantia_15_anios", {"meses_garantizados": 180}),
    ("garantia_20_anios", {"meses_garantizados": 240}),
    (
        "aumento_36_100",
        {
            "meses_garantizados": 240,
            "meses_aumento_temporal": 36,
            "porcentaje_aumento_temporal": 100.0,
        },
    ),
    (
        "aumento_48_100",
        {
            "meses_garantizados": 240,
            "meses_aumento_temporal": 48,
            "porcentaje_aumento_temporal": 100.0,
        },
    ),
    (
        "aumento_60_100",
        {
            "meses_garantizados": 240,
            "meses_aumento_temporal": 60,
            "porcentaje_aumento_temporal": 100.0,
        },
    ),
    (
        "aumento_36_80",
        {
            "meses_garantizados": 240,
            "meses_aumento_temporal": 36,
            "porcentaje_aumento_temporal": 80.0,
        },
    ),
    (
        "aumento_48_80",
        {
            "meses_garantizados": 240,
            "meses_aumento_temporal": 48,
            "porcentaje_aumento_temporal": 80.0,
        },
    ),
    (
        "aumento_60_80",
        {
            "meses_garantizados": 240,
            "meses_aumento_temporal": 60,
            "porcentaje_aumento_temporal": 80.0,
        },
    ),
    (
        "con_conyuge",
        {
            "tiene_conyuge": True,
            "escenario": Escenario(
                "renta_inmediata_familia", "Renta vitalicia inmediata con cónyuge"
            ),
        },
    ),
    ("con_valor_uf", {"valor_uf": 37000.0}),
    ("sin_nombre", {"lead_nombre": ""}),
    (
        "renta_temporal_rvd",
        {
            "anios_diferidos": 5,
            "escenario": Escenario("renta_temporal_rvd", "Renta temporal + RVD"),
            "resultado": _resultado(
                pension=150.25, renta_temporal_mensual=120.5, meses_diferidos=60
            ),
            "valor_uf": 37000.0,
        },
    ),
]


def _kwargs_base() -> dict[str, Any]:
    return {
        "fecha_hora": _FECHA_HORA,
        "ejecutivo": _EJECUTIVO,
        "lead_nombre": "María Soto",
        "sexo_causante": "M",
        "causante_nacimiento": date(1962, 3, 21),
        "tiene_conyuge": False,
        "escenario": Escenario("renta_inmediata_causante", "Renta vitalicia inmediata (causante)"),
        "resultado": _resultado(),
        "tasa_venta_pct": 4.7,
        "valor_uf": None,
        "saldo_uf": 3000.0,
        "meses_garantizados": 0,
        "meses_aumento_temporal": 0,
        "porcentaje_aumento_temporal": 0.0,
        "anios_diferidos": 0,
        "codigo": "0123456789ab",
    }


def _descomprimir_streams(pdf: bytes) -> list[bytes]:
    """Descomprime todos los flujos del PDF (ASCII85+Flate), como las pruebas del PDF."""
    partes: list[bytes] = []
    for raw in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.DOTALL):
        data = raw.strip(b"\r\n")
        if data.endswith(b"~>"):
            try:
                data = base64.a85decode(data, adobe=True)
            except ValueError:
                continue
        try:
            data = zlib.decompress(data)
        except zlib.error:
            pass
        partes.append(data)
    return partes


def _texto_paginas(pdf: bytes) -> list[str]:
    """Texto de cada página (una sola aquí) a partir de los flujos de contenido."""
    contenido: list[bytes] = []
    for data in _descomprimir_streams(pdf):
        if b"Tj" in data or b"TJ" in data or b"Tf" in data:
            contenido.append(data)
    return [b"\n".join(contenido).decode("latin-1")]


def _cantidad_paginas(pdf: bytes) -> int:
    match = re.search(rb"/Count\s+(\d+)", pdf)
    return int(match.group(1)) if match else 0


def _metadatos(pdf: bytes) -> dict[str, str]:
    def campo(clave: bytes) -> str:
        match = re.search(clave + rb"\s*\((.*?)\)", pdf, re.DOTALL)
        return match.group(1).decode("latin-1") if match else ""

    return {
        "title": campo(rb"/Title"),
        "author": campo(rb"/Author"),
        "subject": campo(rb"/Subject"),
    }


def _extraer(pdf: bytes) -> dict[str, Any]:
    return {
        "page_count": _cantidad_paginas(pdf),
        "metadata": _metadatos(pdf),
        "pages": _texto_paginas(pdf),
    }


def _generar_golden() -> dict[str, Any]:
    """Genera el golden con el código actual (usado una sola vez, antes del refactor)."""
    golden: dict[str, Any] = {}
    for nombre, extra in _ESCENARIOS:
        kwargs = _kwargs_base()
        kwargs.update(extra)
        golden[nombre] = _extraer(generar_pdf(**kwargs))
    return golden


def test_pdf_caracterizacion() -> None:
    """El PDF de cada combinación es idéntico al fijado antes del refactor (AC-1)."""
    esperado = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    assert set(esperado.keys()) == {nombre for nombre, _ in _ESCENARIOS}

    for nombre, extra in _ESCENARIOS:
        kwargs = _kwargs_base()
        kwargs.update(extra)
        actual = _extraer(generar_pdf(**kwargs))
        assert actual == esperado[nombre], f"El PDF del escenario {nombre!r} cambió."
