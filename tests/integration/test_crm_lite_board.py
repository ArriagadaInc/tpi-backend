"""Integration tests for CRM lead board queries."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from app.database.healthcheck import full_health_check
from app.models.crm_states import CRM_STATE_CONTRACT
from app.models.solicitud import (
    ConsentimientosData,
    PersonaData,
    RegistrarSolicitudRequest,
    SolicitudData,
)
from app.services.solicitud_service import SolicitudService

pytestmark = pytest.mark.integration

CRM_TZ = ZoneInfo("America/Santiago")


@pytest.fixture(scope="session", autouse=True)
def verify_database():
    health = full_health_check()
    if not health.get("all_ready"):
        pytest.skip("Base de datos no disponible para tests de integración")


@pytest.fixture
def service():
    return SolicitudService()


def test_crm_board_searches_newly_created_lead_and_keeps_existing_columns(service):
    afp_id = UUID(str(service.get_catalogo_afp()[0]["id"]))
    genero_id = UUID(str(service.get_catalogo_genero()[0]["id"]))
    estado_civil_id = UUID(str(service.get_catalogo_estado_civil()[0]["id"]))
    rut = "20123456-7"
    request = RegistrarSolicitudRequest(
        persona=PersonaData(
            rut=rut,
            nombre_completo="CRM Test",
            email="crm.lite.test@example.com",
            telefono="+56911112222",
            fecha_nacimiento=date(1990, 1, 1),
        ),
        solicitud=SolicitudData(
            genero_id=genero_id,
            estado_civil_id=estado_civil_id,
            afp_id=afp_id,
            saldo_afp=Decimal("2500000"),
            comentarios="Lead de prueba para CRM",
        ),
        consentimientos=ConsentimientosData(
            acepta_terminos=True,
            acepta_politica_privacidad=True,
            finalidad_contacto=True,
        ),
    )

    response = service.registrar_solicitud(request)
    try:
        result = service.get_crm_bandeja(page=1, page_size=10, masked=False, search=rut)
        assert result["total"] >= 1
        assert any(row["id_lead"] == response.id_lead for row in result["solicitudes"])
        lead = next(row for row in result["solicitudes"] if row["id_lead"] == response.id_lead)
        assert lead["rut"] == rut
        assert lead["nombre_completo"] == "CRM Test"
        assert "saldo_afp" in lead
        assert "estado_lead" in lead
        assert "created_at" in lead
    finally:
        from app.database.connection import get_db_connection

        with get_db_connection(operation="test_crm_lite_board_cleanup") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM tpi.consentimientos WHERE id_lead = %s",
                    (str(response.id_lead),),
                )
                cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (str(response.id_lead),))
            conn.commit()


def test_crm_board_combines_afp_estado_and_date_filters(service):
    afps = service.get_catalogo_afp()
    generos = service.get_catalogo_genero()
    estados = service.get_catalogo_estado_civil()
    assert afps and generos and estados

    afp_id = UUID(str(afps[0]["id"]))
    afp_name = str(afps[0]["nombre"])
    genero_id = UUID(str(generos[0]["id"]))
    estado_civil_id = UUID(str(estados[0]["id"]))
    rut = "20987654-3"

    request = RegistrarSolicitudRequest(
        persona=PersonaData(
            rut=rut,
            nombre_completo="CRM Filter",
            email="crm.lite.filter@example.com",
            telefono="+56933334444",
            fecha_nacimiento=date(1991, 1, 1),
        ),
        solicitud=SolicitudData(
            genero_id=genero_id,
            estado_civil_id=estado_civil_id,
            afp_id=afp_id,
            saldo_afp=Decimal("3100000"),
            comentarios="Filtro combinado CRM",
        ),
        consentimientos=ConsentimientosData(
            acepta_terminos=True,
            acepta_politica_privacidad=True,
            finalidad_contacto=True,
        ),
    )

    response = service.registrar_solicitud(request)
    try:
        by_name = service.get_crm_bandeja(page=1, page_size=10, masked=False, search="CRM Filter")
        assert by_name["total"] == 1

        lead = by_name["solicitudes"][0]
        lead_date = lead["fecha_ingreso"].astimezone(CRM_TZ).date()

        combined = service.get_crm_bandeja(
            page=1,
            page_size=10,
            masked=False,
            search=rut,
            estado_lead="nuevo",
            afp_id=afp_id,
            date_from=lead_date,
            date_to=lead_date,
        )

        assert combined["total"] == 1
        assert combined["solicitudes"][0]["id_lead"] == response.id_lead
        assert combined["solicitudes"][0]["afp"] == afp_name

        empty = service.get_crm_bandeja(
            page=1,
            page_size=10,
            masked=False,
            date_from=lead_date + timedelta(days=1),
            date_to=lead_date + timedelta(days=1),
        )
        assert empty["total"] == 0
        assert empty["solicitudes"] == []
    finally:
        from app.database.connection import get_db_connection

        with get_db_connection(operation="test_crm_lite_board_cleanup") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM tpi.consentimientos WHERE id_lead = %s",
                    (str(response.id_lead),),
                )
                cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (str(response.id_lead),))
            conn.commit()


def test_crm_board_date_filters_use_santiago_day_boundary(service):
    afp_id = UUID(str(service.get_catalogo_afp()[0]["id"]))
    genero_id = UUID(str(service.get_catalogo_genero()[0]["id"]))
    estado_civil_id = UUID(str(service.get_catalogo_estado_civil()[0]["id"]))
    rut = "20987654-4"

    request = RegistrarSolicitudRequest(
        persona=PersonaData(
            rut=rut,
            nombre_completo="CRM TZ Boundary",
            email="crm.lite.tz.boundary@example.com",
            telefono="+56944445555",
            fecha_nacimiento=date(1991, 1, 1),
        ),
        solicitud=SolicitudData(
            genero_id=genero_id,
            estado_civil_id=estado_civil_id,
            afp_id=afp_id,
            saldo_afp=Decimal("3200000"),
            comentarios="Filtro de fecha en borde UTC/Santiago",
        ),
        consentimientos=ConsentimientosData(
            acepta_terminos=True,
            acepta_politica_privacidad=True,
            finalidad_contacto=True,
        ),
    )

    response = service.registrar_solicitud(request)
    try:
        lead = service.get_solicitud_detalle(response.id_lead)
        assert lead is not None

        fecha_ingreso_utc = datetime(2026, 8, 22, 0, 30, tzinfo=UTC)
        fecha_ingreso_santiago = fecha_ingreso_utc.astimezone(CRM_TZ)
        assert fecha_ingreso_santiago.date().isoformat() == "2026-08-21"

        from app.database.connection import get_db_connection

        with get_db_connection(operation="test_crm_lite_board_timezone_boundary") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE tpi.leads
                       SET fecha_ingreso = %s
                     WHERE id_lead = %s
                    """,
                    (fecha_ingreso_utc, str(response.id_lead)),
                )
            conn.commit()

        boundary_day = fecha_ingreso_santiago.date()
        included = service.get_crm_bandeja(
            page=1,
            page_size=10,
            masked=False,
            search=rut,
            estado_lead="nuevo",
            afp_id=afp_id,
            date_from=boundary_day,
            date_to=boundary_day,
        )

        assert included["total"] == 1
        assert included["solicitudes"][0]["id_lead"] == response.id_lead

        excluded = service.get_crm_bandeja(
            page=1,
            page_size=10,
            masked=False,
            search=rut,
            estado_lead="nuevo",
            afp_id=afp_id,
            date_from=boundary_day + timedelta(days=1),
            date_to=boundary_day + timedelta(days=1),
        )
        assert excluded["total"] == 0
    finally:
        from app.database.connection import get_db_connection

        with get_db_connection(operation="test_crm_lite_board_timezone_cleanup") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM tpi.consentimientos WHERE id_lead = %s",
                    (str(response.id_lead),),
                )
                cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (str(response.id_lead),))
            conn.commit()


def test_fecha_ingreso_dirige_lista_filtros_y_exportacion(service):
    """CRM-ASISTENTE-MCP-4-ENLACES, AC-2: la lista, el orden, los filtros y la
    exportación usan ``fecha_ingreso`` (no ``created_at``), en America/Santiago.

    Un lead con ``fecha_ingreso`` 20/12 23:30 en Chile (21/12 02:30 en UTC) debe
    mostrarse como 20/12, ordenarse y filtrarse por esa fecha, y la exportación
    debe coincidir.
    """
    afp_id = UUID(str(service.get_catalogo_afp()[0]["id"]))
    genero_id = UUID(str(service.get_catalogo_genero()[0]["id"]))
    estado_civil_id = UUID(str(service.get_catalogo_estado_civil()[0]["id"]))

    def _registrar(rut: str, nombre: str) -> UUID:
        return service.registrar_solicitud(
            RegistrarSolicitudRequest(
                persona=PersonaData(
                    rut=rut,
                    nombre_completo=nombre,
                    email=f"{rut}@example.com",
                    telefono="+56900000000",
                    fecha_nacimiento=date(1990, 1, 1),
                ),
                solicitud=SolicitudData(
                    genero_id=genero_id,
                    estado_civil_id=estado_civil_id,
                    afp_id=afp_id,
                    saldo_afp=Decimal("2000000"),
                    comentarios="fecha_ingreso vs created_at",
                ),
                consentimientos=ConsentimientosData(
                    acepta_terminos=True,
                    acepta_politica_privacidad=True,
                    finalidad_contacto=True,
                ),
            )
        ).id_lead

    lead_tarde = _registrar("21000000-3", "Fecha Ingreso Tarde")
    lead_manana = _registrar("21000001-1", "Fecha Ingreso Manana")

    fecha_ingreso_tarde = datetime(2026, 12, 20, 23, 30, tzinfo=CRM_TZ)
    fecha_ingreso_manana = datetime(2026, 12, 21, 10, 0, tzinfo=CRM_TZ)
    created_at_tarde = datetime(2026, 12, 19, 9, 0, tzinfo=CRM_TZ)
    created_at_manana = datetime(2026, 12, 20, 9, 0, tzinfo=CRM_TZ)

    try:
        from app.database.connection import get_db_connection

        with get_db_connection(operation="test_fecha_ingreso_seed") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE tpi.leads SET fecha_ingreso = %s, created_at = %s "
                    "WHERE id_lead = %s",
                    (fecha_ingreso_tarde, created_at_tarde, str(lead_tarde)),
                )
                cur.execute(
                    "UPDATE tpi.leads SET fecha_ingreso = %s, created_at = %s "
                    "WHERE id_lead = %s",
                    (fecha_ingreso_manana, created_at_manana, str(lead_manana)),
                )
            conn.commit()

        # La lista muestra la fecha en America/Santiago como dd/mm/aaaa (20/12,
        # no el 21/12 en que caería en UTC).
        row_tarde = service.get_crm_bandeja(
            page=1, page_size=50, masked=False, search="Fecha Ingreso Tarde"
        )
        assert row_tarde["total"] == 1
        assert row_tarde["solicitudes"][0]["fecha_ingreso_display"] == "20/12/2026"

        # Orden «Más recientes» (clave created_at) ordena por fecha_ingreso.
        orden = service.get_crm_bandeja(
            page=1,
            page_size=50,
            masked=False,
            search="Fecha Ingreso",
            sort_by="created_at",
            sort_direction="desc",
        )
        ids = [str(row["id_lead"]) for row in orden["solicitudes"]]
        assert ids.index(str(lead_manana)) < ids.index(str(lead_tarde))

        # Los filtros «Fecha Desde/Hasta» comparan fecha_ingreso.
        filtrado = service.get_crm_bandeja(
            page=1,
            page_size=50,
            masked=False,
            search="Fecha Ingreso Tarde",
            date_from=date(2026, 12, 20),
            date_to=date(2026, 12, 20),
        )
        assert filtrado["total"] == 1
        assert filtrado["solicitudes"][0]["id_lead"] == lead_tarde

        excluido = service.get_crm_bandeja(
            page=1,
            page_size=50,
            masked=False,
            search="Fecha Ingreso Tarde",
            date_from=date(2026, 12, 21),
            date_to=date(2026, 12, 21),
        )
        assert excluido["total"] == 0

        # La exportación coincide con la lista (columna «Fecha Ingreso»). Se pasa por
        # la misma normalización de fechas del servicio (America/Santiago) que usa
        # ``export_leads_xlsx`` para no depender del fallback UTC del repositorio.
        export_rows = service.repository.get_crm_solicitudes_export(
            search="Fecha Ingreso Tarde",
            date_from=service._normalize_crm_date(date(2026, 12, 20), end_of_day=False),
            date_to=service._normalize_crm_date(date(2026, 12, 20), end_of_day=True),
        )
        assert len(export_rows) == 1
        assert export_rows[0]["fecha_ingreso"].astimezone(CRM_TZ).strftime("%d/%m/%Y") == (
            "20/12/2026"
        )
    finally:
        from app.database.connection import get_db_connection

        with get_db_connection(operation="test_fecha_ingreso_cleanup") as conn:
            with conn.cursor() as cur:
                for lead_id in (lead_tarde, lead_manana):
                    cur.execute(
                        "DELETE FROM tpi.consentimientos WHERE id_lead = %s", (str(lead_id),)
                    )
                    cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (str(lead_id),))
            conn.commit()


def test_crm_board_computes_edad_at_the_boundaries(service):
    """CRM-UI-1 AC-3(a): la edad sale en años cumplidos en los bordes.

    Cumpleaños hoy -> edad exacta; cumpleaños mañana -> un año menos; sin fecha
    de nacimiento -> NULL. Las fechas se derivan del ``CURRENT_DATE`` de la propia
    base de datos, de modo que el caso de borde no depende de la zona horaria.
    """
    from app.database.connection import get_db_connection

    with get_db_connection(operation="test_edad_today") as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT CURRENT_DATE AS today")
            today = cur.fetchone()["today"]

    def years_ago(base: date, years: int) -> date:
        try:
            return base.replace(year=base.year - years)
        except ValueError:
            # 29 de febrero -> 28 de febrero del año objetivo.
            return base.replace(year=base.year - years, day=28)

    birthday_today = years_ago(today, 64)
    birthday_tomorrow = birthday_today + timedelta(days=1)

    afp_id = UUID(str(service.get_catalogo_afp()[0]["id"]))
    genero_id = UUID(str(service.get_catalogo_genero()[0]["id"]))
    estado_civil_id = UUID(str(service.get_catalogo_estado_civil()[0]["id"]))

    def registrar(rut: str, nacimiento: date) -> str:
        request = RegistrarSolicitudRequest(
            persona=PersonaData(
                rut=rut,
                nombre_completo=f"CRM Edad {rut}",
                email=f"edad.{rut}@example.com",
                telefono="+56911112222",
                fecha_nacimiento=nacimiento,
            ),
            solicitud=SolicitudData(
                genero_id=genero_id,
                estado_civil_id=estado_civil_id,
                afp_id=afp_id,
                saldo_afp=Decimal("2500000"),
                comentarios="Borde de edad",
            ),
            consentimientos=ConsentimientosData(
                acepta_terminos=True,
                acepta_politica_privacidad=True,
                finalidad_contacto=True,
            ),
        )
        return str(service.registrar_solicitud(request).id_lead)

    ids: list[str] = []
    try:
        ids.append(registrar("20990001-1", birthday_today))
        ids.append(registrar("20990002-2", birthday_tomorrow))
        ids.append(registrar("20990003-3", date(1990, 1, 1)))

        # El tercer lead queda sin fecha de nacimiento (legacy).
        with get_db_connection(operation="test_edad_null_birthdate") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE tpi.personas p
                       SET fecha_nacimiento = NULL
                     WHERE p.id_persona = (
                           SELECT l.id_persona FROM tpi.leads l WHERE l.id_lead = %s
                       )
                    """,
                    (ids[2],),
                )
            conn.commit()

        def edad_de(rut: str):
            result = service.get_crm_bandeja(page=1, page_size=10, masked=False, search=rut)
            assert result["total"] == 1, f"esperaba 1 lead para {rut}, hay {result['total']}"
            return result["solicitudes"][0]["edad"]

        assert edad_de("20990001-1") == 64
        assert edad_de("20990002-2") == 63
        assert edad_de("20990003-3") is None
    finally:
        with get_db_connection(operation="test_edad_cleanup") as conn:
            with conn.cursor() as cur:
                for id_lead in ids:
                    cur.execute("DELETE FROM tpi.consentimientos WHERE id_lead = %s", (id_lead,))
                    cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (id_lead,))
            conn.commit()


def test_crm_estado_options_are_present_and_non_empty(service):
    afp_id = UUID(str(service.get_catalogo_afp()[0]["id"]))
    genero_id = UUID(str(service.get_catalogo_genero()[0]["id"]))
    estado_civil_id = UUID(str(service.get_catalogo_estado_civil()[0]["id"]))
    rut = "20999999-9"

    request = RegistrarSolicitudRequest(
        persona=PersonaData(
            rut=rut,
            nombre_completo="CRM Estado Test",
            email="crm.lite.estado@example.com",
            telefono="+56999998888",
            fecha_nacimiento=date(1992, 2, 2),
        ),
        solicitud=SolicitudData(
            genero_id=genero_id,
            estado_civil_id=estado_civil_id,
            afp_id=afp_id,
            saldo_afp=Decimal("1500000"),
            comentarios="Lead de prueba para estados CRM",
        ),
        consentimientos=ConsentimientosData(
            acepta_terminos=True,
            acepta_politica_privacidad=True,
            finalidad_contacto=True,
        ),
    )

    response = service.registrar_solicitud(request)
    try:
        lead = service.get_solicitud_detalle(response.id_lead)
        assert lead is not None
        assert lead["estado_lead"] == "nuevo"

        states = service.get_crm_estado_lead_options()

        assert states
        assert all(state == state.strip().lower() for state in states)
        assert states == list(CRM_STATE_CONTRACT)
    finally:
        from app.database.connection import get_db_connection

        with get_db_connection(operation="test_crm_estado_options_cleanup") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM tpi.consentimientos WHERE id_lead = %s",
                    (str(response.id_lead),),
                )
                cur.execute("DELETE FROM tpi.leads WHERE id_lead = %s", (str(response.id_lead),))
            conn.commit()
