"""Application service for the Executive CRM Dashboard (H3.3.4, Parte B).

Coordinates the aggregate repository queries and assembles the typed response
contract with the two explicit scopes (``current_snapshot`` vs
``period_activity``). Access is server-side only: ``ceo``/``cto`` (superusers);
the caller must reject any other role before invoking this service so that no
dashboard query runs for unauthorized access.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date
from typing import Any, TypeVar, cast

from app.auth.models import AuthenticatedUser, is_superuser
from app.config import Settings, get_settings
from app.models.crm_states import (
    CRM_STATE_CONTRACT,
    crm_state_aggregate_key,
    crm_state_label,
    iter_crm_state_options,
)
from app.models.crm_transitions import MOTIVO_NO_RECONTACTAR, MOTIVOS_PERDIDA
from app.models.executive_dashboard import (
    GRUPO_COORDINADOR,
    GRUPO_RUNNER,
    GRUPO_SIN_ASESOR,
    GRUPO_SOCIO,
    SECTION_ANTIGUEDAD,
    SECTION_ASESORES,
    SECTION_CATEGORIAS,
    SECTION_ESTADO,
    SECTION_EVOLUCION,
    SECTION_FUNNEL,
    SECTION_MOTIVOS,
    SECTION_RESUMEN,
    SECTION_TIEMPOS,
    AlertTarget,
    AntiguedadBucket,
    AsesorRow,
    CurrentSnapshot,
    DashboardFilters,
    DistribucionBucket,
    EstadoAsesorCell,
    EstadoBucket,
    EvolucionPoint,
    ExecutiveDashboard,
    Funnel,
    FunnelStage,
    FunnelStep,
    MotivoPerdidaBucket,
    PeriodActivity,
    TiempoMetric,
    estancamiento_dias_default,
    percentage,
)
from app.repositories.executive_dashboard_repository import (
    ExecutiveDashboardRepository,
    dashboard_read_snapshot,
)

_SIN_ASESOR_LABEL = "Sin asesor"

_logger = logging.getLogger(__name__)

_T = TypeVar("_T")


class ExecutiveDashboardService:
    """Builds the executive dashboard contract from aggregate repository data."""

    def __init__(
        self,
        repository: ExecutiveDashboardRepository | None = None,
        settings: Settings | None = None,
        *,
        estancamiento_dias: int = estancamiento_dias_default(),
    ) -> None:
        self.repository = repository or ExecutiveDashboardRepository()
        self.settings = settings or get_settings()
        self.estancamiento_dias = estancamiento_dias

    def can_access(self, user: AuthenticatedUser | None) -> bool:
        """Return True only for superuser roles (ceo, cto)."""
        return user is not None and is_superuser(user.role)

    @property
    def cutover(self) -> date | None:
        return self.settings.lead_state_history_cutover

    def build_executive_dashboard(self, filters: DashboardFilters) -> ExecutiveDashboard:
        """Assemble both scopes from bounded aggregate queries (no per-lead fan-out).

        The whole render runs inside a single ``REPEATABLE READ READ ONLY``
        snapshot (``dashboard_read_snapshot``), so the KPIs, alerts, charts, funnel
        and advisor table all observe the same database state and cannot mix two
        instants under concurrent writes.

        Each section is isolated: if one aggregate query fails, that section is
        reported as failed and the rest of the dashboard still renders (each query
        runs in its own savepoint, so a failure never aborts the shared snapshot).
        A failed section is never presented as a zero.
        """
        with dashboard_read_snapshot():
            failed: list[str] = []
            snapshot = self._build_snapshot(filters, failed)
            period = self._build_period(filters, failed)
            alerts = [
                AlertTarget(
                    key="sin_asignar",
                    count=snapshot.sin_asignar,
                    filters={"sin_asignar": True},
                ),
                AlertTarget(
                    key="estancados",
                    count=snapshot.estancados,
                    filters={"estancado": True},
                ),
            ]
            return ExecutiveDashboard(
                filters=filters,
                current_snapshot=snapshot,
                period_activity=period,
                alerts=alerts,
                failed_sections=tuple(failed),
            )

    def _section(
        self,
        section: str,
        failed: list[str],
        producer: Callable[[], _T],
        fallback: _T,
    ) -> _T:
        """Run one section, recording a failure instead of propagating it.

        Only the section name and the exception class are logged: never the query,
        its parameters, or any row content.
        """
        try:
            return producer()
        except Exception as exc:  # noqa: BLE001 - section isolation is the point
            if section not in failed:
                failed.append(section)
            _logger.warning(
                "executive_dashboard section failed section=%s error_type=%s",
                section,
                type(exc).__name__,
            )
            return fallback

    def _build_snapshot(self, filters: DashboardFilters, failed: list[str]) -> CurrentSnapshot:
        total, cartera_activa, sin_asignar, estancados = self._snapshot_kpis(filters, failed)
        casos_por_estado = self._snapshot_casos_por_estado(filters, failed, total)
        antiguedad = self._snapshot_antiguedad(filters, failed, cartera_activa)
        estancados_por_antiguedad = self._snapshot_estancados_por_antiguedad(
            filters, failed, estancados
        )
        cartera_por_asesor = self._snapshot_cartera_por_asesor(filters, failed)
        casos_por_estado_y_asesor = self._snapshot_casos_por_estado_y_asesor(filters, failed)
        categorias = self._snapshot_categorias(filters, failed, total)
        motivos_perdida = self._snapshot_motivos_perdida(filters, failed)

        return CurrentSnapshot(
            total_leads=total,
            cartera_activa=cartera_activa,
            sin_asignar=sin_asignar,
            estancados=estancados,
            casos_por_estado=casos_por_estado,
            antiguedad=antiguedad,
            estancados_por_antiguedad=estancados_por_antiguedad,
            cartera_por_asesor=cartera_por_asesor,
            casos_por_estado_y_asesor=casos_por_estado_y_asesor,
            distribucion_afp=categorias[0],
            distribucion_origen=categorias[1],
            distribucion_fuente=categorias[2],
            motivos_perdida=motivos_perdida,
        )

    def _snapshot_kpis(
        self, filters: DashboardFilters, failed: list[str]
    ) -> tuple[int, int, int, int]:
        kpis = self._section(
            SECTION_RESUMEN,
            failed,
            lambda: self.repository.get_kpi_snapshot(filters),
            {"total_leads": 0, "cartera_activa": 0, "sin_asignar": 0},
        )
        total = int(kpis["total_leads"])
        cartera_activa = int(kpis["cartera_activa"])
        sin_asignar = int(kpis["sin_asignar"])
        estancados = self._section(
            SECTION_RESUMEN,
            failed,
            lambda: self.repository.get_estancados(filters, self.estancamiento_dias),
            0,
        )
        return total, cartera_activa, sin_asignar, estancados

    def _snapshot_casos_por_estado(
        self, filters: DashboardFilters, failed: list[str], total: int
    ) -> list[EstadoBucket]:
        return self._section(
            SECTION_ESTADO,
            failed,
            lambda: self._build_casos_por_estado(filters, total),
            cast(list[EstadoBucket], []),
        )

    def _build_casos_por_estado(self, filters: DashboardFilters, total: int) -> list[EstadoBucket]:
        """8 funnel stages in order, zero-filled; legacy codes sum into their canonical stage.

        Unknown states are preserved at the end (in the repository's n-desc order),
        so no lead is hidden and no legacy code is double-counted.
        """
        counts: dict[str, int] = {}
        for row in self.repository.get_casos_por_estado(filters):
            key = crm_state_aggregate_key(row["estado"]) or str(row["estado"])
            counts[key] = counts.get(key, 0) + int(row["n"])

        buckets: list[EstadoBucket] = []
        for estado in CRM_STATE_CONTRACT:
            n = counts.pop(estado, 0)
            buckets.append(
                EstadoBucket(
                    estado=estado,
                    label=crm_state_label(estado),
                    n=n,
                    denominador=total,
                    percentage=percentage(n, total),
                )
            )
        for estado, n in counts.items():
            buckets.append(
                EstadoBucket(
                    estado=estado,
                    label=crm_state_label(estado),
                    n=n,
                    denominador=total,
                    percentage=percentage(n, total),
                )
            )
        return buckets

    def _snapshot_motivos_perdida(
        self, filters: DashboardFilters, failed: list[str]
    ) -> list[MotivoPerdidaBucket]:
        return self._section(
            SECTION_MOTIVOS,
            failed,
            lambda: self._build_motivos_perdida(filters),
            cast(list[MotivoPerdidaBucket], []),
        )

    def _build_motivos_perdida(self, filters: DashboardFilters) -> list[MotivoPerdidaBucket]:
        """Six canonical loss motives + "Sin motivo registrado" when needed (AC-2).

        Returns an empty list when there are no lost leads at all, so the UI can
        show the "Sin leads en estado Perdido" empty state instead of six "0/0"
        rows.
        """
        by_motivo: dict[str, int] = {}
        sin_motivo = 0
        for row in self.repository.get_motivos_perdida(filters):
            raw = row.get("motivo")
            n = int(row["n"])
            if raw is None:
                sin_motivo += n
                continue
            motivo = " ".join(str(raw).strip().split())
            if motivo in MOTIVOS_PERDIDA:
                by_motivo[motivo] = by_motivo.get(motivo, 0) + n
            else:
                # Defensive: a motive outside the contract counts as "sin motivo"
                # so no lost lead disappears from the total.
                sin_motivo += n

        total_perdidos = sum(by_motivo.values()) + sin_motivo
        if total_perdidos == 0:
            # No lost leads at all: report the empty state instead of six
            # canonical rows of "0/0" (AC-2).
            return []
        buckets: list[MotivoPerdidaBucket] = []
        for motivo in MOTIVOS_PERDIDA:
            n = by_motivo.get(motivo, 0)
            buckets.append(
                MotivoPerdidaBucket(
                    motivo=motivo,
                    label=motivo,
                    n=n,
                    denominador=total_perdidos,
                    percentage=percentage(n, total_perdidos),
                    es_no_recontactar=motivo == MOTIVO_NO_RECONTACTAR,
                )
            )
        if sin_motivo > 0:
            buckets.append(
                MotivoPerdidaBucket(
                    motivo=None,
                    label="Sin motivo registrado",
                    n=sin_motivo,
                    denominador=total_perdidos,
                    percentage=percentage(sin_motivo, total_perdidos),
                    es_no_recontactar=False,
                )
            )
        return buckets

    def _snapshot_antiguedad(
        self, filters: DashboardFilters, failed: list[str], cartera_activa: int
    ) -> list[AntiguedadBucket]:
        return self._section(
            SECTION_ANTIGUEDAD,
            failed,
            lambda: [
                AntiguedadBucket(
                    bucket=str(row["bucket"]),
                    n=int(row["n"]),
                    denominador=cartera_activa,
                    percentage=percentage(int(row["n"]), cartera_activa),
                )
                for row in self.repository.get_antiguedad(filters)
            ],
            cast(list[AntiguedadBucket], []),
        )

    def _snapshot_estancados_por_antiguedad(
        self, filters: DashboardFilters, failed: list[str], estancados: int
    ) -> list[AntiguedadBucket]:
        return self._section(
            SECTION_ANTIGUEDAD,
            failed,
            lambda: [
                AntiguedadBucket(
                    bucket=str(row["bucket"]),
                    n=int(row["n"]),
                    denominador=estancados,
                    percentage=percentage(int(row["n"]), estancados),
                )
                for row in self.repository.get_estancados_por_antiguedad(
                    filters, self.estancamiento_dias
                )
            ],
            cast(list[AntiguedadBucket], []),
        )

    def _snapshot_cartera_por_asesor(
        self, filters: DashboardFilters, failed: list[str]
    ) -> list[AsesorRow]:
        return self._section(
            SECTION_ASESORES,
            failed,
            lambda: self._build_asesores(filters),
            cast(list[AsesorRow], []),
        )

    def _snapshot_casos_por_estado_y_asesor(
        self, filters: DashboardFilters, failed: list[str]
    ) -> list[EstadoAsesorCell]:
        return self._section(
            SECTION_ASESORES,
            failed,
            lambda: [
                EstadoAsesorCell(
                    id_asesor=str(row["id_asesor"]) if row.get("id_asesor") is not None else None,
                    nombre=self._asesor_nombre(row.get("nombre")),
                    estado=str(row["estado"]),
                    estado_label=crm_state_label(row["estado"]),
                    n=int(row["n"]),
                    grupo=self._grupo_de_row(row),
                )
                for row in self.repository.get_casos_por_estado_y_asesor(filters)
            ],
            cast(list[EstadoAsesorCell], []),
        )

    def _snapshot_categorias(
        self, filters: DashboardFilters, failed: list[str], total: int
    ) -> tuple[list[DistribucionBucket], list[DistribucionBucket], list[DistribucionBucket]]:
        return self._section(
            SECTION_CATEGORIAS,
            failed,
            lambda: (
                self._distribucion(self.repository.get_distribucion_afp(filters), total),
                self._distribucion(self.repository.get_distribucion_origen(filters), total),
                self._distribucion(self.repository.get_distribucion_fuente(filters), total),
            ),
            cast(
                tuple[
                    list[DistribucionBucket],
                    list[DistribucionBucket],
                    list[DistribucionBucket],
                ],
                ([], [], []),
            ),
        )

    def _build_asesores(self, filters: DashboardFilters) -> list[AsesorRow]:
        """Merge portfolio counts with per-advisor stuck count and response times."""
        metricas = {
            (str(row["id_asesor"]) if row.get("id_asesor") is not None else None): row
            for row in self.repository.get_metricas_operacionales_por_asesor(
                filters, self.estancamiento_dias, self.cutover
            )
        }
        rows: list[AsesorRow] = []
        for row in self.repository.get_cartera_por_asesor(filters):
            id_asesor = str(row["id_asesor"]) if row.get("id_asesor") is not None else None
            extra = metricas.get(id_asesor, {})
            rows.append(
                AsesorRow(
                    id_asesor=id_asesor,
                    nombre=self._asesor_nombre(row.get("nombre")),
                    cartera_total=int(row["cartera_total"]),
                    cartera_activa=int(row["cartera_activa"]),
                    estancados=int(extra.get("estancados") or 0),
                    n_asignacion=int(extra.get("n_asignacion") or 0),
                    tiempo_asignacion_dias=self._media(extra.get("tiempo_asignacion_dias")),
                    n_primera_gestion=int(extra.get("n_primera_gestion") or 0),
                    tiempo_primera_gestion_dias=self._media(
                        extra.get("tiempo_primera_gestion_dias")
                    ),
                    grupo=self._grupo_de_row(row),
                )
            )
        return rows

    def get_filter_options(self) -> dict[str, Any]:
        """Filter options for the MVP categories only (estado, asesor, AFP, origen, fuente)."""
        return {
            "estados": [
                {"value": option.value, "label": option.label}
                for option in iter_crm_state_options()
            ],
            "asesores": [
                {"value": str(row["id_asesor"]), "label": str(row.get("nombre") or "")}
                for row in self.repository.get_asesor_options()
            ],
            "afps": [
                {"value": str(row["id"]), "label": str(row.get("nombre") or "")}
                for row in self.repository.get_afp_options()
            ],
            "origenes": list(self.repository.get_origen_options()),
            "fuentes": list(self.repository.get_fuente_options()),
        }

    def _build_period(self, filters: DashboardFilters, failed: list[str]) -> PeriodActivity:
        leads_ingresados = self._section(
            SECTION_EVOLUCION,
            failed,
            lambda: self.repository.get_leads_ingresados(filters),
            0,
        )
        evolucion = self._section(
            SECTION_EVOLUCION,
            failed,
            lambda: [
                EvolucionPoint(bucket=self._bucket_label(row["bucket"]), n=int(row["n"]))
                for row in self.repository.get_evolucion(filters)
            ],
            cast(list[EvolucionPoint], []),
        )
        funnel = self._section(
            SECTION_FUNNEL,
            failed,
            lambda: self._build_funnel(filters),
            Funnel(
                scope="period_activity",
                cutover=None,
                cobertura_completa=False,
                excluidos_pre_cutover=0,
                denominador=0,
                steps=[],
                periodo_activo=filters.period_active,
            ),
        )
        tiempos = self._section(
            SECTION_TIEMPOS,
            failed,
            lambda: (
                self._tiempo(self.repository.get_tiempo_asignacion(filters)),
                self._tiempo(self.repository.get_tiempo_primera_gestion(filters, self.cutover)),
            ),
            (TiempoMetric(n=0, media_dias=None), TiempoMetric(n=0, media_dias=None)),
        )
        return PeriodActivity(
            leads_ingresados=leads_ingresados,
            evolucion=evolucion,
            funnel=funnel,
            tiempo_asignacion=tiempos[0],
            tiempo_primera_gestion=tiempos[1],
        )

    def _build_funnel(self, filters: DashboardFilters) -> Funnel:
        raw = self.repository.get_funnel(filters, self.cutover)
        # Los códigos legacy del historial se suman a su equivalente del embudo de 8
        # estados (AC-9): sin_contacto→asignado, ficha_generada→reunion_realizada y
        # los tres códigos de perdido→perdido.
        bases: dict[str, int] = {}
        for origen, base in (raw.get("bases") or {}).items():
            origen_key = crm_state_aggregate_key(origen) or str(origen)
            bases[origen_key] = bases.get(origen_key, 0) + int(base)

        aggregated: dict[tuple[str, str], dict[str, Any]] = {}
        for step in raw.get("steps") or []:
            origen = crm_state_aggregate_key(step["origen"]) or str(step["origen"])
            destino = crm_state_aggregate_key(step["destino"]) or str(step["destino"])
            # Al sumar los códigos legacy, un paso puede quedar con origen == destino
            # (p. ej. sin_contacto→asignado se agrega como asignado→asignado); esos
            # pasos no son transiciones del embudo y se descartan (R4 del review).
            if origen == destino:
                continue
            step_key = (origen, destino)
            if step_key not in aggregated:
                aggregated[step_key] = {"origen": origen, "destino": destino, "n": 0}
            aggregated[step_key]["n"] += int(step["n"])

        steps = [
            FunnelStep(
                origen=item["origen"],
                destino=item["destino"],
                origen_label=crm_state_label(item["origen"]),
                destino_label=crm_state_label(item["destino"]),
                n=item["n"],
                base=int(bases.get(item["origen"], 0)),
                rate=percentage(item["n"], int(bases.get(item["origen"], 0))),
            )
            for item in aggregated.values()
        ]
        stages, perdido = self._build_funnel_stages(raw, int(raw.get("denominador") or 0))
        return Funnel(
            scope="period_activity",
            cutover=raw.get("cutover"),
            cobertura_completa=bool(raw.get("cobertura_completa")),
            excluidos_pre_cutover=int(raw.get("excluidos_pre_cutover") or 0),
            denominador=int(raw.get("denominador") or 0),
            steps=steps,
            periodo_activo=filters.period_active,
            stages=stages,
            perdido=perdido,
        )

    @staticmethod
    def _build_funnel_stages(
        raw: dict[str, Any], denominador: int
    ) -> tuple[list[FunnelStage], FunnelStage | None]:
        """Sequential 7-stage funnel + Perdido exit from the reach pairs (AC-1).

        Each progressive stage counts the leads whose *maximum* progressive stage
        reached is that stage or a later one ("alcanzó esta etapa o una
        posterior"). Legacy codes collapse via ``crm_state_aggregate_key``, so a
        lead never counts twice in the same stage. Because a lead that skips a
        stage (e.g. ``asignado -> reunion_agendada``) still counts for the skipped
        stage, ``n`` is non-increasing, ``step_rate <= 100 %`` and
        ``cumulative_rate`` is monotonic. Perdido is the exit and is reported
        apart.
        """
        reached: dict[str, set[str]] = {}
        for row in raw.get("reach") or []:
            raw_state = row.get("raw_state")
            if raw_state is None:
                continue
            key = crm_state_aggregate_key(raw_state) or str(raw_state)
            reached.setdefault(str(row["id_lead"]), set()).add(key)

        progressive = CRM_STATE_CONTRACT[:-1]
        perdido_state = CRM_STATE_CONTRACT[-1]
        index_of = {estado: i for i, estado in enumerate(progressive)}
        max_by_lead: list[int] = []
        perdido_n = 0
        for states in reached.values():
            max_idx = -1
            for estado in states:
                if estado == perdido_state:
                    continue
                idx = index_of.get(estado)
                if idx is not None and idx > max_idx:
                    max_idx = idx
            if max_idx >= 0:
                max_by_lead.append(max_idx)
            if perdido_state in states:
                perdido_n += 1

        # Histogram of the maximum stage reached, then a suffix sum so each stage
        # counts "this stage or later": monotonic and step_rate <= 100 %.
        histogram = [0] * len(progressive)
        for idx in max_by_lead:
            histogram[idx] += 1
        counts: dict[str, int] = {}
        acc = 0
        for i in range(len(progressive) - 1, -1, -1):
            acc += histogram[i]
            counts[progressive[i]] = acc

        ingreso_n = counts[progressive[0]] or denominador
        stages: list[FunnelStage] = []
        anterior_n: int | None = None
        for estado in progressive:
            n = counts[estado]
            stages.append(
                FunnelStage(
                    estado=estado,
                    label=crm_state_label(estado),
                    n=n,
                    cohorte_n=ingreso_n,
                    cumulative_rate=percentage(n, ingreso_n),
                    anterior_n=anterior_n,
                    step_rate=percentage(n, anterior_n) if anterior_n is not None else None,
                )
            )
            anterior_n = n

        perdido = FunnelStage(
            estado=perdido_state,
            label=crm_state_label(perdido_state),
            n=perdido_n,
            cohorte_n=denominador,
            cumulative_rate=percentage(perdido_n, denominador),
            anterior_n=None,
            step_rate=None,
        )
        return stages, perdido

    @staticmethod
    def _distribucion(rows: list[dict[str, Any]], denominador: int) -> list[DistribucionBucket]:
        return [
            DistribucionBucket(
                categoria=str(row["categoria"]),
                n=int(row["n"]),
                denominador=denominador,
                percentage=percentage(int(row["n"]), denominador),
            )
            for row in rows
        ]

    @staticmethod
    def _media(value: Any) -> float | None:
        """Round a mean to two decimals, preserving ``None`` (never a fake zero)."""
        return round(float(value), 2) if value is not None else None

    @staticmethod
    def _tiempo(raw: dict[str, Any]) -> TiempoMetric:
        return TiempoMetric(
            n=int(raw.get("n") or 0),
            media_dias=ExecutiveDashboardService._media(raw.get("media_dias")),
        )

    @staticmethod
    def _bucket_label(value: Any) -> str:
        if value is None:
            return ""
        if hasattr(value, "date"):
            return str(value.date().isoformat())
        return str(value)

    @staticmethod
    def _asesor_nombre(nombre: Any) -> str | None:
        if nombre is None:
            return _SIN_ASESOR_LABEL
        return str(nombre)

    @staticmethod
    def _grupo(rol: Any, atiende_reuniones: Any) -> str:
        """Clasifica un asesor por su perfil (AC-5).

        Coordinador = ``rol='asesor'`` y ``atiende_reuniones=true``; Runner =
        ``rol='asesor'`` y ``atiende_reuniones=false``; Socio = ``rol='socio'``.
        Cualquier otro valor cae en Runner para no ocultar filas inesperadas.
        """
        rol_n = str(rol or "").strip().casefold()
        if rol_n == "socio":
            return GRUPO_SOCIO
        if rol_n == "asesor":
            return GRUPO_COORDINADOR if bool(atiende_reuniones) else GRUPO_RUNNER
        return GRUPO_RUNNER

    @classmethod
    def _grupo_de_row(cls, row: dict[str, Any]) -> str:
        """Grupo de una fila del repositorio (``sin_asesor`` cuando no hay asignacion)."""
        if row.get("id_asesor") is None:
            return GRUPO_SIN_ASESOR
        return cls._grupo(row.get("rol"), row.get("atiende_reuniones"))
