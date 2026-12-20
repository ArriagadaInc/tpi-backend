"""Tests for the FastAPI web CRM UX layer."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult
from app.components.urls import get_public_simulator_url, get_public_site_url
from app.config import Settings
from app.validators import mask_email, mask_phone, mask_rut
from app.web.main import create_web_app
from app.web.presentation import parse_lead_comments


class _FakeAuthProvider:
    def __init__(self, *, authenticated_role: str = "readonly") -> None:
        self.authenticated_role = authenticated_role

    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        valid_users = {
            "alvaro.local": ("Alvaro Local", "tester"),
            "ceo.local": ("CEO Demo", "ceo"),
            "cto.local": ("CTO Demo", "cto"),
            "exec.local": ("Ejecutivo Demo", "executive"),
        }
        if username in valid_users and password == "AlvaroLocal!2026":
            display_name, role = valid_users[username]
            return AuthenticationResult(
                status="authenticated",
                user=AuthenticatedUser(
                    subject="local-demo-alvaro",
                    username=username,
                    display_name=display_name,
                    role=self.authenticated_role if self.authenticated_role else role,
                ),
            )
        if username == "unavailable":
            return AuthenticationResult(status="unavailable")
        return AuthenticationResult(status="invalid")


class _FakeWebService:
    def __init__(
        self,
        rows: list[dict[str, object]] | None = None,
        *,
        cleanup_enabled: bool = True,
        events: list[dict[str, object]] | None = None,
        state_changes: list[dict[str, object]] | None = None,
        simulations: list[dict[str, object]] | None = None,
    ) -> None:
        self.events = events or []
        self.state_changes = state_changes or []
        self.simulations = simulations or []
        self._full_detail = {
            "id_lead": "11111111-1111-1111-1111-111111111111",
            "nombre_completo": "Juan Perez",
            "rut": "12.345.678-5",
            "telefono": "+56 9 1234 5678",
            "afp": "Habitat",
            "saldo_afp": 1234567,
            "estado_lead": "nuevo",
            "comentarios": "Lead de prueba",
            "email": "juan@example.com",
            "fecha_nacimiento": date(1990, 1, 1),
            "genero": "Masculino",
            "estado_civil": "Soltero",
            "created_at": datetime(2026, 8, 21, 9, 45, tzinfo=UTC),
        }
        self.rows = (
            rows
            if rows is not None
            else [
                {
                    "id_lead": self._full_detail["id_lead"],
                    "nombre_completo": self._full_detail["nombre_completo"],
                    "rut": self._full_detail["rut"],
                    "telefono": self._full_detail["telefono"],
                    "afp": self._full_detail["afp"],
                    "saldo_afp": self._full_detail["saldo_afp"],
                    "estado_lead": self._full_detail["estado_lead"],
                    "comentarios": self._full_detail["comentarios"],
                    "created_at": self._full_detail["created_at"],
                    "email": self._full_detail["email"],
                    "fecha_nacimiento": self._full_detail["fecha_nacimiento"],
                    "genero": self._full_detail["genero"],
                    "estado_civil": self._full_detail["estado_civil"],
                }
            ]
        )
        self.last_board_kwargs: dict[str, object] = {}
        self.status_updates: list[tuple[str, str]] = []
        self.comment_appends: list[tuple[str, str, str]] = []
        self.cleanup_calls: list[str] = []
        self._cleanup_enabled = cleanup_enabled

    def can_view_full_pii(self, user) -> bool:
        return user.role in ("ceo", "cto")

    def get_crm_bandeja(self, *args, **kwargs):
        self.last_board_kwargs = dict(kwargs)
        page = int(kwargs.get("page", 1))
        page_size = int(kwargs.get("page_size", 10))
        masked = bool(kwargs.get("masked", True))
        rows = [self._masked_row(row) if masked else dict(row) for row in self.rows]
        return {
            "solicitudes": rows,
            "total": len(rows),
            "page": page,
            "page_size": page_size,
            "total_pages": 1 if rows else 0,
        }

    def get_crm_estado_lead_options(self):
        return [
            "nuevo",
            "asignado",
            "en_seguimiento",
            "reunion_agendada",
            "reunion_realizada",
            "en_tramite",
            "cerrado",
            "perdido",
        ]

    def get_crm_estado_lead_options_for_update(self, actor=None):
        return [
            "nuevo",
            "en_seguimiento",
            "reunion_agendada",
            "reunion_realizada",
            "en_tramite",
            "cerrado",
            "perdido",
        ]

    def get_catalogo_afp(self):
        return [{"id": "afp-1", "nombre": "Habitat"}]

    def get_asesores_disponibles_para_asignacion(self):
        return [
            {
                "id_asesor": "22222222-2222-2222-2222-222222222222",
                "nombre": "Ejecutivo Demo",
                "rol": "asesor",
                "estado_disponibilidad": "activo",
                "especialidad": "General",
                "carga_activa": 3,
            }
        ]

    @staticmethod
    def can_assign_lead(user: AuthenticatedUser) -> bool:
        return user.role in {"ceo", "cto"}

    def get_solicitud_detalle_masked(self, id_lead, *, user=None):
        if str(id_lead) != str(self._full_detail["id_lead"]):
            return None
        if user and getattr(user, "role", None) in {"ceo", "cto"}:
            return dict(self._full_detail)
        return self._masked_row(self._full_detail)

    def get_solicitud_detalle(self, id_lead):
        if str(id_lead) != str(self._full_detail["id_lead"]):
            return None
        return dict(self._full_detail)

    def get_lead_assignment_events(self, id_lead):
        return list(self.events)

    def get_lead_state_change_events(self, id_lead):
        return list(self.state_changes)

    def get_lead_simulation_events(self, id_lead):
        return list(self.simulations)

    def get_lead_agenda_events(self, id_lead):
        return []

    def update_lead_status(
        self,
        id_lead,
        estado_lead,
        *,
        actor=None,
        motivo_perdida=None,
        detalle_perdida=None,
        expected_state=None,
    ):
        if str(id_lead) != str(self._full_detail["id_lead"]):
            return False
        if estado_lead == "asignado":
            raise ValueError(
                "El estado asignado solo puede establecerse mediante una asignacion valida"
            )
        allowed = {
            "nuevo",
            "en_seguimiento",
            "reunion_agendada",
            "reunion_realizada",
            "en_tramite",
            "cerrado",
            "perdido",
        }
        if estado_lead not in allowed:
            raise ValueError("Estado de lead invalido")
        self._full_detail["estado_lead"] = estado_lead
        for row in self.rows:
            if str(row["id_lead"]) == str(id_lead):
                row["estado_lead"] = estado_lead
        self.status_updates.append((str(id_lead), estado_lead))
        return True

    def append_lead_comment(self, id_lead, comment_text, *, actor=None):
        if str(id_lead) != str(self._full_detail["id_lead"]):
            return False
        author = getattr(actor, "display_name", "Usuario") if actor else "Usuario"
        fragment = f"[23/08/2026 10:15] {author}\n{comment_text}"
        previous = str(self._full_detail.get("comentarios") or "")
        self._full_detail["comentarios"] = f"{previous}\n\n{fragment}" if previous else fragment
        for row in self.rows:
            if str(row["id_lead"]) == str(id_lead):
                row["comentarios"] = self._full_detail["comentarios"]
        self.comment_appends.append((str(id_lead), comment_text, author))
        return True

    def assign_lead(self, id_lead, id_asesor, *, actor):
        if str(id_lead) != str(self._full_detail["id_lead"]):
            return False
        self._full_detail["estado_lead"] = "asignado"
        self._full_detail["id_asesor"] = str(id_asesor)
        self._full_detail["asesor_nombre"] = "Ejecutivo Demo"
        self._full_detail["asignado_por"] = actor.subject
        for row in self.rows:
            if str(row["id_lead"]) == str(id_lead):
                row["estado_lead"] = "asignado"
                row["id_asesor"] = str(id_asesor)
        return True

    def delete_test_lead(self, id_lead):
        self.cleanup_calls.append(str(id_lead))
        return type("Cleanup", (), {"status": "deleted", "message": "OK"})()

    def is_test_lead_cleanup_enabled(self):
        return self._cleanup_enabled

    def get_solicitudes_por_rut(self, rut, masked=True):
        return []

    @staticmethod
    def _masked_row(row: dict[str, object]) -> dict[str, object]:
        masked = dict(row)
        masked["rut"] = mask_rut(str(masked["rut"]))
        masked["email"] = mask_email(str(masked["email"]))
        masked["telefono"] = mask_phone(str(masked["telefono"]))
        return masked


def _build_app(
    service: object | None = None,
    *,
    auth_provider: object | None = None,
    settings: Settings | None = None,
) -> Any:
    app = create_web_app()
    app.state.web_service = service or _FakeWebService()
    app.state.auth_provider = auth_provider or _FakeAuthProvider()
    app.state.settings = settings or Settings(
        APP_ENV="local",
        AUTH_ENABLED=True,
        AUTH_MODE="simple-dev",
        AUTH_USERS_JSON='{"users":[{"subject":"local-demo-alvaro","username":"alvaro.local","display_name":"Alvaro Local","role":"tester","password_hash":"$argon2id$v=19$m=65536,t=3,p=4$6NT/a6vLo9fBUi0s9oMZaQ$IyXdFj9Z2fhWtB49KKo4yeO/YhNaanInI55f9TjlF0o"},{"subject":"ceo-demo","username":"ceo.local","display_name":"CEO Demo","role":"ceo","password_hash":"$argon2id$v=19$m=65536,t=3,p=4$6NT/a6vLo9fBUi0s9oMZaQ$IyXdFj9Z2fhWtB49KKo4yeO/YhNaanInI55f9TjlF0o"},{"subject":"cto-demo","username":"cto.local","display_name":"CTO Demo","role":"cto","password_hash":"$argon2id$v=19$m=65536,t=3,p=4$6NT/a6vLo9fBUi0s9oMZaQ$IyXdFj9Z2fhWtB49KKo4yeO/YhNaanInI55f9TjlF0o"},{"subject":"executive-demo","username":"exec.local","display_name":"Ejecutivo Demo","role":"executive","password_hash":"$argon2id$v=19$m=65536,t=3,p=4$6NT/a6vLo9fBUi0s9oMZaQ$IyXdFj9Z2fhWtB49KKo4yeO/YhNaanInI55f9TjlF0o"}]}',
        WEB_MASK_PII=False,
    )
    app.state.web_cleanup_enabled = app.state.settings.is_test_lead_cleanup_enabled
    app.state.web_simulator_url = get_public_simulator_url(app.state.settings)
    app.state.web_public_site_url = get_public_site_url(app.state.settings)
    return app


def _build_client(
    service: object | None = None,
    *,
    auth_provider: object | None = None,
    settings: Settings | None = None,
) -> TestClient:
    return TestClient(_build_app(service=service, auth_provider=auth_provider, settings=settings))


def _login(
    client: TestClient, username: str = "alvaro.local", password: str = "AlvaroLocal!2026"
) -> None:
    response = client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )
    assert response.status_code == 303


def _extract_csrf(html: str) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def test_web_app_initializes() -> None:
    app = create_web_app()
    assert app.title == "TPI Backoffice Web"


def test_login_and_leads_routes_render() -> None:
    client = _build_client()
    login = client.get("/login")
    assert login.status_code == 200
    assert "CRM" in login.text

    invalid = client.post("/login", data={"username": "bad", "password": "bad"})
    assert invalid.status_code == 401
    assert "Credenciales invalidas" in invalid.text

    valid = client.post(
        "/login",
        data={"username": "alvaro.local", "password": "AlvaroLocal!2026"},
        follow_redirects=False,
    )
    assert valid.status_code == 303
    assert valid.headers["location"] == "/leads"

    leads = client.get("/leads")
    assert leads.status_code == 200
    assert "Leads" in leads.text
    assert "Buscar por nombre o RUT" in leads.text
    assert "Detalle del lead" not in leads.text
    assert "Contacto" not in leads.text

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert "Juan Perez" in detail.text
    assert "Buscar por nombre o RUT" not in detail.text
    assert "Mostrando" not in detail.text
    assert "Abrir simulador" not in detail.text
    assert "Juan Perez" in detail.text
    assert "12.***.***-5" in detail.text
    assert "ju***@example.com" in detail.text
    assert "+56 9 **** 5678" in detail.text

    missing = client.get("/leads/00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404
    assert "No encontramos el lead solicitado" in missing.text


def test_login_redirects_authenticated_users_to_board() -> None:
    client = _build_client()
    _login(client)

    response = client.get("/login", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/leads"


def test_login_returns_service_unavailable_when_auth_provider_is_missing() -> None:
    client = _build_client()
    client.app.state.auth_provider = None

    response = client.post("/login", data={"username": "demo", "password": "demo"})
    assert response.status_code == 503
    assert "Autenticacion no disponible" in response.text


def test_protected_routes_redirect_without_session() -> None:
    client = _build_client()
    client.cookies.clear()

    leads = client.get("/leads", follow_redirects=False)
    assert leads.status_code == 307
    assert leads.headers["location"] == "/login"

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111", follow_redirects=False)
    assert detail.status_code == 307
    assert detail.headers["location"] == "/login"


def test_logout_invalidates_session() -> None:
    client = _build_client()
    _login(client)

    logged = client.get("/leads")
    assert logged.status_code == 200

    logout = client.get("/logout", follow_redirects=False)
    assert logout.status_code == 303
    assert logout.headers["location"] == "/login"

    after_logout = client.get("/leads", follow_redirects=False)
    assert after_logout.status_code == 307
    assert after_logout.headers["location"] == "/login"


def test_readonly_users_do_not_see_write_actions() -> None:
    client = _build_client(auth_provider=_FakeAuthProvider(authenticated_role="readonly"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert "Eliminar lead de prueba" not in detail.text
    assert "Guardar estado" not in detail.text
    assert "Agregar nueva nota de seguimiento" not in detail.text
    assert "Eliminar lead de prueba" not in detail.text


def test_ceo_and_cto_can_view_full_pii() -> None:
    ceo_client = _build_client(auth_provider=_FakeAuthProvider(authenticated_role="ceo"))
    _login(ceo_client, username="ceo.local")
    ceo_detail = ceo_client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "12.345.678-5" in ceo_detail.text
    assert "juan@example.com" in ceo_detail.text
    assert "+56 9 1234 5678" in ceo_detail.text

    cto_client = _build_client(auth_provider=_FakeAuthProvider(authenticated_role="cto"))
    _login(cto_client, username="cto.local")
    cto_detail = cto_client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "12.345.678-5" in cto_detail.text
    assert "juan@example.com" in cto_detail.text
    assert "+56 9 1234 5678" in cto_detail.text


def test_ceo_and_cto_can_execute_superuser_actions() -> None:
    for username, role in (("ceo.local", "ceo"), ("cto.local", "cto")):
        service = _FakeWebService(cleanup_enabled=True)
        client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role=role))
        client.app.state.web_cleanup_enabled = True
        _login(client, username=username)

        detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
        assert detail.status_code == 200
        # Superusers see assignment, write and cleanup controls.
        assert 'name="id_asesor"' in detail.text
        assert "Guardar estado" in detail.text
        assert "Agregar nueva nota de seguimiento" in detail.text
        assert "Eliminar lead de prueba" in detail.text

        csrf = _extract_csrf(detail.text)

        assign = client.post(
            "/leads/11111111-1111-1111-1111-111111111111/assign",
            data={"csrf_token": csrf, "id_asesor": "22222222-2222-2222-2222-222222222222"},
            follow_redirects=False,
        )
        assert assign.status_code == 303
        assert service._full_detail["estado_lead"] == "asignado"

        status = client.post(
            "/leads/11111111-1111-1111-1111-111111111111/status",
            data={"csrf_token": csrf, "estado_lead": "en_seguimiento"},
            follow_redirects=False,
        )
        assert status.status_code == 303

        comment = client.post(
            "/leads/11111111-1111-1111-1111-111111111111/comments",
            data={"csrf_token": csrf, "new_comment": "Nota de superusuario"},
            follow_redirects=False,
        )
        assert comment.status_code == 303

        cleanup = client.post(
            "/leads/11111111-1111-1111-1111-111111111111/cleanup",
            data={"csrf_token": csrf},
            follow_redirects=False,
        )
        assert cleanup.status_code == 200


def test_non_privileged_users_continue_to_see_masked_pii() -> None:
    client = _build_client(
        auth_provider=_FakeAuthProvider(authenticated_role="readonly"),
        settings=Settings(
            APP_ENV="local",
            AUTH_ENABLED=True,
            AUTH_MODE="simple-dev",
            AUTH_USERS_JSON='{"users":[{"subject":"local-demo-alvaro","username":"alvaro.local","display_name":"Alvaro Local","role":"readonly","password_hash":"$argon2id$v=19$m=65536,t=3,p=4$6NT/a6vLo9fBUi0s9oMZaQ$IyXdFj9Z2fhWtB49KKo4yeO/YhNaanInI55f9TjlF0o"}]}',
            WEB_MASK_PII=True,
        ),
    )
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert mask_rut("12.345.678-5") in detail.text
    assert mask_email("juan@example.com") in detail.text
    assert mask_phone("+56 9 1234 5678") in detail.text


def test_assign_lead_updates_status_and_executes_with_authorization() -> None:
    service = _FakeWebService()
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="ceo"))
    _login(client, username="ceo.local")

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    csrf = _extract_csrf(detail.text)

    response = client.post(
        "/leads/11111111-1111-1111-1111-111111111111/assign",
        data={"csrf_token": csrf, "id_asesor": "22222222-2222-2222-2222-222222222222"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert service._full_detail["estado_lead"] == "asignado"
    assert service._full_detail["id_asesor"] == "22222222-2222-2222-2222-222222222222"
    assert service._full_detail["asesor_nombre"] == "Ejecutivo Demo"
    assert service._full_detail["asignado_por"] == "local-demo-alvaro"
    follow_up = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "asignado" in follow_up.text.lower()
    assert "Ejecutivo Demo" in follow_up.text
    assert 'name="id_asesor"' in follow_up.text


def test_assign_lead_rejects_unauthorized_user_and_direct_bypass() -> None:
    privileged = _build_client(auth_provider=_FakeAuthProvider(authenticated_role="ceo"))
    _login(privileged, username="ceo.local")
    detail = privileged.get("/leads/11111111-1111-1111-1111-111111111111")
    csrf = _extract_csrf(detail.text)

    client = _build_client(auth_provider=_FakeAuthProvider(authenticated_role="readonly"))
    _login(client)

    denied = client.post(
        "/leads/11111111-1111-1111-1111-111111111111/assign",
        data={"csrf_token": csrf, "id_asesor": "22222222-2222-2222-2222-222222222222"},
        follow_redirects=False,
    )
    assert denied.status_code == 403
    assert "Esta accion no esta disponible para este usuario" in denied.text

    unauthenticated = _build_client()
    unauthenticated.cookies.clear()
    bypass = unauthenticated.post(
        "/leads/11111111-1111-1111-1111-111111111111/assign",
        data={"csrf_token": "bad", "id_asesor": "22222222-2222-2222-2222-222222222222"},
        follow_redirects=False,
    )
    assert bypass.status_code == 307
    assert bypass.headers["location"] == "/login"


def test_cleanup_visibility_depends_on_cleanup_flag_and_role() -> None:
    allowed_service = _FakeWebService(cleanup_enabled=True)
    allowed_client = _build_client(
        allowed_service,
        auth_provider=_FakeAuthProvider(authenticated_role="tester"),
    )
    allowed_client.app.state.web_cleanup_enabled = True
    _login(allowed_client)
    detail = allowed_client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "Eliminar lead de prueba" in detail.text

    operations_client = _build_client(
        _FakeWebService(cleanup_enabled=True),
        auth_provider=_FakeAuthProvider(authenticated_role="operations"),
    )
    operations_client.app.state.web_cleanup_enabled = True
    _login(operations_client)
    operations_detail = operations_client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "Eliminar lead de prueba" not in operations_detail.text

    disabled_client = _build_client(
        _FakeWebService(cleanup_enabled=False),
        auth_provider=_FakeAuthProvider(authenticated_role="tester"),
    )
    _login(disabled_client)
    disabled_detail = disabled_client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "Eliminar lead de prueba" not in disabled_detail.text


def test_cleanup_requires_role_flag_and_csrf() -> None:
    service = _FakeWebService(cleanup_enabled=True)
    tester_client = _build_client(
        service, auth_provider=_FakeAuthProvider(authenticated_role="tester")
    )
    tester_client.app.state.web_cleanup_enabled = True
    _login(tester_client)
    detail = tester_client.get("/leads/11111111-1111-1111-1111-111111111111")
    csrf = _extract_csrf(detail.text)

    missing_csrf = tester_client.post(
        "/leads/11111111-1111-1111-1111-111111111111/cleanup",
        data={},
        follow_redirects=False,
    )
    assert missing_csrf.status_code == 403

    invalid_csrf = tester_client.post(
        "/leads/11111111-1111-1111-1111-111111111111/cleanup",
        data={"csrf_token": "bad"},
        follow_redirects=False,
    )
    assert invalid_csrf.status_code == 403

    denied_operations = _build_client(
        _FakeWebService(cleanup_enabled=True),
        auth_provider=_FakeAuthProvider(authenticated_role="operations"),
    )
    denied_operations.app.state.web_cleanup_enabled = True
    _login(denied_operations)
    operations_detail = denied_operations.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "Eliminar lead de prueba" not in operations_detail.text
    denied_post = denied_operations.post(
        "/leads/11111111-1111-1111-1111-111111111111/cleanup",
        data={"csrf_token": csrf},
        follow_redirects=False,
    )
    assert denied_post.status_code == 403

    disabled_service = _FakeWebService(cleanup_enabled=False)
    disabled_client = _build_client(
        disabled_service, auth_provider=_FakeAuthProvider(authenticated_role="tester")
    )
    _login(disabled_client)
    disabled_detail = disabled_client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "Eliminar lead de prueba" not in disabled_detail.text
    disabled_post = disabled_client.post(
        "/leads/11111111-1111-1111-1111-111111111111/cleanup",
        data={"csrf_token": csrf},
        follow_redirects=False,
    )
    assert disabled_post.status_code == 403

    allowed_post = tester_client.post(
        "/leads/11111111-1111-1111-1111-111111111111/cleanup",
        data={"csrf_token": csrf},
        follow_redirects=False,
    )
    assert allowed_post.status_code == 200
    assert service.cleanup_calls[-1] == "11111111-1111-1111-1111-111111111111"


def test_web_cleanup_follows_settings_and_fails_closed_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.web.main.get_settings",
        lambda: Settings(
            _env_file=None,
            APP_ENV="aws-dev",
            DEV_DELETE_ENABLED="true",
            AUTH_ENABLED=True,
            AUTH_MODE="simple-dev",
            AUTH_USERS_JSON='{"users":[{"subject":"local-demo-alvaro","username":"alvaro.local","display_name":"Alvaro Local","role":"tester","password_hash":"$argon2id$v=19$m=65536,t=3,p=4$6NT/a6vLo9fBUi0s9oMZaQ$IyXdFj9Z2fhWtB49KKo4yeO/YhNaanInI55f9TjlF0o"}]}',
            WEB_SESSION_SECRET="local-secret",
            TPI_PUBLIC_SITE_URL="https://dev.tupensioninteligente.cl/",
        ),
    )
    aws_dev_app = create_web_app()
    assert aws_dev_app.state.web_cleanup_enabled is True

    monkeypatch.setattr(
        "app.web.main.get_settings",
        lambda: Settings(
            _env_file=None,
            APP_ENV="aws-dev",
            DEV_DELETE_ENABLED="false",
            AUTH_ENABLED=True,
            AUTH_MODE="simple-dev",
            AUTH_USERS_JSON='{"users":[{"subject":"local-demo-alvaro","username":"alvaro.local","display_name":"Alvaro Local","role":"tester","password_hash":"$argon2id$v=19$m=65536,t=3,p=4$6NT/a6vLo9fBUi0s9oMZaQ$IyXdFj9Z2fhWtB49KKo4yeO/YhNaanInI55f9TjlF0o"}]}',
            WEB_SESSION_SECRET="local-secret",
            TPI_PUBLIC_SITE_URL="https://dev.tupensioninteligente.cl/",
        ),
    )
    aws_dev_disabled_app = create_web_app()
    assert aws_dev_disabled_app.state.web_cleanup_enabled is False

    monkeypatch.setattr(
        "app.web.main.get_settings",
        lambda: Settings(
            _env_file=None,
            APP_ENV="production",
            DEV_DELETE_ENABLED="true",
            AUTH_ENABLED=True,
            AUTH_MODE="simple-dev",
            AUTH_USERS_JSON='{"users":[{"subject":"local-demo-alvaro","username":"alvaro.local","display_name":"Alvaro Local","role":"tester","password_hash":"$argon2id$v=19$m=65536,t=3,p=4$6NT/a6vLo9fBUi0s9oMZaQ$IyXdFj9Z2fhWtB49KKo4yeO/YhNaanInI55f9TjlF0o"}]}',
            WEB_SESSION_SECRET="local-secret",
            TPI_PUBLIC_SITE_URL="https://dev.tupensioninteligente.cl/",
        ),
    )
    production_app = create_web_app()
    assert production_app.state.web_cleanup_enabled is False


def test_detail_return_to_is_internal_and_preserves_context() -> None:
    client = _build_client()
    _login(client)

    response = client.get(
        "/leads/11111111-1111-1111-1111-111111111111",
        params={"return_to": "/leads?page=3&search=Perez"},
    )
    assert response.status_code == 200
    assert 'href="/leads?page=3&amp;search=Perez"' in response.text

    fallback = client.get(
        "/leads/11111111-1111-1111-1111-111111111111",
        params={"return_to": "https://evil.example.com"},
    )
    assert fallback.status_code == 200
    assert 'href="/leads"' in fallback.text


def test_web_status_update_and_comment_append_are_protected_and_incremental() -> None:
    service = _FakeWebService()
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert 'value="asignado"' not in detail.text
    csrf = _extract_csrf(detail.text)

    status_response = client.post(
        "/leads/11111111-1111-1111-1111-111111111111/status",
        data={"csrf_token": csrf, "estado_lead": "en_seguimiento", "return_to": "/leads?page=2"},
        follow_redirects=False,
    )
    assert status_response.status_code == 303
    assert (
        "/leads/11111111-1111-1111-1111-111111111111?return_to="
        in status_response.headers["location"]
    )
    assert service.status_updates[-1][1] == "en_seguimiento"

    refreshed = client.get("/leads/11111111-1111-1111-1111-111111111111")
    csrf = _extract_csrf(refreshed.text)
    comment_response = client.post(
        "/leads/11111111-1111-1111-1111-111111111111/comments",
        data={
            "csrf_token": csrf,
            "new_comment": "Seguimiento agregado desde test",
            "return_to": "/leads?page=2",
        },
        follow_redirects=False,
    )
    assert comment_response.status_code == 303
    assert service.comment_appends[-1][1] == "Seguimiento agregado desde test"

    final_detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "En seguimiento" in final_detail.text
    assert "Seguimiento agregado desde test" in final_detail.text
    assert "Lead de prueba" in final_detail.text
    assert "Solicitud Original" in final_detail.text
    assert "Seguimiento y Notas Internas" in final_detail.text


def test_web_status_update_rejects_direct_transition_to_asignado() -> None:
    service = _FakeWebService()
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    csrf = _extract_csrf(detail.text)

    denied = client.post(
        "/leads/11111111-1111-1111-1111-111111111111/status",
        data={"csrf_token": csrf, "estado_lead": "asignado"},
        follow_redirects=False,
    )
    assert denied.status_code == 400
    assert "No fue posible actualizar el estado" in denied.text
    assert service._full_detail["estado_lead"] == "nuevo"


def test_comment_parser_separates_original_and_followups_safely() -> None:
    empty = parse_lead_comments("")
    assert empty.original_request == ""
    assert empty.notes == []

    original_only = parse_lead_comments("Quiero revisar mi pensión.")
    assert original_only.original_request == "Quiero revisar mi pensión."
    assert original_only.notes == []

    one_note = parse_lead_comments(
        "Quiero revisar mi pensión.\n\n[23/08/2026 22:32] Alvaro Local\nCliente contactado."
    )
    assert one_note.original_request == "Quiero revisar mi pensión."
    assert len(one_note.notes) == 1
    assert one_note.notes[0].timestamp == "23/08/2026 22:32"
    assert one_note.notes[0].author == "Alvaro Local"
    assert one_note.notes[0].text == "Cliente contactado."

    many_notes = parse_lead_comments(
        "Solicitud original.\n\n"
        "[23/08/2026 22:32] Alvaro Local\nCliente contactado.\n\n"
        "[24/08/2026 09:14] Carolina Silva\nNueva nota de seguimiento."
    )
    assert many_notes.original_request == "Solicitud original."
    assert [note.author for note in many_notes.notes] == ["Alvaro Local", "Carolina Silva"]

    multiline_note = parse_lead_comments(
        "Solicitud original.\n\n[23/08/2026 22:32] Alvaro Local\nLinea 1\nLinea 2"
    )
    assert multiline_note.notes[0].text == "Linea 1\nLinea 2"

    malformed = parse_lead_comments("Solicitud original.\n\n[texto no valido]")
    assert malformed.original_request == "Solicitud original.\n\n[texto no valido]"
    assert malformed.notes == []
    assert malformed.is_fallback is True

    brackets = parse_lead_comments("Solicitud original con [corchetes] sin marcador.")
    assert brackets.original_request == "Solicitud original con [corchetes] sin marcador."
    assert brackets.notes == []


def test_web_status_update_rejects_invalid_csrf_and_readonly_role() -> None:
    service = _FakeWebService()
    readonly_client = _build_client(
        service, auth_provider=_FakeAuthProvider(authenticated_role="readonly")
    )
    _login(readonly_client)

    denied = readonly_client.post(
        "/leads/11111111-1111-1111-1111-111111111111/status",
        data={"csrf_token": "bad", "estado_lead": "en_seguimiento"},
        follow_redirects=False,
    )
    assert denied.status_code == 403
    assert "Esta accion no esta disponible para este usuario" in denied.text

    authorized_client = _build_client(
        service, auth_provider=_FakeAuthProvider(authenticated_role="tester")
    )
    _login(authorized_client)
    detail = authorized_client.get("/leads/11111111-1111-1111-1111-111111111111")
    csrf = _extract_csrf(detail.text)

    invalid = authorized_client.post(
        "/leads/11111111-1111-1111-1111-111111111111/status",
        data={"csrf_token": csrf, "estado_lead": "estado-inventado"},
        follow_redirects=False,
    )
    assert invalid.status_code == 400
    assert "No fue posible actualizar el estado" in invalid.text

    invalid_comment = authorized_client.post(
        "/leads/11111111-1111-1111-1111-111111111111/comments",
        data={"csrf_token": csrf, "new_comment": "   "},
        follow_redirects=False,
    )
    assert invalid_comment.status_code == 400
    assert "Debes ingresar una nota de seguimiento" in invalid_comment.text


def test_detail_page_does_not_render_board_controls() -> None:
    client = _build_client(auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert "Solicitud Original" in detail.text
    assert "Seguimiento y Notas Internas" in detail.text
    assert "Buscar por nombre o RUT" not in detail.text
    assert "Mostrando" not in detail.text
    assert "Guardar estado" in detail.text
    assert "Agregar nueva nota de seguimiento" in detail.text


def test_web_filters_and_pagination_preserve_query_params() -> None:
    service = _FakeWebService()
    client = _build_client(service)
    _login(client)

    response = client.get(
        "/leads",
        params={
            "search": "Perez",
            "afp_id": "afp-1",
            "estado_lead": "nuevo",
            "date_from": "2026-08-21",
            "date_to": "2026-08-21",
            "sort_by": "nombre_completo",
            "sort_direction": "asc",
            "page": "2",
        },
    )
    assert response.status_code == 200
    assert service.last_board_kwargs["search"] == "Perez"
    assert service.last_board_kwargs["afp_id"] == "afp-1"
    assert service.last_board_kwargs["estado_lead"] == "nuevo"
    assert service.last_board_kwargs["date_from"] == date(2026, 8, 21)
    assert service.last_board_kwargs["date_to"] == date(2026, 8, 21)
    assert service.last_board_kwargs["sort_by"] == "nombre_completo"
    assert service.last_board_kwargs["sort_direction"] == "asc"
    assert (
        'href="/leads?search=Perez&amp;afp_id=afp-1&amp;estado_lead=nuevo'
        "&amp;date_from=2026-08-21&amp;date_to=2026-08-21&amp;sort_by=nombre_completo"
        '&amp;sort_direction=asc&amp;page=1"'
    ) in response.text


def test_web_board_empty_states_are_distinct() -> None:
    empty_client = _build_client(_FakeWebService(rows=[]))
    _login(empty_client)

    no_filters = empty_client.get("/leads")
    assert no_filters.status_code == 200
    assert "no existen solicitudes en el sistema" in no_filters.text

    with_filters = empty_client.get("/leads", params={"search": "sin coincidencias"})
    assert with_filters.status_code == 200
    assert "No encontramos leads con estos filtros" in with_filters.text


def test_board_listing_shows_edad_instead_of_rut_or_birthdate() -> None:
    service = _FakeWebService(
        rows=[
            {
                "id_lead": "11111111-1111-1111-1111-111111111111",
                "nombre_completo": "Juan Perez",
                "rut": "12.345.678-5",
                "telefono": "+56 9 1234 5678",
                "afp": "Habitat",
                "saldo_afp": 1234567,
                "estado_lead": "nuevo",
                "comentarios": "Lead de prueba",
                "created_at": datetime(2026, 8, 21, 9, 45, tzinfo=UTC),
                "email": "juan@example.com",
                "fecha_nacimiento": date(1961, 1, 1),
                "edad": 64,
            }
        ]
    )
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="ceo"))
    _login(client)

    response = client.get("/leads")
    assert response.status_code == 200
    body = response.text
    # La tabla del listado muestra la columna Edad con el valor calculado...
    assert "Edad" in body
    assert "64 años" in body
    # ...y no el RUT ni la fecha de nacimiento en el listado.
    assert "12.345.678-5" not in body
    assert "1961-01-01" not in body
    assert "01/01/1961" not in body


def test_templates_and_static_assets_exist() -> None:
    for relative in (
        Path("app/web/templates/base.html"),
        Path("app/web/templates/login.html"),
        Path("app/web/templates/leads.html"),
        Path("app/web/templates/leads_board.html"),
        Path("app/web/templates/lead_detail.html"),
        Path("app/web/templates/lead_detail_panel.html"),
        Path("app/web/static/css/app.css"),
        Path("app/web/static/js/app.js"),
        Path("app/web/static/img/official-logo-on-light.png"),
        Path("app/web/static/img/official-logo-on-dark.png"),
    ):
        assert relative.exists(), f"Missing web asset: {relative}"


def test_static_assets_can_be_served() -> None:
    client = _build_client()
    response = client.get("/static/css/app.css")
    assert response.status_code == 200
    assert "text/css" in response.headers["content-type"].lower()

    script = client.get("/static/js/app.js")
    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"].lower()


def test_typography_is_hosted_locally_without_external_font_requests() -> None:
    css = Path("app/web/static/css/app.css").read_text(encoding="utf-8")
    base = Path("app/web/templates/base.html").read_text(encoding="utf-8")
    for source in (css, base):
        assert "fonts.googleapis.com" not in source
        assert "fonts.gstatic.com" not in source
    assert "font-display: swap" in css
    assert 'url("/static/fonts/PlusJakartaSans-latin.woff2")' in css
    assert Path("app/web/static/fonts/PlusJakartaSans-latin.woff2").exists()
    assert Path("app/web/static/fonts/OFL.txt").exists()

    client = _build_client()
    response = client.get("/static/fonts/PlusJakartaSans-latin.woff2")
    assert response.status_code == 200
    assert "font/woff2" in response.headers["content-type"].lower()
    assert response.content[:4] == b"wOF2"


def test_board_html_uses_relative_static_asset_urls() -> None:
    client = _build_client()
    _login(client)

    response = client.get("/leads")
    assert response.status_code == 200
    assert "/static/css/app.css" in response.text
    assert "/static/js/app.js" in response.text
    assert "http://backoffice.dev.tupensioninteligente.cl/static/" not in response.text


def test_official_logo_asset_is_served_locally() -> None:
    client = _build_client()
    response = client.get("/static/img/official-logo-on-light.png")
    assert response.status_code == 200
    assert "image/png" in response.headers["content-type"].lower()
    assert response.content.startswith(b"\x89PNG\r\n\x1a\n")


def test_header_and_login_render_official_logo_with_alt_text() -> None:
    client = _build_client()

    login = client.get("/login")
    assert login.status_code == 200
    assert 'src="/static/img/official-logo-on-light.png"' in login.text
    assert 'alt="Tu Pensión Inteligente"' in login.text

    _login(client)
    leads = client.get("/leads")
    assert leads.status_code == 200
    assert 'src="/static/img/official-logo-on-light.png"' in leads.text
    assert 'alt="Tu Pensión Inteligente"' in leads.text


def test_official_logo_is_never_loaded_from_an_external_origin() -> None:
    client = _build_client()
    login = client.get("/login").text
    _login(client)
    leads = client.get("/leads").text
    for html in (login, leads):
        assert 'src="/static/img/official-logo-on-light.png"' in html
        assert re.search(r'<img[^>]*src="https?://', html) is None


def test_dark_theme_has_light_logo_variant() -> None:
    client = _build_client()

    dark = client.get("/static/img/official-logo-on-dark.png")
    assert dark.status_code == 200
    assert "image/png" in dark.headers["content-type"].lower()
    assert dark.content.startswith(b"\x89PNG\r\n\x1a\n")

    login = client.get("/login")
    assert login.status_code == 200
    _login(client)
    leads = client.get("/leads")
    assert leads.status_code == 200

    for html in (login.text, leads.text):
        assert 'src="/static/img/official-logo-on-dark.png"' in html
        assert 'alt="Tu Pensión Inteligente"' in html

    css = Path("app/web/static/css/app.css").read_text(encoding="utf-8")
    assert '[data-theme="dark"] .brand-logo-dark' in css
    assert '[data-theme="dark"] .brand-logo' in css


def test_detail_renders_logo_link_when_approved_and_authenticated() -> None:
    client = _build_client(
        settings=Settings(
            _env_file=None,
            APP_ENV="aws-dev",
            TPI_PUBLIC_SITE_URL="https://dev.tupensioninteligente.cl/",
        )
    )
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    # El botón Home desapareció: el logo es ahora el enlace al sitio público.
    assert "Home" not in detail.text
    assert 'class="brand-link"' in detail.text
    assert 'href="https://dev.tupensioninteligente.cl/"' in detail.text
    assert 'target="_blank"' in detail.text
    assert 'rel="noopener noreferrer"' in detail.text


def test_login_page_does_not_render_logo_link() -> None:
    client = _build_client(
        settings=Settings(
            _env_file=None,
            APP_ENV="aws-dev",
            TPI_PUBLIC_SITE_URL="https://dev.tupensioninteligente.cl/",
        )
    )

    login = client.get("/login")
    assert login.status_code == 200
    assert "Home" not in login.text
    # Sin sesión el logo queda sin enlace.
    assert 'class="brand-link"' not in login.text


def test_detail_hides_logo_link_when_url_missing_or_invalid() -> None:
    missing = _build_client(settings=Settings(_env_file=None, APP_ENV="aws-dev"))
    _login(missing)
    missing_detail = missing.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "Home" not in missing_detail.text
    assert 'class="brand-link"' not in missing_detail.text

    invalid = _build_client(
        settings=Settings(
            _env_file=None,
            APP_ENV="aws-dev",
            TPI_PUBLIC_SITE_URL="https://unapproved.example/",
        )
    )
    _login(invalid)
    invalid_detail = invalid.get("/leads/11111111-1111-1111-1111-111111111111")
    assert "Home" not in invalid_detail.text
    assert 'class="brand-link"' not in invalid_detail.text


def test_detail_timeline_merges_event_and_note_with_badge() -> None:
    service = _FakeWebService(
        events=[
            {
                "fecha_hora": datetime(2026, 9, 5, 12, 0, tzinfo=UTC),
                "actor_subject": "user-001",
                "asesor_nombre": "Asesor Demo",
                "estado_anterior": "nuevo",
                "estado_nuevo": "asignado",
            }
        ]
    )
    service._full_detail["comentarios"] = (
        "Solicitud original.\n\n[05/09/2026 10:00] Alvaro\nNota humana"
    )
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert "Automático" in detail.text
    assert "user-001" in detail.text
    assert "Asesor Demo" in detail.text
    assert "nuevo" in detail.text
    assert "asignado" in detail.text
    assert "Nota humana" in detail.text
    assert "Alvaro" in detail.text


def test_detail_timeline_escapes_html_in_event_fields() -> None:
    service = _FakeWebService(
        events=[
            {
                "fecha_hora": datetime(2026, 9, 5, 12, 0, tzinfo=UTC),
                "actor_subject": "<script>alert(1)</script>",
                "asesor_nombre": "<b>Asesor</b>",
                "estado_anterior": "<i>nuevo</i>",
                "estado_nuevo": "<i>asignado</i>",
            }
        ]
    )
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert "<script>alert(1)</script>" not in detail.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in detail.text


def test_detail_timeline_renders_state_change_with_badge_and_no_edit_delete() -> None:
    service = _FakeWebService(
        state_changes=[
            {
                "fecha_hora": datetime(2026, 9, 5, 12, 0, tzinfo=UTC),
                "actor_subject": "user-001",
                "estado_anterior": "en_seguimiento",
                "estado_nuevo": "cerrado",
            }
        ]
    )
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert "Automático" in detail.text
    assert "user-001" in detail.text
    assert "Cambio de estado: en_seguimiento → cerrado" in detail.text
    # CRM-UI-1: el aviso de la migración 008 ya no se muestra en el detalle del lead.
    assert "migracion 008" not in detail.text
    # System events are read-only: no edit/delete controls are rendered.
    assert "Editar" not in detail.text
    assert "Eliminar" not in detail.text


def test_detail_timeline_empty_state_is_coherent() -> None:
    client = _build_client(_FakeWebService())
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert (
        "Aún no existen notas de seguimiento, asignaciones, cambios de estado ni simulaciones."
        in detail.text
    )


def test_detail_timeline_renders_simulation_with_summary_and_full_detail() -> None:
    service = _FakeWebService(
        simulations=[
            {
                "fecha_hora": datetime(2026, 9, 5, 12, 0, tzinfo=UTC),
                "actor_subject": "user-exec",
                "tipo_escenario": "renta_inmediata_familia",
                "version_modelo": "sim-rv-v1",
                "codigo_verificacion": "abc123def456",
                "entradas": {
                    "fecha_simulacion": "2026-10-15",
                    "saldo_uf": 1000.0,
                    "tasa_venta_pct": 2.63,
                    "valor_uf": 38000.0,
                    "meses_garantizados": 120,
                    "meses_aumento_temporal": 0,
                    "pct_aumento_temporal": 0.0,
                    "anios_diferidos": 0,
                    "porcentaje_rvd": 100.0,
                    "causante": {"sexo": "H", "fecha_nacimiento": "1960-01-15"},
                    "beneficiarios": [
                        {
                            "parentesco": "hijo",
                            "sexo": "M",
                            "fecha_nacimiento": "1995-06-01",
                            "invalidez": "no",
                            "comun": True,
                        }
                    ],
                },
                "resultado": {"pension_uf": 5.23, "renta_temporal_uf": None, "meses_diferidos": 0},
            }
        ]
    )
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert "Automático" in detail.text
    assert "user-exec" in detail.text
    assert "Simulación generada" in detail.text
    assert "renta_inmediata_familia" in detail.text
    assert "5.23" in detail.text
    assert "abc123def456" in detail.text
    assert "Ver detalle de la simulación" in detail.text
    # AC-7 (CRM-UI-2): las fechas visibles del historial se muestran en dd/mm/aaaa
    # aunque la auditoría conserve el ISO.
    assert "15/01/1960" in detail.text
    assert "01/06/1995" in detail.text
    # The evidence carries no direct PII (names, RUT, email, phone) from the simulation.
    assert "común" in detail.text


def test_detail_timeline_renders_legacy_simulation_with_note_and_no_detail() -> None:
    service = _FakeWebService(
        simulations=[
            {
                "fecha_hora": datetime(2026, 9, 5, 12, 0, tzinfo=UTC),
                "actor_subject": "user-exec",
                "tipo_escenario": "renta_inmediata_familia",
                "version_modelo": "sim-rv-v1",
                "codigo_verificacion": "abc123def456",
                "entradas": None,
                "resultado": None,
            }
        ]
    )
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert "Automático" in detail.text
    assert "user-exec" in detail.text
    assert "Simulación generada" in detail.text
    assert "renta_inmediata_familia" in detail.text
    assert "Modelo sim-rv-v1" in detail.text
    assert "Código abc123def456" in detail.text
    assert (
        "Registro anterior al guardado de entradas: solo se conservan escenario, version y codigo"
        in detail.text
    )
    # Legacy events have no entradas/resultado evidence: no collapsible detail is rendered.
    assert "Ver detalle de la simulación" not in detail.text


def test_detail_timeline_tolerates_partial_simulation_evidence_without_500() -> None:
    service = _FakeWebService(
        simulations=[
            {
                "fecha_hora": datetime(2026, 9, 5, 12, 0, tzinfo=UTC),
                "actor_subject": "user-exec",
                "tipo_escenario": "renta_inmediata_familia",
                "version_modelo": "sim-rv-v1",
                "codigo_verificacion": "abc123def456",
                "entradas": {
                    "fecha_simulacion": None,
                    "saldo_uf": 1000.0,
                    "causante": {"sexo": "H"},
                    "beneficiarios": [{"parentesco": "hijo"}],
                },
                "resultado": {
                    "pension_uf": None,
                    "renta_temporal_uf": None,
                    "meses_diferidos": None,
                },
            }
        ]
    )
    client = _build_client(service, auth_provider=_FakeAuthProvider(authenticated_role="tester"))
    _login(client)

    detail = client.get("/leads/11111111-1111-1111-1111-111111111111")
    assert detail.status_code == 200
    assert "Simulación generada" in detail.text
    assert "Ver detalle de la simulación" in detail.text
    # Missing/null evidence fields render empty (never a 500 / UndefinedError).
    assert "Sin beneficiarios." not in detail.text
    assert "hijo" in detail.text
