"""Contratos de dominio para la escritura concurrente del estado de un lead."""

from __future__ import annotations

from app.database.errors import DatabaseAppError


class LeadStateConflictError(DatabaseAppError):
    """El lead cambio de estado mientras otro usuario lo estaba editando.

    La detecta ``update_lead_status`` dentro de la transacción ``SELECT ... FOR
    UPDATE`` cuando el ``expected_state`` informado ya no coincide con el estado
    real y el lead tampoco está en el destino pedido (AC-4). El llamador responde
    un 409 sin sobrescribir el estado real.
    """

    code = "lead_state_conflict"
    default_user_message = "El lead cambió de estado mientras lo editabas."

    def __init__(self, current_state: str) -> None:
        super().__init__(
            f"El lead ya no esta en el estado esperado (actual={current_state})",
            operation="update_lead_status",
        )
        self.current_state = current_state
