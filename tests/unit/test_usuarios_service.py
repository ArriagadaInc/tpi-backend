"""Pruebas del servicio de usuarios (reglas de negocio sin base de datos).

CRM-USUARIOS-2-MODULO. Ejercita los permisos de Socio, las reglas de alta/baja/
reactivacion, el cambio de perfil y las claves con un repositorio falso.
"""

from __future__ import annotations

from typing import Any, cast
from uuid import UUID

import pytest

from app.auth.models import AuthenticatedUser, UserRole
from app.models.usuario import (
    UsuarioCurrentPasswordError,
    UsuarioNotFoundError,
    UsuarioPermissionError,
    UsuarioValidationError,
)
from app.services.usuario_service import UsuarioService

ID_SOCIO = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
ID_RUNNER = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")


def _actor(role: str, username: str = "alguien") -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=f"subject-{username}",
        username=username,
        display_name=f"User {username}",
        role=cast(UserRole, role),
    )


class _FakeHasher:
    def hash(self, password: str) -> str:
        return f"hash:{password}"

    def verify(self, password_hash: str, password: str) -> bool:
        return password_hash == f"hash:{password}"


class FakeRepo:
    def __init__(self, rows: list[dict[str, Any]] | None = None) -> None:
        self.rows: dict[str, dict[str, Any]] = {str(r["id_usuario"]): r for r in (rows or [])}
        self.active_socios = 2
        self.portfolio = {"leads": 3, "reuniones": 1}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def list_all(self) -> list[dict[str, Any]]:
        return list(self.rows.values())

    def find_by_id(self, id_usuario: UUID | str) -> dict[str, Any] | None:
        return self.rows.get(str(id_usuario))

    def find_by_username(self, username: str) -> dict[str, Any] | None:
        for row in self.rows.values():
            if str(row.get("usuario", "")).casefold() == str(username).casefold():
                return row
        return None

    def session_state(self, username: str) -> dict[str, Any] | None:
        row = self.find_by_username(username)
        if row is None:
            return None
        return {
            "activo": bool(row.get("activo")),
            "rol": row.get("rol"),
            "debe_cambiar_clave": bool(row.get("debe_cambiar_clave")),
            "nombre": row.get("nombre"),
            "id_asesor": row.get("id_asesor"),
            "updated_at": row.get("updated_at", "v1"),
        }

    def count_active_socios(self) -> int:
        return self.active_socios

    def portfolio_counts(self, id_asesor: UUID | str | None) -> dict[str, int]:
        return dict(self.portfolio)

    def create_user(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("create_user", kwargs))
        return {"id_usuario": str(ID_RUNNER), "usuario": kwargs["usuario"]}

    def set_activo(
        self, id_usuario: UUID | str, *, activo: bool, actor: AuthenticatedUser
    ) -> dict[str, Any]:
        self.calls.append(("set_activo", {"id_usuario": str(id_usuario), "activo": activo}))
        return {"id_usuario": str(id_usuario), "activo": activo}

    def change_profile(self, id_usuario: UUID | str, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("change_profile", {"id_usuario": str(id_usuario), **kwargs}))
        return {"id_usuario": str(id_usuario)}

    def set_password(
        self, id_usuario: UUID | str, *, password_hash: str, actor: AuthenticatedUser, own: bool
    ) -> dict[str, Any]:
        self.calls.append(
            (
                "set_password",
                {"id_usuario": str(id_usuario), "password_hash": password_hash, "own": own},
            )
        )
        return {"id_usuario": str(id_usuario), "updated_at": "v2"}


def _row(
    id_usuario: UUID,
    *,
    usuario: str = "usuario",
    rol: str = "advisor",
    activo: bool = True,
    id_asesor: UUID | None = None,
    password_hash: str = "hash:actual",
) -> dict[str, Any]:
    return {
        "id_usuario": id_usuario,
        "usuario": usuario,
        "nombre": "Nombre",
        "rol": rol,
        "activo": activo,
        "id_asesor": id_asesor,
        "debe_cambiar_clave": False,
        "password_hash": password_hash,
        "updated_at": "v1",
    }


def _service(repo: FakeRepo) -> UsuarioService:
    return UsuarioService(repository=repo, hasher=_FakeHasher())


# ------------------------------------------------------------------ permisos


def test_list_users_solo_socio() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER)])
    assert _service(repo).list_users(_actor("ceo")) == [_row(ID_RUNNER)]

    with pytest.raises(UsuarioPermissionError):
        _service(repo).list_users(_actor("advisor"))


def test_create_user_solo_socio() -> None:
    repo = FakeRepo()
    with pytest.raises(UsuarioPermissionError):
        _service(repo).create_user(
            _actor("advisor"), nombre="X", usuario="x", perfil="runner", clave="1234567890"
        )


# --------------------------------------------------------------------- alta


@pytest.mark.parametrize(
    ("perfil", "rol", "asesor_rol", "atiende_reuniones", "link_asesor"),
    [
        ("socio", "ceo", "socio", True, True),
        ("coordinador", "coordinator", "asesor", True, True),
        ("runner", "advisor", "asesor", False, True),
        ("cuenta_tecnica", "cto", None, False, False),
    ],
)
def test_create_user_mapea_perfil_a_rol_y_asesor(
    perfil: str,
    rol: str,
    asesor_rol: str | None,
    atiende_reuniones: bool,
    link_asesor: bool,
) -> None:
    repo = FakeRepo()
    result = _service(repo).create_user(
        _actor("ceo"),
        nombre="Nombre Usuario",
        usuario="usuario.nuevo",
        perfil=perfil,
        clave="clave-larga-123",
    )

    assert result["usuario"] == "usuario.nuevo"
    call = repo.calls[0]
    assert call[0] == "create_user"
    kwargs = call[1]
    assert kwargs["rol"] == rol
    assert kwargs["asesor_rol"] == asesor_rol
    assert kwargs["atiende_reuniones"] is atiende_reuniones
    assert kwargs["link_asesor"] is link_asesor
    assert kwargs["password_hash"] == "hash:clave-larga-123"  # pragma: allowlist secret


def test_create_user_rechaza_perfil_invalido() -> None:
    repo = FakeRepo()
    with pytest.raises(UsuarioValidationError):
        _service(repo).create_user(
            _actor("ceo"), nombre="X", usuario="x", perfil="admin", clave="1234567890"
        )


def test_create_user_rechaza_clave_corta() -> None:
    repo = FakeRepo()
    with pytest.raises(UsuarioValidationError):
        _service(repo).create_user(
            _actor("ceo"), nombre="X", usuario="x", perfil="runner", clave="corta"
        )


def test_create_user_rechaza_campos_vacios() -> None:
    repo = FakeRepo()
    with pytest.raises(UsuarioValidationError):
        _service(repo).create_user(
            _actor("ceo"), nombre="  ", usuario="x", perfil="runner", clave="1234567890"
        )


# --------------------------------------------------------------- baja / reactivacion


def test_deactivate_no_se_puede_a_si_mismo() -> None:
    repo = FakeRepo(rows=[_row(ID_SOCIO, usuario="yo", rol="ceo")])
    with pytest.raises(UsuarioValidationError):
        _service(repo).deactivate(_actor("ceo", username="yo"), ID_SOCIO)


def test_deactivate_ultima_baja_se_valida_en_el_repositorio() -> None:
    # La regla del "ultimo Socio activo" se valida en la transaccion de set_activo
    # (con bloqueo), no en el servicio: el servicio delega y el repositorio decide.
    repo = FakeRepo(rows=[_row(ID_SOCIO, usuario="otro", rol="ceo")])
    repo.active_socios = 1
    _service(repo).deactivate(_actor("ceo"), ID_SOCIO)

    assert repo.calls[-1] == ("set_activo", {"id_usuario": str(ID_SOCIO), "activo": False})


def test_deactivate_llama_set_activo_false() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    _service(repo).deactivate(_actor("ceo"), ID_RUNNER)

    assert repo.calls[-1] == ("set_activo", {"id_usuario": str(ID_RUNNER), "activo": False})


def test_reactivate_llama_set_activo_true() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor", activo=False)])
    _service(repo).reactivate(_actor("ceo"), ID_RUNNER)

    assert repo.calls[-1] == ("set_activo", {"id_usuario": str(ID_RUNNER), "activo": True})


def test_deactivate_usuario_inexistente_404() -> None:
    repo = FakeRepo()
    with pytest.raises(UsuarioNotFoundError):
        _service(repo).deactivate(_actor("ceo"), ID_RUNNER)


# --------------------------------------------------------------- perfil / claves


def test_change_profile_rechaza_rol_tecnico() -> None:
    repo = FakeRepo(rows=[_row(ID_SOCIO, usuario="tester", rol="tester")])
    with pytest.raises(UsuarioValidationError):
        _service(repo).change_profile(_actor("ceo"), ID_SOCIO, "runner")


def test_change_profile_mapea_perfil() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    _service(repo).change_profile(_actor("ceo"), ID_RUNNER, "coordinador")

    call = repo.calls[-1]
    assert call[0] == "change_profile"
    assert call[1]["rol"] == "coordinator"
    assert call[1]["asesor_rol"] == "asesor"
    assert call[1]["atiende_reuniones"] is True
    assert call[1]["link_asesor"] is True


def test_change_profile_a_cuenta_tecnica_sin_asesor() -> None:
    # La Cuenta tecnica no tiene cartera: al cambiar de perfil se envia asesor_rol
    # None y link_asesor False para que el repositorio desactive el asesor previo.
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    _service(repo).change_profile(_actor("ceo"), ID_RUNNER, "cuenta_tecnica")

    call = repo.calls[-1]
    assert call[0] == "change_profile"
    assert call[1]["rol"] == "cto"
    assert call[1]["asesor_rol"] is None
    assert call[1]["atiende_reuniones"] is False
    assert call[1]["link_asesor"] is False


def test_change_profile_ultimo_socio_se_valida_en_el_repositorio() -> None:
    # La regla del "ultimo Socio activo" se valida DENTRO de la transaccion de
    # change_profile (con bloqueo), no en el servicio (AC-6): el servicio delega y el
    # repositorio decide al cambiar un Socio a un perfil no Socio.
    repo = FakeRepo(rows=[_row(ID_SOCIO, usuario="otro", rol="ceo")])
    repo.active_socios = 1
    result = _service(repo).change_profile(_actor("ceo"), ID_SOCIO, "runner")

    assert repo.calls[-1][0] == "change_profile"
    assert result["id_usuario"] == str(ID_SOCIO)


def test_change_profile_no_puede_cambiar_propio_perfil() -> None:
    repo = FakeRepo(rows=[_row(ID_SOCIO, usuario="yo", rol="ceo")])
    with pytest.raises(UsuarioValidationError):
        _service(repo).change_profile(_actor("ceo", username="yo"), ID_SOCIO, "runner")


def test_change_profile_rechaza_usuario_dado_de_baja() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor", activo=False)])
    with pytest.raises(UsuarioValidationError):
        _service(repo).change_profile(_actor("ceo"), ID_RUNNER, "coordinador")


def test_change_profile_mismo_perfil_no_llama_repositorio() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    result = _service(repo).change_profile(_actor("ceo"), ID_RUNNER, "runner")

    assert result["rol"] == "advisor"
    assert repo.calls == []


def test_reset_password_valida_longitud_y_hashea() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    _service(repo).reset_password(_actor("ceo"), ID_RUNNER, "nueva-clave-123")

    call = repo.calls[-1]
    assert call[0] == "set_password"
    assert call[1]["password_hash"] == "hash:nueva-clave-123"  # pragma: allowlist secret
    assert call[1]["own"] is False


def test_reset_password_rechaza_clave_corta() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    with pytest.raises(UsuarioValidationError):
        _service(repo).reset_password(_actor("ceo"), ID_RUNNER, "corta")


def test_change_own_password_verifica_actual_y_hashea() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    result = _service(repo).change_own_password(
        _actor("advisor", username="runner"),
        clave_actual="actual",
        clave="mi-clave-nueva",
        clave_repetida="mi-clave-nueva",
    )

    call = repo.calls[-1]
    assert call[0] == "set_password"
    assert call[1]["password_hash"] == "hash:mi-clave-nueva"  # pragma: allowlist secret
    assert call[1]["own"] is True
    assert result["updated_at"] == "v2"


def test_change_own_password_rechaza_clave_actual_incorrecta() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    with pytest.raises(UsuarioCurrentPasswordError):
        _service(repo).change_own_password(
            _actor("advisor", username="runner"),
            clave_actual="incorrecta",
            clave="mi-clave-nueva",
            clave_repetida="mi-clave-nueva",
        )
    assert repo.calls == []


def test_change_own_password_rechaza_claves_nuevas_distintas() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    with pytest.raises(UsuarioValidationError):
        _service(repo).change_own_password(
            _actor("advisor", username="runner"),
            clave_actual="actual",
            clave="mi-clave-nueva",
            clave_repetida="otra-distinta",
        )
    assert repo.calls == []


def test_change_own_password_rechaza_clave_corta() -> None:
    repo = FakeRepo(rows=[_row(ID_RUNNER, usuario="runner", rol="advisor")])
    with pytest.raises(UsuarioValidationError):
        _service(repo).change_own_password(
            _actor("advisor", username="runner"),
            clave_actual="actual",
            clave="corta",
            clave_repetida="corta",
        )
    assert repo.calls == []


def test_session_state_devuelve_estado_vigente() -> None:
    repo = FakeRepo(
        rows=[
            _row(ID_RUNNER, usuario="runner", rol="advisor"),
            _row(ID_SOCIO, usuario="inactivo", rol="advisor", activo=False),
        ]
    )
    assert _service(repo).session_state("runner")["activo"] is True
    assert _service(repo).session_state("inactivo")["activo"] is False
    assert _service(repo).session_state("nadie") is None
