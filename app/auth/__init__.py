"""Public application authentication boundary."""

from app.auth.database import DatabaseAuthProvider
from app.auth.models import AuthenticatedUser, AuthenticationResult, UserRole
from app.auth.provider import AuthProvider
from app.auth.simple_dev import AuthConfigurationError, SimpleDevAuth


def build_auth_provider(settings: object) -> AuthProvider:
    """Create the configured provider for the application (DB-backed, DEV).

    CRM-USUARIOS-2-MODULO: la autenticacion del CRM verifica el acceso contra
    ``tpi.usuarios``. ``settings`` se acepta por compatibilidad con la firma
    anterior y no se usa porque el proveedor lee la base de datos.
    """
    return DatabaseAuthProvider()


__all__ = [
    "AuthenticatedUser",
    "AuthenticationResult",
    "AuthConfigurationError",
    "AuthProvider",
    "DatabaseAuthProvider",
    "SimpleDevAuth",
    "UserRole",
    "build_auth_provider",
]
