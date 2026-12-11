"""Versionado de activos estáticos del backoffice (CRM-UI-3-SEGUIMIENTO-Y-CACHE, AC-4).

Cada enlace a CSS y JS de las plantillas lleva una versión derivada del contenido del
archivo (un prefijo de su SHA-256). Así la URL cambia solo si el archivo cambia y, al
desplegar, un navegador que ya tenía la versión anterior descarga la nueva en la primera
carga sin Ctrl+F5. El ``Cache-Control: no-cache`` de las respuestas de ``/static`` (ver
``app.web.main``) fuerza además la revalidación de los recursos no versionados (fuentes,
logos).
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parent / "static"


@lru_cache(maxsize=128)
def static_asset_version(relative_path: str) -> str:
    """Versión corta derivada del contenido de ``relative_path`` bajo ``static/``.

    Estable mientras el contenido no cambie y distinta en cuanto cambia. Si el archivo
    no existe se devuelve ``dev`` para no romper el render en desarrollo; las pruebas
    y la auditoría de CI verifican que los activos reales existen.
    """
    asset = STATIC_DIR / relative_path
    if not asset.is_file():
        return "dev"
    digest = hashlib.sha256(asset.read_bytes()).hexdigest()
    return digest[:12]


def versioned_static_url(relative_path: str) -> str:
    """URL de un activo CSS/JS con su versión de contenido (``/static/...?v=...``)."""
    return f"/static/{relative_path}?v={static_asset_version(relative_path)}"
