"""Pruebas de las rutas web del modulo de usuarios (CRM-USUARIOS-2-MODULO).

Cubre AC-1 (solo Socios ven y usan /usuarios, 403 real y CSRF), AC-2 (alta),
AC-3/AC-4 (baja con cartera y reactivacion), AC-5 (cambio de clave y obligacion de
cambiarla) y el guard de sesion (baja invalida la sesion abierta).
"""

from __future__ import annotations

import re
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.services.usuario_service import UsuarioService
from app.web.main import create_web_app

ID_RUNNER = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
ID_SOCIO = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")


class _FakeAuthProvider:
    def __init__(self, role: str = "ceo", must_change: bool = False) -> None:
        self.role = role
        self.must_change = must_change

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
                must_change_password=self.must_change,
            )
        return AuthenticationResult(status="invalid")


class _FakeUsuarioService:
    def __init__(self) -> None:
        self.users: list[dict[str, Any]] = []
        self.session_rol: str | None = None
        self.session_activo = True
        self.session_debe_cambiar = False
        self.session_missing = False
        self.calls: list[tuple[str, Any]] = []

    def list_users(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        return list(self.users)

    def session_state(self, username: str) -> dict[str, Any] | None:
        if self.session_missing:
            return None
        return {
            "activo": self.session_activo,
            "rol": self.session_rol or "ceo",
            "debe_cambiar_clave": self.session_debe_cambiar,
            "nombre": "Usuario OK",
            "id_asesor": None,
        }

    def create_user(self, actor: AuthenticatedUser, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("create_user", kwargs))
        return {"usuario": kwargs["usuario"]}

    def deactivate(self, actor: AuthenticatedUser, id_usuario: UUID | str) -> dict[str, Any]:
        self.calls.append(("deactivate", str(id_usuario)))
        return {}

    def reactivate(self, actor: AuthenticatedUser, id_usuario: UUID | str) -> dict[str, Any]:
        self.calls.append(("reactivate", str(id_usuario)))
        return {}

    def change_profile(
        self, actor: AuthenticatedUser, id_usuario: UUID | str, perfil: str | None
    ) -> dict[str, Any]:
        self.calls.append(("change_profile", (str(id_usuario), perfil)))
        return {}

    def reset_password(
        self, actor: AuthenticatedUser, id_usuario: UUID | str, clave: str
    ) -> dict[str, Any]:
        self.calls.append(("reset_password", str(id_usuario)))
        return {}

    def change_own_password(self, actor: AuthenticatedUser, clave: str) -> dict[str, Any]:
        self.calls.append(("change_own_password", actor.username))
        return {}

    def portfolio_counts(self, actor: AuthenticatedUser, id_usuario: UUID | str) -> dict[str, Any]:
        return {
            "id_usuario": str(id_usuario),
            "usuario": "runner",
            "nombre": "Runner Uno",
            "rol": "advisor",
            "activo": True,
            "leads": 4,
            "reuniones": 2,
        }


def _client(
    role: str = "ceo",
    *,
    must_change: bool = False,
    service: _FakeUsuarioService | None = None,
) -> tuple[TestClient, _FakeUsuarioService]:
    app = create_web_app()
    fake_service = service or _FakeUsuarioService()
    fake_service.session_rol = role  # la "base" coincide con el rol del login por defecto
    app.state.usuario_service = fake_service
    app.state.auth_provider = _FakeAuthProvider(role=role, must_change=must_change)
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


def _decorated_user() -> dict[str, Any]:
    return {
        "id_usuario": str(ID_RUNNER),
        "usuario": "runner",
        "nombre": "Runner Uno",
        "rol": "advisor",
        "activo": True,
        "debe_cambiar_clave": False,
        "profile_key": "runner",
        "profile_label": "Runner",
    }


# ------------------------------------------------------------------ AC-1


def test_usuarios_solo_para_socio() -> None:
    client, _ = _client(role="ceo")
    _login(client)
    resp = client.get("/usuarios")
    assert resp.status_code == 200
    assert "Usuarios" in resp.text


def test_usuarios_advisor_recibe_403() -> None:
    client, _ = _client(role="advisor")
    _login(client)
    resp = client.get("/usuarios")
    assert resp.status_code == 403


def test_usuarios_anonimo_redirige_a_login() -> None:
    client, _ = _client(role="ceo")
    resp = client.get("/usuarios", follow_redirects=False)
    assert resp.status_code == 307
    assert resp.headers["location"] == "/login"


def test_usuarios_pagina_muestra_enlace_solo_socio() -> None:
    client, _ = _client(role="ceo")
    _login(client)
    resp = client.get("/usuarios")
    assert 'href="/usuarios"' in resp.text


def test_create_usuario_sin_csrf_es_rechazado() -> None:
    client, _ = _client(role="ceo")
    _login(client)
    resp = client.post(
        "/usuarios",
        data={"nombre": "X", "usuario": "x", "perfil": "runner", "clave": "1234567890"},
    )
    assert resp.status_code == 403


# ------------------------------------------------------------------ AC-2


def test_create_usuario_con_csrf() -> None:
    client, fake = _client(role="ceo")
    _login(client)
    page = client.get("/usuarios")
    token = _csrf(page.text)

    resp = client.post(
        "/usuarios",
        data={
            "csrf_token": token,
            "nombre": "Runner Nuevo",
            "usuario": "runner.nuevo",
            "perfil": "runner",
            "clave": "1234567890",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/usuarios"
    assert fake.calls[0][0] == "create_user"
    assert fake.calls[0][1]["perfil"] == "runner"
    assert fake.calls[0][1]["usuario"] == "runner.nuevo"


# ------------------------------------------------------------------ AC-3 / AC-4


def test_baja_confirm_muestra_cartera() -> None:
    client, _ = _client(role="ceo")
    _login(client)
    resp = client.get(f"/usuarios/{ID_RUNNER}/baja")
    assert resp.status_code == 200
    assert "4" in resp.text  # leads
    assert "2" in resp.text  # reuniones


def test_baja_post_delega_al_servicio() -> None:
    client, fake = _client(role="ceo")
    _login(client)
    page = client.get("/usuarios")
    token = _csrf(page.text)

    resp = client.post(
        f"/usuarios/{ID_RUNNER}/baja",
        data={"csrf_token": token},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert fake.calls[0] == ("deactivate", str(ID_RUNNER))


def test_reactivar_delega_al_servicio() -> None:
    client, fake = _client(role="ceo")
    _login(client)
    page = client.get("/usuarios")
    token = _csrf(page.text)

    resp = client.post(
        f"/usuarios/{ID_RUNNER}/reactivar",
        data={"csrf_token": token},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert fake.calls[0] == ("reactivate", str(ID_RUNNER))


def test_cambiar_perfil_delega_al_servicio() -> None:
    client, fake = _client(role="ceo")
    _login(client)
    page = client.get("/usuarios")
    token = _csrf(page.text)

    resp = client.post(
        f"/usuarios/{ID_RUNNER}/perfil",
        data={"csrf_token": token, "perfil": "coordinador"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert fake.calls[0] == ("change_profile", (str(ID_RUNNER), "coordinador"))


def test_restablecer_clave_delega_al_servicio() -> None:
    client, fake = _client(role="ceo")
    _login(client)
    page = client.get("/usuarios")
    token = _csrf(page.text)

    resp = client.post(
        f"/usuarios/{ID_RUNNER}/clave",
        data={"csrf_token": token, "clave": "nueva-clave-123"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert fake.calls[0] == ("reset_password", str(ID_RUNNER))


# ------------------------------------------------------------------ AC-5


def test_cambiar_clave_form_y_submit() -> None:
    client, fake = _client(role="ceo")
    _login(client)
    form = client.get("/cambiar-clave")
    assert form.status_code == 200
    token = _csrf(form.text)

    resp = client.post(
        "/cambiar-clave",
        data={"csrf_token": token, "clave": "nueva-clave-123"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert fake.calls[-1] == ("change_own_password", "ok")


def test_login_con_clave_inicial_redirige_a_cambiar_clave() -> None:
    client, _ = _client(role="ceo", must_change=True)
    resp = client.post(
        "/login",
        data={"username": "ok", "password": "clave"},  # pragma: allowlist secret
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/cambiar-clave"

    # Cualquier otra ruta redirige a /cambiar-clave mientras la marca este activa.
    leads = client.get("/leads", follow_redirects=False)
    assert leads.status_code == 307
    assert leads.headers["location"] == "/cambiar-clave"


def test_sesion_de_usuario_dado_de_baja_se_invalida() -> None:
    client, fake = _client(role="advisor")
    _login(client)

    fake.session_activo = False
    leads = client.get("/leads", follow_redirects=False)
    assert leads.status_code == 307
    assert leads.headers["location"] == "/login"


def test_sesion_de_usuario_ausente_en_la_base_no_se_invalida() -> None:
    # Un usuario que no esta en tpi.usuarios no es un usuario dado de baja (la baja
    # no borra): la sesion sigue sirviendo, igual que hacia is_deactivated.
    client, fake = _client(role="advisor")
    _login(client)

    fake.session_missing = True
    page = client.get("/cambiar-clave", follow_redirects=False)
    assert page.status_code == 200


def test_sesion_de_usuario_con_rol_cambiado_se_invalida() -> None:
    client, fake = _client(role="ceo")
    _login(client)

    fake.session_rol = "advisor"  # un Socio degradado en la base
    leads = client.get("/leads", follow_redirects=False)
    assert leads.status_code == 307
    assert leads.headers["location"] == "/login"


def test_sesion_obliga_cambiar_clave_si_se_restablecio() -> None:
    client, fake = _client(role="ceo")
    _login(client)

    fake.session_debe_cambiar = True
    leads = client.get("/leads", follow_redirects=False)
    assert leads.status_code == 307
    assert leads.headers["location"] == "/cambiar-clave"


# ------------------------------------------------------------------ reglas de ruta


class _LastSocioRepo:
    """Repositorio minimo para ejercitar la regla real de change_profile en la ruta."""

    def find_by_id(self, id_usuario: UUID | str) -> dict[str, Any] | None:
        return {
            "id_usuario": id_usuario,
            "usuario": "socio.unico",
            "nombre": "Socio Unico",
            "rol": "ceo",
            "activo": True,
            "id_asesor": None,
            "debe_cambiar_clave": False,
        }

    def session_state(self, username: str) -> dict[str, Any] | None:
        return {
            "activo": True,
            "rol": "ceo",
            "debe_cambiar_clave": False,
            "nombre": "Socio Unico",
            "id_asesor": None,
        }

    def list_all(self) -> list[dict[str, Any]]:
        return []

    def count_active_socios(self) -> int:
        return 1

    def change_profile(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        raise AssertionError("change_profile no debe llamarse")


class _InactiveRepo:
    def find_by_id(self, id_usuario: UUID | str) -> dict[str, Any] | None:
        return {
            "id_usuario": id_usuario,
            "usuario": "runner",
            "nombre": "Runner Uno",
            "rol": "advisor",
            "activo": False,
            "id_asesor": None,
            "debe_cambiar_clave": False,
        }

    def session_state(self, username: str) -> dict[str, Any] | None:
        return {
            "activo": True,
            "rol": "ceo",
            "debe_cambiar_clave": False,
            "nombre": "Socio Unico",
            "id_asesor": None,
        }

    def list_all(self) -> list[dict[str, Any]]:
        return []

    def count_active_socios(self) -> int:
        return 2

    def change_profile(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        raise AssertionError("change_profile no debe llamarse")


def _client_real_service(repo: Any) -> TestClient:
    app = create_web_app()
    app.state.usuario_service = UsuarioService(repository=repo)
    app.state.auth_provider = _FakeAuthProvider(role="ceo")
    return TestClient(app)


def test_cambiar_perfil_no_deja_sin_socio_activo_en_ruta() -> None:
    client = _client_real_service(_LastSocioRepo())
    _login(client)
    page = client.get("/usuarios")
    token = _csrf(page.text)

    resp = client.post(
        f"/usuarios/{ID_SOCIO}/perfil",
        data={"csrf_token": token, "perfil": "runner"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "sin un Socio activo" in resp.text


def test_cambiar_perfil_de_usuario_dado_de_baja_en_ruta() -> None:
    client = _client_real_service(_InactiveRepo())
    _login(client)
    page = client.get("/usuarios")
    token = _csrf(page.text)

    resp = client.post(
        f"/usuarios/{ID_RUNNER}/perfil",
        data={"csrf_token": token, "perfil": "coordinador"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "dado de baja" in resp.text
