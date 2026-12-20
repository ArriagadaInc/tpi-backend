"""Deduplicador en memoria de envios de notas (CRM-PROD-HARDENING-1, AC-3).

Evita que un doble clic o dos envios simultaneos del formulario de nota guarden la
misma nota dos veces. Es acotado (TTL y tamano maximo) y thread-safe para Uvicorn
con varios workers/hilos, y vive en ``app.state`` por proceso (cada render emite un
``submission_token`` unico, asi que el deduplicador solo necesita memoria local).
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict

SubmissionKey = tuple[str, str, str]


class SubmissionDeduplicator:
    """Mantiene los tokens ya procesados por un TTL acotado, con ``threading.Lock``."""

    def __init__(self, *, ttl_seconds: float = 900.0, max_size: int = 1000) -> None:
        self._ttl_seconds = ttl_seconds
        self._max_size = max_size
        self._lock = threading.Lock()
        self._seen: OrderedDict[SubmissionKey, float] = OrderedDict()

    def try_acquire(self, key: SubmissionKey) -> bool:
        """Devuelve True si el token es nuevo (y lo marca); False si ya se proceso."""
        with self._lock:
            self._evict_expired_locked()
            if key in self._seen:
                return False
            self._seen[key] = time.monotonic()
            self._evict_overflow_locked()
            return True

    def release(self, key: SubmissionKey) -> None:
        """Libera el token para permitir reintentar tras una validacion o error."""
        with self._lock:
            self._seen.pop(key, None)

    def _evict_expired_locked(self) -> None:
        """Borra solo las entradas cuyo TTL ya vencio."""
        now = time.monotonic()
        expired = [key for key, seen_at in self._seen.items() if now - seen_at > self._ttl_seconds]
        for key in expired:
            self._seen.pop(key, None)

    def _evict_overflow_locked(self) -> None:
        """Borra las entradas mas antiguas hasta volver al tamano maximo."""
        while len(self._seen) > self._max_size:
            self._seen.popitem(last=False)
