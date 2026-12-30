"""Pruebas del dominio de usuarios y del proveedor de autenticacion por base de datos.

CRM-USUARIOS-2-MODULO. Cubre los contratos puros de ``app.models.usuario`` y el
``DatabaseAuthProvider`` (AC-3 y AC-6): un usuario inactivo no entra, una clave
incorrecta se rechaza sin revelar cual de los dos casos es, la marca de clave
inicial/restablecida viaja en el resultado y la base caida devuelve ``unavailable``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.auth.database import DatabaseAuthProvider
from app.database.errors import DatabaseAppError
from app.models.usuario import (
    BUSINESS_PROFILES,
    MIN_PASSWORD_LENGTH,
    PROFILE_TO_ROLE,
    UsuarioConflictError,
    UsuarioNotFoundError,
    UsuarioPermissionError,
    UsuarioValidationError,
    is_business_role,
    normalize_profile,
    profile_for_role,
)
from app.repositories.usuario_repository import UsuarioRepository

ID_USUARIO = UUID("11111111-1111-1111-1111-111111111111")
ID_ASESOR = UUID("22222222-2222-2222-2222-222222222222")


def _row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id_usuario": ID_USUARIO,
        "usuario": "socio.uno",
        "nombre": "Socio Uno",
        "password_hash": "hash-real",  # pragma: allowlist secret
        "rol": "ceo",
        "id_asesor": None,
        "activo": True,
        "debe_cambiar_clave": False,
        "creado_por": "otro",
        "created_at": None,
        "updated_at": None,
    }
    base.update(overrides)
    return base


class _FakeHasher:
    def __init__(self, valid_password: str = "clave-correcta") -> None:
        self.valid_password = valid_password
        self.hash_calls: list[str] = []
        self.verify_calls: list[tuple[str, str]] = []

    def verify(self, password_hash: str, password: str) -> bool:
        self.verify_calls.append((password_hash, password))
        return password == self.valid_password

    def hash(self, password: str) -> str:
        self.hash_calls.append(password)
        return f"hash:{password}"


def _provider(row: dict[str, object] | None, hasher: _FakeHasher) -> DatabaseAuthProvider:
    return DatabaseAuthProvider(hasher=hasher)


# ---------------------------------------------------------------- modelo puro


def test_profiles_son_los_cuatro_de_negocio() -> None:
    assert BUSINESS_PROFILES == ("socio", "coordinador", "runner", "cuenta_tecnica")


def test_min_password_length_es_diez() -> None:
    assert MIN_PASSWORD_LENGTH == 10


def test_normalize_profile_acepta_mayusculas_y_etiquetas() -> None:
    assert normalize_profile("socio") == "socio"
    assert normalize_profile("  Socio ") == "socio"
    assert normalize_profile("Coordinador") == "coordinador"
    assert normalize_profile("Runner") == "runner"
    assert normalize_profile("cuenta_tecnica") == "cuenta_tecnica"
    assert normalize_profile("Cuenta técnica") == "cuenta_tecnica"
    assert normalize_profile("admin") is None
    assert normalize_profile(None) is None


def test_profile_for_role_y_is_business_role() -> None:
    assert profile_for_role("ceo") == "socio"
    assert profile_for_role("cto") == "cuenta_tecnica"
    assert profile_for_role("coordinator") == "coordinador"
    assert profile_for_role("advisor") == "runner"
    assert profile_for_role("tester") is None

    assert is_business_role("ceo") is True
    assert is_business_role("advisor") is True
    assert is_business_role("tester") is False


def test_profile_to_role_mapa() -> None:
    assert PROFILE_TO_ROLE["socio"] == "ceo"
    assert PROFILE_TO_ROLE["coordinador"] == "coordinator"
    assert PROFILE_TO_ROLE["runner"] == "advisor"
    assert PROFILE_TO_ROLE["cuenta_tecnica"] == "cto"


def test_errores_de_dominio_llevan_http() -> None:
    assert UsuarioValidationError("x").status_code == 400
    assert UsuarioConflictError("x").status_code == 409
    assert UsuarioPermissionError("x").status_code == 403
    assert UsuarioNotFoundError("x").status_code == 404


# ------------------------------------------------------- proveedor de autenticacion


def test_authenticate_valido(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        UsuarioRepository, "find_by_username", staticmethod(lambda username: _row())
    )
    result = _provider(_row(), _FakeHasher()).authenticate("socio.uno", "clave-correcta")

    assert result.status == "authenticated"
    assert result.user is not None
    assert result.user.subject == str(ID_USUARIO)
    assert result.user.username == "socio.uno"
    assert result.user.role == "ceo"
    assert result.must_change_password is False


def test_authenticate_establece_session_version(monkeypatch: pytest.MonkeyPatch) -> None:
    # La version de sesion viaja en el resultado (ISO de updated_at) para que el login
    # la guarde en la cookie y el guard invalide las sesiones abiertas antes de un
    # cambio de clave o de perfil (CRM-USUARIOS-3, AC-1).
    now = datetime(2026, 12, 15, 20, 0, tzinfo=UTC)
    monkeypatch.setattr(
        UsuarioRepository,
        "find_by_username",
        staticmethod(lambda username: _row(updated_at=now)),
    )
    result = _provider(_row(updated_at=now), _FakeHasher()).authenticate(
        "socio.uno", "clave-correcta"
    )

    assert result.status == "authenticated"
    assert result.session_version == now.isoformat()


def test_authenticate_clave_incorrecta_es_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        UsuarioRepository, "find_by_username", staticmethod(lambda username: _row())
    )
    result = _provider(_row(), _FakeHasher()).authenticate("socio.uno", "clave-mala")

    assert result.status == "invalid"
    assert result.user is None


def test_authenticate_usuario_inexistente_es_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(UsuarioRepository, "find_by_username", staticmethod(lambda username: None))
    result = _provider(None, _FakeHasher()).authenticate("nadie", "clave-correcta")

    assert result.status == "invalid"
    assert result.user is None


def test_authenticate_usuario_inactivo_es_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        UsuarioRepository,
        "find_by_username",
        staticmethod(lambda username: _row(activo=False)),
    )
    result = _provider(_row(activo=False), _FakeHasher()).authenticate(
        "socio.uno", "clave-correcta"
    )

    assert result.status == "invalid"


def test_authenticate_usuario_inactivo_verifica_el_hash(monkeypatch: pytest.MonkeyPatch) -> None:
    # Un usuario inactivo verifica su hash igual que uno activo: no debe haber un
    # atajo que lo distinga de un usuario inexistente por el tiempo de respuesta.
    hasher = _FakeHasher()
    monkeypatch.setattr(
        UsuarioRepository,
        "find_by_username",
        staticmethod(lambda username: _row(activo=False)),
    )
    result = _provider(_row(activo=False), hasher).authenticate("socio.uno", "clave-correcta")

    assert result.status == "invalid"
    assert hasher.verify_calls == [("hash-real", "clave-correcta")]  # pragma: allowlist secret


def test_authenticate_sujeto_estable_y_deterministico(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # El subject es str(id_usuario) y NO cambia entre accesos del mismo usuario:
    # fija el contrato de continuidad de identidad (estudios, adjuntos y auditoria
    # referencian a este subject y no deben volver a romperse con otro cambio).
    monkeypatch.setattr(
        UsuarioRepository, "find_by_username", staticmethod(lambda username: _row())
    )
    provider = _provider(_row(), _FakeHasher())

    first = provider.authenticate("socio.uno", "clave-correcta")
    second = provider.authenticate("socio.uno", "clave-correcta")

    assert first.user is not None and second.user is not None
    assert first.user.subject == second.user.subject == str(ID_USUARIO)


def test_authenticate_marca_debe_cambiar_clave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        UsuarioRepository,
        "find_by_username",
        staticmethod(lambda username: _row(debe_cambiar_clave=True)),
    )
    result = _provider(_row(debe_cambiar_clave=True), _FakeHasher()).authenticate(
        "socio.uno", "clave-correcta"
    )

    assert result.status == "authenticated"
    assert result.must_change_password is True


def test_authenticate_base_caida_devuelve_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def _explode(username: str) -> dict[str, object] | None:
        raise DatabaseAppError("boom", operation="usuario.find_by_username")

    monkeypatch.setattr(UsuarioRepository, "find_by_username", staticmethod(_explode))
    result = _provider(None, _FakeHasher()).authenticate("socio.uno", "clave-correcta")

    assert result.status == "unavailable"
    assert result.user is None


def test_authenticate_resuelve_advisor_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        UsuarioRepository,
        "find_by_username",
        staticmethod(lambda username: _row(id_asesor=ID_ASESOR)),
    )
    result = _provider(_row(id_asesor=ID_ASESOR), _FakeHasher()).authenticate(
        "socio.uno", "clave-correcta"
    )

    assert result.user is not None
    assert result.user.advisor_id == ID_ASESOR


def test_authenticate_rol_tecnico_entra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        UsuarioRepository,
        "find_by_username",
        staticmethod(lambda username: _row(rol="tester")),
    )
    result = _provider(_row(rol="tester"), _FakeHasher()).authenticate(
        "socio.uno", "clave-correcta"
    )

    assert result.status == "authenticated"
    assert result.user is not None
    assert result.user.role == "tester"
