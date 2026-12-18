"""Perfil y reglas de transición del embudo de 8 estados (CRM-EMBUDO-2-REGLAS).

Define qué perfil mueve un lead a qué estado, los motivos de pérdida válidos y las
reglas de reapertura de un lead perdido. Es la única fuente de verdad de las
transiciones: el servicio valida el perfil antes de abrir la transacción y el
repositorio valida la transición concreta con el estado actual del lead bajo candado
(``SELECT ... FOR UPDATE``).
"""

from __future__ import annotations

from typing import Final

from app.models.crm_states import CRM_STATE_CONTRACT

# Los seis motivos de pérdida (los mismos del CHECK de la migración 014).
MOTIVOS_PERDIDA: Final[tuple[str, ...]] = (
    "no le interesa",
    "no contestó en 14 días",
    "datos erróneos",
    "se arrepintió en el trámite",
    "pidió no ser contactado",
    "otro",
)

# Un lead perdido con este motivo no se reabre (ni con el Socio).
MOTIVO_NO_RECONTACTAR: Final[str] = "pidió no ser contactado"

MAX_DETALLE_PERDIDA_LEN: Final[int] = 300

# Estados que el Runner (advisor) no puede fijar directamente (AC-5).
RUNNER_FORBIDDEN_STATES: Final[frozenset[str]] = frozenset(
    {"nuevo", "asignado", "reunion_realizada", "en_tramite", "cerrado"}
)

# Estados origen que el Runner puede mover (AC-5).
RUNNER_SOURCE_STATES: Final[frozenset[str]] = frozenset(
    {"asignado", "en_seguimiento", "reunion_agendada"}
)

# Estados destino que el Runner puede fijar (AC-5).
RUNNER_TARGET_STATES: Final[frozenset[str]] = frozenset(
    {"en_seguimiento", "reunion_agendada", "perdido"}
)

# Transiciones del Coordinador sin contar Perdido (AC-3).
COORDINATOR_TRANSITIONS: Final[dict[str, frozenset[str]]] = {
    "asignado": frozenset({"en_seguimiento", "reunion_agendada"}),
    "en_seguimiento": frozenset({"reunion_agendada"}),
    "reunion_agendada": frozenset({"reunion_realizada", "en_seguimiento"}),
    "reunion_realizada": frozenset({"en_tramite", "en_seguimiento"}),
    "en_tramite": frozenset({"cerrado"}),
}

# Estados desde los que se puede llegar a Perdido (AC-4).
PERDIDO_SOURCE_STATES: Final[frozenset[str]] = frozenset(
    {"asignado", "en_seguimiento", "reunion_agendada", "reunion_realizada", "en_tramite"}
)

# Perfiles de Socio.
SOCIO_ROLES: Final[frozenset[str]] = frozenset({"ceo", "cto"})


class PerdidaValidationError(ValueError):
    """Payload de pérdida inválido (motivo faltante/inválido o detalle muy largo)."""


def normalize_motivo_perdida(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = " ".join(str(value).strip().split())
    return normalized or None


def normalize_detalle_perdida(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = " ".join(str(value).strip().split())
    return normalized or None


def validate_perdida_payload(motivo_perdida: str | None, detalle_perdida: str | None) -> None:
    """Validate the loss motive payload for a move to ``perdido`` (AC-4)."""
    motivo = normalize_motivo_perdida(motivo_perdida)
    if motivo is None:
        raise PerdidaValidationError("El motivo de pérdida es obligatorio para pasar a Perdido")
    if motivo not in MOTIVOS_PERDIDA:
        raise PerdidaValidationError("El motivo de pérdida no es válido")

    detalle = normalize_detalle_perdida(detalle_perdida)
    if detalle is not None and len(detalle) > MAX_DETALLE_PERDIDA_LEN:
        raise PerdidaValidationError("El detalle de pérdida excede los 300 caracteres")


def validate_transition(
    role: str,
    current_state: str | None,
    target_state: str,
    *,
    current_motivo_perdida: str | None = None,
) -> None:
    """Validate a lead state transition for the acting role.

    Raises ``ValueError`` (domain rule) or ``PermissionError`` (role limitation).
    ``asignado`` is rejected here as well as upstream (assignment-only); ``nuevo``
    is the initial state, never a destination (CRM-EMBUDO-3-AJUSTES, AC-4). A no-op
    (target == current) is always accepted, so a lead already in ``nuevo`` stays.
    """
    if target_state == "asignado":
        raise ValueError(
            "El estado asignado solo puede establecerse mediante una asignacion valida"
        )
    if current_state == target_state:
        return

    if role == "advisor":
        _validate_runner(current_state, target_state)
        return

    if role == "coordinator":
        _validate_coordinator(current_state, target_state, current_motivo_perdida)
        return

    # Socio (ceo/cto) y roles técnicos de escritura (tester/operations/admin):
    # cualquier destino salvo asignado y el actual; al salir de perdido solo se
    # reabre a en_seguimiento y nunca si pidió no ser contactado (AC-6/AC-4).
    _validate_permissive(current_state, target_state, current_motivo_perdida)


def _validate_runner(current_state: str | None, target_state: str) -> None:
    if target_state not in RUNNER_TARGET_STATES:
        raise PermissionError("Este perfil no puede fijar el estado seleccionado")
    if current_state not in RUNNER_SOURCE_STATES:
        raise PermissionError("Este perfil no puede mover un lead en este estado")


def _validate_coordinator(
    current_state: str | None,
    target_state: str,
    current_motivo_perdida: str | None,
) -> None:
    if target_state == "perdido":
        if current_state not in PERDIDO_SOURCE_STATES:
            raise ValueError("No se puede pasar a Perdido desde este estado")
        return

    if current_state == "perdido":
        _validate_reopen(target_state, current_motivo_perdida)
        return

    allowed = COORDINATOR_TRANSITIONS.get(current_state or "", frozenset())
    if target_state not in allowed:
        raise ValueError("No se puede mover el lead a ese estado")


def _validate_permissive(
    current_state: str | None,
    target_state: str,
    current_motivo_perdida: str | None,
) -> None:
    if current_state == "perdido":
        _validate_reopen(target_state, current_motivo_perdida)
        return
    if target_state == "nuevo":
        raise ValueError("El estado nuevo no es un destino valido")


def _validate_reopen(target_state: str, current_motivo_perdida: str | None) -> None:
    if target_state != "en_seguimiento":
        raise ValueError("Un lead perdido solo se reabre a en_seguimiento")
    if current_motivo_perdida == MOTIVO_NO_RECONTACTAR:
        raise ValueError("Este lead pidió no ser contactado y no se reabre")


def potential_target_states(role: str) -> frozenset[str]:
    """States a role could ever set, for role-aware UI options (union over sources)."""
    if role == "advisor":
        return RUNNER_TARGET_STATES
    if role == "coordinator":
        return frozenset(
            state for state in CRM_STATE_CONTRACT if state not in {"asignado", "nuevo"}
        )
    # Socio y roles técnicos: todo salvo asignado (solo por asignación) y nuevo
    # (estado inicial, nunca destino) — CRM-EMBUDO-3-AJUSTES, AC-4.
    return frozenset(state for state in CRM_STATE_CONTRACT if state not in {"asignado", "nuevo"})


def allowed_transition_targets(
    role: str,
    current_state: str | None,
    current_motivo_perdida: str | None = None,
) -> frozenset[str]:
    """Destination states the server would accept for this role and current state.

    Espeja exactamente :func:`validate_transition` y es la unica fuente que usan las
    vistas (tablero y ficha) para ofrecer solo los destinos validos por perfil,
    estado y motivo; ni las plantillas ni el JavaScript reimplementan las reglas.
    ``asignado`` (solo por asignacion), ``nuevo`` (estado inicial, nunca destino) y
    el estado actual (no-op) nunca se incluyen.
    """
    if current_state is None:
        return frozenset()

    if role == "advisor":
        if current_state in RUNNER_SOURCE_STATES:
            return RUNNER_TARGET_STATES - {current_state}
        return frozenset()

    if role == "coordinator":
        if current_state == "perdido":
            if current_motivo_perdida == MOTIVO_NO_RECONTACTAR:
                return frozenset()
            return frozenset({"en_seguimiento"})
        targets = set(COORDINATOR_TRANSITIONS.get(current_state, frozenset()))
        if current_state in PERDIDO_SOURCE_STATES:
            targets.add("perdido")
        targets.discard(current_state)
        return frozenset(targets)

    # Socio (ceo/cto) y roles técnicos de escritura: cualquier destino salvo asignado
    # y el actual; ``nuevo`` tampoco es destino (estado inicial). Al salir de perdido
    # solo se reabre a en_seguimiento y nunca si pidió no ser contactado (AC-6/AC-4).
    if current_state == "perdido":
        if current_motivo_perdida == MOTIVO_NO_RECONTACTAR:
            return frozenset()
        return frozenset({"en_seguimiento"})
    return frozenset(CRM_STATE_CONTRACT) - {"asignado", "nuevo", current_state}
