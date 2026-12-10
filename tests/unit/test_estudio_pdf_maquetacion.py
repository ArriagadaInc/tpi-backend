"""Maquetación del PDF del estudio de pensión (CRM-SIM-3-AJUSTES, AC-3).

El estudio de 6 filas (3 en Opción I y 3 en Opción II) quedaba con una segunda página que
solo contenía la banda del logo: el pie, la leyenda y la banda del logo se mantienen ahora
juntos (KeepTogether) y la maquetación se compactó lo justo para que las 6 filas entren en
una sola hoja apaisada.

La verificación de «ninguna fila queda partida entre dos hojas» la sostiene reportlab: las
tablas usan ``splitByRow=1`` (comportamiento por defecto), que parte la tabla entre filas y
nunca por la mitad de una fila; estos cambios no alteran ese comportamiento y la aceptación
humana (AC-3, verificación «both») confirma el resultado visual.
"""

from __future__ import annotations

import base64
import re
import zlib
from datetime import date, datetime

from app.services.simulador_pdf import FilaEstudioPDF, generar_pdf_estudio
from app.simulador_pension import Resultado


def _resultado(pension: float) -> Resultado:
    return Resultado(
        pension_mensual=pension,
        pension_exacta=pension,
        prima_uf=3000.0,
        prima_neta_afp_uf=0.0,
        cnu=20.0,
    )


def _fila(
    *,
    tasa: float = 4.7,
    garantia: int = 0,
    aumento: int = 0,
    porcentaje: float = 0.0,
    pension: float = 10.0,
    codigo: str = "aaaaaaaaaaaa",
) -> FilaEstudioPDF:
    return FilaEstudioPDF(
        tasa_venta_pct=tasa,
        meses_garantizados=garantia,
        meses_aumento_temporal=aumento,
        porcentaje_aumento_temporal=porcentaje,
        pension=pension,
        codigo=codigo,
        resultado=_resultado(pension),
        escenario_tipo="renta_inmediata_causante",
        escenario_descripcion="Renta vitalicia inmediata (causante)",
    )


def _pdf(filas: list[FilaEstudioPDF], **kwargs: object) -> bytes:
    base: dict[str, object] = {
        "fecha_hora": datetime(2026, 10, 14, 12, 0, 0),
        "ejecutivo": "Ejecutivo Demo",
        "lead_nombre": "Juan Perez",
        "sexo_causante": "H",
        "causante_nacimiento": date(1960, 1, 15),
        "tiene_conyuge": False,
        "saldo_uf": 3000.0,
        "valor_uf": 20000.0,
        "filas": filas,
    }
    base.update(kwargs)
    return generar_pdf_estudio(**base)  # type: ignore[arg-type]


def _descomprimir_streams(pdf: bytes) -> list[bytes]:
    """Descomprime los flujos del PDF (ASCII85+Flate), igual que las demás pruebas del PDF."""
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


def _cantidad_paginas(pdf: bytes) -> int:
    match = re.search(rb"/Count\s+(\d+)", pdf)
    return int(match.group(1)) if match else 0


def _paginas_con_texto(pdf: bytes) -> list[bool]:
    """True por página con texto visible (Tj/TJ). Un flujo de contenido de página siempre
    lleva el operador Tf (selección de fuente); la página de la banda del logo solo dibuja
    el rectángulo y la imagen (Do), sin Tj/TJ."""
    resultado: list[bool] = []
    for data in _descomprimir_streams(pdf):
        if b"Tf" in data:
            resultado.append(bool(b"Tj" in data or b"TJ" in data))
    return resultado


def _estudio_6_filas() -> list[FilaEstudioPDF]:
    """6 filas: 3 en Opción I y 3 en Opción II, como describe AC-3."""
    return [
        _fila(garantia=0, pension=10.0),
        _fila(garantia=120, pension=12.0),
        _fila(garantia=240, pension=14.0),
        _fila(aumento=36, porcentaje=100.0, garantia=240, pension=10.0),
        _fila(aumento=48, porcentaje=80.0, garantia=240, pension=12.0),
        _fila(aumento=60, porcentaje=100.0, garantia=360, pension=14.0),
    ]


def _estudio_n_filas(n: int) -> list[FilaEstudioPDF]:
    """Un estudio de n filas alternando Opción I y Opción II (1..10)."""
    filas: list[FilaEstudioPDF] = []
    for i in range(n):
        if i % 2 == 0:
            filas.append(_fila(garantia=0 if i < 3 else 120, pension=10.0 + i))
        else:
            filas.append(_fila(aumento=36, porcentaje=100.0, garantia=240, pension=10.0 + i))
    return filas


def test_estudio_6_filas_ocupa_una_sola_pagina() -> None:
    pdf = _pdf(_estudio_6_filas())
    assert _cantidad_paginas(pdf) == 1


def test_estudio_1_a_10_filas_sin_pagina_solo_logo() -> None:
    for n in range(1, 11):
        pdf = _pdf(_estudio_n_filas(n))
        paginas = _paginas_con_texto(pdf)
        assert len(paginas) == _cantidad_paginas(
            pdf
        ), f"Estudio de {n} filas: no se pudo leer el contenido de cada pagina"
        assert all(
            paginas
        ), f"Estudio de {n} filas: hay una pagina sin texto (solo la banda del logo)"
