"""Pruebas del repositorio de usuarios con conexion simulada.

CRM-USUARIOS-2-MODULO. Cubre el SQL, la transaccion y, sobre todo, que los errores
de dominio (``UsuarioNotFoundError``/``UsuarioConflictError``) salen SIN ser
re-empaquetados como ``DatabaseAppError`` por ``get_db_connection``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from psycopg.errors import UniqueViolation

from app.auth.models import AuthenticatedUser
from app.models.usuario import UsuarioConflictError, UsuarioNotFoundError, UsuarioValidationError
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


def test_session_state_usuario_activo_devuelve_estado() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = {
            "activo": True,
            "rol": "advisor",
            "debe_cambiar_clave": False,
            "nombre": "Runner Uno",
            "id_asesor": ID_ASESOR,
        }

        result = UsuarioRepository.session_state("runner")

    assert result is not None
    assert result["activo"] is True
    assert result["rol"] == "advisor"


def test_session_state_usuario_inactivo_devuelve_activo_false() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = {
            "activo": False,
            "rol": "advisor",
            "debe_cambiar_clave": False,
            "nombre": "Runner Uno",
            "id_asesor": ID_ASESOR,
        }

        result = UsuarioRepository.session_state("runner")

    assert result is not None
    assert result["activo"] is False


def test_session_state_usuario_inexistente_devuelve_none() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = None

        assert UsuarioRepository.session_state("nadie") is None


def test_session_state_serializa_updated_at_a_iso() -> None:
    now = datetime(2026, 12, 15, 20, 0, 0, tzinfo=UTC)
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        cur = _cursor(gdb.return_value.__enter__.return_value)
        cur.fetchone.return_value = {
            "activo": True,
            "rol": "advisor",
            "debe_cambiar_clave": False,
            "nombre": "Runner Uno",
            "id_asesor": ID_ASESOR,
            "updated_at": now,
        }

        result = UsuarioRepository.session_state("runner")

    assert result["updated_at"] == now.isoformat()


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


def test_set_activo_baja_ya_inactivo_no_audita() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = _row(activo=False)

        result = UsuarioRepository.set_activo(ID_USUARIO, activo=False, actor=_actor())

    assert result["activo"] is False
    # Solo el FOR UPDATE: sin UPDATE ni auditoria (idempotencia).
    assert cur.execute.call_count == 1


def test_set_activo_reactivar_ya_activo_no_audita() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = _row(activo=True)

        result = UsuarioRepository.set_activo(ID_USUARIO, activo=True, actor=_actor())

    assert result["activo"] is True
    assert cur.execute.call_count == 1


def test_set_activo_ultima_baja_socio_se_bloquea() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = _row(rol="ceo")
        cur.fetchall.return_value = [{"id_usuario": ID_USUARIO}]  # solo un Socio activo

        with pytest.raises(UsuarioValidationError):
            UsuarioRepository.set_activo(ID_USUARIO, activo=False, actor=_actor())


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


def test_change_profile_ultimo_socio_se_bloquea() -> None:
    # AC-6: la regla del "ultimo Socio activo" se comprueba DENTRO de la transaccion
    # de change_profile (con FOR UPDATE), igual que en la baja.
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = _row(rol="ceo")
        cur.fetchall.return_value = [{"id_usuario": ID_USUARIO}]

        with pytest.raises(UsuarioValidationError):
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


def test_change_profile_usuario_inactivo_conserva_asesor_inactivo() -> None:
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = _row(activo=False)

        UsuarioRepository.change_profile(
            ID_USUARIO,
            rol="coordinator",
            asesor_rol="asesor",
            atiende_reuniones=True,
            link_asesor=True,
            actor=_actor(),
        )

    # El UPDATE del asesor debe conservar estado_disponibilidad='inactivo' (no 'activo')
    # para que un usuario dado de baja no vuelva a recibir cartera.
    asesor_update = cur.execute.call_args_list[1]
    assert "estado_disponibilidad = %s" in asesor_update.args[0]
    assert asesor_update.args[1][2] == "inactivo"


def test_create_user_cuenta_tecnica_sin_asesor() -> None:
    # CRM-PROD-AJUSTES-B-2 (AC-3): al crear una Cuenta tecnica no se crea asesor y
    # ``id_asesor`` queda NULL (no aparece en responsables ni recibe leads).
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.side_effect = [
            {"existe": False},  # _ensure_username_available
            {
                "id_usuario": ID_USUARIO,
                "usuario": "cto.uno",
                "nombre": "Cuenta Uno",
                "rol": "cto",
                "id_asesor": None,
                "activo": True,
                "debe_cambiar_clave": True,
                "created_at": None,
            },  # INSERT RETURNING
        ]

        result = UsuarioRepository.create_user(
            usuario="cto.uno",
            nombre="Cuenta Uno",
            rol="cto",
            password_hash="hash",  # pragma: allowlist secret
            asesor_rol=None,
            atiende_reuniones=False,
            link_asesor=False,
            actor=_actor(),
        )

    assert result["id_asesor"] is None
    # check de usuario + alta de usuario + auditoria (sin alta de asesor).
    assert cur.execute.call_count == 3
    insert = cur.execute.call_args_list[1]
    assert insert.args[1][4] is None  # id_asesor NULL en tpi.usuarios


def test_change_profile_a_cuenta_tecnica_desactiva_asesor() -> None:
    # CRM-PROD-AJUSTES-B-2 (AC-3): al pasar a Cuenta tecnica se desactiva el asesor
    # previo y ``id_asesor`` queda NULL en tpi.usuarios.
    with patch("app.repositories.usuario_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = _cursor(conn)
        cur.fetchone.return_value = _row()

        result = UsuarioRepository.change_profile(
            ID_USUARIO,
            rol="cto",
            asesor_rol=None,
            atiende_reuniones=False,
            link_asesor=False,
            actor=_actor(),
        )

    assert result["rol"] == "cto"
    # FOR UPDATE + UPDATE asesor (inactivo) + UPDATE usuario + auditoria.
    assert cur.execute.call_count == 4
    asesor_update = cur.execute.call_args_list[1]
    assert "estado_disponibilidad = 'inactivo'" in asesor_update.args[0]
    usuario_update = cur.execute.call_args_list[2]
    assert usuario_update.args[1][1] is None  # id_asesor NULL en tpi.usuarios
