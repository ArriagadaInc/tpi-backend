"""Cálculo puro del «Recorrido del lead» para la ficha del CRM (CRM-EMBUDO-5-LINEA-TIEMPO).

Convierte el estado actual del lead y los eventos de historial ya cargados en una línea
de tiempo de los 7 estados progresivos del embudo (Nuevo → Cerrado) más, cuando
corresponde, el nodo de salida «Perdido». No consulta la base de datos: solo formatea y
calcula sobre datos en memoria, con fecha corta (dd/mm, America/Santiago) y días por
etapa. El cálculo es determinista y tolera historial incompleto, etapas saltadas y
retrocesos sin lanzar errores (una etapa sin evento de entrada se muestra honestamente
sin fecha).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.models.crm_states import (
    CRM_STATE_CONTRACT,
    crm_state_label,
    normalize_crm_state_for_display,
)

_CRM_TZ = ZoneInfo("America/Santiago")
_PROGRESSIVE = CRM_STATE_CONTRACT[:-1]  # los 7 estados progresivos del embudo
_LOST = CRM_STATE_CONTRACT[-1]  # "perdido" (variante de salida)
_DAY_SECONDS = 86400


@dataclass(frozen=True, slots=True)
class FunnelStage:
    """Una etapa progresiva del recorrido."""

    estado: str
    label: str
    visual: str  # "completed" | "current" | "future"
    fecha_corta: str | None
    duracion_label: str | None


@dataclass(frozen=True, slots=True)
class FunnelPerdido:
    """Nodo de salida «Perdido» (solo cuando el estado canónico es perdido)."""

    fecha_corta: str | None
    motivo: str | None


@dataclass(frozen=True, slots=True)
class LeadFunnelTimeline:
    """Resultado del cálculo del recorrido del lead."""

    stages: tuple[FunnelStage, ...]
    perdido: FunnelPerdido | None
    resumen: str


def _as_santiago(value: object) -> datetime | None:
    """Normaliza un timestamp de BD a un datetime aware en America/Santiago."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=_CRM_TZ)
        return value.astimezone(_CRM_TZ)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=_CRM_TZ)
    return None


def _fecha_corta(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(_CRM_TZ).strftime("%d/%m")


def _normalize_text(value: str | None) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).strip().split())
    return text or None


def _earliest_entries(history_events: Sequence[Mapping[str, Any]]) -> dict[str, datetime]:
    """Primer ingreso por estado canónico, a partir de los eventos ya cargados."""
    entries: dict[str, datetime] = {}
    for item in history_events:
        estado = normalize_crm_state_for_display(item.get("estado_nuevo"))
        ts = _as_santiago(item.get("timestamp"))
        if estado is None or ts is None:
            continue
        if estado not in entries or ts < entries[estado]:
            entries[estado] = ts
    return entries


def _dias_total(start: datetime | None, end: datetime | None) -> int:
    if start is None or end is None or end <= start:
        return 0
    return int((end - start).total_seconds() // _DAY_SECONDS)


def _dias_label(days: int) -> str:
    if days < 1:
        return "< 1 día"
    if days == 1:
        return "1 día"
    return f"{days} días"


def _duracion(start: datetime | None, end: datetime | None) -> str | None:
    if start is None or end is None or end <= start:
        return None
    return _dias_label(_dias_total(start, end))


def _frontier(times: Sequence[datetime | None], current: str | None) -> int:
    """Índice de la etapa actual (o la última alcanzada cuando el estado es desconocido)."""
    if current in _PROGRESSIVE:
        return _PROGRESSIVE.index(current)
    last = -1
    for index, entry in enumerate(times):
        if entry is not None:
            last = index
    return last if last >= 0 else 0


def _next_entry(
    index: int,
    times: Sequence[datetime | None],
    frontier: int,
    perdido_exit: datetime | None,
) -> datetime | None:
    for j in range(index + 1, len(times)):
        if j <= frontier and times[j] is not None:
            return times[j]
    return perdido_exit


def _stage_duracion(
    index: int,
    times: Sequence[datetime | None],
    frontier: int,
    visual: str,
    now_dt: datetime,
    perdido_exit: datetime | None,
    estado: str,
) -> str | None:
    start = times[index]
    if visual == "future":
        return None
    if visual == "current":
        # «Cerrado» es terminal: la etapa no acumula tiempo; la fecha de cierre es
        # la entrada misma y el resumen ya totaliza «Cerrado en X días».
        if estado == "cerrado":
            return None
        return _duracion(start, now_dt)
    return _duracion(start, _next_entry(index, times, frontier, perdido_exit))


def _build_stages(
    times: Sequence[datetime | None],
    *,
    frontier: int,
    current_idx: int | None,
    now_dt: datetime,
    perdido_exit: datetime | None,
) -> tuple[FunnelStage, ...]:
    stages: list[FunnelStage] = []
    for index, estado in enumerate(_PROGRESSIVE):
        if current_idx is not None and index == current_idx:
            visual = "current"
        elif index <= frontier:
            visual = "completed"
        else:
            visual = "future"
        # Una etapa futura se muestra siempre «—», aun si un retroceso la visitó antes:
        # el recorrido describe la posición actual y lo que falta, sin reescribir fechas.
        fecha = None if visual == "future" else _fecha_corta(times[index])
        stages.append(
            FunnelStage(
                estado=estado,
                label=crm_state_label(estado),
                visual=visual,
                fecha_corta=fecha,
                duracion_label=_stage_duracion(
                    index, times, frontier, visual, now_dt, perdido_exit, estado
                ),
            )
        )
    return tuple(stages)


def _resumen_activo(
    nuevo: datetime | None,
    current: str | None,
    cerrado_entry: datetime | None,
    now_dt: datetime,
) -> str:
    if current == "cerrado":
        return f"Cerrado en {_dias_label(_dias_total(nuevo, cerrado_entry or now_dt))}"
    return f"{_dias_label(_dias_total(nuevo, now_dt))} en proceso"


def _resumen_perdido(nuevo: datetime | None, perdido_exit: datetime | None) -> str:
    return f"Perdido tras {_dias_label(_dias_total(nuevo, perdido_exit))}"


def build_lead_funnel_timeline(
    *,
    estado_lead: str | None,
    motivo_perdida: str | None,
    fecha_ingreso: object,
    created_at: object,
    history_events: Sequence[Mapping[str, Any]],
    now: datetime | None = None,
) -> LeadFunnelTimeline:
    """Calcula el recorrido del lead sin consultar la base de datos.

    ``history_events`` son los eventos ya cargados para la ficha (asignaciones y cambios
    de estado), cada uno con ``timestamp`` (datetime) y ``estado_nuevo`` (str).
    """
    current = normalize_crm_state_for_display(estado_lead)
    entries = _earliest_entries(history_events)
    nuevo = _as_santiago(fecha_ingreso) or _as_santiago(created_at)
    now_dt = _as_santiago(now) or datetime.now(_CRM_TZ)

    times = [nuevo] + [entries.get(estado) for estado in _PROGRESSIVE[1:]]
    perdido_exit = entries.get(_LOST)

    if current == _LOST:
        frontier = _frontier(times, None)
        stages = _build_stages(
            times,
            frontier=frontier,
            current_idx=None,
            now_dt=now_dt,
            perdido_exit=perdido_exit,
        )
        return LeadFunnelTimeline(
            stages=stages,
            perdido=FunnelPerdido(
                fecha_corta=_fecha_corta(perdido_exit),
                motivo=_normalize_text(motivo_perdida),
            ),
            resumen=_resumen_perdido(nuevo, perdido_exit),
        )

    frontier = _frontier(times, current)
    stages = _build_stages(
        times,
        frontier=frontier,
        current_idx=frontier,
        now_dt=now_dt,
        perdido_exit=None,
    )
    return LeadFunnelTimeline(
        stages=stages,
        perdido=None,
        resumen=_resumen_activo(nuevo, current, entries.get("cerrado"), now_dt),
    )
