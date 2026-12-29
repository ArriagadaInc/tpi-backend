"""Pruebas de integración de «crear lead referido desde el Estudio de pensión».

Verifican contra PostgreSQL (F-2) que ``SolicitudService.registrar_lead_referido_desde_estudio``
persiste el lead referido en estado ``nuevo`` y sin asignación activa, con
``origen_lead='referido'`` y ``fuente_actual='estudio_pension'``, y que vincula un estudio
guardado o guarda simulaciones en curso con ``nombre_cliente=NULL``, todo en una sola
transacción (con rollback completo si falla la vinculación).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, cast
from unittest.mock import patch
from uuid import UUID

import pytest
from psycopg import connect
from psycopg.rows import dict_row

from app.auth.models import AuthenticatedUser, UserRole
from app.config import Settings, get_settings
from app.database.healthcheck import full_health_check
from app.models.solicitud import (
    ConsentimientosData,
    PersonaData,
    RegistrarSolicitudRequest,
    SolicitudData,
)
from app.services.estudio_pension_service import EstudioPensionService
from app.services.solicitud_service import SolicitudService

pytestmark = pytest.mark.integration

_ACCIONES_ESTUDIO = "('estudio_pension_vinculado', 'estudio_pension_guardado')"


@pytest.fixture(scope="session", autouse=True)
def _verify_db() -> None:
    if not full_health_check().get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integración")


def _actor() -> AuthenticatedUser:
    return AuthenticatedUser(
        subject="subject-ceo",
        username="ceo.local",
        display_name="Socio Demo",
        role=cast(UserRole, "ceo"),
    )


def _service() -> SolicitudService:
    return SolicitudService(settings=Settings(APP_ENV="testing", LEAD_NOTIFICATIONS_ENABLED=False))


def _catalogo_id(service: SolicitudService, metodo: str) -> UUID:
    items = getattr(service, metodo)()
    assert items, f"Catálogo vacío: {metodo}"
    return UUID(str(items[0]["id"]))


def _request(service: SolicitudService, rut: str = "12.345.678-5") -> RegistrarSolicitudRequest:
    return RegistrarSolicitudRequest(
        persona=PersonaData(
            rut=rut,
            nombre_completo="Cliente Referido",
            email="referido@example.com",
            telefono="+56912345678",
            fecha_nacimiento=date(1960, 1, 15),
        ),
        solicitud=SolicitudData(
            genero_id=_catalogo_id(service, "get_catalogo_genero"),
            estado_civil_id=_catalogo_id(service, "get_catalogo_estado_civil"),
            afp_id=_catalogo_id(service, "get_catalogo_afp"),
            saldo_afp=Decimal("5000000"),
        ),
        consentimientos=ConsentimientosData(
            acepta_terminos=True,
            acepta_politica_privacidad=True,
            finalidad_contacto=True,
        ),
    )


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


def _limpiar() -> None:
    """Deja limpia la base de referidos, estudios y su auditoría (orden de FKs).

    Las hijas que referencian ``tpi.leads`` (auditoria, consentimientos, asignaciones) se
    borran antes que el propio lead; el estudio y sus eventos se borran aparte (los eventos
    de «guardar» de un estudio sin lead llevan ``id_lead=NULL`` y se cubren por ``accion``).
    """
    with connect(get_settings().get_database_url(), autocommit=True) as conn:
        conn.execute(
            "DELETE FROM tpi.auditoria WHERE accion LIKE 'estudio_pension_%' "
            "OR id_lead IN (SELECT id_lead FROM tpi.leads WHERE origen_lead = 'referido')"
        )
        conn.execute(
            "DELETE FROM tpi.consentimientos WHERE id_lead IN "
            "(SELECT id_lead FROM tpi.leads WHERE origen_lead = 'referido')"
        )
        conn.execute(
            "DELETE FROM tpi.asignaciones WHERE id_lead IN "
            "(SELECT id_lead FROM tpi.leads WHERE origen_lead = 'referido')"
        )
        conn.execute("DELETE FROM tpi.estudios_pension")
        conn.execute("DELETE FROM tpi.leads WHERE origen_lead = 'referido'")


def _lead(lead_id: Any) -> dict[str, Any] | None:
    with connect(get_settings().get_database_url(), row_factory=dict_row) as conn:
        row = conn.execute(
            "SELECT estado_lead, origen_lead, fuente_actual FROM tpi.leads " "WHERE id_lead = %s",
            (str(lead_id),),
        ).fetchone()
        return dict(row) if row else None


def _n_asignaciones(lead_id: Any) -> int:
    with connect(get_settings().get_database_url(), row_factory=dict_row) as conn:
        row = conn.execute(
            "SELECT count(*) AS n FROM tpi.asignaciones WHERE id_lead = %s",
            (str(lead_id),),
        ).fetchone()
        return int(row["n"])


def _estudio(id_estudio: Any) -> dict[str, Any] | None:
    with connect(get_settings().get_database_url(), row_factory=dict_row) as conn:
        row = conn.execute(
            "SELECT id_lead, nombre_cliente, jsonb_array_length(simulaciones) AS n "
            "FROM tpi.estudios_pension WHERE id_estudio = %s",
            (str(id_estudio),),
        ).fetchone()
        return dict(row) if row else None


def _n_eventos(accion: str, id_estudio: Any | None = None) -> int:
    with connect(get_settings().get_database_url(), row_factory=dict_row) as conn:
        if id_estudio is None:
            row = conn.execute(
                "SELECT count(*) AS n FROM tpi.auditoria WHERE accion = %s", (accion,)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT count(*) AS n FROM tpi.auditoria "
                "WHERE accion = %s AND detalle->>'id_estudio' = %s",
                (accion, str(id_estudio)),
            ).fetchone()
        return int(row["n"])


def test_persiste_lead_referido_sin_asignacion() -> None:
    _limpiar()
    service = _service()
    response = service.registrar_lead_referido_desde_estudio(_request(service), actor=_actor())
    assert response.estado_lead == "nuevo"

    lead = _lead(response.id_lead)
    assert lead is not None
    assert lead["estado_lead"] == "nuevo"
    assert lead["origen_lead"] == "referido"
    assert lead["fuente_actual"] == "estudio_pension"
    assert _n_asignaciones(response.id_lead) == 0

    _limpiar()


def test_vincula_estudio_guardado_sin_lead() -> None:
    _limpiar()
    service = _service()
    actor = _actor()

    row, _ = EstudioPensionService().guardar(
        id_lead=None,
        nombre_cliente="Cliente Sin Lead",
        datos_fijos=_datos_fijos(),
        simulaciones=_simulaciones(),
        actor=actor,
    )
    id_estudio = row["id_estudio"]

    response = service.registrar_lead_referido_desde_estudio(
        _request(service), actor=actor, estudio_id=id_estudio
    )

    estudio = _estudio(id_estudio)
    assert estudio is not None
    assert str(estudio["id_lead"]) == str(response.id_lead)
    assert estudio["nombre_cliente"] is None
    assert _n_eventos("estudio_pension_vinculado", id_estudio) == 1

    _limpiar()


def test_guarda_simulaciones_en_curso_con_nombre_nulo() -> None:
    _limpiar()
    service = _service()

    response = service.registrar_lead_referido_desde_estudio(
        _request(service),
        actor=_actor(),
        datos_fijos=_datos_fijos(),
        simulaciones=_simulaciones(),
    )

    with connect(get_settings().get_database_url(), row_factory=dict_row) as conn:
        row = conn.execute(
            "SELECT id_estudio, id_lead, nombre_cliente, "
            "jsonb_array_length(simulaciones) AS n "
            "FROM tpi.estudios_pension WHERE id_lead = %s",
            (str(response.id_lead),),
        ).fetchone()
    assert row is not None
    assert str(row["id_lead"]) == str(response.id_lead)
    assert row["nombre_cliente"] is None  # nombre_cliente NULL
    assert int(row["n"]) == 1
    assert _n_eventos("estudio_pension_guardado", row["id_estudio"]) == 1

    _limpiar()


def test_rollback_completo_si_falla_la_vinculacion() -> None:
    _limpiar()
    service = _service()

    with patch(
        "app.services.solicitud_service.record_estudio_event",
        side_effect=RuntimeError("falla forzada"),
    ):
        with pytest.raises(RuntimeError):
            service.registrar_lead_referido_desde_estudio(
                _request(service, rut="11.111.111-1"),
                actor=_actor(),
                datos_fijos=_datos_fijos(),
                simulaciones=_simulaciones(),
            )

    # Nada quedó a medias: ni lead, ni estudio, ni evento de auditoría.
    with connect(get_settings().get_database_url(), row_factory=dict_row) as conn:
        lead_row = conn.execute(
            "SELECT count(*) AS n FROM tpi.leads WHERE origen_lead = 'referido'"
        ).fetchone()
        estudio_row = conn.execute("SELECT count(*) AS n FROM tpi.estudios_pension").fetchone()
        audit_row = conn.execute(
            f"SELECT count(*) AS n FROM tpi.auditoria WHERE accion IN {_ACCIONES_ESTUDIO}"
        ).fetchone()
    assert int(lead_row["n"]) == 0
    assert int(estudio_row["n"]) == 0
    assert int(audit_row["n"]) == 0
