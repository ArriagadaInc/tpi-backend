"""Pruebas unitarias de ``EstudioPensionService.guardar`` (CRM-SIM-3-ESTUDIO-PENSION).

Cubren la decisión del servidor de actualizar o guardar una copia propia según la ruta
(AC-8, AC-11): el ``estudio_id`` abierto solo se actualiza cuando pertenece a la ruta
actual (mismo ``id_lead``, o ambos ``None`` en la ruta sin lead) y el usuario es su autor
o un Socio. Un ``estudio_id`` de otro lead (o de lead en la ruta sin lead, o sin lead en
la ruta de un lead) se ignora y se guarda como copia propia de la ruta, con autor y con
Socio.
"""

from __future__ import annotations

from typing import Any, cast
from unittest.mock import patch
from uuid import UUID

import pytest

from app.auth.models import AuthenticatedUser, UserRole
from app.services.estudio_pension_service import EstudioPensionService

LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")
OTRO_LEAD_ID = UUID("99999999-9999-9999-9999-999999999999")
ESTUDIO_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
NUEVO_ESTUDIO_ID = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"


def _actor(subject: str = "subject-author", role: str = "executive") -> AuthenticatedUser:
    return AuthenticatedUser(
        subject=subject,
        username=f"{role}.local",
        display_name=f"User {role}",
        role=cast(UserRole, role),
    )


def _socio(subject: str = "subject-ceo") -> AuthenticatedUser:
    return _actor(subject, role="ceo")


def _datos_fijos() -> dict[str, Any]:
    return {
        "saldo_uf": 3000.0,
        "valor_uf": None,
        "causante": {"sexo": "H", "nacimiento": "1960-01-15"},
        "conyuge": None,
        "hijos": [],
    }


def _simulaciones() -> list[dict[str, Any]]:
    return [
        {
            "tasa": 4.7,
            "meses_garantizados": 0,
            "meses_aumento_temporal": 0,
            "porcentaje_aumento_temporal": 0.0,
        }
    ]


class _FakeCursor:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    def execute(self, sql: str, params: Any = None) -> None:
        self.calls.append((sql, params))

    def __enter__(self) -> _FakeCursor:
        return self

    def __exit__(self, *exc: Any) -> None:
        return None


class _FakeConn:
    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False

    def cursor(self) -> _FakeCursor:
        return _FakeCursor()

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        self.rolled_back = True


class _FakeDB:
    def __init__(self) -> None:
        self.conn = _FakeConn()

    def __enter__(self) -> _FakeConn:
        return self.conn

    def __exit__(self, *exc: Any) -> None:
        return None


class _FakeRepository:
    def __init__(self, existing: dict[str, Any] | None = None) -> None:
        self.existing = existing
        self.insert_calls: list[dict[str, Any]] = []
        self.update_calls: list[dict[str, Any]] = []
        self.count_lead_value = 0
        self.count_sin_lead_value = 0

    def get_by_id(self, id_estudio: Any) -> dict[str, Any] | None:
        return dict(self.existing) if self.existing is not None else None

    def count_by_lead(self, id_lead: Any) -> int:
        return self.count_lead_value

    def count_sin_lead(self, autor_subject: str) -> int:
        return self.count_sin_lead_value

    def insert(self, conn: Any, **kwargs: Any) -> dict[str, Any]:
        self.insert_calls.append(kwargs)
        return {"id_estudio": NUEVO_ESTUDIO_ID, **kwargs}

    def update(self, conn: Any, **kwargs: Any) -> dict[str, Any]:
        self.update_calls.append(kwargs)
        return {"id_estudio": kwargs["id_estudio"], **kwargs}

    def delete(self, conn: Any, id_estudio: Any) -> bool:
        return True


def _estudio(id_lead: Any, *, creado_por_subject: str = "subject-author") -> dict[str, Any]:
    return {
        "id_estudio": ESTUDIO_ID,
        "id_lead": id_lead,
        "creado_por_subject": creado_por_subject,
        "creado_por_nombre": "Autor",
        "nombre_cliente": None,
        "datos_fijos": _datos_fijos(),
        "simulaciones": _simulaciones(),
        "updated_at": None,
    }


def _guardar(
    *,
    existing: dict[str, Any] | None,
    id_lead: Any,
    actor: AuthenticatedUser,
    estudio_id: Any = ESTUDIO_ID,
) -> tuple[_FakeRepository, dict[str, Any], str | None]:
    repo = _FakeRepository(existing=existing)
    servicio = EstudioPensionService(repository=cast(Any, repo))
    with patch(
        "app.services.estudio_pension_service.get_db_connection",
        side_effect=lambda operation=None: _FakeDB(),
    ):
        row, aviso = servicio.guardar(
            id_lead=id_lead,
            nombre_cliente=None,
            datos_fijos=_datos_fijos(),
            simulaciones=_simulaciones(),
            actor=actor,
            estudio_id=estudio_id,
        )
    return repo, row, aviso


# --- La ruta manda: un estudio_id de otra ruta nunca se actualiza (AC-11, R1) ---------


@pytest.mark.parametrize(
    ("existing_id_lead", "route_id_lead", "actor"),
    [
        # estudio_id de otro lead en una ruta de lead
        (OTRO_LEAD_ID, LEAD_ID, "autor"),
        (OTRO_LEAD_ID, LEAD_ID, "socio"),
        # estudio_id de un lead en la ruta sin lead
        (LEAD_ID, None, "autor"),
        (LEAD_ID, None, "socio"),
        # estudio_id sin lead en la ruta de un lead
        (None, LEAD_ID, "autor"),
        (None, LEAD_ID, "socio"),
    ],
)
def test_guardar_no_actualiza_estudio_de_otra_ruta(
    existing_id_lead: Any, route_id_lead: Any, actor: str
) -> None:
    usuario = _actor() if actor == "autor" else _socio()
    repo, row, aviso = _guardar(
        existing=_estudio(existing_id_lead), id_lead=route_id_lead, actor=usuario
    )

    assert repo.update_calls == []
    assert len(repo.insert_calls) == 1
    assert repo.insert_calls[0]["id_lead"] == route_id_lead
    assert repo.insert_calls[0]["creado_por_subject"] == usuario.subject
    assert row["id_estudio"] == NUEVO_ESTUDIO_ID
    assert aviso is None


# --- La ruta coincide: se actualiza o se copia según el permiso (AC-8) -----------------


def test_guardar_actualiza_estudio_de_la_ruta_del_autor() -> None:
    repo, row, _ = _guardar(existing=_estudio(LEAD_ID), id_lead=LEAD_ID, actor=_actor())
    assert repo.update_calls != []
    assert repo.insert_calls == []
    assert row["id_estudio"] == ESTUDIO_ID


def test_guardar_actualiza_estudio_de_la_ruta_por_socio() -> None:
    existing = _estudio(LEAD_ID, creado_por_subject="subject-otro")
    repo, row, _ = _guardar(existing=existing, id_lead=LEAD_ID, actor=_socio())
    assert repo.update_calls != []
    assert repo.insert_calls == []
    assert row["id_estudio"] == ESTUDIO_ID


def test_guardar_copia_estudio_de_la_ruta_si_no_es_autor_ni_socio() -> None:
    existing = _estudio(LEAD_ID, creado_por_subject="subject-otro")
    repo, row, _ = _guardar(existing=existing, id_lead=LEAD_ID, actor=_actor())
    assert repo.update_calls == []
    assert len(repo.insert_calls) == 1
    assert repo.insert_calls[0]["id_lead"] == LEAD_ID
    assert repo.insert_calls[0]["creado_por_subject"] == "subject-author"
    assert row["id_estudio"] == NUEVO_ESTUDIO_ID


def test_guardar_actualiza_estudio_sin_lead_en_ruta_sin_lead() -> None:
    repo, row, _ = _guardar(existing=_estudio(None), id_lead=None, actor=_actor())
    assert repo.update_calls != []
    assert repo.insert_calls == []
    assert row["id_estudio"] == ESTUDIO_ID
