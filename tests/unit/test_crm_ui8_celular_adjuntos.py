"""CRM-UI-8-CELULAR-Y-ADJUNTOS — ficha y botón de estudios en celular, y adjuntos sin JavaScript.

Cubre sin navegador:

- AC-1: la línea de metadatos de las notas automáticas (fecha, «Automático» y autor) baja
  de línea cuando no cabe y el autor largo se rompe dentro de su propia línea.
- AC-2: «Estudios guardados» conserva el centrado del botón (no pisa el flex de .secondary).
- AC-3: sin JavaScript la nota muestra el input nativo de archivos (selector del navegador)
  y no invita a arrastrar; con JavaScript la zona personalizada funciona como hoy.
- AC-4: la auditoría no suma valores sueltos y la entrada queda en docs/BITACORA.md.
"""

from __future__ import annotations

import re
from pathlib import Path

from scripts.ui_css_audit import auditar

REPO_ROOT = Path(__file__).resolve().parents[2]
CSS_PATH = REPO_ROOT / "app" / "web" / "static" / "css" / "app.css"
TEMPLATES = REPO_ROOT / "app" / "web" / "templates"
JS = REPO_ROOT / "app" / "web" / "static" / "js"
DOCS = REPO_ROOT / "docs"


def _css() -> str:
    return CSS_PATH.read_text(encoding="utf-8")


def _template(nombre: str) -> str:
    return (TEMPLATES / nombre).read_text(encoding="utf-8")


def _js(nombre: str) -> str:
    return (JS / nombre).read_text(encoding="utf-8")


def _bloques(css: str, selector: str) -> list[str]:
    return re.findall(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", css, re.DOTALL)


# --------------------------------------------------------------------------- #
# AC-1: la línea de fecha, «Automático» y autor baja de línea en celular      #
# --------------------------------------------------------------------------- #


def test_nota_metadatos_bajan_de_linea_cuando_no_caben() -> None:
    css = _css()
    bloques = _bloques(css, ".timeline-meta")
    assert any("flex-wrap: wrap" in b for b in bloques)


def test_autor_largo_se_rompe_dentro_de_su_linea() -> None:
    css = _css()
    bloques = _bloques(css, ".timeline-author")
    assert any("overflow-wrap: anywhere" in b for b in bloques)


# --------------------------------------------------------------------------- #
# AC-2: «Estudios guardados» queda centrado en su botón                       #
# --------------------------------------------------------------------------- #


def test_boton_estudios_guardados_conserva_el_centrado() -> None:
    css = _css()
    # El defecto era .sim-head-link { display: inline-block } pisando el centrado
    # flex del componente .secondary. Debe dejar que el componente centre el texto.
    bloques = _bloques(css, ".sim-head-link")
    assert bloques, "no se encontro .sim-head-link"
    assert all("display: inline-block" not in b for b in bloques)
    # El componente de botón centra el texto vertical y horizontalmente.
    bases = re.findall(
        r"\.link-button,\s*\.primary,\s*\.secondary,\s*\.danger\s*\{([^}]*)\}",
        css,
        re.DOTALL,
    )
    assert any(
        "display: inline-flex" in b
        and "align-items: center" in b
        and "justify-content: center" in b
        for b in bases
    )


# --------------------------------------------------------------------------- #
# AC-3: sin JavaScript se ve el selector nativo; con JavaScript, como hoy      #
# --------------------------------------------------------------------------- #


def test_sin_javascript_la_zona_de_arrastre_queda_oculta() -> None:
    css = _css()
    # Por defecto .dropzone-area está oculta; adjuntos.js la muestra con .is-js.
    match = re.search(r"\.dropzone-area\s*\{([^}]*)\}", css, re.DOTALL)
    assert match is not None
    assert "display: none" in match.group(1)


def test_sin_javascript_el_input_nativo_queda_visible() -> None:
    css = _css()
    detail = _template("lead_detail_panel.html")
    # El input nativo sigue existiendo con name/multiple/accept para enviar archivos.
    assert 'name="files"' in detail
    assert 'type="file"' in detail
    assert "multiple" in detail
    assert "accept=" in detail
    # Ya no hay una regla que oculte el input por defecto: solo se oculta con .is-js.
    assert ".note-form .dropzone-input" not in css
    bloques = _bloques(css, ".dropzone.is-js .dropzone-input")
    assert any("position: absolute" in b and "opacity: 0" in b for b in bloques)


def test_sin_javascript_ningun_texto_invita_a_arrastrar() -> None:
    css = _css()
    html = _template("lead_detail_panel.html")
    # La invitación a arrastrar vive dentro de .dropzone-area, que sin JavaScript
    # queda oculta (display: none), así que no se muestra.
    label = re.search(r'<label class="dropzone-area"[^>]*>(.*?)</label>', html, re.DOTALL)
    assert label is not None
    assert "Arrastra" in label.group(1)
    area = re.search(r"\.dropzone-area\s*\{([^}]*)\}", css, re.DOTALL)
    assert area is not None
    assert "display: none" in area.group(1)


def test_con_javascript_la_zona_de_adjuntos_funciona_como_hoy() -> None:
    css = _css()
    bloques = _bloques(css, ".dropzone.is-js .dropzone-area")
    assert any("display: grid" in b for b in bloques)


def test_adjuntos_js_marca_la_zona_como_mejorada() -> None:
    js = _js("adjuntos.js")
    assert "is-js" in js
    assert 'querySelectorAll("[data-dropzone]")' in js
    assert 'classList.add("is-js")' in js


# --------------------------------------------------------------------------- #
# AC-4: auditoría sin valores sueltos y bitácora                               #
# --------------------------------------------------------------------------- #


def test_auditoria_no_suma_valores_sueltos() -> None:
    metricas = auditar(_css())
    # La línea base fijada por CRM-UI-7 no sube con esta tarea.
    assert metricas["colores_sueltos_distintos"] <= 64
    assert metricas["tamanos_de_letra_distintos"] <= 13
    assert metricas["radios_distintos"] <= 11
    assert metricas["sombras_distintas"] <= 6
    assert metricas["espaciados_distintos"] <= 65


def test_bitacora_registra_la_tarea() -> None:
    bitacora = (DOCS / "BITACORA.md").read_text(encoding="utf-8")
    assert "CRM-UI-8-CELULAR-Y-ADJUNTOS" in bitacora
