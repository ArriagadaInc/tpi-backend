"""Regresión de presentación de las columnas bloqueadas del tablero (CRM-UI-5-AJUSTES, AC-2).

Sostiene por contenido (sobre ``app/web/static/css/app.css``) que la nota visible
«No disponible como destino» alcanza el contraste AA de 4,5:1 sobre el fondo de la
columna (``--surface-soft``) en tema claro y oscuro, usando el token dedicado
``--board-blocked-fg`` (sin tocar el token compartido ``--muted``).
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CSS_PATH = REPO_ROOT / "app" / "web" / "static" / "css" / "app.css"

CONTRAST_MIN = 4.5


def _css() -> str:
    return CSS_PATH.read_text(encoding="utf-8")


def _tokens_del_bloque(css: str, selector: str) -> dict[str, str]:
    """Tokens ``--nombre: valor`` de TODOS los bloques ``:root`` / ``[data-theme="dark"]``.

    La hoja declara ``:root`` y el tema oscuro en dos bloques cada uno; se fusionan
    para resolver los valores entre bloques.
    """
    cuerpos = re.findall(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", css, re.DOTALL)
    assert cuerpos, f"no se encontro el bloque {selector}"
    tokens: dict[str, str] = {}
    for cuerpo in cuerpos:
        for nombre, valor in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", cuerpo):
            tokens[nombre.strip()] = valor.strip()
    return tokens


def _parse_color(valor: str) -> tuple[int, int, int, float]:
    """Convierte un literal CSS (#rgb, #rrggbb) en (r, g, b, alpha)."""
    valor = valor.strip().lower()
    hex_match = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})", valor)
    if hex_match:
        hexo = hex_match.group(1)
        if len(hexo) == 3:
            hexo = "".join(ch * 2 for ch in hexo)
        r = int(hexo[0:2], 16)
        g = int(hexo[2:4], 16)
        b = int(hexo[4:6], 16)
        a = int(hexo[6:8], 16) / 255 if len(hexo) == 8 else 1.0
        return r, g, b, a
    raise AssertionError(f"color no reconocido: {valor!r}")


def _resolver(valor: str, tokens: dict[str, str]) -> tuple[int, int, int, float]:
    limite = 10
    while limite:
        match = re.fullmatch(r"var\(\s*(--[\w-]+)\s*\)", valor.strip())
        if not match:
            break
        valor = tokens[match.group(1)]
        limite -= 1
    return _parse_color(valor)


def _luminancia(r: int, g: int, b: int) -> float:
    def canal(c: float) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def _contraste(fg: tuple[int, int, int, float], bg: tuple[int, int, int, float]) -> float:
    l1 = _luminancia(fg[0], fg[1], fg[2])
    l2 = _luminancia(bg[0], bg[1], bg[2])
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def test_board_blocked_note_alcanza_contraste_aa_en_claro() -> None:
    css = _css()
    tokens = _tokens_del_bloque(css, ":root")
    ratio = _contraste(
        _resolver(tokens["--board-blocked-fg"], tokens),
        _resolver(tokens["--surface-soft"], tokens),
    )
    assert ratio >= CONTRAST_MIN, (
        f"El texto de la nota bloqueada tiene contraste {ratio:.2f} en claro, "
        f"por debajo de {CONTRAST_MIN}:1 (CRM-UI-5-AJUSTES, AC-2)."
    )


def test_board_blocked_note_alcanza_contraste_aa_en_oscuro() -> None:
    css = _css()
    tokens = _tokens_del_bloque(css, '[data-theme="dark"]')
    ratio = _contraste(
        _resolver(tokens["--board-blocked-fg"], tokens),
        _resolver(tokens["--surface-soft"], tokens),
    )
    assert ratio >= CONTRAST_MIN, (
        f"El texto de la nota bloqueada tiene contraste {ratio:.2f} en oscuro, "
        f"por debajo de {CONTRAST_MIN}:1 (CRM-UI-5-AJUSTES, AC-2)."
    )


def test_board_blocked_note_no_usa_el_token_compartido_muted() -> None:
    """La nota usa un token propio: no se toca --muted ni otros colores compartidos."""
    css = _css()
    bloque = re.search(r"\.board-col-blocked-note\s*\{([^}]*)\}", css, re.DOTALL)
    assert bloque is not None, "falta la regla .board-col-blocked-note"
    assert "color: var(--board-blocked-fg)" in bloque.group(1), (
        "La nota bloqueada debe usar --board-blocked-fg y no --muted, para alcanzar "
        "contraste sin tocar el token compartido (CRM-UI-5-AJUSTES, AC-2)."
    )
    assert "--board-blocked-fg" in _tokens_del_bloque(css, ":root")
    assert "--board-blocked-fg" in _tokens_del_bloque(css, '[data-theme="dark"]')


def test_board_blocked_note_no_depende_solo_de_color() -> None:
    """AC-2: la marca de bloqueo no es solo color (borde discontinuo + texto)."""
    css = _css()
    bloque = re.search(r"\.board-col-blocked\s*\{([^}]*)\}", css, re.DOTALL)
    assert bloque is not None, "falta la regla .board-col-blocked"
    assert "border-style: dashed" in bloque.group(
        1
    ), "La columna bloqueada debe usar borde discontinuo: la marca no puede ser solo color."
