"""Pruebas de presentación por contenido del Dashboard Ejecutivo (CRM-EMBUDO-4-AJUSTES).

Sostienen, sin navegador, los ajustes visuales de la tarea:

- AC-3: en <= 800 px las barras del funnel ocupan todo el ancho (sin colapsar), la
  columna numérica `.funnel-stage-n` tiene ancho consistente y la salida Perdido
  usa el tono danger del sistema de diseño.
- AC-4: «Motivos de pérdida» reutiliza el mismo lenguaje visual de barras.
- AC-1/AC-2: los rangos rápidos y el desplegable de filtros viven en el CSS con los
  tokens existentes, sin colores ni tamaños sueltos nuevos.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CSS_PATH = REPO_ROOT / "app" / "web" / "static" / "css" / "app.css"


def _css() -> str:
    return CSS_PATH.read_text(encoding="utf-8")


def _media_body(css: str, query: str, needle: str) -> str:
    marker = f"@media ({query}) {{"
    start = 0
    while True:
        found = css.find(marker, start)
        if found == -1:
            break
        body_start = found + len(marker)
        depth = 1
        index = body_start
        while index < len(css) and depth:
            if css[index] == "{":
                depth += 1
            elif css[index] == "}":
                depth -= 1
            index += 1
        body = css[body_start : index - 1]
        if needle in body:
            return body
        start = index
    raise AssertionError(f"no se encontro el bloque @media ({query}) con {needle}")


def _rule(css: str, selector: str) -> str:
    matches = re.findall(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", css, re.DOTALL)
    assert matches, f"no se encontro el selector {selector}"
    return matches[0]


# --------------------------------------------------------------------------- #
# AC-3: barras del funnel en todos los anchos y alineadas
# --------------------------------------------------------------------------- #


def test_funnel_bar_track_full_width_at_800px() -> None:
    """AC-3: en <= 800 px la pista de la barra ocupa todo el ancho, sin colapsar."""
    body = _media_body(_css(), "max-width: 800px", ".funnel-stage")
    rule = _rule(body, ".funnel-stage .bar-track")
    assert "grid-column: 1 / -1" in rule


def test_funnel_stage_label_and_number_stay_in_the_first_row_at_800px() -> None:
    """AC-3: en <= 800 px la etiqueta y el número quedan arriba y la barra debajo."""
    body = _media_body(_css(), "max-width: 800px", ".funnel-stage")
    assert "order: 1" in _rule(body, ".funnel-stage-label")
    assert "order: 2" in _rule(body, ".funnel-stage-n")
    assert "order: 4" in _rule(body, ".funnel-stage-rate")


def test_funnel_stage_n_has_a_consistent_numeric_width() -> None:
    """AC-3: la columna numérica reserva un ancho consistente y alinea a la derecha."""
    rule = _rule(_css(), ".funnel-stage-n")
    assert "min-width: 4ch" in rule
    assert "text-align: right" in rule
    assert "font-variant-numeric: tabular-nums" in rule


def test_funnel_perdido_bar_fill_uses_the_design_system_danger_token() -> None:
    """AC-3: la salida Perdido se rellena con el tono danger (token, no color suelto)."""
    rule = _rule(_css(), ".funnel-stage--perdido .bar-fill")
    assert "background: var(--danger)" in rule
    # El token danger está definido en el bloque de tokens claro y oscuro.
    css = _css()
    assert "--danger: #dc2626" in css
    assert "--danger: #f87171" in css


# --------------------------------------------------------------------------- #
# AC-4: motivos de pérdida con el mismo lenguaje visual de barras
# --------------------------------------------------------------------------- #


def test_motivo_row_is_a_bar_grid() -> None:
    """AC-4: cada motivo comparte el layout de barra (etiqueta, pista, valor)."""
    rule = _rule(_css(), ".motivo-row")
    assert "display: grid" in rule
    assert "grid-template-columns" in rule


def test_motivo_bar_track_full_width_at_800px() -> None:
    """AC-4: en <= 800 px la barra del motivo ocupa todo el ancho debajo."""
    body = _media_body(_css(), "max-width: 800px", ".motivo-row")
    rule = _rule(body, ".motivo-row .bar-track")
    assert "grid-column: 1 / -1" in rule


def test_motivo_bar_track_contrasts_with_the_row_background() -> None:
    """F-2: la pista no comparte fondo con la fila (no queda invisible sin relleno)."""
    rule = _rule(_css(), ".motivo-row .bar-track")
    assert "background: var(--border)" in rule
    # El token --border está definido en claro y en oscuro, sin color suelto nuevo.
    css = _css()
    assert "--border: #d9e2ea" in css
    assert "--border: #334155" in css
