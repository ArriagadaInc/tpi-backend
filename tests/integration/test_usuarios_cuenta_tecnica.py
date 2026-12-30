"""Integracion PostgreSQL del perfil Cuenta tecnica (CRM-PROD-AJUSTES-B-2, AC-3).

Verifica contra la base real que:

- al crear una Cuenta tecnica (``asesor_rol=None``) no se crea fila en
  ``tpi.asesores`` y ``tpi.usuarios.id_asesor`` queda NULL;
- al cambiar un usuario con cartera a Cuenta tecnica se desactiva su asesor previo
  (``estado_disponibilidad='inactivo'``) y ``id_asesor`` queda NULL, de modo que no
  aparece en ``get_responsables`` (selector de /agenda ni asignacion de leads).

Se omite si la base de datos no esta disponible.
"""

from __future__ import annotations

from typing import cast
from uuid import uuid4

import pytest

from app.auth.models import AuthenticatedUser, UserRole
from app.database.connection import get_db_connection
from app.database.healthcheck import full_health_check
from app.repositories.agenda_repository import AgendaRepository
from app.repositories.usuario_repository import UsuarioRepository

pytestmark = pytest.mark.integration


@pytest.fixture(scope="session", autouse=True)
def verify_database() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integración")


def _actor() -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=f"subject-ceo-{uuid4().hex[:6]}",
        username="ceo@example.com",
        display_name="User ceo",
        role=cast(UserRole, "ceo"),
    )


def _usuario_con_asesor(nombre: str) -> tuple[str, str]:
    """Crea un Coordinador (con asesor que atiende reuniones) y devuelve (id_usuario, id_asesor)."""
    username = f"coord.{uuid4().hex[:8]}"
    row = UsuarioRepository.create_user(
        usuario=username,
        nombre=nombre,
        rol="coordinator",
        password_hash="huella-ficticia",  # pragma: allowlist secret
        asesor_rol="asesor",
        atiende_reuniones=True,
        link_asesor=True,
        actor=_actor(),
    )
    return str(row["id_usuario"]), str(row["id_asesor"])


def _limpiar(id_usuario: str, id_asesor: str | None) -> None:
    with get_db_connection(operation="usuarios.integration.cleanup") as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM tpi.auditoria WHERE id_usuario = %s", (id_usuario,))
            cur.execute("DELETE FROM tpi.usuarios WHERE id_usuario = %s", (id_usuario,))
            if id_asesor:
                cur.execute("DELETE FROM tpi.asesores WHERE id_asesor = %s", (id_asesor,))
            conn.commit()


def _asesor_estado(id_asesor: str) -> str | None:
    with get_db_connection(operation="usuarios.integration.asesor_estado") as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT estado_disponibilidad FROM tpi.asesores WHERE id_asesor = %s",
                (id_asesor,),
            )
            row = cur.fetchone()
            return str(row["estado_disponibilidad"]) if row else None


def test_create_cuenta_tecnica_no_crea_asesor() -> None:
    username = f"cto.{uuid4().hex[:8]}"
    row = UsuarioRepository.create_user(
        usuario=username,
        nombre="Cuenta Tecnica",
        rol="cto",
        password_hash="huella-ficticia",  # pragma: allowlist secret
        asesor_rol=None,
        atiende_reuniones=False,
        link_asesor=False,
        actor=_actor(),
    )
    id_usuario = str(row["id_usuario"])
    try:
        assert row["id_asesor"] is None
        with get_db_connection(operation="usuarios.integration.assert_sin_asesor") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id_asesor FROM tpi.usuarios WHERE id_usuario = %s", (id_usuario,)
                )
                assert cur.fetchone()["id_asesor"] is None
    finally:
        _limpiar(id_usuario, None)


def test_change_profile_a_cuenta_tecnica_desactiva_asesor() -> None:
    nombre = f"Coord CT {uuid4().hex[:6]}"
    id_usuario, id_asesor = _usuario_con_asesor(nombre)
    try:
        # El asesor empieza activo y aparece como responsable.
        assert _asesor_estado(id_asesor) == "activo"
        responsables = {str(r["id_asesor"]) for r in AgendaRepository.get_responsables()}
        assert id_asesor in responsables

        UsuarioRepository.change_profile(
            id_usuario,
            rol="cto",
            asesor_rol=None,
            atiende_reuniones=False,
            link_asesor=False,
            actor=_actor(),
        )

        assert _asesor_estado(id_asesor) == "inactivo"
        with get_db_connection(operation="usuarios.integration.assert_id_null") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id_asesor, rol FROM tpi.usuarios WHERE id_usuario = %s",
                    (id_usuario,),
                )
                fila = cur.fetchone()
                assert fila["rol"] == "cto"
                assert fila["id_asesor"] is None
        # Ya no aparece en el selector de responsables (ni en asignacion de leads).
        responsables = {str(r["id_asesor"]) for r in AgendaRepository.get_responsables()}
        assert id_asesor not in responsables
    finally:
        _limpiar(id_usuario, id_asesor)
