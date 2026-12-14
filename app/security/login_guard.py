"""Guardia de intentos de acceso al CRM (CRM-SEGURIDAD-1, AC-1).

Contador de fallos en memoria con ventana deslizante, valido para una sola
instancia (ver ``docs/BITACORA.md``). Nunca registra claves ni datos personales
y nunca evalua la clave por si mismo: solo decide si un intento debe frenarse
antes de que la ruta llame al proveedor de autenticacion.

La clave interna resume el usuario con un hash (``sha256``) para no retener
usernames arbitrariamente largos en memoria, y las claves vencidas o sin fallos
se descartan en cada consulta para no acumular entradas.
"""

from __future__ import annotations

import hashlib
import time
from collections import deque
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
    _user_failures: dict[str, deque[float]] = field(default_factory=dict)
    _ip_failures: dict[str, deque[float]] = field(default_factory=dict)

    @staticmethod
    def _user_key(username: str, ip: str | None) -> str:
        """Clave acotada: el usuario se resume con sha256 (casefold), la IP no."""
        digest = hashlib.sha256(username.casefold().encode("utf-8")).hexdigest()
        return f"{digest}\x00{ip or ''}"

    @staticmethod
    def _pruned_queue(
        failures: dict[str, deque[float]],
        key: str,
        now: float,
        window_seconds: int,
    ) -> deque[float]:
        """Devuelve la cola vigente de ``key`` descartando fallos vencidos.

        Si la cola queda vacia se retira la clave del diccionario para no
        acumular entradas retenidas para siempre. No crea entradas nuevas al
        consultar una clave inexistente.
        """
        queue = failures.get(key)
        if queue is None:
            return deque()
        window_start = now - window_seconds
        while queue and queue[0] <= window_start:
            queue.popleft()
        if not queue:
            failures.pop(key, None)
        return queue

    def is_blocked(self, username: str, ip: str | None) -> bool:
        """Indica si el intento debe frenarse sin evaluar la clave.

        Si no se conoce la IP real (``ip`` es ``None``) no se aplica el limite
        global por IP para no dejar fuera a todos los usuarios.
        """
        now = time.monotonic()
        if ip:
            ip_failures = self._pruned_queue(self._ip_failures, ip, now, self.window_seconds)
            if len(ip_failures) >= self.max_ip_failures:
                return True
        user_failures = self._pruned_queue(
            self._user_failures, self._user_key(username, ip), now, self.window_seconds
        )
        return len(user_failures) >= self.max_user_ip_failures

    def record_failure(self, username: str, ip: str | None) -> None:
        now = time.monotonic()
        if ip:
            self._ip_failures.setdefault(ip, deque()).append(now)
        self._user_failures.setdefault(self._user_key(username, ip), deque()).append(now)

    def reset_user(self, username: str, ip: str | None) -> None:
        self._user_failures.pop(self._user_key(username, ip), None)
