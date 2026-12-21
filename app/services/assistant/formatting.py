"""Limpieza defensiva de respuestas del asistente a texto plano (CRM-ASISTENTE-MCP-2-AJUSTES, AC-1).

``sanitize_plain_text_reply`` es una funcion pura y determinista: toma la respuesta
cruda del modelo y devuelve texto plano estricto, eliminando cualquier Markdown
residual (encabezados, negritas/cursivas, backticks, enlaces, tablas y listas con
``- ``/``* ``) sin alterar montos, porcentajes, fechas, horas ni tildes.
"""

from __future__ import annotations

import re

_HEADER_RE = re.compile(r"^\s*#{1,6}\s*")
_BULLET_RE = re.compile(r"^\s*[-*+]\s+")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_BOLD_ASTERISK_RE = re.compile(r"\*\*(.+?)\*\*")
_BOLD_UNDERSCORE_RE = re.compile(r"__(.+?)__")
_ITALIC_RE = re.compile(r"\*([^*\n]+)\*")
_TABLE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
_BLANK_LINES_RE = re.compile(r"\n{3,}")

_SEPARATOR_CHARS = {"|", "-", ":", " "}


def sanitize_plain_text_reply(text: str) -> str:
    """Devuelve ``text`` en texto plano estricto, sin Markdown residual.

    Reglas (CRM-ASISTENTE-MCP-2-AJUSTES, AC-1): elimina encabezados (``#``), negritas
    y cursivas (``**texto**``, ``__texto__``, ``*texto*``), backticks, enlaces
    ``[etiqueta](url)`` y filas separadoras de tablas (``|---|---|``); normaliza listas
    ``- ``/``* `` a ``• `` y filas de tabla a texto plano legible; colapsa lineas en
    blanco excesivas. Preserva montos (``$85.000.000``), UF, porcentajes, fechas, horas
    y tildes.
    """
    if not text:
        return ""

    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cleaned: list[str] = []
    for raw_line in lines:
        line = _clean_inline(raw_line)
        if _is_table_separator(line):
            continue
        if _TABLE_ROW_RE.match(line):
            line = _table_row_to_text(line)
        line = _HEADER_RE.sub("", line)
        line = _BULLET_RE.sub("• ", line)
        cleaned.append(line.strip())

    return _BLANK_LINES_RE.sub("\n\n", "\n".join(cleaned)).strip()


def _clean_inline(line: str) -> str:
    """Quita el marcado inline de una linea: backticks, enlaces, negritas y cursivas."""
    line = line.replace("`", "")
    line = _LINK_RE.sub(r"\1", line)
    line = _BOLD_ASTERISK_RE.sub(r"\1", line)
    line = _BOLD_UNDERSCORE_RE.sub(r"\1", line)
    return _ITALIC_RE.sub(r"\1", line)


def _is_table_separator(line: str) -> bool:
    """True si la linea es una fila separadora de tabla (solo ``|``, ``-``, ``:``, espacio)."""
    stripped = line.strip()
    if not stripped or "-" not in stripped:
        return False
    return set(stripped) <= _SEPARATOR_CHARS


def _table_row_to_text(line: str) -> str:
    """Convierte una fila ``| a | b |`` en ``a · b`` (texto plano legible)."""
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return " · ".join(cell for cell in cells if cell)
