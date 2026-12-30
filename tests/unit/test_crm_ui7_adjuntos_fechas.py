"""CRM-UI-7-ADJUNTOS-Y-FECHAS — adjuntos arrastrando, selector de fecha/hora, perfil y recarga de Leads.

Cubre sin navegador:

- AC-1/AC-5: la nota tiene zona de adjuntos (arrastrar/soltar, lista, quitar) y el
  input de archivos sigue siendo nativo (funciona sin JavaScript).
- AC-2: el JS del cliente limita tipo (PNG/JPEG/PDF), tamaño (10 MB) y cantidad (5), y
  soltar fuera de la zona no abre el archivo ni borra lo escrito.
- AC-3/AC-4: el selector de fecha/hora solo actúa en computador, cierra con Escape o al
  pulsar fuera, y el calendario de la reunión deshabilita sábados y domingos.
- AC-6: el nombre y el rótulo del perfil se muestran dentro del menú en cualquier ancho.
- AC-7: el filtro de Leads empuja la URL de la página completa (/leads) y recargar
  muestra la barra y los estilos.
- AC-8: la auditoría no suma valores sueltos y la entrada queda en docs/BITACORA.md.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult
from app.config import Settings
from app.web.main import create_web_app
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
# Helpers de TestClient (igual al patrón de test_leads_operational_filters)   #
# --------------------------------------------------------------------------- #


class _FakeAuthProvider:
    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        if username != "ceo.local":
            return AuthenticationResult(status="invalid")
        return AuthenticationResult(
            status="authenticated",
            user=AuthenticatedUser(
                subject="ceo-subject",
                username=username,
                display_name="Ceo Demo",
                role="ceo",  # type: ignore[arg-type]
            ),
        )


class _SpyService:
    def can_view_full_pii(self, user) -> bool:  # noqa: ANN001
        return user.role in ("ceo", "cto")

    def get_crm_bandeja(self, **kwargs):  # noqa: ANN001, ANN003
        return {"solicitudes": [], "total": 0, "page": 1, "page_size": 10, "total_pages": 0}

    def get_catalogo_afp(self):  # noqa: ANN201
        return []

    def get_crm_estado_lead_options(self):  # noqa: ANN201
        return ["nuevo", "cerrado"]


def _client() -> TestClient:
    app = create_web_app()
    app.state.web_service = _SpyService()
    app.state.auth_provider = _FakeAuthProvider()
    app.state.settings = Settings(APP_ENV="local", AUTH_ENABLED=True, AUTH_MODE="simple-dev")
    return TestClient(app)


def _login(client: TestClient) -> None:
    response = client.post(
        "/login", data={"username": "ceo.local", "password": "x"}, follow_redirects=False
    )
    assert response.status_code == 303


# --------------------------------------------------------------------------- #
# AC-1 / AC-5: zona de adjuntos en la nota, con input nativo                   #
# --------------------------------------------------------------------------- #


def test_nota_tiene_zona_de_adjuntos_con_lista_y_quitar() -> None:
    html = _template("lead_detail_panel.html")
    assert 'class="dropzone" data-dropzone' in html
    assert 'id="note-files"' in html
    assert 'name="files"' in html
    assert 'type="file"' in html
    assert "multiple" in html
    assert "accept=" in html
    assert "data-dropzone-files" in html
    assert "data-dropzone-error" in html


def test_sin_javascript_el_input_de_archivos_sigue_siendo_nativo() -> None:
    detail = _template("lead_detail_panel.html")
    # El servidor sigue recibiendo los archivos: el input conserva name/multiple/accept.
    assert 'name="files"' in detail
    assert 'type="file"' in detail
    assert "multiple" in detail
    assert 'accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf"' in detail
    # Los campos de fecha y hora siguen siendo inputs nativos.
    agenda = _template("agenda_form_fields.html")
    assert 'type="date"' in agenda
    assert 'name="hora"' in agenda


def test_adjuntos_deshabilitados_no_renderean_la_zona() -> None:
    html = _template("lead_detail_panel.html")
    # La zona completa vive dentro del bloque que el servidor solo muestra con
    # attachments_enabled (el texto sin JS no cambia esa condición).
    assert "{% if attachments_enabled %}" in html
    assert "data-dropzone" in html


# --------------------------------------------------------------------------- #
# AC-2: validación en el cliente y soltar fuera de la zona                      #
# --------------------------------------------------------------------------- #


def test_adjuntos_js_limita_tipo_tamano_y_cantidad() -> None:
    js = _js("adjuntos.js")
    assert "png|jpe?g|pdf" in js
    assert "10 * 1024 * 1024" in js
    assert "MAXIMO_ARCHIVOS = 5" in js
    assert "solo PNG, JPEG o PDF" in js
    assert "más de 10 MB" in js
    assert "por nota" in js


def test_adjuntos_js_lista_y_permite_quitar_antes_de_guardar() -> None:
    js = _js("adjuntos.js")
    assert "Quitar" in js
    assert "data-dropzone-files" in js
    # Los archivos elegidos se reflejan en el input antes de enviar el formulario.
    assert "entrada.files = transferencia.files" in js


def test_soltar_fuera_de_la_zona_no_abre_ni_borra() -> None:
    js = _js("adjuntos.js")
    # Evitar que el navegador abra el archivo suelto (y se pierda lo escrito).
    assert "event.preventDefault()" in js
    assert 'dropEffect = zona ? "copy" : "none"' in js
    # Solo se agrega el archivo si cayó dentro de la zona.
    assert "if (zona)" in js


# --------------------------------------------------------------------------- #
# AC-3 / AC-4: selector de fecha y hora solo en computador                     #
# --------------------------------------------------------------------------- #


def test_selector_fecha_js_solo_actua_en_computador() -> None:
    js = _js("selector_fecha.js")
    assert 'matchMedia("(pointer: fine)")' in js
    # En pantallas táctiles sale enseguida y se usa el selector nativo del teléfono.
    assert "return;" in js


def test_selector_fecha_js_abre_y_cierra_con_escape_o_fuera() -> None:
    js = _js("selector_fecha.js")
    assert 'input[type="date"], input[type="time"]' in js
    assert '"Escape"' in js
    # Cierra al pulsar fuera (click en la página) y al mover el foco.
    assert "focusin" in js
    assert "cerrar" in js


def test_calendario_de_reunion_deshabilita_sabados_y_domingos() -> None:
    js = _js("selector_fecha.js")
    assert "data-dias-habiles" in js
    assert "getDay() === 0" in js
    assert "getDay() === 6" in js


def test_campo_de_fecha_de_la_agenda_marca_dias_habiles() -> None:
    agenda = _template("agenda_form_fields.html")
    assert 'type="date" data-dias-habiles' in agenda
    # La hora ya no se digita manualmente: el panel de disponibilidad alimenta un
    # campo oculto name="hora" (CRM-PROD-AJUSTES-B-2, AC-1).
    assert 'name="hora"' in agenda
    assert 'type="time"' not in agenda


def test_base_carga_adjuntos_y_selector_despues_de_menu() -> None:
    base = _template("base.html")
    assert "versioned_static('js/menu.js')" in base
    assert "versioned_static('js/adjuntos.js')" in base
    assert "versioned_static('js/selector_fecha.js')" in base
    assert base.index("menu.js") < base.index("adjuntos.js") < base.index("selector_fecha.js")


def test_nuevos_js_tienen_version_de_contenido() -> None:
    from app.web import static_assets

    for relative in ("js/adjuntos.js", "js/selector_fecha.js"):
        url = static_assets.versioned_static_url(relative)
        assert url.startswith(f"/static/{relative}?v=")
        assert not url.endswith("?v=dev"), relative


# --------------------------------------------------------------------------- #
# AC-6: nombre y rótulo del perfil dentro del menú en cualquier ancho           #
# --------------------------------------------------------------------------- #


def test_perfil_se_muestra_dentro_del_menu_en_cualquier_ancho() -> None:
    css = _css()
    # La regla vive fuera del corte de 640 px, ligada a is-compact/is-tiny, que
    # menu.js aplica en cualquier ancho cuando la barra no cabe.
    assert ".topbar.is-compact.is-tiny .nav-extra-user" in css
    bloque = _bloques(css, ".topbar.is-compact.is-tiny .nav-extra-user")
    assert any("display: flex" in b for b in bloque)
    assert ".topbar.is-compact.is-tiny .nav-extra-user .user-name" in css
    assert ".topbar.is-compact.is-tiny .nav-extra-user .env-pill" in css


# --------------------------------------------------------------------------- #
# AC-7: filtrar en Leads empuja /leads (página completa) y recarga con barra    #
# --------------------------------------------------------------------------- #


def test_filtro_de_leads_empuja_la_pagina_completa() -> None:
    html = _template("leads.html")
    # La petición HTMX va a /leads (no al fragmento /leads/board), de modo que
    # hx-push-url deja /leads?filtros en la barra y recargar muestra todo.
    assert 'hx-get="/leads"' in html
    assert 'hx-get="/leads/board"' not in html
    assert 'hx-select="#board-fragment"' in html
    assert 'hx-swap="outerHTML"' in html


def test_leads_es_pagina_completa_y_board_es_fragmento() -> None:
    client = _client()
    _login(client)

    completo = client.get("/leads").text
    assert "<!doctype html" in completo
    assert "topbar" in completo
    assert 'id="board-fragment"' in completo

    fragmento = client.get("/leads/board").text
    assert "<!doctype html" not in fragmento
    assert "topbar" not in fragmento


# --------------------------------------------------------------------------- #
# AC-8: auditoría sin valores sueltos y bitácora                                #
# --------------------------------------------------------------------------- #


def test_auditoria_no_suma_valores_sueltos() -> None:
    metricas = auditar(_css())
    # La línea base fijada por CRM-UI-6 no sube con esta tarea.
    assert metricas["colores_sueltos_distintos"] <= 64
    assert metricas["tamanos_de_letra_distintos"] <= 13
    assert metricas["radios_distintos"] <= 11
    assert metricas["sombras_distintas"] <= 6
    assert metricas["espaciados_distintos"] <= 65


def test_bitacora_registra_la_tarea() -> None:
    bitacora = (DOCS / "BITACORA.md").read_text(encoding="utf-8")
    assert "CRM-UI-7-ADJUNTOS-Y-FECHAS" in bitacora
