"""Regresión de maquetación móvil: .table-wrap debe contener al .sr-only (CRM-SIM-3-AJUSTES, AC-2).

En las vistas con tablas (estudio con y sin lead, «Estudios de pensión» y «Estudios guardados»)
el `.sr-only` (position: absolute) quedaba posicionado contra un ancestro y escapaba de
`.table-wrap`, empujando la página hacia los lados en celular. La regla base de `.table-wrap`
tiene que declarar `position: relative` para que ese `.sr-only` se contenga dentro del
contenedor con `overflow-x: auto` y el desborde no vuelva a aparecer.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CSS_PATH = REPO_ROOT / "app" / "web" / "static" / "css" / "app.css"


def _bloques_table_wrap(css: str) -> list[str]:
    """Contenido de cada bloque ``.table-wrap { ... }`` del archivo CSS."""
    return re.findall(r"\.table-wrap\s*\{([^}]*)\}", css, re.DOTALL)


def test_regla_base_table_wrap_tiene_position_relative() -> None:
    """La regla base de .table-wrap (la que habilita overflow-x: auto) fija position: relative."""
    css = CSS_PATH.read_text(encoding="utf-8")
    base = [bloque for bloque in _bloques_table_wrap(css) if "overflow-x: auto" in bloque]

    assert base, "No se encontro la regla base .table-wrap con overflow-x: auto"
    assert len(base) == 1, (
        "Se esperaba una unica regla base .table-wrap con overflow-x: auto; "
        f"se encontraron {len(base)}"
    )
    assert "position: relative" in base[0], (
        "La regla base .table-wrap perdio position: relative; sin ella el .sr-only "
        "(position: absolute) escapa del contenedor y el desplazamiento horizontal en "
        "celular vuelve a aparecer (CRM-SIM-3-AJUSTES, AC-1/AC-2)."
    )
