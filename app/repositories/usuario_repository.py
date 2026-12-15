"""Acceso a datos del modulo de usuarios (``tpi.usuarios`` y ``tpi.asesores``).

CRM-USUARIOS-2-MODULO. Todas las escrituras son transaccionales y registran su
evento de auditoria en ``tpi.auditoria`` (append-only, ``tabla_afectada =
'tpi.usuarios'``). Nunca se borra un usuario: la baja es ``activo = false`` y la
desactivacion de su asesor en ``tpi.asesores`` (sin ``DELETE``). Los hashes de
clave nunca se devuelven fuera de la consulta de autenticacion.
"""

from __future__ import annotations

import json
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation

from app.auth.models import AuthenticatedUser
from app.database.connection import get_db_connection
from app.models.usuario import (
    ACCION_ALTA,
    ACCION_BAJA,
    ACCION_CAMBIO_CLAVE,
    ACCION_CAMBIO_PERFIL,
    ACCION_REACTIVACION,
    ACCION_RESTABLECER_CLAVE,
    SOCIO_ROLES,
    TABLA_AFECTADA,
    UsuarioConflictError,
    UsuarioNotFoundError,
    UsuarioValidationError,
)

_SELECT_USUARIO = """
    SELECT id_usuario, usuario, nombre, password_hash, rol, id_asesor, activo,
           debe_cambiar_clave, creado_por, created_at, updated_at
    FROM tpi.usuarios
"""

_DOMAIN_ERRORS = (UsuarioNotFoundError, UsuarioConflictError, UsuarioValidationError)


def _session_version(value: Any) -> str:
    """Version de sesion derivada de ``updated_at`` (sin secretos, comparable).

    ``updated_at`` cambia en cada escritura de la fila (clave, perfil, baja), de modo
    que una sesion abierta antes de un cambio de clave o de perfil deja de coincidir y
    el guard de sesion la invalida (CRM-USUARIOS-3, AC-1). Se serializa como ISO para
    poder guardarla en la cookie de sesion y compararla con la de cada peticion.
    """
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return str(value.isoformat())
    return str(value)


@contextmanager
def _usuario_tx(operation: str) -> Generator[Any, None, None]:
    """Transaccion del modulo que conserva los errores de dominio.

    ``get_db_connection`` re-empaqueta cualquier excepcion como ``DatabaseAppError``.
    Para que el servicio pueda distinguir ``UsuarioNotFoundError``,
    ``UsuarioConflictError`` y ``UsuarioValidationError``, los capturamos aqui, los
    guardamos y los re-lanzamos FUERA del contexto del pool (mismo patron que
    ``agenda_repository._agenda_tx``).
    """
    error: Exception | None = None
    try:
        with get_db_connection(operation=operation) as conn:
            try:
                with conn.cursor() as cur:
                    yield cur
                conn.commit()
            except _DOMAIN_ERRORS as exc:
                conn.rollback()
                error = exc
            except UniqueViolation:
                conn.rollback()
                error = UsuarioConflictError(
                    "Ya existe un usuario o un asesor con ese nombre o identificador."
                )
            except (ForeignKeyViolation, CheckViolation):
                conn.rollback()
                error = UsuarioValidationError("Los datos del usuario no son validos.")
            except Exception:
                conn.rollback()
                raise
    except Exception:
        if error is None:
            raise
    if error is not None:
        raise error


class UsuarioRepository:
    """Repositorio del modulo de usuarios (solo ``tpi.usuarios`` y ``tpi.asesores``)."""

    @staticmethod
    def find_by_username(username: str) -> dict[str, Any] | None:
        query = _SELECT_USUARIO + " WHERE lower(usuario) = lower(%s) LIMIT 1"
        with get_db_connection(operation="usuario.find_by_username") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (username.strip(),))
                row = cur.fetchone()
                return dict(row) if row else None

    @staticmethod
    def find_by_id(id_usuario: UUID | str) -> dict[str, Any] | None:
        query = _SELECT_USUARIO + " WHERE id_usuario = %s LIMIT 1"
        with get_db_connection(operation="usuario.find_by_id") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_usuario),))
                row = cur.fetchone()
                return dict(row) if row else None

    @staticmethod
    def list_all() -> list[dict[str, Any]]:
        query = """
            SELECT id_usuario, usuario, nombre, rol, id_asesor, activo,
                   debe_cambiar_clave, creado_por, created_at, updated_at
            FROM tpi.usuarios
            ORDER BY lower(usuario), id_usuario
        """
        with get_db_connection(operation="usuario.list_all") as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                return [dict(row) for row in cur.fetchall()]

    @staticmethod
    def session_state(username: str) -> dict[str, Any] | None:
        """Estado vigente del usuario para el guard de sesion (sin el hash).

        Devuelve ``activo``, ``rol``, ``debe_cambiar_clave``, ``nombre`` e
        ``id_asesor``, o ``None`` si el usuario no existe. La ausencia de fila no
        se confunde con una baja: como la baja no borra nada, un usuario inexistente
        devuelve ``None`` y el guard decide aparte como tratarlo.
        """
        query = """
            SELECT activo, rol, debe_cambiar_clave, nombre, id_asesor, updated_at
            FROM tpi.usuarios
            WHERE lower(usuario) = lower(%s)
            LIMIT 1
        """
        with get_db_connection(operation="usuario.session_state") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (username.strip(),))
                row = cur.fetchone()
                if row is None:
                    return None
                result = dict(row)
                result["updated_at"] = _session_version(result.get("updated_at"))
                return result

    @staticmethod
    def count_active_socios() -> int:
        query = """
            SELECT COUNT(*) AS n
            FROM tpi.usuarios
            WHERE rol IN ('ceo', 'cto') AND activo = TRUE
        """
        with get_db_connection(operation="usuario.count_active_socios") as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                row = cur.fetchone()
                return int(row["n"]) if row else 0

    @staticmethod
    def portfolio_counts(id_asesor: UUID | str | None) -> dict[str, int]:
        """Leads y reuniones a cargo del asesor enlazado (0/0 si no hay enlace)."""
        if id_asesor is None:
            return {"leads": 0, "reuniones": 0}
        with get_db_connection(operation="usuario.portfolio_counts") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        (SELECT COUNT(*) FROM tpi.asignaciones
                         WHERE id_asesor = %s AND estado_asignacion = 'activa') AS leads,
                        (SELECT COUNT(*) FROM tpi.citas
                         WHERE id_asesor = %s AND estado_cita = 'agendada') AS reuniones
                    """,
                    (str(id_asesor), str(id_asesor)),
                )
                row = cur.fetchone()
                return {
                    "leads": int(row["leads"]) if row else 0,
                    "reuniones": int(row["reuniones"]) if row else 0,
                }

    @staticmethod
    def create_user(
        *,
        usuario: str,
        nombre: str,
        rol: str,
        password_hash: str,
        asesor_rol: str | None,
        atiende_reuniones: bool,
        link_asesor: bool,
        actor: AuthenticatedUser,
    ) -> dict[str, Any]:
        """Alta de usuario (+ asesor de cartera si corresponde) en una transaccion."""
        with _usuario_tx("usuario.create_user") as cur:
            _ensure_username_available(cur, usuario)
            id_asesor = None
            if asesor_rol is not None:
                id_asesor = _create_asesor(cur, nombre, asesor_rol, atiende_reuniones)
            cur.execute(
                """
                INSERT INTO tpi.usuarios
                    (usuario, nombre, password_hash, rol, id_asesor, activo,
                     debe_cambiar_clave, creado_por)
                VALUES (%s, %s, %s, %s, %s, TRUE, TRUE, %s)
                RETURNING id_usuario, usuario, nombre, rol, id_asesor, activo,
                          debe_cambiar_clave, created_at
                """,
                (
                    usuario,
                    nombre,
                    password_hash,
                    rol,
                    str(id_asesor) if link_asesor and id_asesor is not None else None,
                    actor.subject.strip(),
                ),
            )
            row = dict(cur.fetchone())
            _insert_audit(
                cur,
                accion=ACCION_ALTA,
                actor=actor,
                id_usuario=row["id_usuario"],
                usuario=row["usuario"],
                detalle_extra={"rol": rol},
            )
        return row

    @staticmethod
    def set_activo(
        id_usuario: UUID | str,
        *,
        activo: bool,
        actor: AuthenticatedUser,
    ) -> dict[str, Any]:
        """Baja o reactivacion (sin borrar) + desactivacion/activacion del asesor."""
        accion = ACCION_REACTIVACION if activo else ACCION_BAJA
        with _usuario_tx("usuario.set_activo") as cur:
            cur.execute(
                _SELECT_USUARIO + " WHERE id_usuario = %s FOR UPDATE",
                (str(id_usuario),),
            )
            row = cur.fetchone()
            if row is None:
                raise UsuarioNotFoundError("No encontramos el usuario solicitado.")

            if bool(row["activo"]) == activo:
                # Sin cambio: no se toca nada ni se registra auditoria (idempotencia).
                return {
                    "id_usuario": str(row["id_usuario"]),
                    "usuario": row["usuario"],
                    "activo": activo,
                }

            if not activo and row["rol"] in SOCIO_ROLES:
                _ensure_active_socio_remaining(cur)

            cur.execute(
                """
                UPDATE tpi.usuarios
                SET activo = %s, updated_at = now()
                WHERE id_usuario = %s
                """,
                (activo, str(id_usuario)),
            )
            if row["id_asesor"] is not None:
                cur.execute(
                    """
                    UPDATE tpi.asesores
                    SET estado_disponibilidad = %s
                    WHERE id_asesor = %s
                    """,
                    ("activo" if activo else "inactivo", str(row["id_asesor"])),
                )
            _insert_audit(
                cur,
                accion=accion,
                actor=actor,
                id_usuario=row["id_usuario"],
                usuario=row["usuario"],
                detalle_extra={"activo": activo},
            )
        return {
            "id_usuario": str(row["id_usuario"]),
            "usuario": row["usuario"],
            "activo": activo,
        }

    @staticmethod
    def change_profile(
        id_usuario: UUID | str,
        *,
        rol: str,
        asesor_rol: str | None,
        atiende_reuniones: bool,
        link_asesor: bool,
        actor: AuthenticatedUser,
    ) -> dict[str, Any]:
        """Cambia el rol del usuario y deja su asesor coherente con el nuevo perfil."""
        with _usuario_tx("usuario.change_profile") as cur:
            cur.execute(
                _SELECT_USUARIO + " WHERE id_usuario = %s FOR UPDATE",
                (str(id_usuario),),
            )
            row = cur.fetchone()
            if row is None:
                raise UsuarioNotFoundError("No encontramos el usuario solicitado.")
            rol_anterior = row["rol"]
            if rol_anterior in SOCIO_ROLES and rol not in SOCIO_ROLES:
                # La regla del "ultimo Socio activo" se valida DENTRO de la transaccion
                # (con bloqueo) tambien al cambiar el perfil (AC-6), igual que en la baja.
                _ensure_active_socio_remaining(cur)

            id_asesor = row["id_asesor"]
            if asesor_rol is not None:
                if id_asesor is not None:
                    # Un usuario dado de baja conserva su asesor inactivo: cambiar el
                    # perfil no debe devolverlo a 'activo' y reabrirle la cartera.
                    disponibilidad = "activo" if row["activo"] else "inactivo"
                    cur.execute(
                        """
                        UPDATE tpi.asesores
                        SET rol = %s, atiende_reuniones = %s,
                            estado_disponibilidad = %s
                        WHERE id_asesor = %s
                        """,
                        (asesor_rol, atiende_reuniones, disponibilidad, str(id_asesor)),
                    )
                else:
                    id_asesor = _create_asesor(cur, row["nombre"], asesor_rol, atiende_reuniones)
            elif id_asesor is not None:
                # Pasa a un perfil sin cartera: desactiva el asesor para que no reciba
                # leads ni reuniones.
                cur.execute(
                    """
                    UPDATE tpi.asesores SET estado_disponibilidad = 'inactivo'
                    WHERE id_asesor = %s
                    """,
                    (str(id_asesor),),
                )
                id_asesor = None

            cur.execute(
                """
                UPDATE tpi.usuarios
                SET rol = %s, id_asesor = %s, updated_at = now()
                WHERE id_usuario = %s
                """,
                (
                    rol,
                    str(id_asesor) if link_asesor and id_asesor is not None else None,
                    str(row["id_usuario"]),
                ),
            )
            _insert_audit(
                cur,
                accion=ACCION_CAMBIO_PERFIL,
                actor=actor,
                id_usuario=row["id_usuario"],
                usuario=row["usuario"],
                detalle_extra={"rol_anterior": rol_anterior, "rol_nuevo": rol},
            )
        return {
            "id_usuario": str(row["id_usuario"]),
            "usuario": row["usuario"],
            "rol": rol,
        }

    @staticmethod
    def set_password(
        id_usuario: UUID | str,
        *,
        password_hash: str,
        actor: AuthenticatedUser,
        own: bool,
    ) -> dict[str, Any]:
        """Restablece la clave (Socio) o cambia la propia; marca ``debe_cambiar_clave``."""
        accion = ACCION_CAMBIO_CLAVE if own else ACCION_RESTABLECER_CLAVE
        with _usuario_tx("usuario.set_password") as cur:
            cur.execute(
                _SELECT_USUARIO + " WHERE id_usuario = %s FOR UPDATE",
                (str(id_usuario),),
            )
            row = cur.fetchone()
            if row is None:
                raise UsuarioNotFoundError("No encontramos el usuario solicitado.")
            cur.execute(
                """
                UPDATE tpi.usuarios
                SET password_hash = %s, debe_cambiar_clave = %s, updated_at = now()
                WHERE id_usuario = %s
                RETURNING updated_at
                """,
                (password_hash, not own, str(id_usuario)),
            )
            updated = cur.fetchone()
            _insert_audit(
                cur,
                accion=accion,
                actor=actor,
                id_usuario=row["id_usuario"],
                usuario=row["usuario"],
                detalle_extra={"debe_cambiar_clave": not own},
            )
        return {
            "id_usuario": str(row["id_usuario"]),
            "usuario": row["usuario"],
            "updated_at": _session_version(updated["updated_at"] if updated else None),
        }


def _ensure_username_available(cur: Any, usuario: str) -> None:
    cur.execute(
        "SELECT EXISTS (SELECT 1 FROM tpi.usuarios WHERE lower(usuario) = lower(%s)) AS existe",
        (usuario.strip(),),
    )
    if cur.fetchone()["existe"]:
        raise UsuarioConflictError("Ya existe un usuario con ese identificador.")


def _ensure_active_socio_remaining(cur: Any) -> None:
    """Lanza error si la baja dejaria el CRM sin un Socio activo.

    Se ejecuta DENTRO de la transaccion de ``set_activo`` y bloquea con ``FOR UPDATE``
    las filas de los Socios activos: dos bajas concurrentes se serializan sobre el
    bloqueo y la segunda ve el estado ya confirmado de la primera, de modo que la
    comprobacion del "ultimo Socio" no queda en una transaccion separada.
    """
    cur.execute(
        "SELECT id_usuario FROM tpi.usuarios "
        "WHERE rol IN ('ceo', 'cto') AND activo = TRUE FOR UPDATE"
    )
    socios_activos = cur.fetchall()
    if len(socios_activos) <= 1:
        raise UsuarioValidationError("No puedes dejar el CRM sin un Socio activo.")


def _create_asesor(cur: Any, nombre: str, rol: str, atiende_reuniones: bool) -> Any:
    cur.execute(
        """
        INSERT INTO tpi.asesores
            (nombre, rol, estado_disponibilidad, carga_activa, atiende_reuniones)
        VALUES (%s, %s, 'activo', 0, %s)
        RETURNING id_asesor
        """,
        (nombre.strip(), rol, atiende_reuniones),
    )
    return cur.fetchone()["id_asesor"]


def _insert_audit(
    cur: Any,
    *,
    accion: str,
    actor: AuthenticatedUser,
    id_usuario: Any,
    usuario: str,
    detalle_extra: dict[str, Any] | None = None,
) -> None:
    detalle: dict[str, Any] = {
        "actor_subject": actor.subject.strip(),
        "actor_username": actor.username,
        "usuario": usuario,
        "id_usuario": str(id_usuario) if id_usuario is not None else None,
    }
    if detalle_extra:
        detalle.update(detalle_extra)
    cur.execute(
        """
        INSERT INTO tpi.auditoria
            (id_usuario, id_persona, id_lead, accion, tabla_afectada, detalle)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (None, None, None, accion, TABLA_AFECTADA, json.dumps(detalle)),
    )
