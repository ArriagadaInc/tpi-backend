"""Autenticacion DEV contra ``tpi.usuarios`` (CRM-USUARIOS-2-MODULO).

Reemplaza a ``SimpleDevAuth`` en la aplicacion: se entra solo con usuario y clave, y
la clave se verifica contra la huella Argon2id guardada en ``tpi.usuarios``. Nunca
retiene claves ni huellas fuera de la consulta. Si la base no responde, devuelve
``unavailable`` (nadie entra); un usuario inactivo o desconocido devuelve ``invalid``
sin revelar cual de los dos casos es.

Identidad (``subject``): antes ``SimpleDevAuth`` tomaba el ``subject`` de la
configuracion de usuarios (``AUTH_USERS_JSON``); ahora es ``str(id_usuario)`` (el
UUID de ``tpi.usuarios``). Es un identificador estable y unico por usuario, pero
cambia respecto del ``subject`` historico de la configuracion. La continuidad de los
datos que ya referenciaban al ``subject`` anterior (estudios sin lead, adjuntos y
auditoria de los no Socios) queda declarada como impacto de la migracion a la
autenticacion por base de datos y requiere la aceptacion del humano en el despliegue
(ver ``docs/BITACORA.md`` y ``docs/database/04_MIGRATIONS.md``).
"""

from __future__ import annotations

from typing import cast
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.auth.provider import AuthProvider
from app.database.errors import DatabaseAppError
from app.repositories.usuario_repository import UsuarioRepository

# Clave de relleno para igualar el costo de verificacion de los usuarios inexistentes.
# No es una credencial real y nunca se usa para autenticar.
# pragma: allowlist nextline secret
_DUMMY_PASSWORD = "tpi-dummy-password-for-timing-equalization"  # noqa: S105


class DatabaseAuthProvider(AuthProvider):
    """Verifica credenciales contra ``tpi.usuarios`` con Argon2id."""

    def __init__(self, hasher: PasswordHasher | None = None) -> None:
        self._hasher = hasher or PasswordHasher()
        self._dummy_hash: str | None = None

    def authenticate(self, username: str, password: str) -> AuthenticationResult:
        normalized = username.strip().casefold()
        try:
            row = UsuarioRepository.find_by_username(normalized)
        except DatabaseAppError:
            return AuthenticationResult(status="unavailable")

        if row is None:
            self._verify_dummy(password)
            return AuthenticationResult(status="invalid")

        try:
            is_valid = self._hasher.verify(row["password_hash"], password)
        except (InvalidHashError, VerificationError):
            return AuthenticationResult(status="invalid")

        if not is_valid:
            return AuthenticationResult(status="invalid")

        # Se verifica el hash TAMBIEN para los usuarios inactivos (y antes de mirar
        # ``activo``) para no distinguirlos de un usuario inexistente por el tiempo
        # de respuesta (canal lateral de enumeracion).
        if not row["activo"]:
            return AuthenticationResult(status="invalid")

        user = AuthenticatedUser(
            subject=str(row["id_usuario"]),
            username=row["usuario"],
            display_name=row["nombre"],
            role=cast(UserRole, row["rol"]),
            advisor_id=_parse_uuid(row.get("id_asesor")),
        )
        return AuthenticationResult(
            status="authenticated",
            user=user,
            must_change_password=bool(row["debe_cambiar_clave"]),
            session_version=_session_version(row.get("updated_at")),
        )

    def _verify_dummy(self, password: str) -> None:
        """Consume el mismo costo Argon2id que una verificacion real (usuario ausente)."""
        try:
            self._hasher.verify(self._ensure_dummy_hash(), password)
        except (InvalidHashError, VerificationError):
            pass

    def _ensure_dummy_hash(self) -> str:
        if self._dummy_hash is None:
            self._dummy_hash = self._hasher.hash(_DUMMY_PASSWORD)
        return self._dummy_hash


def _parse_uuid(value: object) -> UUID | None:
    if value is None:
        return None
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def _session_version(value: object) -> str:
    """Version de sesion derivada de ``updated_at`` (ISO, sin secretos).

    Debe coincidir con la que ``UsuarioRepository.session_state`` expone para la
    misma fila: el guard de sesion compara ambas en cada peticion y cierra la sesion
    cuando la clave o el perfil cambiaron despues del login.
    """
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return str(value.isoformat())
    return str(value)
