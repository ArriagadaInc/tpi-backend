"""Unit tests for study timeline items (CRM-UI-3-SEGUIMIENTO-Y-CACHE, AC-1/AC-2).

The «Estudios de pensión» card and the Seguimiento share the same read
(``tpi.estudios_pension``); these tests pin the presentation contract: a study
becomes one timeline item, exposes author and simulation count but never client
data, and merges into the timeline with the same stable sort.
"""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.web.presentation import build_study_timeline_items, merge_timeline_items

_TZ = ZoneInfo("America/Santiago")


def _study(
    updated_at: datetime | None,
    *,
    creado_por_nombre: str = "Socio Demo",
    creado_por_subject: str = "subject-ceo",
    n_simulaciones: int = 3,
    id_estudio: str = "11111111-1111-1111-1111-111111111111",
) -> dict:
    return {
        "id_estudio": id_estudio,
        "updated_at": updated_at,
        "creado_por_subject": creado_por_subject,
        "creado_por_nombre": creado_por_nombre,
        "nombre_cliente": "Cliente Secreto",
        "n_simulaciones": n_simulaciones,
    }


def test_study_item_exposes_author_count_and_link_fields_but_no_client_data() -> None:
    items = build_study_timeline_items([_study(datetime(2026, 12, 1, 10, 0, tzinfo=_TZ))])

    assert len(items) == 1
    item = items[0]
    assert item["kind"] == "study"
    assert item["display_time"] == "01/12/2026 10:00"
    assert item["author"] == "Socio Demo"
    assert item["n_simulaciones"] == 3
    assert item["id_estudio"] == "11111111-1111-1111-1111-111111111111"
    # AC-2: nunca nombre del cliente, fechas de nacimiento, saldo ni cifras.
    assert "nombre_cliente" not in item
    assert "Cliente Secreto" not in item.values()


def test_study_author_falls_back_to_subject_when_name_is_missing() -> None:
    estudio = _study(datetime(2026, 12, 1, 10, 0, tzinfo=_TZ), creado_por_nombre=None)

    item = build_study_timeline_items([estudio])[0]

    assert item["author"] == "subject-ceo"


def test_study_timestamp_is_displayed_in_america_santiago() -> None:
    utc_time = datetime(2026, 12, 1, 13, 30, tzinfo=UTC)

    item = build_study_timeline_items([_study(utc_time)])[0]

    assert item["display_time"] == utc_time.astimezone(_TZ).strftime("%d/%m/%Y %H:%M")
    assert item["timestamp"].tzinfo is not None


def test_study_without_timestamp_is_skipped() -> None:
    assert build_study_timeline_items([_study(None)]) == []


def test_study_merges_chronologically_and_ranks_after_simulation_on_tie() -> None:
    moment = datetime(2026, 9, 5, 10, 0, tzinfo=_TZ)
    note = {
        "kind": "note",
        "timestamp": moment,
        "display_time": "05/09/2026 10:00",
        "author": "Alvaro",
        "text": "nota",
    }
    study_item = build_study_timeline_items([_study(moment)])[0]
    merged = merge_timeline_items([note], [study_item])

    assert [item["kind"] for item in merged] == ["study", "note"]
    # El orden cronológico descendente se respeta al mezclar con otras fuentes.
    earlier = datetime(2026, 9, 4, 9, 0, tzinfo=_TZ)
    merged = merge_timeline_items([note], build_study_timeline_items([_study(earlier)]))
    assert [item["kind"] for item in merged] == ["note", "study"]
