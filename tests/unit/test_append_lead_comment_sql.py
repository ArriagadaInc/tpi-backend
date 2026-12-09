"""Prueba de seguridad del S608 resuelto en SolicitudRepository.append_lead_comment (AC-2b).

``append_lead_comment`` recibe entrada del usuario (``new_fragment``). El unico
fragmento interpolado en el SQL es ``ownership_sql``, que es una constante fija
(vacia, o una cadena con marcadores ``%s``). Esta prueba demuestra que un valor
hostil (comillas, punto y coma, intento de segunda sentencia) viaja como
parametro y nunca se interpola en el texto del SQL, de modo que el
``# noqa: S608`` de ``append_lead_comment`` es un falso positivo real y no un
silenciamiento de una inyeccion.
"""

from __future__ import annotations

from unittest.mock import patch
from uuid import UUID

from app.repositories.solicitud_repository import SolicitudRepository

LEAD_ID = UUID("11111111-1111-1111-1111-111111111111")
ADVISOR_ID = UUID("22222222-2222-2222-2222-222222222222")


def test_append_lead_comment_hostile_value_travels_as_parameter() -> None:
    hostile = "'; DROP TABLE tpi.leads; -- nota de prueba con 'comillas'"

    with patch("app.repositories.solicitud_repository.get_db_connection") as gdb:
        conn = gdb.return_value.__enter__.return_value
        cur = conn.cursor.return_value.__enter__.return_value
        cur.fetchone.return_value = {"id_lead": str(LEAD_ID)}

        assert (
            SolicitudRepository.append_lead_comment(LEAD_ID, hostile, advisor_scope=ADVISOR_ID)
            is True
        )

    sql, params = cur.execute.call_args.args

    # El valor hostil viaja completo como parametro (aparece dos veces: rama THEN/ELSE).
    assert hostile in params
    # Y nunca queda interpolado en el texto del SQL.
    assert hostile not in sql
    # El texto y los identificadores van por marcadores %s.
    assert "%s" in sql
    # No hay una segunda sentencia inyectada (el punto y coma vive solo en el parametro).
    assert ";" not in sql
    assert "drop table" not in sql.lower()
