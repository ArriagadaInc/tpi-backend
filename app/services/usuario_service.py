"""Servicio del modulo de usuarios del CRM (CRM-USUARIOS-2-MODULO).

Orquesta las reglas de negocio de altas, bajas, reactivaciones, cambio de perfil y
claves, y delega la persistencia transaccional (y la auditoria) en
``UsuarioRepository``. Solo los Socios (ceo/cto) administran usuarios; cualquier
usuario autenticado puede cambiar su propia clave.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.auth.models import AuthenticatedUser, is_superuser
from app.models.usuario import (
    MIN_PASSWORD_LENGTH,
    PROFILE_ASESOR,
    PROFILE_LABELS,
    PROFILE_TO_ROLE,
    UsuarioCurrentPasswordError,
    UsuarioNotFoundError,
    UsuarioPermissionError,
    UsuarioValidationError,
    is_business_role,
    normalize_profile,
    profile_for_role,
)
from app.repositories.usuario_repository import UsuarioRepository


class UsuarioService:
    """Reglas de negocio del modulo de usuarios."""

    def __init__(
        self,
        repository: type[UsuarioRepository] | None = None,
        hasher: PasswordHasher | None = None,
    ) -> None:
        self._repository = repository or UsuarioRepository
        self._hasher = hasher or PasswordHasher()

    # ------------------------------------------------------------------ lectura
    def list_users(self, actor: AuthenticatedUser) -> list[dict[str, Any]]:
        self._ensure_socio(actor)
        return self._repository.list_all()

    def portfolio_counts(self, actor: AuthenticatedUser, id_usuario: UUID | str) -> dict[str, Any]:
        self._ensure_socio(actor)
        row = self._repository.find_by_id(id_usuario)
        if row is None:
            raise UsuarioNotFoundError("No encontramos el usuario solicitado.")
        counts = self._repository.portfolio_counts(row.get("id_asesor"))
        rol = str(row.get("rol") or "")
        profile_key = profile_for_role(rol) or ""
        return {
            "id_usuario": str(row["id_usuario"]),
            "usuario": row["usuario"],
            "nombre": row["nombre"],
            "rol": rol,
            "activo": bool(row["activo"]),
            "profile_key": profile_key,
            "profile_label": PROFILE_LABELS.get(profile_key, rol),
            "debe_cambiar_clave": bool(row.get("debe_cambiar_clave")),
            **counts,
        }

    def session_state(self, username: str) -> dict[str, Any] | None:
        """Estado vigente del usuario (activo, rol, clave) para el guard de sesion.

        Devuelve ``None`` si el usuario no existe. No expone el hash de la clave.
        """
        return self._repository.session_state(username)

    # ------------------------------------------------------------------- escritura
    def create_user(
        self,
        actor: AuthenticatedUser,
        *,
        nombre: str,
        usuario: str,
        perfil: str | None,
        clave: str,
    ) -> dict[str, Any]:
        self._ensure_socio(actor)
        nombre = _require_text(nombre, "nombre", 200)
        usuario = _require_text(usuario, "usuario", 150)
        perfil = normalize_profile(perfil)
        if perfil is None:
            raise UsuarioValidationError(
                "El perfil debe ser Socio, Coordinador, Runner o Cuenta técnica."
            )
        clave = _validate_password(clave)

        rol = PROFILE_TO_ROLE[perfil]
        asesor = PROFILE_ASESOR[perfil]
        return self._repository.create_user(
            usuario=usuario,
            nombre=nombre,
            rol=rol,
            password_hash=self._hasher.hash(clave),
            asesor_rol=asesor["rol"],
            atiende_reuniones=bool(asesor["atiende_reuniones"]),
            link_asesor=asesor["rol"] is not None,
            actor=actor,
        )

    def deactivate(self, actor: AuthenticatedUser, id_usuario: UUID | str) -> dict[str, Any]:
        self._ensure_socio(actor)
        row = self._repository.find_by_id(id_usuario)
        if row is None:
            raise UsuarioNotFoundError("No encontramos el usuario solicitado.")
        if _same_user(actor, row["usuario"]):
            raise UsuarioValidationError("No puedes darte de baja a ti mismo.")
        # La regla del "ultimo Socio activo" se valida DENTRO de la transaccion de
        # set_activo (con bloqueo) para que dos bajas concurrentes no se cuelen.
        return self._repository.set_activo(id_usuario, activo=False, actor=actor)

    def reactivate(self, actor: AuthenticatedUser, id_usuario: UUID | str) -> dict[str, Any]:
        self._ensure_socio(actor)
        if self._repository.find_by_id(id_usuario) is None:
            raise UsuarioNotFoundError("No encontramos el usuario solicitado.")
        return self._repository.set_activo(id_usuario, activo=True, actor=actor)

    def change_profile(
        self, actor: AuthenticatedUser, id_usuario: UUID | str, perfil: str | None
    ) -> dict[str, Any]:
        self._ensure_socio(actor)
        perfil = normalize_profile(perfil)
        if perfil is None:
            raise UsuarioValidationError(
                "El perfil debe ser Socio, Coordinador, Runner o Cuenta técnica."
            )

        row = self._repository.find_by_id(id_usuario)
        if row is None:
            raise UsuarioNotFoundError("No encontramos el usuario solicitado.")
        if not is_business_role(row["rol"]):
            raise UsuarioValidationError(
                "Este perfil no se administra desde la pantalla de usuarios."
            )
        if not bool(row["activo"]):
            raise UsuarioValidationError("No puedes cambiar el perfil de un usuario dado de baja.")

        rol = PROFILE_TO_ROLE[perfil]
        asesor = PROFILE_ASESOR[perfil]

        if rol == row["rol"]:
            # Mismo perfil: no hay cambio ni auditoria (idempotencia).
            return {"id_usuario": str(row["id_usuario"]), "usuario": row["usuario"], "rol": rol}

        if _same_user(actor, row["usuario"]):
            raise UsuarioValidationError("No puedes cambiar tu propio perfil.")

        # La regla del "ultimo Socio activo" se valida DENTRO de la transaccion de
        # change_profile (con bloqueo), no aqui: el repositorio decide al cambiar un
        # Socio a un perfil no Socio (AC-6).
        return self._repository.change_profile(
            id_usuario,
            rol=rol,
            asesor_rol=asesor["rol"],
            atiende_reuniones=bool(asesor["atiende_reuniones"]),
            link_asesor=asesor["rol"] is not None,
            actor=actor,
        )

    def reset_password(
        self, actor: AuthenticatedUser, id_usuario: UUID | str, clave: str
    ) -> dict[str, Any]:
        self._ensure_socio(actor)
        clave = _validate_password(clave)
        if self._repository.find_by_id(id_usuario) is None:
            raise UsuarioNotFoundError("No encontramos el usuario solicitado.")
        return self._repository.set_password(
            id_usuario, password_hash=self._hasher.hash(clave), actor=actor, own=False
        )

    def change_own_password(
        self,
        actor: AuthenticatedUser,
        *,
        clave_actual: str,
        clave: str,
        clave_repetida: str,
    ) -> dict[str, Any]:
        row = self._repository.find_by_username(actor.username)
        if row is None:
            raise UsuarioNotFoundError("No encontramos el usuario solicitado.")
        # La clave actual se verifica ANTES de validar la nueva: un fallo aqui es un
        # intento fallido de acceso y debe poder contarse para el bloqueo (AC-2).
        if not self._verify_password(row.get("password_hash"), clave_actual):
            raise UsuarioCurrentPasswordError("La clave actual no coincide.")
        clave = _validate_password(clave)
        if clave != clave_repetida:
            raise UsuarioValidationError("Las claves nuevas no coinciden.")
        return self._repository.set_password(
            row["id_usuario"], password_hash=self._hasher.hash(clave), actor=actor, own=True
        )

    def _verify_password(self, password_hash: Any, password: str) -> bool:
        """Verifica ``password`` contra ``password_hash``; un hash invalido falla cerrado."""
        if not password_hash:
            return False
        try:
            return bool(self._hasher.verify(password_hash, password))
        except (InvalidHashError, VerificationError):
            return False

    # ------------------------------------------------------------------- helpers
    @staticmethod
    def _ensure_socio(actor: AuthenticatedUser) -> None:
        if not is_superuser(actor.role):
            raise UsuarioPermissionError("Solo un Socio puede administrar usuarios.")


def _require_text(value: str, label: str, max_length: int) -> str:
    text = (value or "").strip()
    if not text:
        raise UsuarioValidationError(f"El campo {label} es obligatorio.")
    if len(text) > max_length:
        raise UsuarioValidationError(f"El campo {label} excede {max_length} caracteres.")
    return text


def _validate_password(clave: str) -> str:
    if not clave or len(clave) < MIN_PASSWORD_LENGTH:
        raise UsuarioValidationError(
            f"La clave debe tener al menos {MIN_PASSWORD_LENGTH} caracteres."
        )
    return clave


def _same_user(actor: AuthenticatedUser, usuario: str) -> bool:
    return (actor.username or "").strip().casefold() == (usuario or "").strip().casefold()
