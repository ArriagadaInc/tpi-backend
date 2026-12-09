"""Servicio de aplicación del simulador de renta vitalicia (SIM-RV-V1).

Orquesta el motor puro (:mod:`app.simulador_pension`), la generación del PDF efímero y el
evento funcional de auditoría. Las entradas y el resultado se guardan únicamente como
evidencia append-only en ``tpi.auditoria.detalle`` (solo escritura, sin nombres ni
identificadores directos); no se altera el lead.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

from app.auth.models import AuthenticatedUser, is_superuser
from app.services.simulador_auditoria import record_simulacion_event, record_simulacion_events_multi
from app.services.simulador_pdf import (
    FilaEstudioPDF,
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
    generar_pdf_estudio,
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
    "generar_pdf_estudio",
    "FilaEstudioPDF",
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


# ---------------------------------------------------------------------------
# Estudio de pensión (CRM-SIM-3-ESTUDIO-PENSION): reglas del estudio de trabajo
# ---------------------------------------------------------------------------

# Tope de filas por estudio y tope de tamaño del campo ``estudio`` (AC-1, AC-3).
MAX_FILAS_ESTUDIO = 10
ESTUDIO_FIELD_MAX_BYTES = 8192

# Rangos de cada condición de fila (los mismos del borde web, AC-3).
_TASA_MIN, _TASA_MAX = 0.5, 8.0
_GARANTIA_MAX = 480
_AUMENTO_MAX = 600
_PORCENTAJE_MAX = 100.0


class EstudioInvalidoError(ValueError):
    """El campo ``estudio`` no es válido (mal formado, fuera de rango o demasiado grande)."""


class EstudioDatosFijosError(ValueError):
    """Los datos fijos cambiaron con un estudio en curso."""


@dataclass(frozen=True)
class CondicionesEstudio:
    """Condiciones de una fila del estudio (tasa, meses garantizados, meses y % de aumento)."""

    tasa_venta_pct: float
    meses_garantizados: int
    meses_aumento_temporal: int
    porcentaje_aumento_temporal: float


def clasificar_fila_estudio(fila: CondicionesEstudio | FilaEstudioPDF) -> str:
    """Clasifica una fila: ``opcion_i`` (sin aumento) o ``opcion_ii`` (con aumento)."""
    return "opcion_ii" if fila.meses_aumento_temporal > 0 else "opcion_i"


def datos_fijos_desde(
    *,
    saldo_uf: float | None,
    valor_uf: float | None,
    causante: Persona | None,
    conyuge: Persona | None,
    hijos: tuple[Hijo, ...],
) -> dict[str, Any]:
    """Normaliza los datos fijos (AC-3) para la huella y el guardado, sin HTML ni cifras calculadas."""
    hijos_ordenados = sorted(hijos, key=lambda h: (h.nacimiento.isoformat(), h.sexo))

    def _persona(p: Persona | None) -> dict[str, Any] | None:
        return None if p is None else {"sexo": p.sexo, "nacimiento": p.nacimiento.isoformat()}

    return {
        "saldo_uf": None if saldo_uf is None else round(float(saldo_uf), 6),
        "valor_uf": None if valor_uf is None else round(float(valor_uf), 6),
        "causante": _persona(causante),
        "conyuge": _persona(conyuge),
        "hijos": [
            {
                "sexo": h.sexo,
                "nacimiento": h.nacimiento.isoformat(),
                "comun": bool(h.comun),
                "invalidez": h.invalidez,
            }
            for h in hijos_ordenados
        ],
    }


def huella_datos_fijos(datos_fijos: dict[str, Any]) -> str:
    """Huella determinística (sha256) de los datos fijos que el servidor emite y revalida (AC-3)."""
    canonico = json.dumps(datos_fijos, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _meses_entero(valor: Any) -> int:
    """Convierte a entero una condición de meses; rechaza no enteros (AC-3)."""
    numero = float(valor)
    if not numero.is_integer():
        raise EstudioInvalidoError
    return int(numero)


def _parse_condiciones(item: Any) -> CondicionesEstudio:
    """Valida una fila del campo ``estudio`` y la convierte en ``CondicionesEstudio``."""
    if not isinstance(item, dict):
        raise EstudioInvalidoError
    try:
        tasa = float(item["tasa"])
        meses_garantizados = _meses_entero(item["meses_garantizados"])
        meses_aumento = _meses_entero(item["meses_aumento_temporal"])
        porcentaje = float(item["porcentaje_aumento_temporal"])
    except (KeyError, TypeError, ValueError, EstudioInvalidoError):
        raise EstudioInvalidoError from None
    if not _TASA_MIN <= tasa <= _TASA_MAX:
        raise EstudioInvalidoError
    if not 0 <= meses_garantizados <= _GARANTIA_MAX:
        raise EstudioInvalidoError
    if not 0 <= meses_aumento <= _AUMENTO_MAX:
        raise EstudioInvalidoError
    if not 0 <= porcentaje <= _PORCENTAJE_MAX:
        raise EstudioInvalidoError
    return CondicionesEstudio(
        tasa_venta_pct=tasa,
        meses_garantizados=meses_garantizados,
        meses_aumento_temporal=meses_aumento,
        porcentaje_aumento_temporal=porcentaje,
    )


def parse_estudio(raw: Any) -> list[CondicionesEstudio]:
    """Parsea y valida el campo oculto ``estudio`` (JSON) sin lanzar excepciones ajenas.

    Un valor vacío (``None`` o string en blanco) es un estudio vacío. Cualquier estructura
    inválida (no lista, más de 10 filas, valores fuera de rango o más de 8 KB) levanta
    ``EstudioInvalidoError``.
    """
    if raw is None:
        return []
    if isinstance(raw, str):
        if len(raw.encode("utf-8")) > ESTUDIO_FIELD_MAX_BYTES:
            raise EstudioInvalidoError
        texto = raw.strip()
        if not texto:
            return []
        try:
            data = json.loads(texto)
        except (ValueError, TypeError):
            raise EstudioInvalidoError from None
    else:
        data = raw
    if not isinstance(data, list):
        raise EstudioInvalidoError
    if len(data) > MAX_FILAS_ESTUDIO:
        raise EstudioInvalidoError
    return [_parse_condiciones(item) for item in data]


def recalcular_estudio(
    condiciones: list[CondicionesEstudio],
    *,
    fecha_simulacion: date,
    saldo_uf: float,
    valor_uf: float | None,
    causante: Persona,
    conyuge: Persona | None,
    hijos: tuple[Hijo, ...],
) -> list[FilaEstudioPDF]:
    """Recalcula todas las filas con el motor y la fecha de hoy (AC-3): nunca usa cifras del cliente."""
    service = SimuladorService()
    tiene_conyuge = conyuge is not None
    filas: list[FilaEstudioPDF] = []
    for c in condiciones:
        resultado = service.simular(
            fecha_simulacion=fecha_simulacion,
            saldo_uf=saldo_uf,
            tasa_venta_pct=c.tasa_venta_pct,
            causante=causante,
            conyuge=conyuge,
            hijos=hijos,
            meses_garantizados=c.meses_garantizados,
            meses_aumento_temporal=c.meses_aumento_temporal,
            porcentaje_aumento_temporal=c.porcentaje_aumento_temporal,
            anios_diferidos=0,
            porcentaje_rvd=100.0,
        )
        codigo = codigo_verificacion(
            fecha_simulacion=fecha_simulacion,
            saldo_uf=saldo_uf,
            tasa_venta_pct=c.tasa_venta_pct,
            causante=causante,
            conyuge=conyuge,
            hijos=hijos,
            meses_garantizados=c.meses_garantizados,
            meses_aumento_temporal=c.meses_aumento_temporal,
            porcentaje_aumento_temporal=c.porcentaje_aumento_temporal,
            anios_diferidos=0,
            porcentaje_rvd=100.0,
        )
        escenario = clasificar_escenario(
            anios_diferidos=0,
            tiene_conyuge=tiene_conyuge,
            n_hijos=len(hijos),
            con_garantia_aumento=bool(c.meses_garantizados or c.meses_aumento_temporal),
        )
        filas.append(
            FilaEstudioPDF(
                tasa_venta_pct=c.tasa_venta_pct,
                meses_garantizados=c.meses_garantizados,
                meses_aumento_temporal=c.meses_aumento_temporal,
                porcentaje_aumento_temporal=c.porcentaje_aumento_temporal,
                pension=resultado.pension_mensual,
                codigo=codigo,
                resultado=resultado,
                escenario_tipo=escenario.tipo,
                escenario_descripcion=escenario.descripcion,
            )
        )
    return filas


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

    def record_estudio_events(
        self,
        *,
        id_lead: Any,
        actor: AuthenticatedUser,
        fecha_simulacion: date,
        saldo_uf: float,
        valor_uf: float | None,
        causante: Persona,
        conyuge: Persona | None,
        hijos: tuple[Hijo, ...],
        filas: list[FilaEstudioPDF],
    ) -> None:
        """Registra N eventos de simulación (uno por fila) en una sola transacción (AC-7)."""
        rows = [
            {
                "actor_subject": actor.subject,
                "role": actor.role,
                "tipo_escenario": f.escenario_tipo,
                "version_modelo": MODELO_VERSION,
                "codigo_verificacion": f.codigo,
                "fecha_simulacion": fecha_simulacion,
                "saldo_uf": saldo_uf,
                "tasa_venta_pct": f.tasa_venta_pct,
                "valor_uf": valor_uf,
                "meses_garantizados": f.meses_garantizados,
                "meses_aumento_temporal": f.meses_aumento_temporal,
                "pct_aumento_temporal": f.porcentaje_aumento_temporal,
                "anios_diferidos": 0,
                "porcentaje_rvd": 100.0,
                "causante": causante,
                "conyuge": conyuge,
                "hijos": hijos,
                "resultado": f.resultado,
            }
            for f in filas
        ]
        record_simulacion_events_multi(id_lead=id_lead, rows=rows)
