"""Regresión de presentación del tablero (CRM-UI-4-AJUSTES, AC-1 y AC-3, sin render).

Sostiene por contenido (sobre ``app/web/static/css/app.css``) los arreglos de la
aceptación:

- AC-1: el contenedor ``.board-kanban-scroll`` declara ``position: relative`` para que
  el ``.sr-only`` (position: absolute) de las tarjetas quede contenido dentro de la zona
  con ``overflow-x: auto`` y no ensanche toda la página en celular.
- AC-3: los 6 estilos del número «días en la cartera» (neutro y 5 tramos) alcanzan un
  contraste de al menos 4,5:1 sobre la tarjeta en tema claro y oscuro, usando los tokens
  ``--cartera-*`` y sin depender del token compartido ``--muted`` para el neutro.

La verificación visual final (desborde a 1280/375 px y aspecto) queda para el smoke humano.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CSS_PATH = REPO_ROOT / "app" / "web" / "static" / "css" / "app.css"

CONTRAST_MIN = 4.5


def _css() -> str:
    return CSS_PATH.read_text(encoding="utf-8")


def _bloques_kanban_scroll(css: str) -> list[str]:
    return re.findall(r"\.board-kanban-scroll\s*\{([^}]*)\}", css, re.DOTALL)


def test_board_kanban_scroll_tiene_position_relative() -> None:
    """AC-1: el contenedor del tablero contiene al .sr-only (position absolute)."""
    css = _css()
    base = [bloque for bloque in _bloques_kanban_scroll(css) if "overflow-x: auto" in bloque]

    assert base, "No se encontro la regla .board-kanban-scroll con overflow-x: auto"
    assert len(base) == 1, (
        "Se esperaba una unica regla .board-kanban-scroll con overflow-x: auto; "
        f"se encontraron {len(base)}"
    )
    assert "position: relative" in base[0], (
        "La regla .board-kanban-scroll perdio position: relative; sin ella el .sr-only "
        "(position: absolute) de las tarjetas escapa del contenedor y la pagina se "
        "desborda en horizontal en celular (CRM-UI-4-AJUSTES, AC-1)."
    )


# --- AC-3: contraste del numero «dias en la cartera» ---------------------------------

_TONES = [
    # (nombre, token fg, token bg, bg_solido)
    ("neutral", "--cartera-neutral-fg", "--surface-muted", True),
    ("0-2", "--cartera-0-2-fg", "--cartera-0-2-bg", False),
    ("3-7", "--cartera-3-7-fg", "--cartera-3-7-bg", False),
    ("8-15", "--cartera-8-15-fg", "--cartera-8-15-bg", False),
    ("16-30", "--cartera-16-30-fg", "--cartera-16-30-bg", False),
    ("plus30", "--cartera-plus30-fg", "--cartera-plus30-bg", False),
]


def _tokens_del_bloque(css: str, selector: str) -> dict[str, str]:
    """Tokens ``--nombre: valor`` de TODOS los bloques ``:root`` o ``[data-theme="dark"]``.

    La hoja declara el ``:root`` y el tema oscuro en dos bloques cada uno; se fusionan
    para resolver ``var()`` entre bloques (el ``--surface``/``--surface-muted`` base y
    los ``--cartera-*`` de la capa de armonía).
    """
    cuerpos = re.findall(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", css, re.DOTALL)
    assert cuerpos, f"no se encontro el bloque {selector}"
    tokens: dict[str, str] = {}
    for cuerpo in cuerpos:
        for nombre, valor in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", cuerpo):
            tokens[nombre.strip()] = valor.strip()
    return tokens


def _parse_color(valor: str) -> tuple[int, int, int, float]:
    """Convierte un literal CSS (#rgb, #rrggbb, rgb()/rgba()) en (r, g, b, alpha)."""
    valor = valor.strip().lower()
    hex_match = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})", valor)
    if hex_match:
        hexo = hex_match.group(1)
        if len(hexo) in (3,):
            hexo = "".join(ch * 2 for ch in hexo)
        r = int(hexo[0:2], 16)
        g = int(hexo[2:4], 16)
        b = int(hexo[4:6], 16)
        a = int(hexo[6:8], 16) / 255 if len(hexo) == 8 else 1.0
        return r, g, b, a
    func = re.fullmatch(r"rgba?\(([^)]+)\)", valor)
    if func:
        partes = [p.strip() for p in func.group(1).split(",")]
        r, g, b = (int(float(p)) for p in partes[:3])
        a = float(partes[3]) if len(partes) == 4 else 1.0
        return r, g, b, a
    raise AssertionError(f"color no reconocido: {valor!r}")


def _resolver(valor: str, tokens: dict[str, str]) -> tuple[int, int, int, float]:
    """Resuelve ``var(--nombre)`` (anidado, sin ciclos) hasta un literal de color."""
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


def _componer(
    color: tuple[int, int, int, float], fondo: tuple[int, int, int]
) -> tuple[int, int, int]:
    """Compone un color con alpha sobre un fondo opaco."""
    r, g, b, a = color
    return (
        round(r * a + fondo[0] * (1 - a)),
        round(g * a + fondo[1] * (1 - a)),
        round(b * a + fondo[2] * (1 - a)),
    )


def _contrastes_por_tema(css: str, selector: str) -> dict[str, float]:
    tokens = _tokens_del_bloque(css, selector)
    surface = _resolver(tokens["--surface"], tokens)
    resultado: dict[str, float] = {}
    for nombre, token_fg, token_bg, solido in _TONES:
        fg = _resolver(tokens[token_fg], tokens)
        bg_raw = _resolver(tokens[token_bg], tokens)
        fondo = bg_raw if solido else _componer(bg_raw, surface)
        resultado[nombre] = _contraste(fg, fondo)
    return resultado


def test_cartera_tones_alcanzan_contraste_aa_en_claro() -> None:
    css = _css()
    contrastes = _contrastes_por_tema(css, ":root")
    for nombre, ratio in contrastes.items():
        assert ratio >= CONTRAST_MIN, (
            f"El tono «{nombre}» tiene contraste {ratio:.2f} en claro, "
            f"por debajo de {CONTRAST_MIN}:1 (CRM-UI-4-AJUSTES, AC-3)."
        )


def test_cartera_tones_alcanzan_contraste_aa_en_oscuro() -> None:
    css = _css()
    contrastes = _contrastes_por_tema(css, '[data-theme="dark"]')
    for nombre, ratio in contrastes.items():
        assert ratio >= CONTRAST_MIN, (
            f"El tono «{nombre}» tiene contraste {ratio:.2f} en oscuro, "
            f"por debajo de {CONTRAST_MIN}:1 (CRM-UI-4-AJUSTES, AC-3)."
        )


def test_neutral_no_usa_el_token_compartido_muted() -> None:
    """El neutro usa un token propio: no se modifica --muted ni otros colores compartidos."""
    css = _css()
    bloque = re.search(r"\.cartera-neutral\s*\{([^}]*)\}", css, re.DOTALL)
    assert bloque is not None, "falta la regla .cartera-neutral"
    assert "color: var(--cartera-neutral-fg)" in bloque.group(1), (
        "El tono neutro debe usar --cartera-neutral-fg y no --muted, para alcanzar "
        "contraste sin tocar el token compartido (CRM-UI-4-AJUSTES, AC-3)."
    )
    assert "--cartera-neutral-fg" in _tokens_del_bloque(css, ":root")
    assert "--cartera-neutral-fg" in _tokens_del_bloque(css, '[data-theme="dark"]')
