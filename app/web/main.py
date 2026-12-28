"""FastAPI application for the CRM web UX."""

from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import Response
from starlette.templating import Jinja2Templates
from starlette.types import Scope

from app.api.abuse import InMemoryRateLimiter
from app.auth import build_auth_provider
from app.auth.models import is_superuser, profile_label
from app.components.formatting import format_currency_clp
from app.config import Settings, get_settings
from app.database.errors import DatabaseConfigurationError
from app.models.agenda import cita_estado_label
from app.models.crm_states import crm_state_label, normalize_crm_state_for_display
from app.security.login_guard import LoginAttemptGuard
from app.services.simulador_service import SimuladorService
from app.services.usuario_service import UsuarioService
from app.web.dashboard_presentation import format_dias, format_int, format_percentage
from app.web.dependencies import resolve_web_public_site_url, resolve_web_simulator_url
from app.web.routes.agenda import router as agenda_router
from app.web.routes.asistente import router as asistente_router
from app.web.routes.auth import WEB_MUST_CHANGE_PASSWORD_KEY
from app.web.routes.auth import router as auth_router
from app.web.routes.dashboard import router as dashboard_router
from app.web.routes.internal_mcp import router as internal_mcp_router
from app.web.routes.leads import _get_csrf_token
from app.web.routes.leads import router as leads_router
from app.web.routes.simulador import router as simulador_router
from app.web.routes.usuarios import router as usuarios_router
from app.web.static_assets import versioned_static_url
from app.web.submission_idempotency import SubmissionDeduplicator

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


def _web_env_label(environment: str) -> str:
    """Etiqueta de ambiente visible en la barra (sin hardcodear DEV en produccion)."""
    if environment == "aws-dev":
        return "Ambiente DEV"
    if environment == "local":
        return "Ambiente Local"
    if environment == "testing":
        return "Ambiente Pruebas"
    return ""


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


class _SessionGuardMiddleware(BaseHTTPMiddleware):
    """Guarda de sesion del backoffice (AC-3 y AC-5).

    Se registra ANTES del ``SessionMiddleware`` para poder leer ``request.session``
    (a diferencia de los ``@app.middleware`` declarados despues, que quedan fuera).
    Por cada peticion autenticada, lee el estado vigente del usuario en la base:

    - Si el usuario fue dado de baja (o ya no existe), su sesion deja de servir y se
      redirige a ``/login`` (la baja no borra, pero invalida la sesion abierta).
    - Si el rol cambio desde el login (p. ej. un Socio degradado a Runner), la sesion
      se invalida para reautenticar con el rol vigente y no conservar permisos viejos.
    - Si la base marca que debe cambiar la clave (inicial o restablecida), solo puede
      ir a ``/cambiar-clave`` (o ``/logout``); cualquier otra ruta redirige alli.

    La consulta a la base es sincrona (psycopg) y se ejecuta en un ``run_in_threadpool``
    para no bloquear el bucle de eventos del middleware async.

    Los recursos estaticos y las rutas de acceso quedan exentos.
    """

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path.startswith("/static/"):
            return await call_next(request)

        session_user = request.session.get("web_user")
        if not isinstance(session_user, dict):
            return await call_next(request)

        username = session_user.get("username")
        if isinstance(username, str) and username:
            service = getattr(request.app.state, "usuario_service", None) or UsuarioService()
            try:
                state = await run_in_threadpool(service.session_state, username)
            except DatabaseConfigurationError:
                # Sin base de datos configurada (tests/local sin DB): no hay sesion
                # que invalidar y el login tampoco habria podido ocurrir contra la DB.
                state = None
            except Exception:
                # Sin base de datos, nadie entra (fail closed).
                request.session.clear()
                return RedirectResponse(url="/login", status_code=307)

            if state is not None:
                if not state.get("activo"):
                    # Baja confirmada (la fila existe e inactiva): invalida la sesion.
                    request.session.clear()
                    return RedirectResponse(url="/login", status_code=307)

                if state.get("rol") != session_user.get("role"):
                    # El rol cambio en la base (p. ej. un Socio degradado): la sesion
                    # no debe conservar permisos del login; se invalida para reautenticar.
                    request.session.clear()
                    return RedirectResponse(url="/login", status_code=307)

                if state.get("updated_at") != session_user.get("session_version"):
                    # La clave o el perfil cambiaron despues del login (CRM-USUARIOS-3,
                    # AC-1): toda sesion abierta de ese usuario, salvo la que hizo el
                    # cambio, deja de servir. Tambien cubre las sesiones abiertas antes
                    # de este despliegue (sin version guardada).
                    request.session.clear()
                    return RedirectResponse(url="/login", status_code=307)

                if state.get("debe_cambiar_clave"):
                    request.session[WEB_MUST_CHANGE_PASSWORD_KEY] = True

            # Un usuario ausente en tpi.usuarios no es una baja (la baja no borra):
            # la sesion sigue sirviendo, igual que con is_deactivated.

        if request.session.get(WEB_MUST_CHANGE_PASSWORD_KEY) and path not in (
            "/cambiar-clave",
            "/logout",
            "/login",
        ):
            return RedirectResponse(url="/cambiar-clave", status_code=307)

        return await call_next(request)


def _register_assistant(app: FastAPI, settings: Settings) -> None:
    """Configura rate limiter, globals de plantilla y rutas del asistente.

    El widget solo se renderiza para usuarios autenticados con rol autorizado y con
    el flag encendido; la ruta refuerza la misma regla (fail-closed) server-side.
    """
    app.state.assistant_rate_limiter = InMemoryRateLimiter(
        max_requests=settings.assistant_rate_limit_requests,
        window_seconds=settings.assistant_rate_limit_window_seconds,
    )

    def assistant_available(user: object | None) -> bool:
        if user is None:
            return False
        role = getattr(user, "role", None)
        return bool(settings.assistant_enabled and role in settings.assistant_allowed_roles_set)

    app.state.templates.env.globals["assistant_available"] = assistant_available
    app.state.templates.env.globals["assistant_csrf_token"] = _get_csrf_token
    app.state.templates.env.globals["assistant_max_message_chars"] = (
        settings.assistant_max_message_chars
    )
    app.include_router(asistente_router)
    # Mini MCP Server de prueba: solo en DEV cuando el demo esta habilitado (nunca en
    # production; la ruta ademas rechaza con 404 si el flag se apaga en caliente).
    if settings.assistant_demo_mcp_enabled:
        app.include_router(internal_mcp_router)


def _resolve_session_secret(settings: Settings) -> str:
    """Resuelve el secreto de sesion; en produccion falla cerrado sin uno efimero."""
    if settings.is_production:
        # Falla rapido si la autenticacion o el secreto de sesion no son validos;
        # nunca se genera un secreto efimero en produccion (AC-1).
        settings.validate_auth_configuration()
        secret = settings.web_session_secret
        if secret is None:
            raise ValueError(
                "Production requires WEB_SESSION_SECRET with at least 32 non-empty characters"
            )
        return secret.get_secret_value()

    if settings.web_session_secret is not None:
        return settings.web_session_secret.get_secret_value()

    return secrets.token_urlsafe(32)


def create_web_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="TPI Backoffice Web", docs_url=None, redoc_url=None, openapi_url=None)
    session_secret = _resolve_session_secret(settings)
    app.add_middleware(_SessionGuardMiddleware)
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
    app.state.usuario_service = UsuarioService()
    app.state.attachment_rate_limiter = InMemoryRateLimiter(
        max_requests=settings.attachments_rate_limit_requests,
        window_seconds=settings.attachments_rate_limit_window_seconds,
    )
    app.state.login_attempt_guard = LoginAttemptGuard(
        max_user_ip_failures=settings.web_login_rate_limit_requests,
        max_ip_failures=settings.web_login_rate_limit_ip_requests,
        window_seconds=settings.web_login_rate_limit_window_seconds,
    )
    app.state.submission_deduplicator = SubmissionDeduplicator()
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
    # Ocultar el enlace «Usuarios» a los no Socios es solo conveniencia: la ruta
    # devuelve un 403 real del lado del servidor (CRM-USUARIOS-2-MODULO, AC-1).
    app.state.templates.env.globals["is_superuser"] = is_superuser

    app.state.web_env_label = _web_env_label(settings.normalized_app_env)
    app.state.web_cleanup_enabled = settings.is_test_lead_cleanup_enabled
    app.state.web_simulator_url = resolve_web_simulator_url()
    app.state.web_public_site_url = resolve_web_public_site_url()
    app.mount("/static", _NoCacheStaticFiles(directory=str(STATIC_DIR)), name="static")
    app.include_router(auth_router)
    app.include_router(leads_router)
    app.include_router(dashboard_router)
    app.include_router(simulador_router)
    app.include_router(agenda_router)
    app.include_router(usuarios_router)
    _register_assistant(app, settings)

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
