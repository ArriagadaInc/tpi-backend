"""Regresión de presentación CRM-UI-2: tarjetas y rejillas del simulador (sin render).

Sostiene por contenido (sobre ``app/web/static/css/app.css``) los criterios AC-1..AC-5
de la tarea: la tarjeta «Estudios de pensión» usa el encabezado canónico (18 px / 600),
la descripción del panel de estudio no es cursiva, «Opciones de la renta» usa 2 columnas
con las casillas alineadas por abajo, la tabla «Simulaciones del estudio» ocupa todo el
ancho del simulador (sin scroll horizontal) y los botones de acción se mantienen en una
fila. La verificación visual final queda para el smoke humano.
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


def test_sim_grid_4_usa_dos_columnas_y_casillas_alineadas_abajo() -> None:
    body = _regla(_css(), ".sim-grid-4")
    assert body is not None, "falta la regla .sim-grid-4"
    assert "repeat(2, minmax(0, 1fr))" in body
    assert "align-items: end" in body
    assert (
        "white-space: nowrap" not in body
    ), "las etiquetas de «Opciones de la renta» no deben forzar nowrap"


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


def test_estudio_list_ocupa_todo_el_ancho_del_simulador() -> None:
    body = _regla(_css(), ".sim-layout > .estudio-list")
    assert body is not None, "falta la regla .sim-layout > .estudio-list"
    assert "grid-column: 1 / -1" in body


def test_limpiar_estudio_conserva_ancho_natural() -> None:
    body = _regla(_css(), ".estudio-list .secondary")
    assert body is not None, "falta la regla .estudio-list .secondary"
    assert "justify-self: start" in body


# --- AC-5: botones «Simular» / «Agregar al estudio de pensión» ------------------------


def test_boton_simular_no_envuelve_texto() -> None:
    body = _regla(_css(), ".sim-submit")
    assert body is not None, "falta la regla .sim-submit"
    assert "white-space: nowrap" in body


def test_barra_de_acciones_puede_bajar_y_botones_quedan_en_una_fila() -> None:
    css = _css()
    barra = _regla(css, ".sim-submit-bar")
    assert barra is not None, "falta la regla .sim-submit-bar"
    assert "flex-wrap: wrap" in barra

    bloque_1024 = re.search(r"@media \(min-width: 1024px\)\s*\{(?P<body>.*?)\n\}", css, re.DOTALL)
    assert bloque_1024 is not None, "falta el corte responsive de 1024px"
    cuerpo = bloque_1024.group("body")
    assert ".sim-submit-actions" in cuerpo
    assert "flex-wrap: nowrap" in cuerpo
