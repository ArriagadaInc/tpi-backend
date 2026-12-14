"""Pruebas de CRM-SEGURIDAD-1: limite de intentos, cabeceras y htmx propio.

AC-1: el login frena intentos repetidos sin evaluar la clave ni revelar si el
usuario existe. AC-2: /openapi.json, /docs y /redoc responden 404. AC-3/AC-4:
cabeceras de proteccion del backoffice y CSP que no rompe Agenda/Dashboard.
AC-5: htmx 1.9.12 servido desde /static y ninguna plantilla carga scripts de
otro sitio.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.responses import Response

from app.api import create_api_app
from app.auth.models import AuthenticatedUser, AuthenticationResult
from app.config import Settings
from app.security.login_guard import LoginAttemptGuard
from app.web.main import _WEB_CSP, _apply_security_headers
from tests.unit.test_web_app import _build_client

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = REPO_ROOT / "app" / "web" / "templates"
HTMX_PATH = REPO_ROOT / "app" / "web" / "static" / "js" / "htmx.min.js"
APP_JS_PATH = REPO_ROOT / "app" / "web" / "static" / "js" / "app.js"
BITACORA_PATH = REPO_ROOT / "docs" / "BITACORA.md"


class _CountingAuthProvider:
    def __init__(self) -> None:
        self.authenticate_calls = 0

    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        self.authenticate_calls += 1
        if username == "alvaro.local" and password == "AlvaroLocal!2026":
            return AuthenticationResult(
                status="authenticated",
                user=AuthenticatedUser(
                    subject="local-demo-alvaro",
                    username=username,
                    display_name="Alvaro Local",
                    role="tester",
                ),
            )
        return AuthenticationResult(status="invalid")


class _FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# --- AC-1: guardia de intentos (unidad) -----------------------------------------------


def _guard(*, max_user_ip: int = 5, max_ip: int = 20, window: int = 600) -> LoginAttemptGuard:
    return LoginAttemptGuard(
        max_user_ip_failures=max_user_ip, max_ip_failures=max_ip, window_seconds=window
    )


def test_guard_blocks_after_max_user_ip_failures() -> None:
    guard = _guard(max_user_ip=3)
    for _ in range(3):
        assert not guard.is_blocked("usuario", "198.51.100.1")
        guard.record_failure("usuario", "198.51.100.1")

    assert guard.is_blocked("usuario", "198.51.100.1")


def test_guard_blocks_after_max_ip_failures_across_users() -> None:
    guard = _guard(max_ip=2, max_user_ip=10)
    guard.record_failure("usuario-a", "198.51.100.1")
    guard.record_failure("usuario-b", "198.51.100.1")

    assert guard.is_blocked("usuario-c", "198.51.100.1")


def test_guard_reset_user_clears_its_counter() -> None:
    guard = _guard(max_user_ip=2)
    guard.record_failure("usuario", "198.51.100.1")
    guard.reset_user("usuario", "198.51.100.1")

    assert not guard.is_blocked("usuario", "198.51.100.1")


def test_guard_releases_after_window(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = _FakeClock()
    monkeypatch.setattr("app.security.login_guard.time.monotonic", clock)
    guard = _guard(max_user_ip=1, window=600)

    guard.record_failure("usuario", "198.51.100.1")
    assert guard.is_blocked("usuario", "198.51.100.1")

    clock.advance(601)
    assert not guard.is_blocked("usuario", "198.51.100.1")


def test_guard_unknown_ip_skips_global_ip_limit() -> None:
    guard = _guard(max_ip=1, max_user_ip=10)
    guard.record_failure("usuario-a", None)

    # Sin IP real no se aplica el limite global por IP, pero si el del usuario.
    assert not guard.is_blocked("usuario-b", None)
    assert not guard.is_blocked("usuario-a", None)


def test_guard_user_key_is_case_insensitive() -> None:
    guard = _guard(max_user_ip=2)
    guard.record_failure("Usuario", "198.51.100.1")
    guard.record_failure("usuario", "198.51.100.1")

    assert guard.is_blocked("USUARIO", "198.51.100.1")


def test_guard_discards_expired_keys_after_window(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = _FakeClock()
    monkeypatch.setattr("app.security.login_guard.time.monotonic", clock)
    guard = _guard(max_user_ip=1, max_ip=10, window=600)

    guard.record_failure("usuario", "198.51.100.1")
    assert guard.is_blocked("usuario", "198.51.100.1")

    clock.advance(601)
    assert not guard.is_blocked("usuario", "198.51.100.1")

    # Las claves vencidas se descartan en vez de quedar retenidas para siempre.
    assert guard._user_failures == {}
    assert guard._ip_failures == {}


def test_guard_is_blocked_does_not_create_entries() -> None:
    guard = _guard(max_user_ip=5, max_ip=20)

    assert not guard.is_blocked("usuario-inexistente", "198.51.100.9")

    assert guard._user_failures == {}
    assert guard._ip_failures == {}


def test_guard_user_key_hashes_long_username_without_retaining_it() -> None:
    guard = _guard()
    long_username = "a" * 1_000_000

    guard.record_failure(long_username, "198.51.100.1")

    key, _queue = next(iter(guard._user_failures.items()))
    assert len(key) < 200
    assert long_username not in key


# --- AC-1: login HTTP ------------------------------------------------------------------


def test_login_returns_429_after_failures_without_revealing_user() -> None:
    client = _build_client()
    client.app.state.login_attempt_guard = _guard(max_user_ip=2, max_ip=100)

    first = client.post("/login", data={"username": "alvaro.local", "password": "x"})
    second = client.post("/login", data={"username": "alvaro.local", "password": "x"})
    blocked = client.post("/login", data={"username": "alvaro.local", "password": "x"})

    assert first.status_code == 401
    assert second.status_code == 401
    assert blocked.status_code == 429
    assert "alvaro.local" not in blocked.text
    assert "Credenciales invalidas" not in blocked.text
    assert "Demasiados intentos" in blocked.text


def test_login_blocked_attempt_does_not_evaluate_password() -> None:
    client = _build_client(auth_provider=_CountingAuthProvider())
    client.app.state.login_attempt_guard = _guard(max_user_ip=1, max_ip=100)

    client.post("/login", data={"username": "alvaro.local", "password": "x"})
    calls_after_failure = client.app.state.auth_provider.authenticate_calls

    blocked = client.post("/login", data={"username": "alvaro.local", "password": "x"})

    assert blocked.status_code == 429
    assert client.app.state.auth_provider.authenticate_calls == calls_after_failure


def test_login_correct_attempt_resets_the_counter() -> None:
    client = _build_client(auth_provider=_CountingAuthProvider())
    client.app.state.login_attempt_guard = _guard(max_user_ip=2, max_ip=100)

    client.post("/login", data={"username": "alvaro.local", "password": "x"})
    ok = client.post(
        "/login",
        data={"username": "alvaro.local", "password": "AlvaroLocal!2026"},
        follow_redirects=False,
    )
    after_reset = client.post("/login", data={"username": "alvaro.local", "password": "x"})

    assert ok.status_code == 303
    assert after_reset.status_code == 401


def test_login_rate_limit_ignores_forwarded_for_from_untrusted_peer() -> None:
    client = _build_client()
    client.app.state.settings = Settings(APP_ENV="local", WEB_TRUSTED_PROXY_CIDRS="10.0.0.0/8")
    client.app.state.login_attempt_guard = _guard(max_user_ip=1, max_ip=100)

    # El par directo de TestClient no esta en la red de confianza, asi que el
    # X-Forwarded-For se ignora y el limite se aplica a la IP del par directo.
    response = client.post(
        "/login",
        data={"username": "alvaro.local", "password": "x"},
        headers={"X-Forwarded-For": "203.0.113.9"},
    )

    assert response.status_code == 401


# --- AC-2: esquema de rutas deshabilitado ----------------------------------------------


def test_backoffice_openapi_docs_and_redoc_return_404() -> None:
    client = _build_client()

    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404


def test_public_api_openapi_docs_and_redoc_return_404() -> None:
    settings = Settings(
        _env_file=None, APP_ENV="testing", API_IDEMPOTENCY_HMAC_SECRET="unit-test-hmac-secret"
    )
    app = create_api_app(settings=settings, service_factory=lambda: None)  # type: ignore[arg-type]
    client = TestClient(app)

    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404


# --- AC-3/AC-4: cabeceras de proteccion -------------------------------------------------


def test_backoffice_responses_carry_security_headers() -> None:
    client = _build_client()

    response = client.get("/login")

    assert response.headers["content-security-policy"] == _WEB_CSP
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "same-origin"
    assert "strict-transport-security" not in response.headers


def test_backoffice_hsts_only_in_deployed_environment() -> None:
    aws = _build_client(settings=Settings(APP_ENV="aws-dev"))
    local = _build_client(settings=Settings(APP_ENV="local"))

    assert aws.get("/login").headers["strict-transport-security"] == "max-age=31536000"
    assert "strict-transport-security" not in local.get("/login").headers


def test_apply_security_headers_preserves_existing_csp() -> None:
    settings = Settings(APP_ENV="local")
    response = Response(headers={"Content-Security-Policy": "default-src 'none'; sandbox"})

    _apply_security_headers(response, settings)

    assert response.headers["content-security-policy"] == "default-src 'none'; sandbox"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_web_csp_allows_inline_style_but_not_inline_or_external_scripts() -> None:
    assert "script-src 'self'" in _WEB_CSP
    assert "style-src 'self' 'unsafe-inline'" in _WEB_CSP


# --- AC-5: htmx propio ------------------------------------------------------------------


def test_htmx_is_served_from_static() -> None:
    client = _build_client()

    response = client.get("/static/js/htmx.min.js")

    assert response.status_code == 200
    assert b"htmx" in response.content


def test_htmx_file_matches_the_documented_sha384() -> None:
    digest = hashlib.sha384(HTMX_PATH.read_bytes()).hexdigest()
    bitacora = BITACORA_PATH.read_text(encoding="utf-8")

    match = re.search(r"sha384-([0-9a-f]{96})", bitacora)

    assert match is not None, "falta la huella sha384 documentada en docs/BITACORA.md"
    assert digest == match.group(1)


def test_no_template_loads_scripts_from_another_site() -> None:
    for template in TEMPLATES_DIR.glob("*.html"):
        content = template.read_text(encoding="utf-8")
        assert "unpkg.com" not in content, template.name
        assert 'src="https://' not in content, template.name
        assert "src='https://" not in content, template.name

    base = (TEMPLATES_DIR / "base.html").read_text(encoding="utf-8")
    assert "versioned_static('js/htmx.min.js')" in base


def test_htmx_asset_has_a_content_version() -> None:
    from app.web.static_assets import versioned_static_url

    url = versioned_static_url("js/htmx.min.js")
    assert url.startswith("/static/js/htmx.min.js?v=")
    assert not url.endswith("?v=dev")


def test_templates_have_no_inline_event_handlers() -> None:
    inline_handler = re.compile(r"\son[a-z]+\s*=")
    for template in TEMPLATES_DIR.glob("*.html"):
        content = template.read_text(encoding="utf-8")
        assert not inline_handler.search(content), template.name


def test_attachment_image_error_fallback_moved_to_app_js() -> None:
    template = (TEMPLATES_DIR / "lead_detail_panel.html").read_text(encoding="utf-8")
    app_js = APP_JS_PATH.read_text(encoding="utf-8")

    assert "onerror=" not in template
    assert "timeline-attachment-img" in app_js
    assert "Fallback del adjunto en imagen" in app_js
