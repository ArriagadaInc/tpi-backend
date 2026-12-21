"""Herramientas sintéticas del mini MCP Server de prueba (AC-3).

Sin acceso a base de datos ni PII real: fechas, estimaciones referenciales y métricas
etiquetadas explicitamente como demo. Cada herramienta devuelve texto plano para el
formato de contenido MCP.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

_CHILE_TZ = ZoneInfo("America/Santiago")

# Valor de referencia de la UF usado SOLO para la estimacion referencial demo.
_UF_REFERENCIA_CLP = 38_000.0
_FACTOR_RENTA_REFERENCIAL = 0.0045

_SALDO_UF_MIN = 0.0
_SALDO_UF_MAX = 1_000_000.0
_EDAD_MIN = 18
_EDAD_MAX = 120


class DemoToolError(ValueError):
    """Argumentos invalidos para una herramienta demo (mensaje sin PII)."""


DEMO_TOOLS: list[dict[str, Any]] = [
    {
        "name": "obtener_fecha_hora_chile",
        "description": "Fecha y hora actual en Chile (zona America/Santiago).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "calcular_pension_referencial",
        "description": (
            "Estimación referencial de pensión mensual en UF y CLP a partir de un saldo "
            "y una edad (datos demo, sin valor legal)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "saldo_uf": {"type": "number", "description": "Saldo acumulado en UF."},
                "edad": {"type": "integer", "description": "Edad de la persona (18-120)."},
            },
            "required": ["saldo_uf", "edad"],
            "additionalProperties": False,
        },
    },
    {
        "name": "resumen_demo_embudo",
        "description": "Métricas sintéticas del embudo de leads (datos demo).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "listar_citas_demo",
        "description": "Próximas citas sintéticas (datos demo).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def call_demo_tool(name: str, arguments: dict[str, Any] | None = None) -> str:
    """Ejecuta una herramienta demo y devuelve su texto (o lanza ``DemoToolError``)."""
    args = arguments or {}
    if name == "obtener_fecha_hora_chile":
        return _obtener_fecha_hora_chile()
    if name == "calcular_pension_referencial":
        return _calcular_pension_referencial(args)
    if name == "resumen_demo_embudo":
        return _resumen_demo_embudo()
    if name == "listar_citas_demo":
        return _listar_citas_demo()
    raise DemoToolError(f"Herramienta demo desconocida: {name}")


def _obtener_fecha_hora_chile() -> str:
    now = datetime.now(_CHILE_TZ)
    return f"Fecha y hora en Chile (demo): {now.strftime('%d/%m/%Y %H:%M:%S')}."


def _calcular_pension_referencial(args: dict[str, Any]) -> str:
    saldo = _coerce_number(args.get("saldo_uf"))
    edad = _coerce_int(args.get("edad"))
    if saldo <= _SALDO_UF_MIN or saldo > _SALDO_UF_MAX:
        raise DemoToolError("saldo_uf debe ser un número mayor que 0 y hasta 1.000.000 UF.")
    if edad < _EDAD_MIN or edad > _EDAD_MAX:
        raise DemoToolError("edad debe estar entre 18 y 120 años.")
    pension_uf = round(saldo * _FACTOR_RENTA_REFERENCIAL, 2)
    pension_clp = round(pension_uf * _UF_REFERENCIA_CLP, 0)
    return (
        "Estimación referencial (demo, sin valor legal): con un saldo de "
        f"{saldo:,.2f} UF a los {edad} años, la pensión mensual referencial sería de "
        f"{pension_uf:,.2f} UF, aproximadamente ${pension_clp:,.0f} CLP."
    )


def _resumen_demo_embudo() -> str:
    return (
        "Resumen del embudo (datos demo): 1.240 leads captados, 380 en seguimiento, "
        "95 en estudio de pensión y 42 cerrados este mes. Cifras sintéticas de ejemplo, "
        "no representan la operación real."
    )


def _listar_citas_demo() -> str:
    return (
        "Próximas citas (datos demo): hoy 11:30 con María Soto (seguimiento), hoy 15:00 con "
        "Juan Pérez (estudio de pensión) y mañana 10:00 con Carla Rojas (presentación de "
        "propuesta). Son citas sintéticas de ejemplo."
    )


def _coerce_number(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise DemoToolError("saldo_uf debe ser un número.") from None
    if not math.isfinite(number):
        raise DemoToolError("saldo_uf debe ser un número finito.") from None
    return number


def _coerce_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        raise DemoToolError("edad debe ser un número entero.") from None
