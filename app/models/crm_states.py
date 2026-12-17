"""Canonical CRM lead state contract used by the web CRM and repository layer.

CRM-EMBUDO-2-REGLAS: the funnel now has 8 canonical states. Legacy codes are still
understood when reading, displaying, filtering or reading history (they map to their
8-state equivalent) but are rejected on write. See ``app/models/crm_transitions.py``
for who may move a lead between states and the loss motives.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class CrmStateOption:
    value: str
    label: str


# The 8 funnel states, in order (AC-1). ``en_tramite`` is the new "En trámite" state.
CRM_STATE_CONTRACT: Final[tuple[str, ...]] = (
    "nuevo",
    "asignado",
    "en_seguimiento",
    "reunion_agendada",
    "reunion_realizada",
    "en_tramite",
    "cerrado",
    "perdido",
)

CRM_STATE_LABELS: Final[dict[str, str]] = {
    "nuevo": "Nuevo",
    "asignado": "Asignado",
    "en_seguimiento": "En seguimiento",
    "reunion_agendada": "Reunión agendada",
    "reunion_realizada": "Reunión realizada",
    "en_tramite": "En trámite",
    "cerrado": "Cerrado",
    "perdido": "Perdido",
}

CRM_STATE_TONES: Final[dict[str, str]] = {
    "nuevo": "info",
    "asignado": "info",
    "en_seguimiento": "info",
    "reunion_agendada": "success",
    "reunion_realizada": "success",
    "en_tramite": "success",
    "cerrado": "success",
    "perdido": "error",
}

# Legacy codes map to their 8-state equivalent on read/display/filter (AC-2).
# ``pendiente`` was an approved historical alias already; the rest come from the
# migration 014 conversion (CRM-EMBUDO-1-MIGRACION).
_STATE_DISPLAY_ALIASES: Final[dict[str, str]] = {
    "pendiente": "nuevo",
    "sin_contacto": "asignado",
    "ficha_generada": "reunion_realizada",
    "no_interesado": "perdido",
    "datos_erroneos": "perdido",
    "no_contactado": "perdido",
}

# Filter expansion: each canonical state also matches its legacy equivalents so the
# funnel, dashboard and export sum old codes into the same bucket (AC-9).
_STATE_FILTER_ALIASES: Final[dict[str, tuple[str, ...]]] = {
    "nuevo": ("nuevo", "pendiente"),
    "asignado": ("asignado", "sin_contacto"),
    "en_seguimiento": ("en_seguimiento",),
    "reunion_agendada": ("reunion_agendada",),
    "reunion_realizada": ("reunion_realizada", "ficha_generada"),
    "en_tramite": ("en_tramite",),
    "cerrado": ("cerrado",),
    "perdido": ("perdido", "no_interesado", "datos_erroneos", "no_contactado"),
}

CRM_STATE_OPTIONS: Final[tuple[CrmStateOption, ...]] = tuple(
    CrmStateOption(value=value, label=CRM_STATE_LABELS[value]) for value in CRM_STATE_CONTRACT
)


def iter_crm_state_options() -> list[CrmStateOption]:
    return list(CRM_STATE_OPTIONS)


def normalize_crm_state_for_display(value: str | None) -> str | None:
    if value is None:
        return None

    raw = " ".join(str(value).strip().split())
    if not raw:
        return None

    canonical = raw.casefold()
    if canonical in CRM_STATE_CONTRACT:
        return canonical

    resolved = _STATE_DISPLAY_ALIASES.get(canonical)
    if resolved is not None:
        return resolved

    if raw in CRM_STATE_CONTRACT:
        return raw

    return None


def crm_state_label(value: str | None) -> str:
    """Return the display label for canonical or approved historical states."""
    if value is None:
        return ""

    raw = " ".join(str(value).strip().split())
    if not raw:
        return ""

    canonical = normalize_crm_state_for_display(raw)
    if canonical is not None:
        return CRM_STATE_LABELS[canonical]
    return raw


def crm_state_tone(value: str | None) -> str:
    canonical = normalize_crm_state_for_display(value)
    if canonical is None:
        return "warning"
    return CRM_STATE_TONES.get(canonical, "warning")


def normalize_crm_state_for_filter(value: str | None) -> str | None:
    if value is None:
        return None

    raw = " ".join(str(value).strip().split())
    if not raw:
        return None

    canonical = normalize_crm_state_for_display(raw)
    if canonical is not None:
        return canonical

    fallback = raw.casefold()
    return fallback if fallback else None


def normalize_crm_state_for_write(value: str | None) -> str:
    if value is None:
        raise ValueError("Estado de lead invalido")

    normalized = " ".join(str(value).strip().split())
    if normalized in CRM_STATE_CONTRACT:
        return normalized

    raise ValueError("Estado de lead invalido")


def crm_state_filter_terms(value: str | None) -> tuple[str, ...]:
    canonical = normalize_crm_state_for_filter(value)
    if canonical is None:
        return tuple()
    return _STATE_FILTER_ALIASES.get(canonical, (canonical,))


def crm_state_aggregate_key(value: str | None) -> str | None:
    """Return a stable presentation key for legacy metrics and charts.

    Legacy codes collapse into their 8-state equivalent (AC-2/AC-9), so the funnel
    and the dashboard sum ``sin_contacto`` into ``asignado``, ``ficha_generada`` into
    ``reunion_realizada`` and the three lost legacy codes into ``perdido``.
    """

    canonical = normalize_crm_state_for_display(value)
    if canonical is not None:
        return canonical

    if value is None:
        return None

    raw = " ".join(str(value).strip().split())
    return raw or None
