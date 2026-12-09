"""Servicio de aplicación del simulador de renta vitalicia (SIM-RV-V1).

Orquesta el motor puro (:mod:`app.simulador_pension`), la generación del PDF efímero y el
evento funcional de auditoría. Las entradas y el resultado se guardan únicamente como
evidencia append-only en ``tpi.auditoria.detalle`` (solo escritura, sin nombres ni
identificadores directos); no se altera el lead.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

from app.auth.models import AuthenticatedUser, is_superuser
from app.services.simulador_auditoria import record_simulacion_event
from app.services.simulador_pdf import (
    _anios,
    _clp,
    _esc,
    _pension_aumentada,
    _rescate_opcion_i,
    _rescate_opcion_ii,
    _tratamiento,
    _uf,
    _valor_actual,
    _valor_futuro,
    generar_pdf,
)
from app.simulador_pension import (
    Hijo,
    NoValidadoError,
    Persona,
    Resultado,
    simular,
)
from app.simulador_pension import __version__ as MODELO_VERSION  # noqa: N812
from app.simulador_pension.mortalidad import edad_en_meses

__all__ = [
    "generar_pdf",
    "_anios",
    "_clp",
    "_esc",
    "_pension_aumentada",
    "_rescate_opcion_i",
    "_rescate_opcion_ii",
    "_tratamiento",
    "_uf",
    "_valor_actual",
    "_valor_futuro",
]

CRM_TZ = ZoneInfo("America/Santiago")

# Rangos validados por edad (fuente de la ingeniería inversa; ver docs/SIM_RV_V1_PENDIENTES.md §1).
EDAD_CAUSANTE_INDIVIDUAL = (60, 100)
EDAD_CAUSANTE_CON_CONYUGE = (60, 92)
EDAD_CAUSANTE_CON_HIJOS = (62, 92)
EDAD_CAUSANTE_RENTA_TEMPORAL = (59, 88)
EDAD_CONYUGE = (46, 96)
EDAD_HIJO = (0, 41)


class SimulacionInvalidaError(ValueError):
    """Validación de negocio de la simulación con mensaje claro en español (sin traceback)."""


@dataclass(frozen=True)
class Escenario:
    """Clasificación del escenario para el PDF y la auditoría."""

    tipo: str
    descripcion: str


def _edad_anios(nacimiento: date, referencia: date) -> int:
    return edad_en_meses(nacimiento, referencia) // 12


def clasificar_escenario(
    *,
    anios_diferidos: int,
    tiene_conyuge: bool,
    n_hijos: int,
    con_garantia_aumento: bool,
) -> Escenario:
    """Devuelve el tipo (clave máquina) y la descripción en español del escenario."""
    if anios_diferidos > 0:
        return Escenario(
            tipo="renta_temporal_rvd",
            descripcion="Renta temporal + renta vitalicia diferida (causante individual)",
        )
    partes: list[str] = []
    if tiene_conyuge:
        partes.append("con cónyuge")
    if n_hijos:
        partes.append(f"con {n_hijos} hijo{'s' if n_hijos != 1 else ''}")
    if con_garantia_aumento:
        partes.append("con garantía/aumento temporal")
    if not partes:
        return Escenario(
            tipo="renta_inmediata_causante", descripcion="Renta vitalicia inmediata (causante)"
        )
    return Escenario(
        tipo="renta_inmediata_familia",
        descripcion=f"Renta vitalicia inmediata {'; '.join(partes)}",
    )


def codigo_verificacion(
    *,
    fecha_simulacion: date,
    saldo_uf: float,
    tasa_venta_pct: float,
    causante: Persona,
    conyuge: Persona | None,
    hijos: tuple[Hijo, ...],
    meses_garantizados: int,
    meses_aumento_temporal: int,
    porcentaje_aumento_temporal: float,
    anios_diferidos: int,
    porcentaje_rvd: float,
) -> str:
    """Código de verificación determinístico (sha256, 12 hex) de las entradas canónicas (AC-12)."""
    hijos_canon = ";".join(
        f"{h.sexo},{h.nacimiento.isoformat()},{int(h.comun)},{h.invalidez}"
        for h in sorted(hijos, key=lambda h: (h.nacimiento.isoformat(), h.sexo))
    )
    canonico = "|".join(
        [
            MODELO_VERSION,
            fecha_simulacion.isoformat(),
            repr(round(float(saldo_uf), 6)),
            repr(round(float(tasa_venta_pct), 6)),
            causante.sexo,
            causante.nacimiento.isoformat(),
            f"{conyuge.sexo},{conyuge.nacimiento.isoformat()}" if conyuge else "-",
            hijos_canon or "-",
            str(int(meses_garantizados)),
            str(int(meses_aumento_temporal)),
            repr(round(float(porcentaje_aumento_temporal), 6)),
            str(int(anios_diferidos)),
            repr(round(float(porcentaje_rvd), 6)),
        ]
    )
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()[:12]


def validar_edades(
    *,
    fecha_simulacion: date,
    causante: Persona,
    conyuge: Persona | None,
    hijos: tuple[Hijo, ...],
    anios_diferidos: int,
) -> None:
    """Rechaza (422) edades fuera de los rangos validados por escenario (AC-4)."""
    edad = _edad_anios(causante.nacimiento, fecha_simulacion)
    if anios_diferidos > 0:
        minimo, maximo = EDAD_CAUSANTE_RENTA_TEMPORAL
    elif conyuge is not None:
        minimo, maximo = EDAD_CAUSANTE_CON_CONYUGE
    elif hijos:
        minimo, maximo = EDAD_CAUSANTE_CON_HIJOS
    else:
        minimo, maximo = EDAD_CAUSANTE_INDIVIDUAL
    if not minimo <= edad <= maximo:
        raise SimulacionInvalidaError(
            f"La edad del causante ({edad} años) está fuera del rango validado ({minimo}–{maximo})."
        )
    if conyuge is not None:
        edad_conyuge = _edad_anios(conyuge.nacimiento, fecha_simulacion)
        if not EDAD_CONYUGE[0] <= edad_conyuge <= EDAD_CONYUGE[1]:
            raise SimulacionInvalidaError(
                f"La edad del cónyuge ({edad_conyuge} años) está fuera del rango validado "
                f"({EDAD_CONYUGE[0]}–{EDAD_CONYUGE[1]})."
            )
    for i, h in enumerate(hijos, 1):
        edad_hijo = _edad_anios(h.nacimiento, fecha_simulacion)
        if not EDAD_HIJO[0] <= edad_hijo <= EDAD_HIJO[1]:
            raise SimulacionInvalidaError(
                f"La edad del hijo {i} ({edad_hijo} años) está fuera del rango validado "
                f"({EDAD_HIJO[0]}–{EDAD_HIJO[1]})."
            )


class SimuladorService:
    """Servicio de orquestación del simulador (motor + auditoría)."""

    @staticmethod
    def can_simulate(user: AuthenticatedUser | None) -> bool:
        if user is None:
            return False
        return is_superuser(user.role) or user.role in {"executive", "coordinator"}

    @staticmethod
    def can_simulate_sin_lead(user: AuthenticatedUser | None) -> bool:
        """Regla única de quién puede usar la calculadora sin partir de un lead (AC-1).

        La usan tanto la ruta ``/simulador`` como el enlace de la barra superior. Solo los
        Socios (``ceo``/``cto``) y el Coordinador (``coordinator``); el ``executive`` conserva
        el simulador desde un lead exactamente como hoy (``can_simulate``).
        """
        if user is None:
            return False
        return is_superuser(user.role) or user.role == "coordinator"

    def simular(
        self,
        *,
        fecha_simulacion: date,
        saldo_uf: float,
        tasa_venta_pct: float,
        causante: Persona,
        conyuge: Persona | None,
        hijos: tuple[Hijo, ...],
        meses_garantizados: int,
        meses_aumento_temporal: int,
        porcentaje_aumento_temporal: float,
        anios_diferidos: int,
        porcentaje_rvd: float,
    ) -> Resultado:
        validar_edades(
            fecha_simulacion=fecha_simulacion,
            causante=causante,
            conyuge=conyuge,
            hijos=hijos,
            anios_diferidos=anios_diferidos,
        )
        try:
            return simular(
                fecha_simulacion=fecha_simulacion,
                saldo_uf=saldo_uf,
                tasa_venta_pct=tasa_venta_pct,
                causante=causante,
                conyuge=conyuge,
                hijos=hijos,
                meses_garantizados=meses_garantizados,
                meses_aumento_temporal=meses_aumento_temporal,
                porcentaje_aumento_temporal=porcentaje_aumento_temporal,
                anios_diferidos=anios_diferidos,
                porcentaje_rvd=porcentaje_rvd,
            )
        except NoValidadoError as exc:
            raise SimulacionInvalidaError(str(exc)) from exc
        except ValueError as exc:
            raise SimulacionInvalidaError(str(exc)) from exc

    def record_event(
        self,
        *,
        id_lead: Any,
        actor: AuthenticatedUser,
        tipo_escenario: str,
        codigo: str,
        fecha_simulacion: date,
        saldo_uf: float,
        tasa_venta_pct: float,
        valor_uf: float | None,
        meses_garantizados: int,
        meses_aumento_temporal: int,
        porcentaje_aumento_temporal: float,
        anios_diferidos: int,
        porcentaje_rvd: float,
        causante: Persona,
        conyuge: Persona | None,
        hijos: tuple[Hijo, ...],
        resultado: Resultado,
    ) -> None:
        record_simulacion_event(
            id_lead=id_lead,
            actor_subject=actor.subject,
            role=actor.role,
            tipo_escenario=tipo_escenario,
            version_modelo=MODELO_VERSION,
            codigo_verificacion=codigo,
            fecha_simulacion=fecha_simulacion,
            saldo_uf=saldo_uf,
            tasa_venta_pct=tasa_venta_pct,
            valor_uf=valor_uf,
            meses_garantizados=meses_garantizados,
            meses_aumento_temporal=meses_aumento_temporal,
            pct_aumento_temporal=porcentaje_aumento_temporal,
            anios_diferidos=anios_diferidos,
            porcentaje_rvd=porcentaje_rvd,
            causante=causante,
            conyuge=conyuge,
            hijos=hijos,
            resultado=resultado,
        )
