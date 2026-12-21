"""Resolución del token interno del MCP (configurado o efímero por proceso)."""

from __future__ import annotations

import secrets
from functools import lru_cache

from app.config import Settings


@lru_cache(maxsize=1)
def _ephemeral_token() -> str:
    """Token aleatorio estable por proceso (no se loguea ni se expone)."""
    return secrets.token_urlsafe(32)


def resolve_mcp_token(settings: Settings) -> str:
    """Token efectivo del MCP: el configurado (ASSISTANT_MCP_TOKEN) o uno efímero.

    El efímero es estable por proceso, de modo que el cliente MCP (que corre en el
    mismo proceso) y el mini server comparten el token sin necesidad de configurar un
    secreto. Nunca se loguea ni se renderiza.
    """
    secret = settings.assistant_mcp_token
    if secret is not None:
        configured = secret.get_secret_value().strip()
        if configured:
            return configured
    return _ephemeral_token()
