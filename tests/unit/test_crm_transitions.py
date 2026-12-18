"""Unit tests for the embudo de 8 estados transition rules (CRM-EMBUDO-2-REGLAS)."""

from __future__ import annotations

import pytest

from app.models.crm_states import CRM_STATE_CONTRACT
from app.models.crm_transitions import (
    MOTIVO_NO_RECONTACTAR,
    MOTIVOS_PERDIDA,
    PerdidaValidationError,
    allowed_transition_targets,
    potential_target_states,
    validate_perdida_payload,
    validate_transition,
)


def test_los_seis_motivos_de_perdida_son_los_del_check_de_014() -> None:
    assert MOTIVOS_PERDIDA == (
        "no le interesa",
        "no contestó en 14 días",
        "datos erróneos",
        "se arrepintió en el trámite",
        "pidió no ser contactado",
        "otro",
    )


# --------------------------------------------------------------------------- #
# Coordinador (AC-3 + AC-4)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("origen", "destino"),
    [
        ("asignado", "en_seguimiento"),
        ("asignado", "reunion_agendada"),
        ("en_seguimiento", "reunion_agendada"),
        ("reunion_agendada", "reunion_realizada"),
        ("reunion_agendada", "en_seguimiento"),
        ("reunion_realizada", "en_tramite"),
        ("reunion_realizada", "en_seguimiento"),
        ("en_tramite", "cerrado"),
    ],
)
def test_coordinador_transiciones_permitidas(origen: str, destino: str) -> None:
    validate_transition("coordinator", origen, destino)


@pytest.mark.parametrize(
    ("origen", "destino"),
    [
        ("asignado", "reunion_realizada"),
        ("asignado", "en_tramite"),
        ("asignado", "cerrado"),
        ("en_seguimiento", "en_tramite"),
        ("en_seguimiento", "cerrado"),
        ("reunion_agendada", "cerrado"),
        ("reunion_agendada", "en_tramite"),
        ("reunion_realizada", "cerrado"),
        ("en_tramite", "en_seguimiento"),
        ("nuevo", "en_seguimiento"),
        ("cerrado", "en_seguimiento"),
    ],
)
def test_coordinador_transiciones_rechazadas(origen: str, destino: str) -> None:
    with pytest.raises(ValueError):
        validate_transition("coordinator", origen, destino)


@pytest.mark.parametrize(
    "origen",
    ["asignado", "en_seguimiento", "reunion_agendada", "reunion_realizada", "en_tramite"],
)
def test_coordinador_puede_pasar_a_perdido_desde_los_cinco_estados(origen: str) -> None:
    validate_transition("coordinator", origen, "perdido")


@pytest.mark.parametrize("origen", ["nuevo", "cerrado"])
def test_coordinador_no_pasa_a_perdido_desde_nuevo_ni_cerrado(origen: str) -> None:
    with pytest.raises(ValueError):
        validate_transition("coordinator", origen, "perdido")


def test_coordinador_reabre_perdido_a_en_seguimiento() -> None:
    validate_transition("coordinator", "perdido", "en_seguimiento", current_motivo_perdida="otro")


def test_coordinador_no_reabre_perdido_a_otro_estado() -> None:
    with pytest.raises(ValueError):
        validate_transition("coordinator", "perdido", "cerrado", current_motivo_perdida="otro")


# --------------------------------------------------------------------------- #
# Runner (AC-5)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("origen", "destino"),
    [
        ("asignado", "en_seguimiento"),
        ("asignado", "reunion_agendada"),
        ("asignado", "perdido"),
        ("en_seguimiento", "reunion_agendada"),
        ("en_seguimiento", "perdido"),
        ("reunion_agendada", "en_seguimiento"),
        ("reunion_agendada", "perdido"),
    ],
)
def test_runner_transiciones_permitidas(origen: str, destino: str) -> None:
    validate_transition("advisor", origen, destino)


@pytest.mark.parametrize(
    "destino",
    ["nuevo", "reunion_realizada", "en_tramite", "cerrado"],
)
def test_runner_no_puede_fijar_estados_reservados(destino: str) -> None:
    with pytest.raises(PermissionError):
        validate_transition("advisor", "asignado", destino)


def test_runner_no_puede_fijar_asignado() -> None:
    with pytest.raises(ValueError):
        validate_transition("advisor", "asignado", "asignado")


@pytest.mark.parametrize(
    "origen",
    ["nuevo", "reunion_realizada", "en_tramite", "cerrado", "perdido"],
)
def test_runner_no_mueve_leads_fuera_de_su_alcance(origen: str) -> None:
    with pytest.raises(PermissionError):
        validate_transition("advisor", origen, "en_seguimiento")


def test_runner_no_reabre_perdido() -> None:
    with pytest.raises(PermissionError):
        validate_transition("advisor", "perdido", "en_seguimiento")


# --------------------------------------------------------------------------- #
# Socio (AC-6)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("role", ["ceo", "cto"])
@pytest.mark.parametrize(
    ("origen", "destino"),
    [
        ("nuevo", "en_seguimiento"),
        ("asignado", "reunion_realizada"),
        ("en_seguimiento", "cerrado"),
        ("reunion_agendada", "perdido"),
        ("reunion_realizada", "cerrado"),
        ("en_tramite", "cerrado"),
        ("cerrado", "en_seguimiento"),
    ],
)
def test_socio_mueve_cualquier_estado_salvo_asignado(role: str, origen: str, destino: str) -> None:
    validate_transition(role, origen, destino)


def test_socio_no_puede_fijar_asignado() -> None:
    with pytest.raises(ValueError):
        validate_transition("ceo", "en_seguimiento", "asignado")


@pytest.mark.parametrize("role", ["ceo", "cto"])
@pytest.mark.parametrize("origen", CRM_STATE_CONTRACT)
def test_socio_no_puede_fijar_nuevo(role: str, origen: str) -> None:
    """Ningún perfil —incluido el Socio— mueve un lead hacia «nuevo» (AC-4)."""
    if origen == "nuevo":
        # El no-op hacia el estado actual sigue aceptado.
        validate_transition(role, origen, "nuevo")
        return
    with pytest.raises(ValueError):
        validate_transition(role, origen, "nuevo")


def test_socio_reabre_perdido_a_en_seguimiento() -> None:
    validate_transition("ceo", "perdido", "en_seguimiento", current_motivo_perdida="otro")


def test_socio_no_reabre_perdido_a_otro_estado() -> None:
    with pytest.raises(ValueError):
        validate_transition("ceo", "perdido", "cerrado", current_motivo_perdida="otro")


@pytest.mark.parametrize("role", ["coordinator", "ceo", "cto"])
def test_no_reabre_perdido_con_pidio_no_ser_contactado(role: str) -> None:
    with pytest.raises(ValueError):
        validate_transition(
            role, "perdido", "en_seguimiento", current_motivo_perdida=MOTIVO_NO_RECONTACTAR
        )


# --------------------------------------------------------------------------- #
# Payload de pérdida (AC-4)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("motivo", MOTIVOS_PERDIDA)
def test_motivos_de_perdida_validos(motivo: str) -> None:
    validate_perdida_payload(motivo, None)


def test_perdida_sin_motivo_se_rechaza() -> None:
    with pytest.raises(PerdidaValidationError):
        validate_perdida_payload(None, None)


def test_perdida_con_motivo_invalido_se_rechaza() -> None:
    with pytest.raises(PerdidaValidationError):
        validate_perdida_payload("no sé", None)


def test_perdida_detalle_opcional_y_hasta_300() -> None:
    validate_perdida_payload("otro", None)
    validate_perdida_payload("otro", "x" * 300)
    with pytest.raises(PerdidaValidationError):
        validate_perdida_payload("otro", "x" * 301)


# --------------------------------------------------------------------------- #
# Opciones de la UI por perfil
# --------------------------------------------------------------------------- #


def test_potential_target_states_por_perfil() -> None:
    assert potential_target_states("advisor") == {"en_seguimiento", "reunion_agendada", "perdido"}
    assert "nuevo" not in potential_target_states("coordinator")
    assert "asignado" not in potential_target_states("coordinator")
    assert "perdido" in potential_target_states("coordinator")
    # Ningún perfil —incluido el Socio— puede fijar «nuevo» (CRM-EMBUDO-3-AJUSTES, AC-4).
    assert "nuevo" not in potential_target_states("ceo")
    assert "nuevo" not in potential_target_states("cto")
    assert "asignado" not in potential_target_states("ceo")


# --------------------------------------------------------------------------- #
# Destinos permitidos por estado (espejo de validate_transition) para la UI
# --------------------------------------------------------------------------- #


def test_allowed_transition_targets_runner() -> None:
    assert allowed_transition_targets("advisor", "asignado") == {
        "en_seguimiento",
        "reunion_agendada",
        "perdido",
    }
    assert allowed_transition_targets("advisor", "en_seguimiento") == {
        "reunion_agendada",
        "perdido",
    }
    # Fuera del alcance del runner no hay destinos.
    assert allowed_transition_targets("advisor", "nuevo") == frozenset()
    assert allowed_transition_targets("advisor", "cerrado") == frozenset()
    assert allowed_transition_targets("advisor", "perdido") == frozenset()


def test_allowed_transition_targets_coordinator() -> None:
    assert allowed_transition_targets("coordinator", "asignado") == {
        "en_seguimiento",
        "reunion_agendada",
        "perdido",
    }
    assert allowed_transition_targets("coordinator", "en_tramite") == {"cerrado", "perdido"}
    assert allowed_transition_targets("coordinator", "cerrado") == frozenset()
    assert allowed_transition_targets("coordinator", "nuevo") == frozenset()
    # Reapertura de un lead perdido.
    assert allowed_transition_targets("coordinator", "perdido", "otro") == {"en_seguimiento"}
    assert (
        allowed_transition_targets("coordinator", "perdido", MOTIVO_NO_RECONTACTAR) == frozenset()
    )


def test_allowed_transition_targets_socio() -> None:
    # El socio puede fijar todo salvo asignado, nuevo y el estado actual.
    all_states = {
        "nuevo",
        "asignado",
        "en_seguimiento",
        "reunion_agendada",
        "reunion_realizada",
        "en_tramite",
        "cerrado",
        "perdido",
    }
    assert allowed_transition_targets("ceo", "nuevo") == all_states - {"asignado", "nuevo"}
    # Desde cualquier otro estado «nuevo» tampoco es destino (AC-4).
    assert "nuevo" not in allowed_transition_targets("ceo", "en_seguimiento")
    assert "nuevo" not in allowed_transition_targets("cto", "cerrado")
    # Reapertura de un lead perdido.
    assert allowed_transition_targets("ceo", "perdido", "otro") == {"en_seguimiento"}
    assert allowed_transition_targets("cto", "perdido", MOTIVO_NO_RECONTACTAR) == frozenset()


def test_allowed_transition_targets_nunca_incluye_asignado_ni_actual() -> None:
    for role in ("advisor", "coordinator", "ceo", "cto", "tester", "operations", "admin"):
        targets = allowed_transition_targets(role, "en_seguimiento", None)
        assert "asignado" not in targets, role
        assert "en_seguimiento" not in targets, role


# --------------------------------------------------------------------------- #
# Espejo exhaustivo con validate_transition y potential_target_states (R5)
# --------------------------------------------------------------------------- #


def test_allowed_transition_targets_espeja_validate_transition_exhaustivo() -> None:
    """R5: para todo rol x estado x motivo, los destinos ofrecidos coinciden con
    los que ``validate_transition`` acepta (excluyendo el no-op al estado actual)
    y caen dentro de ``potential_target_states`` del perfil."""
    roles = ("advisor", "coordinator", "ceo", "cto", "tester", "operations", "admin")
    motivos = (None,) + MOTIVOS_PERDIDA
    for role in roles:
        allowed_universe = potential_target_states(role)
        for current in CRM_STATE_CONTRACT:
            for motivo in motivos:
                allowed = allowed_transition_targets(role, current, motivo)
                assert allowed <= allowed_universe, (role, current, motivo, allowed)

                accepted = set()
                for target in CRM_STATE_CONTRACT:
                    if target == current:
                        # ``validate_transition`` acepta el no-op, pero la UI nunca
                        # lo ofrece como destino (AC-2).
                        continue
                    try:
                        validate_transition(role, current, target, current_motivo_perdida=motivo)
                    except (ValueError, PermissionError):
                        continue
                    accepted.add(target)

                assert allowed == accepted, (role, current, motivo, allowed, accepted)
