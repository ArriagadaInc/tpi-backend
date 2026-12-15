"""Pruebas del repositorio de usuarios con conexion simulada.

CRM-USUARIOS-2-MODULO. Cubre el SQL, la transaccion y, sobre todo, que los errores
de dominio (``UsuarioNotFoundError``/``UsuarioConflictError``) salen SIN ser
re-empaquetados como ``DatabaseAppError`` por ``get_db_connection``.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from psycopg.errors import UniqueViolation

from app.auth.models import AuthenticatedUser
from app.models.usuario import UsuarioConflictError, UsuarioNotFoundError
from app.repositories.usuario_repository import UsuarioRepository

ID_USUARIO = UUID("11111111-1111-1111-1111-111111111111")
ID_ASESOR = UUID("22222222-2222-2222-2222-222222222222")


def _actor() -> AuthenticatedUser:
    return AuthenticatedUser(
        subject="subject-socio",
        username="socio",
        display_name="Socio",
        role="ceo",
    )


def _row(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id_usuario": ID_USUARIO,
        "usuario": "runner",
        "nombre": "Runner Uno",
        "password_hash": "hash",  # pragma: allowlist secret
        "rol": "advisor",
        "id_asesor": ID_ASESOR,
        "activo": True,
        "debe_cambiar_clave": False,
        "creado_por": "socio",
        "created_at": None,
        "updated_at": None,
    }
    base.update(overrides)
    return base


def _cursor(conn: MagicMock) -> MagicMock:
    return conn.cursor.return_value.__enter__.return_value


# ------------------------------------------------------------------- lecturas


def test_find_by_username_devuelve_fila() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = _row()

        result = UsuarioRepository.find_by_username("runner")

    assert result is not None
    assert result["usuario"] == "runner"


def test_find_by_username_sin_fila_devuelve_none() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = None

        assert UsuarioRepository.find_by_username("nadie") is None


def test_is_deactivated_usuario_activo_devuelve_false() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = {"activo": True}

        assert UsuarioRepository.is_deactivated("runner") is False


def test_is_deactivated_usuario_inactivo_devuelve_true() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = {"activo": False}

        assert UsuarioRepository.is_deactivated("runner") is True


def test_count_active_socios_devuelve_entero() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = {"n": 2}

        assert UsuarioRepository.count_active_socios() == 2


def test_portfolio_counts_sin_asesor_devuelve_ceros() -> None:
    assert UsuarioRepository.portfolio_counts(None) == {"leads": 0, "reuniones": 0}


# --------------------------------------------------------------- alta (escritura)


def test_create_user_inserta_y_audita() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.side_effect = [
            {"existe": False},  # _ensure_username_available
            {"id_asesor": ID_ASESOR},  # _create_asesor
            {
                "id_usuario": ID_USUARIO,
                "usuario": "runner",
                "nombre": "Runner Uno",
                "rol": "advisor",
                "id_asesor": ID_ASESOR,
                "activo": True,
                "debe_cambiar_clave": True,
                "created_at": None,
            },  # INSERT RETURNING
        ]

        result = UsuarioRepository.create_user(
            usuario="runner",
            nombre="Runner Uno",
            rol="advisor",
            password_hash="hash",  # pragma: allowlist secret
            asesor_rol="asesor",
            atiende_reuniones=False,
            link_asesor=True,
            actor=_actor(),
        )

    assert result["usuario"] == "runner"
    # Se ejecutaron: check de usuario, alta de asesor, alta de usuario y auditoria.
    assert cur.execute.call_count == 4


def test_create_user_usuario_duplicado_lanza_conflicto() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = {"existe": True}

        with pytest.raises(UsuarioConflictError):
            UsuarioRepository.create_user(
                usuario="runner",
                nombre="Runner Uno",
                rol="advisor",
                password_hash="hash",  # pragma: allowlist secret
                asesor_rol="asesor",
                atiende_reuniones=False,
                link_asesor=True,
                actor=_actor(),
            )


def test_create_user_unique_violation_se_traduce_a_conflicto() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.side_effect = [
            {"existe": False},
            UniqueViolation("duplicado"),
        ]

        with pytest.raises(UsuarioConflictError):
            UsuarioRepository.create_user(
                usuario="runner",
                nombre="Runner Uno",
                rol="advisor",
                password_hash="hash",  # pragma: allowlist secret
                asesor_rol="asesor",
                atiende_reuniones=False,
                link_asesor=True,
                actor=_actor(),
            )


# ------------------------------------------------- baja / reactivacion / claves


def test_set_activo_sin_fila_lanza_not_found_sin_envolver() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = None  # FOR UPDATE no encuentra la fila

        with pytest.raises(UsuarioNotFoundError):
            UsuarioRepository.set_activo(ID_USUARIO, activo=False, actor=_actor())


def test_set_activo_actualiza_y_desactiva_asesor() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = _row()

        result = UsuarioRepository.set_activo(ID_USUARIO, activo=False, actor=_actor())

    assert result["activo"] is False
    # FOR UPDATE + UPDATE usuario + UPDATE asesor + auditoria.
    assert cur.execute.call_count == 4


def test_set_password_sin_fila_lanza_not_found() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = None

        with pytest.raises(UsuarioNotFoundError):
            UsuarioRepository.set_password(
                ID_USUARIO,
                password_hash="hash",  # pragma: allowlist secret
                actor=_actor(),
                own=True,
            )


def test_change_profile_sin_fila_lanza_not_found() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = None

        with pytest.raises(UsuarioNotFoundError):
            UsuarioRepository.change_profile(
                ID_USUARIO,
                rol="coordinator",
                asesor_rol="asesor",
                atiende_reuniones=True,
                link_asesor=True,
                actor=_actor(),
            )


def test_find_by_id_devuelve_fila_y_none() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = _row()
        assert UsuarioRepository.find_by_id(ID_USUARIO) is not None

    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = None
        assert UsuarioRepository.find_by_id(ID_USUARIO) is None


def test_list_all_devuelve_lista() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchall.return_value = [_row()]

        result = UsuarioRepository.list_all()

    assert result == [_row()]


def test_is_deactivated_fila_inexistente_devuelve_false() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = None

        assert UsuarioRepository.is_deactivated("nadie") is False


def test_count_active_socios_sin_filas_devuelve_cero() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = None

        assert UsuarioRepository.count_active_socios() == 0


def test_portfolio_counts_con_asesor_devuelve_totales() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = {"leads": 4, "reuniones": 2}

        result = UsuarioRepository.portfolio_counts(ID_ASESOR)

    assert result == {"leads": 4, "reuniones": 2}


def test_set_password_actualiza_y_marca_debe_cambiar() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = _row()

        result = UsuarioRepository.set_password(
            ID_USUARIO,
            password_hash="hash",  # pragma: allowlist secret
            actor=_actor(),
            own=False,
        )

    assert result["usuario"] == "runner"
    # FOR UPDATE + UPDATE usuario + auditoria.
    assert cur.execute.call_count == 3


def test_change_profile_actualiza_asesor_existente() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = _row()

        result = UsuarioRepository.change_profile(
            ID_USUARIO,
            rol="coordinator",
            asesor_rol="asesor",
            atiende_reuniones=True,
            link_asesor=True,
            actor=_actor(),
        )

    assert result["rol"] == "coordinator"
    # FOR UPDATE + UPDATE asesor + UPDATE usuario + auditoria.
    assert cur.execute.call_count == 4


def test_change_profile_crea_asesor_si_no_tenia() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.side_effect = [
            _row(id_asesor=None),  # FOR UPDATE
            {"id_asesor": ID_ASESOR},  # _create_asesor
        ]

        UsuarioRepository.change_profile(
            ID_USUARIO,
            rol="coordinator",
            asesor_rol="asesor",
            atiende_reuniones=True,
            link_asesor=True,
            actor=_actor(),
        )

    # FOR UPDATE + INSERT asesor + UPDATE usuario + auditoria.
    assert cur.execute.call_count == 4
