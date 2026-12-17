"""Contract tests for canonical CRM lead states (embudo de 8 estados)."""

from __future__ import annotations

import pytest

from app.models.crm_states import (
    CRM_STATE_CONTRACT,
    CRM_STATE_LABELS,
    CRM_STATE_TONES,
    crm_state_aggregate_key,
    crm_state_filter_terms,
    crm_state_label,
    crm_state_tone,
    normalize_crm_state_for_display,
    normalize_crm_state_for_filter,
    normalize_crm_state_for_write,
)
from app.repositories.solicitud_repository import SolicitudRepository


def test_crm_state_contract_exposes_eight_canonical_values() -> None:
    assert len(CRM_STATE_CONTRACT) == 8
    assert CRM_STATE_CONTRACT == (
        "nuevo",
        "asignado",
        "en_seguimiento",
        "reunion_agendada",
        "reunion_realizada",
        "en_tramite",
        "cerrado",
        "perdido",
    )


def test_crm_state_labels_keep_their_accents() -> None:
    assert CRM_STATE_LABELS["reunion_agendada"] == "Reunión agendada"
    assert CRM_STATE_LABELS["reunion_realizada"] == "Reunión realizada"
    assert CRM_STATE_LABELS["en_tramite"] == "En trámite"
    assert CRM_STATE_LABELS["en_seguimiento"] == "En seguimiento"
    assert CRM_STATE_LABELS["perdido"] == "Perdido"


def test_crm_state_tones_cover_every_contract_state() -> None:
    assert set(CRM_STATE_TONES) == set(CRM_STATE_CONTRACT)
    assert CRM_STATE_TONES["nuevo"] == "info"
    assert CRM_STATE_TONES["reunion_agendada"] == "success"
    assert CRM_STATE_TONES["en_tramite"] == "success"
    assert CRM_STATE_TONES["perdido"] == "error"


def test_repository_returns_canonical_states_independent_of_database_content() -> None:
    assert SolicitudRepository.get_crm_estado_lead_options() == list(CRM_STATE_CONTRACT)


def test_crm_state_display_labels_cover_canonical_and_approved_aliases() -> None:
    assert crm_state_label("nuevo") == "Nuevo"
    assert crm_state_label("pendiente") == "Nuevo"
    assert crm_state_label("reunion_agendada") == "Reunión agendada"
    assert crm_state_label("en_tramite") == "En trámite"
    assert crm_state_label("Cerrado") == "Cerrado"


def test_crm_state_display_maps_legacy_codes_to_their_equivalent() -> None:
    assert crm_state_label("sin_contacto") == "Asignado"
    assert crm_state_label("ficha_generada") == "Reunión realizada"
    assert crm_state_label("no_interesado") == "Perdido"
    assert crm_state_label("datos_erroneos") == "Perdido"
    assert crm_state_label("no_contactado") == "Perdido"
    assert normalize_crm_state_for_display("sin_contacto") == "asignado"
    assert normalize_crm_state_for_display("ficha_generada") == "reunion_realizada"
    assert normalize_crm_state_for_display("no_interesado") == "perdido"


def test_crm_state_display_is_fail_closed_for_ambiguous_values() -> None:
    assert crm_state_label("simulada") == "simulada"
    assert crm_state_label("en gestion") == "en gestion"
    assert crm_state_label("prospecto") == "prospecto"  # retired state shown verbatim
    assert normalize_crm_state_for_display("simulada") is None
    assert normalize_crm_state_for_display("en gestion") is None
    assert normalize_crm_state_for_display("prospecto") is None
    assert crm_state_tone("simulada") == "warning"


def test_unknown_saved_state_is_preserved_without_error() -> None:
    assert crm_state_label("estado_desconocido_xyz") == "estado_desconocido_xyz"
    assert normalize_crm_state_for_display("estado_desconocido_xyz") is None
    assert crm_state_tone("estado_desconocido_xyz") == "warning"
    assert crm_state_aggregate_key("estado_desconocido_xyz") == "estado_desconocido_xyz"


def test_crm_state_filter_terms_expand_approved_aliases() -> None:
    assert crm_state_filter_terms("nuevo") == ("nuevo", "pendiente")
    assert crm_state_filter_terms("pendiente") == ("nuevo", "pendiente")
    assert crm_state_filter_terms("asignado") == ("asignado", "sin_contacto")
    assert crm_state_filter_terms("sin_contacto") == ("asignado", "sin_contacto")
    assert crm_state_filter_terms("reunion_realizada") == ("reunion_realizada", "ficha_generada")
    assert crm_state_filter_terms("perdido") == (
        "perdido",
        "no_interesado",
        "datos_erroneos",
        "no_contactado",
    )
    assert crm_state_filter_terms("Cerrado") == ("cerrado",)
    assert crm_state_filter_terms("reunion_agendada") == ("reunion_agendada",)
    assert normalize_crm_state_for_filter("Pendiente") == "nuevo"


def test_crm_state_aggregate_key_merges_legacy_with_equivalents() -> None:
    assert crm_state_aggregate_key("nuevo") == "nuevo"
    assert crm_state_aggregate_key("pendiente") == "nuevo"
    assert crm_state_aggregate_key("Pendiente") == "nuevo"
    assert crm_state_aggregate_key("sin_contacto") == "asignado"
    assert crm_state_aggregate_key("ficha_generada") == "reunion_realizada"
    assert crm_state_aggregate_key("no_interesado") == "perdido"
    assert crm_state_aggregate_key("aprobada") == "aprobada"


def test_repository_filter_expands_nuevo_to_legacy_pending_server_side() -> None:
    clause, params = SolicitudRepository._build_crm_query_filters(estado_lead="nuevo")
    assert "LOWER(TRIM(l.estado_lead)) IN (%s, %s)" in clause
    assert params == ["nuevo", "pendiente"]


def test_repository_filter_expands_perdido_to_legacy_lost_codes_server_side() -> None:
    clause, params = SolicitudRepository._build_crm_query_filters(estado_lead="perdido")
    assert "LOWER(TRIM(l.estado_lead)) IN (%s, %s, %s, %s)" in clause
    assert params == ["perdido", "no_interesado", "datos_erroneos", "no_contactado"]


def test_crm_state_write_validation_accepts_only_canonical_values() -> None:
    assert normalize_crm_state_for_write("nuevo") == "nuevo"
    assert normalize_crm_state_for_write("en_tramite") == "en_tramite"
    assert normalize_crm_state_for_write("reunion_agendada") == "reunion_agendada"
    with pytest.raises(ValueError):
        normalize_crm_state_for_write("pendiente")
    with pytest.raises(ValueError):
        normalize_crm_state_for_write("Nuevo")
    with pytest.raises(ValueError):
        normalize_crm_state_for_write("estado-inventado")
    # Legacy codes of the old funnel are rejected on write (AC-2).
    for legacy in (
        "sin_contacto",
        "ficha_generada",
        "no_interesado",
        "datos_erroneos",
        "no_contactado",
    ):
        with pytest.raises(ValueError):
            normalize_crm_state_for_write(legacy)
    # Retired states are no longer part of the contract and are rejected on write.
    for retired in (
        "prospecto",
        "contactado",
        "citado",
        "expediente",
        "no_califica",
        "duplicado",
        "dormido",
    ):
        with pytest.raises(ValueError):
            normalize_crm_state_for_write(retired)
