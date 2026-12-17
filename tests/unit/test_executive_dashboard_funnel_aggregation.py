"""Funnel aggregation test: legacy codes sum into their 8-state equivalent (AC-9)."""

from __future__ import annotations

from app.config import Settings
from app.models.executive_dashboard import DashboardFilters
from app.services.executive_dashboard_service import ExecutiveDashboardService


class _FunnelRepo:
    def get_funnel(self, filters, cutover=None):
        return {
            "cutover": "2026-09-01",
            "cobertura_completa": True,
            "excluidos_pre_cutover": 0,
            "denominador": 6,
            "steps": [
                {"origen": "nuevo", "destino": "asignado", "n": 3},
                {"origen": "nuevo", "destino": "sin_contacto", "n": 1},
                {"origen": "asignado", "destino": "en_seguimiento", "n": 2},
                {"origen": "sin_contacto", "destino": "en_seguimiento", "n": 1},
                {"origen": "en_seguimiento", "destino": "no_interesado", "n": 1},
                {"origen": "en_seguimiento", "destino": "perdido", "n": 1},
            ],
            "bases": {"nuevo": 4, "asignado": 2, "sin_contacto": 1, "en_seguimiento": 2},
        }


def _service() -> ExecutiveDashboardService:
    return ExecutiveDashboardService(
        repository=_FunnelRepo(),  # type: ignore[arg-type]
        settings=Settings(APP_ENV="testing", LEAD_STATE_HISTORY_CUTOVER="2026-09-01"),
    )


def test_funnel_suma_codigos_legacy_a_su_equivalente() -> None:
    funnel = _service()._build_funnel(DashboardFilters.from_raw())
    by_key = {(step.origen, step.destino): step for step in funnel.steps}

    # sin_contacto -> asignado se suma: nuevo -> asignado = 3 + 1.
    assert by_key[("nuevo", "asignado")].n == 4
    # sin_contacto -> en_seguimiento se suma a asignado -> en_seguimiento: 2 + 1.
    assert by_key[("asignado", "en_seguimiento")].n == 3
    # no_interesado -> perdido se suma a en_seguimiento -> perdido: 1 + 1.
    assert by_key[("en_seguimiento", "perdido")].n == 2

    # Las etiquetas y las bases usan el equivalente canónico del embudo.
    assert by_key[("nuevo", "asignado")].origen_label == "Nuevo"
    assert by_key[("en_seguimiento", "perdido")].destino_label == "Perdido"
    assert by_key[("asignado", "en_seguimiento")].base == 3


class _SelfLoopRepo:
    def get_funnel(self, filters, cutover=None):
        return {
            "cutover": "2026-09-01",
            "cobertura_completa": True,
            "excluidos_pre_cutover": 0,
            "denominador": 3,
            "steps": [
                {"origen": "nuevo", "destino": "asignado", "n": 2},
                {"origen": "sin_contacto", "destino": "asignado", "n": 1},
                {"origen": "asignado", "destino": "en_seguimiento", "n": 1},
            ],
            "bases": {"nuevo": 2, "asignado": 2},
        }


def test_funnel_descarta_pasos_con_origen_igual_al_destino() -> None:
    """R4: al agregar los legacy, un paso que queda origen==destino se descarta.

    ``sin_contacto→asignado`` agrega a ``asignado→asignado`` (no es una transición del
    embudo) y no debe aparecer como paso.
    """
    service = ExecutiveDashboardService(
        repository=_SelfLoopRepo(),  # type: ignore[arg-type]
        settings=Settings(APP_ENV="testing", LEAD_STATE_HISTORY_CUTOVER="2026-09-01"),
    )
    funnel = service._build_funnel(DashboardFilters.from_raw())
    by_key = {(step.origen, step.destino): step for step in funnel.steps}

    assert ("asignado", "asignado") not in by_key
    assert ("nuevo", "asignado") in by_key
    assert ("asignado", "en_seguimiento") in by_key
    assert by_key[("nuevo", "asignado")].n == 2
    assert by_key[("asignado", "en_seguimiento")].n == 1
