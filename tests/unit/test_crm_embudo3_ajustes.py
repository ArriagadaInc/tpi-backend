"""Pruebas de regresión de los ajustes QA del embudo (CRM-EMBUDO-3-AJUSTES).

Sostienen por contenido (sin navegador) los arreglos de la aceptación:

- AC-1: el contenedor del tablero declara altura controlada y scroll vertical, de
  modo que la barra horizontal queda siempre accesible sin bajar hasta el final.
- AC-2: los radios del diálogo de pérdida conservan su tamaño natural (reseteo de la
  regla genérica de `input`) y, al cerrar con Cancelar/Esc, el foco vuelve a la
  tarjeta que abrió el diálogo.
- AC-3: la mejora progresiva de la ficha (el motivo y el detalle de pérdida solo se
  muestran con JavaScript al elegir Perdido) y el padding de `.perdida-summary`.
- AC-5: la columna de origen no recibe la clase `.board-col-no-drop` al arrastrar.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CSS_PATH = REPO_ROOT / "app" / "web" / "static" / "css" / "app.css"
BOARD_JS = REPO_ROOT / "app" / "web" / "static" / "js" / "board.js"
APP_JS = REPO_ROOT / "app" / "web" / "static" / "js" / "app.js"


def _css() -> str:
    return CSS_PATH.read_text(encoding="utf-8")


def _bloque(css: str, selector: str) -> str:
    matches = re.findall(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", css, re.DOTALL)
    assert matches, f"no se encontro el selector {selector}"
    return matches[0]


def _func_body(js: str, name: str) -> str:
    marker = f"function {name}("
    start = js.index(marker)
    brace = js.index("{", start)
    depth = 0
    index = brace
    while index < len(js):
        if js[index] == "{":
            depth += 1
        elif js[index] == "}":
            depth -= 1
            if depth == 0:
                return js[brace : index + 1]
        index += 1
    raise AssertionError(f"la funcion {name} no cierra sus llaves")


# --------------------------------------------------------------------------- #
# AC-1: altura controlada del tablero
# --------------------------------------------------------------------------- #


def test_board_kanban_scroll_tiene_altura_controlada() -> None:
    """AC-1: la barra horizontal queda accesible sin bajar al final de la columna."""
    css = _css()
    base = [
        b
        for b in re.findall(r"\.board-kanban-scroll\s*\{([^}]*)\}", css, re.DOTALL)
        if "overflow-x: auto" in b
    ]
    assert len(base) == 1
    assert "max-height" in base[0]
    assert "overflow-y: auto" in base[0]


def test_board_kanban_scroll_max_height_usa_token_no_tamano_suelto() -> None:
    """AC-1 (F-3): la altura del tablero se expresa con un token, no un px suelto."""
    css = _css()
    bloque = _bloque(css, ".board-kanban-scroll")
    assert "max-height: calc(100dvh - var(--board-kanban-chrome))" in bloque
    assert "--board-kanban-chrome: 220px" in css
    assert "calc(100dvh - 220px)" not in css


# --------------------------------------------------------------------------- #
# AC-2: radios naturales y retorno del foco
# --------------------------------------------------------------------------- #


def test_perdida_radio_conserva_tamano_natural() -> None:
    """AC-2: el radio del diálogo revierte min-height/padding/background genéricos."""
    bloque = _bloque(_css(), '.perdida-motivo-option input[type="radio"]')
    assert "min-height: 0" in bloque
    assert "padding: 0" in bloque
    assert "background: transparent" in bloque


def test_board_js_close_devuelve_foco_a_la_tarjeta() -> None:
    """AC-2: al cerrar con Cancelar/Esc, el foco vuelve a la tarjeta que abrió."""
    js = BOARD_JS.read_text(encoding="utf-8")
    match = re.search(r'addEventListener\("close", function \(event\)[\s\S]*?\}, true\);', js)
    assert match is not None
    assert "pendingPerdidaCard" in match.group(0)
    assert "focusCard(card)" in match.group(0)


def test_board_js_close_perdida_limpia_referencia_en_fallback_sin_close() -> None:
    """AC-2 (F-4): sin <dialog>.close(), closePerdidaDialog limpia referencia y foco."""
    body = _func_body(BOARD_JS.read_text(encoding="utf-8"), "closePerdidaDialog")
    assert 'removeAttribute("open")' in body
    assert "pendingPerdidaCard = null" in body
    assert "resetPerdidaDialog()" in body
    assert "focusCard(card)" in body


# --------------------------------------------------------------------------- #
# AC-3: mejora progresiva en la ficha y padding de perdida-summary
# --------------------------------------------------------------------------- #


def test_state_perdida_fields_tiene_mejora_progresiva() -> None:
    """AC-3: con JavaScript los campos se ocultan salvo al elegir Perdido."""
    css = _css()
    assert ".state-perdida-fields.is-js" in css
    assert ".state-perdida-fields.is-js.is-visible" in css


def test_app_js_muestra_perdida_solo_al_elegir_perdido() -> None:
    """AC-3: app.js alterna la visibilidad según el valor del selector."""
    js = APP_JS.read_text(encoding="utf-8")
    assert "data-state-perdida-fields" in js
    assert "is-visible" in js
    assert '"perdido"' in js


def test_perdida_summary_tiene_padding_de_tarjeta() -> None:
    """AC-3: la tarjeta de motivo comparte el padding de las demás tarjetas."""
    bloque = _bloque(_css(), ".card.perdida-summary")
    assert "padding: var(--space-5)" in bloque


# --------------------------------------------------------------------------- #
# AC-5: la columna de origen no se marca como no disponible
# --------------------------------------------------------------------------- #


def test_board_js_no_marca_columna_origen_como_no_drop() -> None:
    """AC-5: al arrastrar, la columna de la tarjeta no recibe .board-col-no-drop."""
    body = _func_body(BOARD_JS.read_text(encoding="utf-8"), "markDropTargetsForCard")
    assert 'closest(".board-col")' in body
    assert "column === source" in body
    assert 'classList.remove("board-col-no-drop")' in body
