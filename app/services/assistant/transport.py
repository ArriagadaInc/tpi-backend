"""Transporte HTTP inyectable para el cliente MCP/LLM (urllib3 + stdlib).

La abstraccion existe para que las pruebas inyecten un transporte falso y no hagan
red real; la implementacion de produccion es un ``urllib3.PoolManager`` sin retries
(el Harness prohibe reintentos automaticos de escrituras).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import urllib3


@dataclass(frozen=True, slots=True)
class HttpResponse:
    """Respuesta HTTP ya leida, sin referencias a sockets ni pools."""

    status: int
    headers: dict[str, str]
    body: bytes


class HttpTransport(Protocol):
    """Contrato minimo de transporte HTTP (inyectable en pruebas)."""

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
        timeout: float,
    ) -> HttpResponse: ...


class Urllib3HttpTransport:
    """Transporte real con ``urllib3``, sin reintentos y con timeout acotado."""

    def __init__(self) -> None:
        self._pool = urllib3.PoolManager(retries=False)

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
        timeout: float = 20.0,
    ) -> HttpResponse:
        response = self._pool.request(
            method.upper(),
            url,
            headers=headers,
            body=body,
            timeout=timeout,
            preload_content=True,
        )
        return HttpResponse(
            status=int(response.status),
            headers={str(key).lower(): str(value) for key, value in response.headers.items()},
            body=response.data or b"",
        )
