"""Dominio del modulo de usuarios del CRM (CRM-USUARIOS-2-MODULO).

Contratos puros, sin acceso a base de datos: el mapa perfil -> rol de aplicacion,
el mapa perfil -> ``tpi.asesores`` (rol y ``atiende_reuniones``) y los errores de
dominio que usan el servicio y las rutas web.

Los Socios administran cuatro perfiles de negocio:

- ``socio``           -> rol de aplicacion ``ceo`` (superusuario con asesor comercial).
- ``cuenta_tecnica``  -> rol de aplicacion ``cto`` (superusuario tecnico sin asesor
  comercial: no aparece en el selector de responsables ni recibe leads).
- ``coordinador``     -> rol de aplicacion ``coordinator`` (cartera: asesor ``rol='asesor'``
  con ``atiende_reuniones=true``).
- ``runner``          -> rol de aplicacion ``advisor`` (cartera: asesor ``rol='asesor'``
  con ``atiende_reuniones=false``).
"""

from __future__ import annotations

from typing import Final, TypedDict

BUSINESS_PROFILES: Final[tuple[str, ...]] = (
    "socio",
    "coordinador",
    "runner",
    "cuenta_tecnica",
)

PROFILE_TO_ROLE: Final[dict[str, str]] = {
    "socio": "ceo",
    "coordinador": "coordinator",
    "runner": "advisor",
    "cuenta_tecnica": "cto",
}

# Roles de aplicacion que la pantalla puede crear/cambiar (los Socios y la Cuenta tecnica).
ROLE_TO_PROFILE: Final[dict[str, str]] = {
    "ceo": "socio",
    "cto": "cuenta_tecnica",
    "coordinator": "coordinador",
    "advisor": "runner",
}

PROFILE_LABELS: Final[dict[str, str]] = {
    "socio": "Socio",
    "coordinador": "Coordinador",
    "runner": "Runner",
    "cuenta_tecnica": "Cuenta técnica",
}


class AsesorProfile(TypedDict):
    """Especificacion de ``tpi.asesores`` para un perfil de negocio."""

    rol: str | None
    atiende_reuniones: bool


# ``rol`` en ``None`` marca perfiles sin cartera: no se crea ni se enlaza asesor
# (``id_asesor`` queda NULL).
PROFILE_ASESOR: Final[dict[str, AsesorProfile]] = {
    "runner": {"rol": "asesor", "atiende_reuniones": False},
    "coordinador": {"rol": "asesor", "atiende_reuniones": True},
    "socio": {"rol": "socio", "atiende_reuniones": True},
    "cuenta_tecnica": {"rol": None, "atiende_reuniones": False},
}

# Roles de aplicacion de cartera (su identidad se resuelve contra tpi.asesores).
PORTFOLIO_ROLES: Final[frozenset[str]] = frozenset({"advisor", "coordinator"})

# Roles de aplicacion que son Socios (superusuarios del backoffice).
SOCIO_ROLES: Final[frozenset[str]] = frozenset({"ceo", "cto"})

MIN_PASSWORD_LENGTH: Final[int] = 10

# Acciones de auditoria del modulo (tabla_afectada = 'tpi.usuarios').
ACCION_ALTA: Final[str] = "usuario_alta"
ACCION_BAJA: Final[str] = "usuario_baja"
ACCION_REACTIVACION: Final[str] = "usuario_reactivacion"
ACCION_CAMBIO_PERFIL: Final[str] = "usuario_cambio_perfil"
ACCION_RESTABLECER_CLAVE: Final[str] = "usuario_restablecer_clave"
ACCION_CAMBIO_CLAVE: Final[str] = "usuario_cambio_clave"

TABLA_AFECTADA: Final[str] = "tpi.usuarios"


def normalize_profile(value: str | None) -> str | None:
    """Normaliza un perfil enviado por la pantalla a su clave canonica, o ``None``."""
    v = (value or "").strip().casefold()
    for key in BUSINESS_PROFILES:
        if key == v or PROFILE_LABELS[key].casefold() == v:
            return key
    return None


def profile_for_role(role: str) -> str | None:
    """Perfil de negocio de un rol de aplicacion, o ``None`` si no es administrable."""
    return ROLE_TO_PROFILE.get((role or "").strip())


def is_business_role(role: str) -> bool:
    """True si el rol de aplicacion corresponde a uno de los tres perfiles de negocio."""
    return (role or "").strip() in ROLE_TO_PROFILE


class UsuarioError(Exception):
    """Base de los errores de dominio del modulo de usuarios; lleva el HTTP asociado."""

    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class UsuarioValidationError(UsuarioError):
    """Violacion de una regla de negocio del modulo (400)."""


class UsuarioCurrentPasswordError(UsuarioValidationError):
    """La clave actual no coincide al cambiarla (400).

    Se distingue de las demas validaciones para que la ruta la cuente como un
    intento fallido de acceso (mismo contador que el ingreso, AC-2).
    """


class UsuarioConflictError(UsuarioError):
    """Conflicto de unicidad o de estado (409)."""

    status_code = 409


class UsuarioPermissionError(UsuarioError):
    """El actor no tiene permiso para la accion (403)."""

    status_code = 403


class UsuarioNotFoundError(UsuarioError):
    """El usuario no existe o no es administrable por el actor (404)."""

    status_code = 404
