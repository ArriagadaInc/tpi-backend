"""FastAPI application for the CRM web UX."""

from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import Response
from starlette.templating import Jinja2Templates
from starlette.types import Scope

from app.api.abuse import InMemoryRateLimiter
from app.auth import build_auth_provider
from app.auth.models import profile_label
from app.components.formatting import format_currency_clp
from app.config import Settings, get_settings
from app.models.agenda import cita_estado_label
from app.models.crm_states import crm_state_label, normalize_crm_state_for_display
from app.security.login_guard import LoginAttemptGuard
from app.services.simulador_service import SimuladorService
from app.web.dashboard_presentation import format_dias, format_int, format_percentage
from app.web.dependencies import resolve_web_public_site_url, resolve_web_simulator_url
from app.web.routes.agenda import router as agenda_router
from app.web.routes.auth import router as auth_router
from app.web.routes.dashboard import router as dashboard_router
from app.web.routes.leads import router as leads_router
from app.web.routes.simulador import router as simulador_router
from app.web.static_assets import versioned_static_url

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

# CRM-SEGURIDAD-1 (AC-3/AC-4): la CSP no permite scripts en linea ni de otros sitios,
# pero si los atributos ``style`` de Agenda/Dashboard y el estilo que htmx inyecta
# (por eso ``style-src 'self' 'unsafe-inline'``). La CSP propia de los adjuntos se
# conserva porque el middleware no pisa una cabecera ya presente.
_WEB_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self'; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


def _apply_security_headers(response: Response, settings: Settings) -> None:
    """Aplica cabeceras de proteccion sin pisar las que ya fijo la ruta (adjuntos)."""
    if "content-security-policy" not in response.headers:
        response.headers["Content-Security-Policy"] = _WEB_CSP
    if "x-frame-options" not in response.headers:
        response.headers["X-Frame-Options"] = "DENY"
    if "x-content-type-options" not in response.headers:
        response.headers["X-Content-Type-Options"] = "nosniff"
    if "referrer-policy" not in response.headers:
        response.headers["Referrer-Policy"] = "same-origin"
    if settings.normalized_app_env in {"aws-dev", "production"} and (
        "strict-transport-security" not in response.headers
    ):
        response.headers["Strict-Transport-Security"] = "max-age=31536000"


class _NoCacheStaticFiles(StaticFiles):
    """Sirve ``/static`` forzando revalidación (CRM-UI-3 AC-4).

    ``Cache-Control: no-cache`` (no ``no-store``) deja que el navegador conserve el
    recurso pero lo revalide en cada carga con el ETag; junto con la versión en la
    URL de CSS/JS garantiza que un despliegue se vea en la primera carga.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


def create_web_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="TPI Backoffice Web", docs_url=None, redoc_url=None, openapi_url=None)
    session_secret = (
        settings.web_session_secret.get_secret_value()
        if settings.web_session_secret is not None
        else secrets.token_urlsafe(32)
    )
    app.add_middleware(
        SessionMiddleware,
        secret_key=session_secret,
        https_only=settings.normalized_app_env in {"aws-dev", "production"},
        same_site="lax",
        max_age=settings.web_session_max_age_seconds,
    )
    app.state.settings = settings
    app.state.web_service = None
    app.state.estudio_pension_service = None
    app.state.executive_dashboard_service = None
    app.state.attachment_rate_limiter = InMemoryRateLimiter(
        max_requests=settings.attachments_rate_limit_requests,
        window_seconds=settings.attachments_rate_limit_window_seconds,
    )
    app.state.login_attempt_guard = LoginAttemptGuard(
        max_user_ip_failures=settings.web_login_rate_limit_requests,
        max_ip_failures=settings.web_login_rate_limit_ip_requests,
        window_seconds=settings.web_login_rate_limit_window_seconds,
    )
    try:
        app.state.auth_provider = build_auth_provider(settings)
    except Exception:
        app.state.auth_provider = None
    app.state.templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    app.state.templates.env.filters["crm_state_label"] = crm_state_label
    app.state.templates.env.filters["crm_state_canonical"] = normalize_crm_state_for_display
    app.state.templates.env.filters["format_currency_clp"] = format_currency_clp
    app.state.templates.env.filters["profile_label"] = profile_label
    app.state.templates.env.filters["format_int"] = format_int
    app.state.templates.env.filters["format_percentage"] = format_percentage
    app.state.templates.env.filters["format_dias"] = format_dias
    app.state.templates.env.filters["cita_estado_label"] = cita_estado_label
    # Regla única (en SimuladorService) de quién puede abrir la calculadora sin lead: la usa la
    # barra superior para mostrar el enlace «Simulador». La autorización real sigue siendo la ruta.
    app.state.templates.env.globals["can_simulate_sin_lead"] = (
        SimuladorService.can_simulate_sin_lead
    )
    app.state.templates.env.globals["versioned_static"] = versioned_static_url
    app.state.web_env_label = "Ambiente DEV"
    app.state.web_cleanup_enabled = settings.is_test_lead_cleanup_enabled
    app.state.web_simulator_url = resolve_web_simulator_url()
    app.state.web_public_site_url = resolve_web_public_site_url()
    app.mount("/static", _NoCacheStaticFiles(directory=str(STATIC_DIR)), name="static")
    app.include_router(auth_router)
    app.include_router(leads_router)
    app.include_router(dashboard_router)
    app.include_router(simulador_router)
    app.include_router(agenda_router)

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        _apply_security_headers(response, request.app.state.settings)
        return response

    @app.get("/")
    def root() -> RedirectResponse:
        return RedirectResponse(url="/login", status_code=307)

    return app


app = create_web_app()
