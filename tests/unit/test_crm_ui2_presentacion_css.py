"""Regresión de presentación CRM-UI-2: tarjetas y rejillas del simulador (sin render).

Sostiene por contenido (sobre ``app/web/static/css/app.css``) los criterios AC-1..AC-5
de la tarea: la tarjeta «Estudios de pensión» usa el encabezado canónico (18 px / 600),
la descripción del panel de estudio no es cursiva, «Opciones de la renta» usa 4 columnas
en escritorio y 2 en móvil, la tabla «Simulaciones del estudio» no fuerza scroll
horizontal y los botones de acción no envuelven su texto. La verificación visual final
queda para el smoke humano.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CSS_PATH = REPO_ROOT / "app" / "web" / "static" / "css" / "app.css"


def _css() -> str:
    return CSS_PATH.read_text(encoding="utf-8")


def _regla(css: str, selector: str) -> str | None:
    """Cuerpo de la primera regla cuyo selector termina/contiene ``selector``."""
    match = re.search(rf"{re.escape(selector)}\s*\{{(?P<body>[^}}]*)\}}", css, re.DOTALL)
    return match.group("body") if match else None


def _selectores_con(css: str, token: str) -> list[str]:
    """Selectores de reglas cuyo cuerpo contiene ``token``."""
    return [
        selector.strip()
        for selector, body in re.findall(r"([^{}]+)\{([^}]*)\}", css, re.DOTALL)
        if token in body
    ]


# --- AC-1: tarjeta «Estudios de pensión» ---------------------------------------------


def test_estudios_card_header_usa_encabezado_canonico() -> None:
    body = _regla(_css(), ".estudios-card .card-head-row h3")
    assert body is not None, "falta la regla .estudios-card .card-head-row h3"
    assert "font-size: var(--text-lg)" in body
    assert "font-weight: var(--weight-semibold)" in body


def test_estudios_card_comparte_relleno_de_tarjeta() -> None:
    selectores = _selectores_con(_css(), "padding: var(--space-5)")
    assert any(
        ".estudios-card" in sel for sel in selectores
    ), ".estudios-card no comparte el padding --space-5 con las tarjetas canónicas"


# --- AC-2: panel «Estudio de pensión» ------------------------------------------------


def test_descripcion_del_panel_no_es_cursiva() -> None:
    body = _regla(_css(), ".state-desc")
    assert body is not None, "falta la regla .state-desc"
    assert "font-style" not in body, "la descripción del panel no debe ser cursiva"


# --- AC-3: «Opciones de la renta» ----------------------------------------------------


def test_sim_grid_4_usa_dos_columnas_en_movil() -> None:
    body = _regla(_css(), ".sim-grid-4")
    assert body is not None, "falta la regla .sim-grid-4"
    assert "repeat(2, minmax(0, 1fr))" in body


def test_sim_grid_4_usa_cuatro_columnas_en_escritorio_sin_envuelve_etiqueta() -> None:
    css = _css()
    bloque_900 = re.search(r"@media \(min-width: 900px\)\s*\{(?P<body>.*?)\n\}", css, re.DOTALL)
    assert bloque_900 is not None, "falta el corte responsive de 900px"
    cuerpo = bloque_900.group("body")
    assert ".sim-grid-4" in cuerpo
    assert "repeat(4, minmax(0, 1fr))" in cuerpo
    # «Meses de aumento temporal» se lee en una línea.
    assert "white-space: nowrap" in cuerpo


# --- AC-4: tabla «Simulaciones del estudio» ------------------------------------------


def test_estudio_table_no_fuerza_ancho_minimo() -> None:
    body = _regla(_css(), ".estudio-table")
    assert body is not None, "falta la regla .estudio-table"
    assert "min-width: 0" in body


def test_opcion_no_envuelve_en_una_linea() -> None:
    css = _css()
    bloque = _regla(css, ".estudio-table td:nth-child(2)")
    assert bloque is not None, "falta la regla de la columna Opción"
    assert "white-space: nowrap" in bloque


# --- AC-5: botones «Simular» / «Agregar al estudio de pensión» ------------------------


def test_boton_simular_no_envuelve_texto() -> None:
    body = _regla(_css(), ".sim-submit")
    assert body is not None, "falta la regla .sim-submit"
    assert "white-space: nowrap" in body
