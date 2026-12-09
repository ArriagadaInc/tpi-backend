"""Generación de la ficha PDF «Estudio de pensión» (SIM-FICHA-PDF).

Módulo nuevo de CRM-CALIDAD-3-REFACTOR-SIMULADOR: reúne los estilos, los cálculos derivados y
los bloques de la ficha que antes vivían como una única función ``generar_pdf`` dentro de
``app/services/simulador_service.py``. ``generar_pdf`` sigue importable desde ese módulo.
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.simulador_pension import Resultado
from app.simulador_pension import __version__ as MODELO_VERSION  # noqa: N812

if TYPE_CHECKING:
    from app.services.simulador_service import Escenario

_LOGO_DARK_PATH = (
    Path(__file__).resolve().parent.parent / "web" / "static" / "img" / "official-logo-on-dark.png"
)

# Carta apaisada (792 × 612 pt) con márgenes de 20 pt (ver docs/specs/SIM_FICHA_PDF_SPEC.md §1).
_PAGE_W, _PAGE_H = landscape(letter)
_MARGEN = 20

# Paleta de la marca TPI (docs/specs/SIM_FICHA_PDF_SPEC.md §2).
_NAVY = colors.HexColor("#0f243e")
_NAVY_LIGHT = colors.HexColor("#b8cce4")
_HIGHLIGHT = colors.HexColor("#b7dee8")
_BODY = colors.HexColor("#1d1b10")

# Intercambio de separadores de miles/decimales al formato es-CL (punto de miles, coma decimal).
_SWAP_MILES = str.maketrans({",": ".", ".": ","})


def _esc(texto: Any) -> str:
    """Escapa texto para Paragraph de reportlab (interpreta marcado XML-like)."""
    return escape(str(texto))


def _uf(valor: float) -> str:
    """Formato es-CL de montos en UF: punto de miles y coma decimal, 2 decimales."""
    return f"{valor:,.2f}".translate(_SWAP_MILES)


def _clp(valor: float) -> str:
    """Formato es-CL de montos en pesos: punto de miles, sin decimales."""
    return f"{valor:,.0f}".translate(_SWAP_MILES)


def _tratamiento(sexo: Literal["H", "M"]) -> str:
    """Tratamiento para la banda superior de la ficha (Sr./Sra.)."""
    return "Sr." if sexo == "H" else "Sra."


def _anios(meses: int) -> str:
    """Años como entero si es exacto, o con 1 decimal es-CL en otro caso."""
    anios = meses / 12.0
    if anios.is_integer():
        return str(int(anios))
    return f"{anios:.1f}".replace(".", ",")


def _pension_aumentada(pension: float, porcentaje_aumento_temporal: float) -> float:
    """Pensión mensual durante el aumento temporal: base × (1 + %/100)."""
    return pension * (1 + porcentaje_aumento_temporal / 100.0)


def _rescate_opcion_i(pension: float, meses_garantizados: int) -> float:
    """Rescate Total de la Opción I = pensión mensual × meses garantizados."""
    return pension * meses_garantizados


def _valor_actual(pension: float, valor_uf: float | None) -> float | None:
    """$ Valor Actual = pensión × valor UF (solo si hay valor UF informado)."""
    return pension * valor_uf if valor_uf is not None else None


def _valor_futuro(valor_actual: float, meses_aumento_temporal: int) -> float:
    """Valor Futuro = Valor Actual × 1,04 elevado a los años de aumento temporal."""
    return valor_actual * math.pow(1.04, meses_aumento_temporal / 12.0)


def _rescate_opcion_ii(
    pension: float,
    porcentaje_aumento_temporal: float,
    meses_aumento_temporal: int,
    meses_garantizados: int,
) -> float:
    """Rescate Total de la Opción II = aumentada × meses aumento + base × (garantía − aumento)."""
    aumentada = _pension_aumentada(pension, porcentaje_aumento_temporal)
    return aumentada * meses_aumento_temporal + pension * (
        meses_garantizados - meses_aumento_temporal
    )


@dataclass(frozen=True)
class _Ficha:
    """Entradas de la ficha agrupadas para que ``generar_pdf`` orqueste por secciones."""

    fecha_hora: datetime
    ejecutivo: str
    lead_nombre: str
    sexo_causante: Literal["H", "M"]
    causante_nacimiento: date
    tiene_conyuge: bool
    escenario: Escenario
    resultado: Resultado
    tasa_venta_pct: float
    valor_uf: float | None
    saldo_uf: float
    meses_garantizados: int
    meses_aumento_temporal: int
    porcentaje_aumento_temporal: float
    anios_diferidos: int
    codigo: str


def _estilos_comunes() -> dict[str, ParagraphStyle]:
    """Estilos comunes de la ficha (banda, datos, opciones, pie y leyenda)."""
    base = getSampleStyleSheet()

    def _ps(
        name: str,
        *,
        font: str,
        size: float,
        leading: float,
        color: Any = _BODY,
        align: int = TA_LEFT,
    ) -> ParagraphStyle:
        return ParagraphStyle(
            name,
            parent=base["Normal"],
            fontName=font,
            fontSize=size,
            leading=leading,
            textColor=color,
            alignment=align,
        )

    return {
        "banda_nombre": _ps(
            "BandaNombre", font="Helvetica-Bold", size=14, leading=16, color=colors.white
        ),
        "banda_titulo": _ps(
            "BandaTitulo",
            font="Helvetica-Bold",
            size=14,
            leading=16,
            color=colors.white,
            align=TA_CENTER,
        ),
        "banda_fecha": _ps(
            "BandaFecha",
            font="Helvetica-Bold",
            size=12,
            leading=14,
            color=colors.white,
            align=TA_RIGHT,
        ),
        "dato": _ps("Dato", font="Helvetica-Bold", size=9, leading=11),
        "opcion_titulo": _ps("OpcionTitulo", font="Helvetica-Bold", size=12, leading=14),
        "cabecera": _ps("Cabecera", font="Helvetica-Bold", size=9, leading=11, color=colors.white),
        "rotulo": _ps("Rotulo", font="Helvetica-Bold", size=8, leading=10),
        "celda_dato": _ps("CeldaDato", font="Helvetica-BoldOblique", size=9, leading=11),
        "nota": _ps("Nota", font="Helvetica-Bold", size=8, leading=10),
        "pie_ejecutivo": _ps(
            "PieEjecutivo", font="Helvetica-Bold", size=10, leading=12, color=_NAVY
        ),
        "pie_texto": _ps("PieTexto", font="Helvetica", size=8, leading=10),
        "leyenda": _ps(
            "Leyenda", font="Helvetica", size=8, leading=10, color=colors.grey, align=TA_CENTER
        ),
    }


def _banda(estilos: dict[str, ParagraphStyle], ficha: _Ficha, ancho: float) -> Table:
    """a) Banda superior: tratamiento + nombre, título y fecha de generación."""
    nombre_banda = (
        f"{_tratamiento(ficha.sexo_causante)} {_esc(ficha.lead_nombre)}"
        if ficha.lead_nombre and ficha.lead_nombre.strip()
        else "Cliente"
    )
    banda = Table(
        [
            [
                Paragraph(nombre_banda, estilos["banda_nombre"]),
                Paragraph("ESTUDIO DE PENSIÓN", estilos["banda_titulo"]),
                Paragraph(_esc(ficha.fecha_hora.strftime("%d-%m-%Y")), estilos["banda_fecha"]),
            ]
        ],
        colWidths=[ancho // 3] * 3,
        hAlign="LEFT",
    )
    banda.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return banda


def _fila_datos(estilos: dict[str, ParagraphStyle], ficha: _Ficha, ancho: float) -> Table:
    """b) Fila de datos bajo la banda (celdas con borde; la del valor UF va destacada)."""
    celdas = [
        Paragraph(
            f"FECHA DE NAC: {ficha.causante_nacimiento.strftime('%Y/%m/%d')}", estilos["dato"]
        )
    ]
    if ficha.tiene_conyuge:
        celdas.append(Paragraph("CÓNYUGE: Sí", estilos["dato"]))
    celdas.append(Paragraph(f"T: {_uf(ficha.tasa_venta_pct)}%", estilos["dato"]))
    if ficha.valor_uf is not None:
        celdas.append(Paragraph(f"VALOR UF: ${_clp(ficha.valor_uf)}", estilos["dato"]))

    fila_datos = Table([celdas], colWidths=[ancho // len(celdas)] * len(celdas), hAlign="LEFT")
    estilo_datos: list[Any] = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if ficha.valor_uf is not None:
        estilo_datos.append(("BACKGROUND", (len(celdas) - 1, 0), (len(celdas) - 1, 0), _HIGHLIGHT))
    fila_datos.setStyle(TableStyle(estilo_datos))
    return fila_datos


def _bloque_renta_temporal_rvd(
    estilos: dict[str, ParagraphStyle], ficha: _Ficha, pension: float
) -> list[Any]:
    """Sección de renta temporal + RVD (conservada con la nueva apariencia)."""
    bloques: list[Any] = [
        Paragraph("RENTA TEMPORAL + RENTA VITALICIA DIFERIDA", estilos["opcion_titulo"]),
        Paragraph(_esc(ficha.escenario.descripcion), estilos["pie_texto"]),
        Spacer(1, 4),
    ]
    filas_rvd: list[list[Any]] = [
        [
            Paragraph("Pensión mensual estimada (UF)", estilos["rotulo"]),
            Paragraph(_uf(pension), estilos["celda_dato"]),
        ],
    ]
    if ficha.resultado.meses_diferidos:
        filas_rvd.append(
            [
                Paragraph("Meses de diferimiento", estilos["rotulo"]),
                Paragraph(str(ficha.resultado.meses_diferidos), estilos["celda_dato"]),
            ]
        )
    if ficha.resultado.renta_temporal_mensual is not None:
        filas_rvd.append(
            [
                Paragraph("Renta temporal mensual (UF)", estilos["rotulo"]),
                Paragraph(_uf(ficha.resultado.renta_temporal_mensual), estilos["celda_dato"]),
            ]
        )
    if ficha.valor_uf is not None:
        filas_rvd.append(
            [
                Paragraph("Valor UF de referencia (CLP)", estilos["rotulo"]),
                Paragraph(_clp(ficha.valor_uf), estilos["celda_dato"]),
            ]
        )
        filas_rvd.append(
            [
                Paragraph("Equivalente en pesos (CLP)", estilos["rotulo"]),
                Paragraph(_clp(pension * ficha.valor_uf), estilos["celda_dato"]),
            ]
        )
    tabla_rvd = Table(filas_rvd, colWidths=[260, 160], hAlign="LEFT")
    tabla_rvd.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (0, -1), _NAVY_LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    bloques.append(tabla_rvd)
    return bloques


def _bloque_opcion_i(
    estilos: dict[str, ParagraphStyle],
    ficha: _Ficha,
    pension: float,
    valor_actual_base: float | None,
) -> list[Any]:
    """c) OPCIÓN I (renta vitalicia inmediata + rescate total)."""
    bloques: list[Any] = [Paragraph("OPCIÓN I", estilos["opcion_titulo"])]
    rescate_i = _rescate_opcion_i(pension, ficha.meses_garantizados)
    if ficha.meses_garantizados:
        etiqueta_i = f"Periodo Garantizado<br/>{_anios(ficha.meses_garantizados)} años"
    else:
        etiqueta_i = "Simple"
    tabla_i = Table(
        [
            [
                Paragraph("Renta Vitalicia Inmediata", estilos["cabecera"]),
                "",
                "",
                "",
                Paragraph("Rescate Total", estilos["cabecera"]),
            ],
            [
                Paragraph(f"Capital: {_uf(ficha.saldo_uf)} UF", estilos["dato"]),
                "",
                Paragraph(f"T: {_uf(ficha.tasa_venta_pct)}%", estilos["dato"]),
                "",
                "",
            ],
            [
                Paragraph("Años", estilos["rotulo"]),
                Paragraph("[UF]", estilos["rotulo"]),
                Paragraph("[$]Valor Actual", estilos["rotulo"]),
                "",
                Paragraph("[UF]", estilos["rotulo"]),
            ],
            [
                Paragraph(etiqueta_i, estilos["celda_dato"]),
                Paragraph(_uf(pension), estilos["celda_dato"]),
                Paragraph(
                    _clp(valor_actual_base) if valor_actual_base is not None else "",
                    estilos["celda_dato"],
                ),
                Paragraph(">>>>", estilos["celda_dato"]),
                Paragraph(_uf(rescate_i), estilos["celda_dato"]),
            ],
        ],
        colWidths=[140, 90, 120, 70, 120],
        hAlign="LEFT",
    )
    tabla_i.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 0), (2, 0)),
                ("SPAN", (0, 1), (1, 1)),
                ("BACKGROUND", (0, 0), (2, 0), _NAVY),
                ("BACKGROUND", (4, 0), (4, 0), _NAVY),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("ALIGN", (3, 3), (3, 3), "CENTER"),
            ]
        )
    )
    bloques.append(tabla_i)
    bloques.append(Paragraph("Esta Opción es vitalicia sin recálculo", estilos["nota"]))
    return bloques


def _tabla_izquierda_opcion_ii(
    estilos: dict[str, ParagraphStyle],
    ficha: _Ficha,
    pension_aumentada: float,
    valor_actual_aumentada: float | None,
) -> Table:
    """Tabla izquierda de la OPCIÓN II (aumento temporal de pensión)."""
    izquierda = Table(
        [
            [Paragraph("Aumento Temporal de Pensión", estilos["cabecera"]), "", "", ""],
            [
                Paragraph(f"Capital: {_uf(ficha.saldo_uf)} UF", estilos["dato"]),
                "",
                Paragraph(f"T: {_uf(ficha.tasa_venta_pct)}%", estilos["dato"]),
                "",
            ],
            [
                Paragraph("Años", estilos["rotulo"]),
                Paragraph("Meses", estilos["rotulo"]),
                Paragraph("[UF]", estilos["rotulo"]),
                Paragraph("[$]", estilos["rotulo"]),
            ],
            [
                Paragraph(_anios(ficha.meses_aumento_temporal), estilos["celda_dato"]),
                Paragraph(str(ficha.meses_aumento_temporal), estilos["celda_dato"]),
                Paragraph(_uf(pension_aumentada), estilos["celda_dato"]),
                Paragraph(
                    _clp(valor_actual_aumentada) if valor_actual_aumentada is not None else "",
                    estilos["celda_dato"],
                ),
            ],
        ],
        colWidths=[90, 60, 80, 90],
        hAlign="LEFT",
    )
    izquierda.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 0), (3, 0)),
                ("SPAN", (0, 1), (1, 1)),
                ("BACKGROUND", (0, 0), (3, 0), _NAVY),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return izquierda


def _tabla_derecha_opcion_ii(
    estilos: dict[str, ParagraphStyle],
    ficha: _Ficha,
    pension: float,
    valor_actual_base: float | None,
    valor_futuro: float | None,
    rescate_ii: float,
) -> Table:
    """Tabla derecha de la OPCIÓN II (renta vitalicia inmediata + rescate)."""
    derecha = Table(
        [
            [Paragraph("Renta Vitalicia Inmediata", estilos["cabecera"]), "", ""],
            [
                Paragraph(f"Capital: {_uf(ficha.saldo_uf)} UF", estilos["dato"]),
                "",
                Paragraph(f"T: {_uf(ficha.tasa_venta_pct)}%", estilos["dato"]),
            ],
            [Paragraph("Sin Excedente", estilos["rotulo"]), "", ""],
            [
                Paragraph("Años", estilos["rotulo"]),
                Paragraph("[UF]", estilos["rotulo"]),
                Paragraph("[$]Valor Actual", estilos["rotulo"]),
            ],
            [
                Paragraph(_anios(ficha.meses_garantizados), estilos["celda_dato"]),
                Paragraph(_uf(pension), estilos["celda_dato"]),
                Paragraph(
                    _clp(valor_actual_base) if valor_actual_base is not None else "",
                    estilos["celda_dato"],
                ),
            ],
            [
                Paragraph("Inflación Futura 4%", estilos["rotulo"]),
                "",
                Paragraph(
                    _clp(valor_futuro) if valor_futuro is not None else "", estilos["celda_dato"]
                ),
            ],
            [
                Paragraph("Rescate Total", estilos["rotulo"]),
                "",
                Paragraph(_uf(rescate_ii), estilos["celda_dato"]),
            ],
        ],
        colWidths=[130, 80, 110],
        hAlign="LEFT",
    )
    derecha.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 0), (2, 0)),
                ("SPAN", (0, 1), (1, 1)),
                ("SPAN", (0, 2), (2, 2)),
                ("BACKGROUND", (0, 0), (2, 0), _NAVY),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return derecha


def _bloque_opcion_ii(
    estilos: dict[str, ParagraphStyle],
    ficha: _Ficha,
    pension: float,
    valor_actual_base: float | None,
) -> list[Any]:
    """d) OPCIÓN II (solo si la simulación incluye aumento temporal)."""
    pension_aumentada = _pension_aumentada(pension, ficha.porcentaje_aumento_temporal)
    valor_actual_aumentada = _valor_actual(pension_aumentada, ficha.valor_uf)
    valor_futuro = (
        _valor_futuro(valor_actual_aumentada, ficha.meses_aumento_temporal)
        if valor_actual_aumentada is not None
        else None
    )
    rescate_ii = _rescate_opcion_ii(
        pension,
        ficha.porcentaje_aumento_temporal,
        ficha.meses_aumento_temporal,
        ficha.meses_garantizados,
    )

    izquierda = _tabla_izquierda_opcion_ii(
        estilos, ficha, pension_aumentada, valor_actual_aumentada
    )
    derecha = _tabla_derecha_opcion_ii(
        estilos, ficha, pension, valor_actual_base, valor_futuro, rescate_ii
    )

    tabla_ii = Table(
        [[izquierda, Paragraph(">>>>", estilos["celda_dato"]), derecha]],
        colWidths=[320, 60, 320],
        hAlign="LEFT",
    )
    tabla_ii.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    return [
        Spacer(1, 8),
        Paragraph("OPCIÓN II", estilos["opcion_titulo"]),
        tabla_ii,
        Paragraph("Esta Opción es vitalicia sin recálculo", estilos["nota"]),
    ]


def _pie(estilos: dict[str, ParagraphStyle], ficha: _Ficha, ancho: float) -> Table:
    """e) Pie: nombre del ejecutivo y contacto corporativo como texto plano."""
    contacto_izq = [
        Paragraph(_esc(ficha.ejecutivo), estilos["pie_ejecutivo"]),
        Paragraph("Tu Pensión Inteligente", estilos["pie_texto"]),
    ]
    contacto_der = [
        Paragraph("Email: contacto@tupensioninteligente.cl", estilos["pie_texto"]),
        Paragraph("Web: www.tupensioninteligente.cl", estilos["pie_texto"]),
        Paragraph("Dirección: Dr. Sotero del Río 508, Of. 612, Santiago", estilos["pie_texto"]),
    ]
    pie = Table([[contacto_izq, contacto_der]], colWidths=[ancho // 2, ancho // 2], hAlign="LEFT")
    pie.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return pie


def _leyenda(estilos: dict[str, ParagraphStyle], ficha: _Ficha) -> list[Any]:
    """g) Leyenda: supuestos y advertencias con aviso referencial permanente."""
    return [
        Paragraph("Supuestos y advertencias", estilos["nota"]),
        Paragraph(
            "Los resultados de esta simulación son valores referenciales y no vinculantes.",
            estilos["leyenda"],
        ),
        Paragraph("Estimación referencial no vinculante", estilos["leyenda"]),
        Paragraph(
            f"Versión del modelo: {MODELO_VERSION} — Código de verificación: {ficha.codigo}",
            estilos["leyenda"],
        ),
        Paragraph(
            "Documento referencial no vinculante — Tu Pensión Inteligente", estilos["leyenda"]
        ),
    ]


def _banda_inferior(ancho: float) -> Table | None:
    """f) Banda inferior con el logo oficial (si el archivo existe)."""
    if not _LOGO_DARK_PATH.exists():
        return None
    logo = Image(str(_LOGO_DARK_PATH))
    ratio = logo.imageWidth / logo.imageHeight
    logo.drawWidth = 270
    logo.drawHeight = 270 / ratio
    banda_inferior = Table([[logo]], colWidths=[ancho], hAlign="LEFT")
    banda_inferior.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _NAVY),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return banda_inferior


def _crear_documento(buf: io.BytesIO) -> SimpleDocTemplate:
    """Crea el documento carta apaisada con los metadatos genéricos sin PII."""
    return SimpleDocTemplate(
        buf,
        pagesize=landscape(letter),
        leftMargin=_MARGEN,
        rightMargin=_MARGEN,
        topMargin=_MARGEN,
        bottomMargin=_MARGEN,
        title="Estudio de pensión",
        author="Tu Pensión Inteligente",
        subject="Estimación referencial no vinculante",
    )


def _armar_story(estilos: dict[str, ParagraphStyle], ficha: _Ficha, ancho: float) -> list[Any]:
    """Arma la secuencia de bloques de la ficha llamando a cada función por sección."""
    pension = ficha.resultado.pension_mensual
    valor_actual_base = _valor_actual(pension, ficha.valor_uf)

    story: list[Any] = [
        _banda(estilos, ficha, ancho),
        Spacer(1, 8),
        _fila_datos(estilos, ficha, ancho),
        Spacer(1, 10),
    ]
    if ficha.anios_diferidos > 0:
        story.extend(_bloque_renta_temporal_rvd(estilos, ficha, pension))
    else:
        story.extend(_bloque_opcion_i(estilos, ficha, pension, valor_actual_base))
        if ficha.meses_aumento_temporal > 0:
            story.extend(_bloque_opcion_ii(estilos, ficha, pension, valor_actual_base))

    story.append(Spacer(1, 10))
    story.append(_pie(estilos, ficha, ancho))
    story.append(Spacer(1, 6))
    story.extend(_leyenda(estilos, ficha))
    story.append(Spacer(1, 6))
    banda_inferior = _banda_inferior(ancho)
    if banda_inferior is not None:
        story.append(banda_inferior)
    return story


def generar_pdf(
    *,
    fecha_hora: datetime,
    ejecutivo: str,
    lead_nombre: str,
    sexo_causante: Literal["H", "M"],
    causante_nacimiento: date,
    tiene_conyuge: bool,
    escenario: Escenario,
    resultado: Resultado,
    tasa_venta_pct: float,
    valor_uf: float | None,
    saldo_uf: float,
    meses_garantizados: int,
    meses_aumento_temporal: int,
    porcentaje_aumento_temporal: float,
    anios_diferidos: int,
    codigo: str,
) -> bytes:
    """Genera en memoria la ficha PDF «Estudio de pensión» (carta apaisada) sin escribir a disco."""
    ficha = _Ficha(
        fecha_hora=fecha_hora,
        ejecutivo=ejecutivo,
        lead_nombre=lead_nombre,
        sexo_causante=sexo_causante,
        causante_nacimiento=causante_nacimiento,
        tiene_conyuge=tiene_conyuge,
        escenario=escenario,
        resultado=resultado,
        tasa_venta_pct=tasa_venta_pct,
        valor_uf=valor_uf,
        saldo_uf=saldo_uf,
        meses_garantizados=meses_garantizados,
        meses_aumento_temporal=meses_aumento_temporal,
        porcentaje_aumento_temporal=porcentaje_aumento_temporal,
        anios_diferidos=anios_diferidos,
        codigo=codigo,
    )
    buf = io.BytesIO()
    doc = _crear_documento(buf)
    estilos = _estilos_comunes()
    ancho = _PAGE_W - 2 * _MARGEN
    doc.build(_armar_story(estilos, ficha, ancho))
    return buf.getvalue()
