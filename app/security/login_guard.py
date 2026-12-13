"""Guardia de intentos de acceso al CRM (CRM-SEGURIDAD-1, AC-1).

Contador de fallos en memoria con ventana deslizante, valido para una sola
instancia (ver ``docs/BITACORA.md``). Nunca registra claves ni datos personales
y nunca evalua la clave por si mismo: solo decide si un intento debe frenarse
antes de que la ruta llame al proveedor de autenticacion.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field


@dataclass
class LoginAttemptGuard:
    """Cuenta fallos por (usuario, IP) y por IP dentro de una ventana de tiempo.

    ``is_blocked`` se consulta antes de evaluar la clave; ``record_failure`` se
    llama solo cuando la autenticacion falla; ``reset_user`` reinicia la cuenta
    del usuario cuando el ingreso es correcto (AC-1: "un ingreso correcto antes
    reinicia la cuenta").
    """

    max_user_ip_failures: int
    max_ip_failures: int
    window_seconds: int
    _user_failures: dict[str, deque[float]] = field(default_factory=lambda: defaultdict(deque))
    _ip_failures: dict[str, deque[float]] = field(default_factory=lambda: defaultdict(deque))

    @staticmethod
    def _user_key(username: str, ip: str | None) -> str:
        return f"{username.casefold()}\x00{ip or ''}"

    @staticmethod
    def _prune(failures: deque[float], now: float, window_seconds: int) -> None:
        window_start = now - window_seconds
        while failures and failures[0] <= window_start:
            failures.popleft()

    def is_blocked(self, username: str, ip: str | None) -> bool:
        """Indica si el intento debe frenarse sin evaluar la clave.

        Si no se conoce la IP real (``ip`` es ``None``) no se aplica el limite
        global por IP para no dejar fuera a todos los usuarios.
        """
        now = time.monotonic()
        if ip:
            ip_failures = self._ip_failures[ip]
            self._prune(ip_failures, now, self.window_seconds)
            if len(ip_failures) >= self.max_ip_failures:
                return True
        user_failures = self._user_failures[self._user_key(username, ip)]
        self._prune(user_failures, now, self.window_seconds)
        return len(user_failures) >= self.max_user_ip_failures

    def record_failure(self, username: str, ip: str | None) -> None:
        now = time.monotonic()
        if ip:
            self._ip_failures[ip].append(now)
        self._user_failures[self._user_key(username, ip)].append(now)

    def reset_user(self, username: str, ip: str | None) -> None:
        self._user_failures.pop(self._user_key(username, ip), None)
