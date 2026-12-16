"""Pruebas de caché y maquetación móvil (CRM-UI-3-SEGUIMIENTO-Y-CACHE, AC-4 y AC-6).

AC-4: cada enlace a CSS y JS lleva una versión derivada del contenido del archivo y las
respuestas de ``/static`` llevan ``Cache-Control: no-cache`` (fuentes y logos incluidos).
AC-6: la ficha a 375 px no se desborda con correos largos ni notas con palabras o URLs
largas (el texto se parte dentro de su tarjeta).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.web import static_assets
from app.web.main import create_web_app

REPO_ROOT = Path(__file__).resolve().parents[2]
CSS_PATH = REPO_ROOT / "app" / "web" / "static" / "css" / "app.css"
BASE_HTML = REPO_ROOT / "app" / "web" / "templates" / "base.html"
SIMULADOR_HTML = REPO_ROOT / "app" / "web" / "templates" / "simulador.html"


def _css() -> str:
    return CSS_PATH.read_text(encoding="utf-8")


def _regla(css: str, selector: str) -> str | None:
    match = re.search(rf"{re.escape(selector)}\s*\{{(?P<body>[^}}]*)\}}", css, re.DOTALL)
    return match.group("body") if match else None


# --- AC-4: versión derivada del contenido ----------------------------------------------


def test_static_asset_version_is_stable_and_content_derived(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(static_assets, "STATIC_DIR", tmp_path)
    static_assets.static_asset_version.cache_clear()
    asset = tmp_path / "app.css"
    asset.write_text("body{}", encoding="utf-8")

    first = static_assets.static_asset_version("app.css")
    assert first == hashlib.sha256(b"body{}").hexdigest()[:12]
    assert static_assets.static_asset_version("app.css") == first  # estable si no cambia

    asset.write_text("body{color:red}", encoding="utf-8")
    static_assets.static_asset_version.cache_clear()
    second = static_assets.static_asset_version("app.css")
    assert second != first  # cambia si el contenido cambia


def test_real_css_and_js_assets_have_a_content_version() -> None:
    for relative in (
        "css/app.css",
        "js/app.js",
        "js/theme.js",
        "js/board.js",
        "js/menu.js",
        "js/simulador_wizard.js",
    ):
        url = static_assets.versioned_static_url(relative)
        assert url.startswith(f"/static/{relative}?v=")
        assert not url.endswith("?v=dev"), f"{relative} no existe o no tiene versión"


def test_templates_version_every_css_and_js_link() -> None:
    base = BASE_HTML.read_text(encoding="utf-8")
    simulador = SIMULADOR_HTML.read_text(encoding="utf-8")

    for relative in ("css/app.css", "js/app.js", "js/theme.js", "js/board.js", "js/menu.js"):
        assert f"versioned_static('{relative}')" in base, relative
    assert "versioned_static('js/simulador_wizard.js')" in simulador

    # No quedan enlaces CSS/JS sin versión en las plantillas.
    assert 'href="/static/css/app.css"' not in base
    assert 'src="/static/js/app.js"' not in base
    assert 'src="/static/js/theme.js"' not in base
    assert 'src="/static/js/board.js"' not in base
    assert 'src="/static/js/menu.js"' not in base
    assert 'src="/static/js/simulador_wizard.js"' not in simulador


def test_static_responses_carry_cache_control_no_cache() -> None:
    client = TestClient(create_web_app())
    for path in (
        "/static/css/app.css",
        "/static/js/app.js",
        "/static/fonts/PlusJakartaSans-latin.woff2",
        "/static/img/official-logo-on-light.png",
    ):
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.headers["cache-control"] == "no-cache", path


def test_fonts_and_logos_keep_loading() -> None:
    client = TestClient(create_web_app())
    font = client.get("/static/fonts/PlusJakartaSans-latin.woff2")
    logo = client.get("/static/img/official-logo-on-light.png")
    assert font.status_code == 200
    assert font.content[:4] == b"wOF2"
    assert logo.status_code == 200
    assert logo.content.startswith(b"\x89PNG\r\n\x1a\n")


# --- AC-6: sin desborde horizontal a 375 px -------------------------------------------


def test_contact_card_values_break_long_unbroken_text() -> None:
    css = _css()
    dd = _regla(css, ".info-card-v2 dd")
    dt = _regla(css, ".info-card-v2 dt")
    assert dd is not None and "overflow-wrap: anywhere" in dd
    assert dt is not None and "overflow-wrap: anywhere" in dt


def test_timeline_notes_break_long_words_and_urls() -> None:
    body = _regla(_css(), ".timeline-text")
    assert body is not None
    assert "overflow-wrap: anywhere" in body


def test_detail_cards_allow_shrinking_inside_the_grid() -> None:
    css = _css()
    match = re.search(
        r"\.info-card-v2,\s*\.story-card,\s*\.dev-tools-card\s*\{(?P<body>[^}]*)\}", css, re.DOTALL
    )
    assert match is not None, "falta el bloque .info-card-v2, .story-card, .dev-tools-card"
    assert "min-width: 0" in match.group("body")
