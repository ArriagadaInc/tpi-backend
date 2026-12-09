"""Ficha PDF del estudio de pensión (varias simulaciones, AC-6)."""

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


def _texto(pdf: bytes) -> bytes:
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
    return b"\n".join(partes)


def test_pdf_estudio_valido_con_dos_filas() -> None:
    pdf = _pdf(
        [
            _fila(garantia=0, pension=10.0, codigo="111111111111"),
            _fila(garantia=120, pension=12.0, codigo="222222222222"),
        ]
    )
    assert pdf.startswith(b"%PDF")
    assert pdf.rstrip().endswith(b"%%EOF")


def test_pdf_estudio_opcion_i_y_leyenda_con_codigos() -> None:
    pdf = _pdf(
        [
            _fila(garantia=0, pension=10.0, codigo="111111111111"),
            _fila(garantia=120, pension=12.0, codigo="222222222222"),
        ]
    )
    texto = _texto(pdf)
    assert b"OPCI" in texto
    assert b"111111111111" in texto
    assert b"222222222222" in texto


def test_pdf_estudio_opcion_ii_con_valor_futuro_base() -> None:
    # Base 10 UF, valor UF 20.000, aumento 100% por 36 meses, garantía 240 meses.
    pdf = _pdf(
        [_fila(garantia=240, aumento=36, porcentaje=100.0, pension=10.0, codigo="333333333333")],
        valor_uf=20000.0,
    )
    texto = _texto(pdf)
    assert b"Aumento Temporal de Pensi" in texto
    assert b"20,00" in texto  # pensión aumentada
    assert b"400.000" in texto  # $ del aumento
    assert b"224.973" in texto  # Valor Futuro sobre la base
    assert b"2.760,00" in texto  # rescate Opción II


def test_pdf_estudio_sin_aumento_no_muestra_opcion_ii() -> None:
    pdf = _pdf([_fila(garantia=0, pension=10.0)])
    texto = _texto(pdf)
    assert b"OPCI" in texto
    assert b"Aumento Temporal de Pensi" not in texto
