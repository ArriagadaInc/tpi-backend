"""Pruebas del cálculo puro del «Recorrido del lead» (CRM-EMBUDO-5-LINEA-TIEMPO, AC-2/AC-3).

Cubren el calculador ``build_lead_funnel_timeline`` con etapas inicial, intermedia,
cerrada, perdida (con motivo), retrocesos, saltos de etapa, alias históricos y ausencia
total de historial. El calculador no consulta la base de datos: recibe los eventos ya
cargados y devuelve una estructura determinista que la plantilla renderiza.
"""

from __future__ import annotations

from datetime import datetime

from app.web.lead_funnel_timeline import (
    FunnelPerdido,
    LeadFunnelTimeline,
    build_lead_funnel_timeline,
)

_PROGRESSIVE = [
    "nuevo",
    "asignado",
    "en_seguimiento",
    "reunion_agendada",
    "reunion_realizada",
    "en_tramite",
    "cerrado",
]


def _ev(estado: str, dt: datetime) -> dict:
    return {"timestamp": dt, "estado_nuevo": estado}


def _build(**overrides: object) -> LeadFunnelTimeline:
    kwargs: dict[str, object] = {
        "estado_lead": None,
        "motivo_perdida": None,
        "fecha_ingreso": None,
        "created_at": None,
        "history_events": [],
        "now": datetime(2026, 12, 13, 9, 0),
    }
    kwargs.update(overrides)
    return build_lead_funnel_timeline(**kwargs)


def test_etapa_inicial_nuevo() -> None:
    nuevo = datetime(2026, 12, 4, 9, 0)
    now = datetime(2026, 12, 13, 9, 0)
    tl = _build(estado_lead="nuevo", fecha_ingreso=nuevo, created_at=nuevo, now=now)

    assert [s.estado for s in tl.stages] == _PROGRESSIVE
    assert [s.visual for s in tl.stages] == [
        "current",
        "future",
        "future",
        "future",
        "future",
        "future",
        "future",
    ]
    assert tl.stages[0].fecha_corta == "04/12"
    assert tl.stages[0].duracion_label == "9 días"
    assert tl.perdido is None
    assert tl.resumen == "9 días en proceso"


def test_etapa_intermedia_en_seguimiento() -> None:
    nuevo = datetime(2026, 12, 4, 9, 0)
    asignado = datetime(2026, 12, 5, 9, 0)
    seguimiento = datetime(2026, 12, 8, 9, 0)
    now = datetime(2026, 12, 13, 9, 0)
    events = [_ev("asignado", asignado), _ev("en_seguimiento", seguimiento)]
    tl = _build(
        estado_lead="en_seguimiento",
        fecha_ingreso=nuevo,
        created_at=nuevo,
        history_events=events,
        now=now,
    )

    assert [s.visual for s in tl.stages] == [
        "completed",
        "completed",
        "current",
        "future",
        "future",
        "future",
        "future",
    ]
    assert tl.stages[0].fecha_corta == "04/12"
    assert tl.stages[0].duracion_label == "1 día"
    assert tl.stages[1].fecha_corta == "05/12"
    assert tl.stages[1].duracion_label == "3 días"
    assert tl.stages[2].fecha_corta == "08/12"
    assert tl.stages[2].duracion_label == "5 días"
    assert tl.resumen == "9 días en proceso"


def test_etapa_cerrada() -> None:
    nuevo = datetime(2026, 12, 4, 9, 0)
    asignado = datetime(2026, 12, 5, 9, 0)
    cerrado = datetime(2026, 12, 20, 9, 0)
    now = datetime(2026, 12, 21, 9, 0)
    events = [_ev("asignado", asignado), _ev("cerrado", cerrado)]
    tl = _build(
        estado_lead="cerrado",
        fecha_ingreso=nuevo,
        created_at=nuevo,
        history_events=events,
        now=now,
    )

    assert tl.stages[6].estado == "cerrado"
    assert tl.stages[6].visual == "current"
    assert tl.stages[6].fecha_corta == "20/12"
    assert tl.stages[6].duracion_label is None  # cerrado es terminal, no acumula tiempo
    assert tl.resumen == "Cerrado en 16 días"


def test_perdida_con_motivo() -> None:
    nuevo = datetime(2026, 12, 4, 9, 0)
    asignado = datetime(2026, 12, 5, 9, 0)
    perdido = datetime(2026, 12, 8, 9, 0)
    now = datetime(2026, 12, 13, 9, 0)
    events = [_ev("asignado", asignado), _ev("perdido", perdido)]
    tl = _build(
        estado_lead="perdido",
        motivo_perdida="  no le interesa  ",
        fecha_ingreso=nuevo,
        created_at=nuevo,
        history_events=events,
        now=now,
    )

    assert isinstance(tl.perdido, FunnelPerdido)
    assert tl.perdido.fecha_corta == "08/12"
    assert tl.perdido.motivo == "no le interesa"
    assert tl.stages[0].visual == "completed"
    assert tl.stages[1].visual == "completed"
    assert tl.stages[1].duracion_label == "3 días"  # asignado -> perdido
    assert tl.stages[2].visual == "future"
    assert tl.resumen == "Perdido tras 4 días"


def test_saltos_de_etapa_se_muestran_sin_fecha() -> None:
    nuevo = datetime(2026, 12, 4, 9, 0)
    asignado = datetime(2026, 12, 5, 9, 0)
    en_tramite = datetime(2026, 12, 10, 9, 0)
    now = datetime(2026, 12, 13, 9, 0)
    events = [_ev("asignado", asignado), _ev("en_tramite", en_tramite)]
    tl = _build(
        estado_lead="en_tramite",
        fecha_ingreso=nuevo,
        created_at=nuevo,
        history_events=events,
        now=now,
    )

    assert tl.stages[0].visual == "completed"
    assert tl.stages[1].visual == "completed"
    # Etapas saltadas (sin evento de entrada): honestas, sin fecha ni duración.
    assert tl.stages[2].visual == "completed"
    assert tl.stages[2].fecha_corta is None
    assert tl.stages[2].duracion_label is None
    assert tl.stages[3].fecha_corta is None
    assert tl.stages[4].fecha_corta is None
    assert tl.stages[5].visual == "current"
    assert tl.stages[5].fecha_corta == "10/12"


def test_retroceso_no_lanza_error_y_usa_primera_entrada() -> None:
    nuevo = datetime(2026, 12, 4, 9, 0)
    asignado = datetime(2026, 12, 5, 9, 0)
    seguimiento = datetime(2026, 12, 6, 9, 0)
    reunion = datetime(2026, 12, 8, 9, 0)
    seguimiento_regresion = datetime(2026, 12, 10, 9, 0)
    now = datetime(2026, 12, 13, 9, 0)
    events = [
        _ev("asignado", asignado),
        _ev("en_seguimiento", seguimiento),
        _ev("reunion_agendada", reunion),
        _ev("en_seguimiento", seguimiento_regresion),
    ]
    tl = _build(
        estado_lead="en_seguimiento",
        fecha_ingreso=nuevo,
        created_at=nuevo,
        history_events=events,
        now=now,
    )

    # La posición actual es en_seguimiento (retroceso): reunion_agendada queda futura.
    assert tl.stages[2].visual == "current"
    assert tl.stages[2].fecha_corta == "06/12"  # primera entrada
    assert tl.stages[3].visual == "future"
    assert tl.stages[3].fecha_corta is None  # futura se muestra «—»


def test_alias_historicos_normalizados() -> None:
    nuevo = datetime(2026, 12, 4, 9, 0)
    sin_contacto = datetime(2026, 12, 5, 9, 0)
    ficha_generada = datetime(2026, 12, 8, 9, 0)
    now = datetime(2026, 12, 13, 9, 0)
    events = [_ev("sin_contacto", sin_contacto), _ev("ficha_generada", ficha_generada)]
    tl = _build(
        estado_lead="reunion_realizada",
        fecha_ingreso=nuevo,
        created_at=nuevo,
        history_events=events,
        now=now,
    )

    assert tl.stages[1].fecha_corta == "05/12"  # sin_contacto -> asignado
    assert tl.stages[4].visual == "current"
    assert tl.stages[4].fecha_corta == "08/12"  # ficha_generada -> reunion_realizada


def test_sin_historial_no_lanza_error() -> None:
    nuevo = datetime(2026, 12, 4, 9, 0)
    now = datetime(2026, 12, 13, 9, 0)
    tl = _build(
        estado_lead="en_seguimiento",
        fecha_ingreso=nuevo,
        created_at=nuevo,
        history_events=[],
        now=now,
    )

    assert tl.stages[0].visual == "completed"
    assert tl.stages[0].fecha_corta == "04/12"
    assert tl.stages[0].duracion_label is None  # sin evento siguiente
    assert tl.stages[1].visual == "completed"
    assert tl.stages[1].fecha_corta is None
    assert tl.stages[2].visual == "current"
    assert tl.stages[2].fecha_corta is None
    assert tl.resumen == "9 días en proceso"


def test_estado_desconocido_no_lanza_error() -> None:
    nuevo = datetime(2026, 12, 4, 9, 0)
    asignado = datetime(2026, 12, 5, 9, 0)
    now = datetime(2026, 12, 13, 9, 0)
    tl = _build(
        estado_lead="estado_que_no_existe",
        fecha_ingreso=nuevo,
        created_at=nuevo,
        history_events=[_ev("asignado", asignado)],
        now=now,
    )

    # Sin estado reconocible, la última etapa alcanzada (asignado) es la actual.
    assert tl.stages[1].visual == "current"
    assert tl.perdido is None
    assert tl.resumen == "9 días en proceso"


def test_perdida_sin_motivo_ni_fecha() -> None:
    tl = _build(estado_lead="perdido", history_events=[], now=datetime(2026, 12, 13, 9, 0))

    assert isinstance(tl.perdido, FunnelPerdido)
    assert tl.perdido.fecha_corta is None
    assert tl.perdido.motivo is None
    assert tl.resumen == "Perdido tras < 1 día"
