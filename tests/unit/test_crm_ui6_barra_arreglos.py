"""CRM-UI-6-BARRA-Y-ARREGLOS — barra por perfil, menú plegable y arreglos de pantalla.

Cubre, sin render ni navegador:

- AC-1: los campos de fecha/hora dejan de desbordar su tarjeta en iPhone (reglas CSS).
- AC-2: Socio y Coordinador tienen barra en una línea con menú plegable que agrupa
  Cambiar clave y Cerrar sesión.
- AC-3: el Runner no tiene hamburguesa y su barra queda como antes; sin JavaScript la
  barra se comporta como hoy.
- AC-4: colores por perfil con contraste AA y perfil rotulado también en el celular.
- AC-6: la tabla de Usuarios pasa a tarjetas hasta 900 px (antes solo hasta 640).
- AC-7: «Cambiar clave» con los intentos bloqueados responde 429 y no evalúa la clave.
- AC-8: la auditoría no suma colores sueltos, tamaños, radios, sombras ni espaciados.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, cast

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.web.main import create_web_app
from scripts.ui_css_audit import auditar

REPO_ROOT = Path(__file__).resolve().parents[2]
CSS_PATH = REPO_ROOT / "app" / "web" / "static" / "css" / "app.css"
BASE_HTML = REPO_ROOT / "app" / "web" / "templates" / "base.html"
MENU_JS = REPO_ROOT / "app" / "web" / "static" / "js" / "menu.js"

_MENSAJE_BLOQUEO = "Demasiados intentos fallidos. Intenta nuevamente en unos minutos."


def _css() -> str:
    return CSS_PATH.read_text(encoding="utf-8")


def _base() -> str:
    return BASE_HTML.read_text(encoding="utf-8")


def _bloques(css: str, selector: str) -> list[str]:
    return re.findall(rf"{re.escape(selector)}\s*\{{([^}}]*)\}}", css, re.DOTALL)


def _media_bodies(css: str, width: int) -> list[str]:
    """Cuerpo completo (con llaves anidadas) de cada ``@media (max-width: {width}px)``."""
    marker = f"@media (max-width: {width}px)"
    bodies: list[str] = []
    idx = 0
    while True:
        start = css.find(marker, idx)
        if start == -1:
            break
        open_brace = css.index("{", start)
        depth = 0
        i = open_brace
        while i < len(css):
            if css[i] == "{":
                depth += 1
            elif css[i] == "}":
                depth -= 1
                if depth == 0:
                    bodies.append(css[open_brace + 1 : i])
                    break
            i += 1
        idx = i + 1
    return bodies


def _tokens_del_bloque(css: str, selector: str) -> dict[str, str]:
    cuerpos = _bloques(css, selector)
    assert cuerpos, f"no se encontro el bloque {selector}"
    tokens: dict[str, str] = {}
    for cuerpo in cuerpos:
        for nombre, valor in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", cuerpo):
            tokens[nombre.strip()] = valor.strip()
    return tokens


# --------------------------------------------------------------------------- #
# Helpers de TestClient (igual al patrón de test_usuarios_web)               #
# --------------------------------------------------------------------------- #


class _FakeAuthProvider:
    def __init__(self, role: str = "ceo") -> None:
        self.role = role

    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        if username == "ok" and password == "clave":  # pragma: allowlist secret
            return AuthenticationResult(
                status="authenticated",
                user=AuthenticatedUser(
                    subject="subject-ok",
                    username="ok",
                    display_name="Usuario OK",
                    role=cast(UserRole, self.role),
                ),
                session_version="v1",
            )
        return AuthenticationResult(status="invalid")


class _FakeUsuarioService:
    def __init__(self) -> None:
        self.session_rol: str | None = None
        self.calls: list[tuple[str, Any]] = []

    def session_state(self, username: str) -> dict[str, Any] | None:
        return {
            "activo": True,
            "rol": self.session_rol or "ceo",
            "debe_cambiar_clave": False,
            "nombre": "Usuario OK",
            "id_asesor": None,
            "updated_at": "v1",
        }

    def change_own_password(
        self,
        actor: AuthenticatedUser,
        *,
        clave_actual: str,
        clave: str,
        clave_repetida: str,
    ) -> dict[str, Any]:
        self.calls.append(("change_own_password", (actor.username, clave_actual)))
        return {"updated_at": "v2"}


def _client(role: str = "ceo") -> tuple[TestClient, _FakeUsuarioService]:
    app = create_web_app()
    fake_service = _FakeUsuarioService()
    fake_service.session_rol = role
    app.state.usuario_service = fake_service
    app.state.auth_provider = _FakeAuthProvider(role=role)
    return TestClient(app), fake_service


def _login(client: TestClient) -> None:
    resp = client.post(
        "/login",
        data={"username": "ok", "password": "clave"},  # pragma: allowlist secret
        follow_redirects=False,
    )
    assert resp.status_code == 303


def _csrf(html: str) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def _barra(role: str) -> str:
    client, _ = _client(role)
    _login(client)
    return client.get("/cambiar-clave").text


# --------------------------------------------------------------------------- #
# AC-1: campos de fecha/hora no desbordan en iPhone                           #
# --------------------------------------------------------------------------- #


def test_fecha_y_hora_normalizan_el_ancho_para_iphone() -> None:
    css = _css()
    # La regla conjunta ``input[type="date"], input[type="time"]`` fija el ancho.
    match = re.search(r'input\[type="date"\]\s*,[^{]*\{([^}]*)\}', css, re.DOTALL)
    assert match is not None
    cuerpo = match.group(1)
    assert "-webkit-appearance: none" in cuerpo
    assert "appearance: none" in cuerpo
    assert "width: 100%" in cuerpo
    assert "min-width: 0" in cuerpo
    assert "max-width: 100%" in cuerpo
    assert "min-height: var(--control-h)" in cuerpo


def test_fecha_y_hora_alinean_su_valor_a_la_izquierda() -> None:
    css = _css()
    assert 'input[type="date"]::-webkit-date-and-time-value' in css
    assert 'input[type="time"]::-webkit-date-and-time-value' in css
    match = re.search(r"::-webkit-date-and-time-value[^{]*\{([^}]*)\}", css, re.DOTALL)
    assert match is not None
    assert "text-align: left" in match.group(1)
    assert "min-height: 1.5em" in match.group(1)


def test_fecha_y_hora_quedan_a_la_misma_altura() -> None:
    css = _css()
    bloque = _bloques(css, ".form-grid > .field")
    assert any("align-content: start" in b for b in bloque)


# --------------------------------------------------------------------------- #
# AC-2: Socio y Coordinador agrupan opciones en una hamburguesa               #
# --------------------------------------------------------------------------- #


def test_socio_tiene_barra_plegable_con_cambiar_clave_y_cerrar_sesion() -> None:
    html = _barra("ceo")
    assert 'class="topbar topbar--socio" data-nav-collapsible' in html
    assert "data-nav-toggle" in html
    # El menú plegable incluye Cambiar clave y Cerrar sesión (nav-extra).
    assert 'href="/cambiar-clave"' in html
    assert 'href="/logout"' in html
    assert "nav-extra" in html


def test_coordinador_tiene_barra_plegable_en_verde_tpi() -> None:
    html = _barra("coordinator")
    assert 'class="topbar topbar--coordinador" data-nav-collapsible' in html
    assert "data-nav-toggle" in html


def test_el_menu_se_abre_y_cierra_con_escape_y_click_fuera() -> None:
    js = MENU_JS.read_text(encoding="utf-8")
    assert "data-nav-collapsible" in js
    assert "nav-toggle" in js
    assert "Escape" in js
    assert "is-open" in js
    # Cierra al pulsar fuera del menú y del botón.
    assert "document.addEventListener" in js
    assert "keydown" in js


# --------------------------------------------------------------------------- #
# AC-3: el Runner no tiene hamburguesa y su barra queda como hoy              #
# --------------------------------------------------------------------------- #


def test_runner_no_tiene_hamburguesa_ni_color_de_perfil() -> None:
    html = _barra("advisor")
    assert 'class="topbar"' in html
    assert "data-nav-collapsible" not in html
    assert "data-nav-toggle" not in html
    assert "topbar--socio" not in html
    assert "topbar--coordinador" not in html
    # El Runner sigue teniendo los accesos de siempre.
    assert 'href="/cambiar-clave"' in html
    assert 'href="/logout"' in html


def test_sin_javascript_la_barra_se_comporta_como_hoy() -> None:
    css = _css()
    # La hamburguesa y el menú extra están ocultos por defecto; solo se activan con
    # las clases que agrega menu.js (.is-ready / .is-compact).
    assert re.search(r"\.nav-toggle\s*,\s*\.nav-extra\s*\{[^}]*display:\s*none", css, re.DOTALL)
    # La navegación sigue envolviendo cuando no hay JavaScript.
    assert ".topbar-nav" in css


# --------------------------------------------------------------------------- #
# AC-4: colores por perfil con contraste AA y perfil rotulado en celular      #
# --------------------------------------------------------------------------- #


def _luminancia(hex_color: str) -> float:
    value = hex_color.lstrip("#")
    channels = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contraste(fg: str, bg: str) -> float:
    mas_claro, mas_oscuro = sorted((_luminancia(fg), _luminancia(bg)), reverse=True)
    return (mas_claro + 0.05) / (mas_oscuro + 0.05)


def test_colores_de_barra_por_perfil_alcanzan_contraste_aa() -> None:
    css = _css()
    claro = _tokens_del_bloque(css, ":root")
    oscuro = _tokens_del_bloque(css, '[data-theme="dark"]')

    # Socio: tono contrario al tema (oscuro en claro, claro en oscuro).
    assert _contraste(claro["--bar-text"], claro["--bar-bg"]) >= 4.5
    assert _contraste(claro["--bar-muted"], claro["--bar-bg"]) >= 4.5
    assert _contraste(oscuro["--bar-text"], oscuro["--bar-bg"]) >= 4.5
    assert _contraste(oscuro["--bar-muted"], oscuro["--bar-bg"]) >= 4.5

    # Coordinador: verde TPI en ambos temas, texto blanco.
    assert _contraste(claro["--coord-text"], claro["--coord-bg"]) >= 4.5
    assert _contraste(claro["--coord-muted"], claro["--coord-bg"]) >= 4.5
    assert _contraste(oscuro["--coord-text"], oscuro["--coord-bg"]) >= 4.5
    assert _contraste(oscuro["--coord-muted"], oscuro["--coord-bg"]) >= 4.5


def test_perfil_queda_rotulado_en_el_celular() -> None:
    html = _barra("ceo")
    # El menú plegable lleva el nombre y la píldora del perfil.
    assert "nav-extra-user" in html
    assert 'class="pill pill-muted">Socio</span>' in html

    css = _css()
    # En celular el perfil se muestra dentro del menú (no depende solo del color).
    bloque = _bloques(css, ".nav-extra-user")
    assert any("display: flex" in b for b in bloque)
    assert ".nav-extra-user .user-name" in css
    assert ".nav-extra-user .env-pill" in css


# --------------------------------------------------------------------------- #
# AC-6: la tabla de Usuarios pasa a tarjetas hasta 900 px                      #
# --------------------------------------------------------------------------- #


def test_tabla_de_usuarios_es_tarjetas_hasta_900px() -> None:
    css = _css()
    # Las reglas de tarjeta viven ahora en el corte de 900 px...
    bloque_900 = "\n".join(_media_bodies(css, 900))
    assert ".users-table thead" in bloque_900
    assert ".users-table," in bloque_900
    assert ".board-table.users-table td:nth-child(4)" in bloque_900

    # ...y ya no están en el corte de 640 px.
    bloque_640 = "\n".join(_media_bodies(css, 640))
    assert ".users-table" not in bloque_640


def test_tabla_de_usuarios_oculta_el_encabezado_en_tarjeta() -> None:
    css = _css()
    assert re.search(r"\.users-table thead\s*\{[^}]*display: none", css, re.DOTALL)


# --------------------------------------------------------------------------- #
# AC-7: «Cambiar clave» con intentos bloqueados responde 429                   #
# --------------------------------------------------------------------------- #


def test_cambiar_clave_bloqueado_responde_429_sin_evaluar_clave() -> None:
    client, fake = _client("ceo")
    _login(client)

    guard = client.app.state.login_attempt_guard
    # La ruta resuelve la IP del TestClient ("testclient"): se bloquea esa misma cuenta.
    for _ in range(guard.max_user_ip_failures):
        guard.record_failure("ok", "testclient")

    form = client.get("/cambiar-clave")
    token = _csrf(form.text)

    resp = client.post(
        "/cambiar-clave",
        data={
            "csrf_token": token,
            "clave_actual": "clave",
            "clave": "nueva-clave-123",
            "clave_repetida": "nueva-clave-123",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 429
    assert _MENSAJE_BLOQUEO in resp.text
    # No evaluó la clave actual ni cambió nada.
    assert fake.calls == []


def test_cambiar_clave_sin_bloqueo_sigue_funcionando() -> None:
    client, fake = _client("ceo")
    _login(client)

    form = client.get("/cambiar-clave")
    token = _csrf(form.text)

    resp = client.post(
        "/cambiar-clave",
        data={
            "csrf_token": token,
            "clave_actual": "clave",
            "clave": "nueva-clave-123",
            "clave_repetida": "nueva-clave-123",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert fake.calls == [("change_own_password", ("ok", "clave"))]


# --------------------------------------------------------------------------- #
# AC-8: la auditoría no suma valores sueltos                                   #
# --------------------------------------------------------------------------- #


def test_auditoria_no_suma_valores_sueltos() -> None:
    metricas = auditar(_css())
    assert metricas["colores_sueltos_distintos"] <= 64
    assert metricas["tamanos_de_letra_distintos"] <= 13
    assert metricas["radios_distintos"] <= 11
    assert metricas["sombras_distintas"] <= 6
    assert metricas["espaciados_distintos"] <= 65
