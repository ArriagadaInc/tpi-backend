"""AC-8: un lead en ``en_tramite`` conserva ``en_tramite`` a través de la agenda."""

from __future__ import annotations

from app.repositories.agenda_repository import AgendaRepository


def test_lead_en_tramite_conserva_en_tramite_en_cualquier_operacion() -> None:
    for default_target in ("reunion_agendada", "reunion_realizada", "en_seguimiento"):
        assert (
            AgendaRepository._lead_estado_tras_agenda("en_tramite", default_target) == "en_tramite"
        )


def test_otros_estados_conservan_el_comportamiento_actual() -> None:
    assert (
        AgendaRepository._lead_estado_tras_agenda("asignado", "reunion_agendada")
        == "reunion_agendada"
    )
    assert (
        AgendaRepository._lead_estado_tras_agenda("en_seguimiento", "reunion_agendada")
        == "reunion_agendada"
    )
    assert (
        AgendaRepository._lead_estado_tras_agenda("reunion_agendada", "reunion_realizada")
        == "reunion_realizada"
    )
    assert (
        AgendaRepository._lead_estado_tras_agenda("reunion_agendada", "en_seguimiento")
        == "en_seguimiento"
    )
