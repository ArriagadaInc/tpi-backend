"""Acceso a datos de ``tpi.estudios_pension`` (CRM-SIM-3-ESTUDIO-PENSION).

Consulta, inserta, actualiza y borra estudios de pensión. Los métodos de escritura
(``insert``, ``update`` y ``delete``) reciben una conexión abierta y no hacen commit: el
servicio ``EstudioPensionService`` orquesta la transacción para que la escritura de la fila
y su evento de auditoría sean todo o nada (AC-12). Todas las consultas son parametrizadas.
"""

from __future__ import annotations

import json
from typing import Any

from app.database.connection import get_db_connection

_FULL_SELECT = """
    SELECT
        id_estudio,
        id_lead,
        creado_por_subject,
        creado_por_nombre,
        actualizado_por_subject,
        nombre_cliente,
        datos_fijos,
        simulaciones,
        version_esquema,
        created_at,
        updated_at
    FROM tpi.estudios_pension
"""

_LIST_SELECT = """
    SELECT
        id_estudio,
        updated_at,
        creado_por_subject,
        creado_por_nombre,
        nombre_cliente,
        jsonb_array_length(simulaciones) AS n_simulaciones
    FROM tpi.estudios_pension
"""


class EstudioPensionRepository:
    """Repositorio de estudios de pensión (solo ``tpi.estudios_pension``)."""

    @staticmethod
    def get_by_id(id_estudio: Any) -> dict[str, Any] | None:
        query = _FULL_SELECT + " WHERE id_estudio = %s"
        with get_db_connection(operation="estudio.get_by_id") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_estudio),))
                row = cur.fetchone()
                return dict(row) if row else None

    @staticmethod
    def list_by_lead(id_lead: Any, limit: int) -> list[dict[str, Any]]:
        query = _LIST_SELECT + " WHERE id_lead = %s ORDER BY updated_at DESC LIMIT %s"
        with get_db_connection(operation="estudio.list_by_lead") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_lead), limit))
                return [dict(row) for row in cur.fetchall()]

    @staticmethod
    def list_sin_lead(
        *, autor_subject: str | None, incluir_todos: bool, limit: int
    ) -> list[dict[str, Any]]:
        if incluir_todos:
            query = _LIST_SELECT + " WHERE id_lead IS NULL ORDER BY updated_at DESC LIMIT %s"
            params: tuple[Any, ...] = (limit,)
        else:
            query = (
                _LIST_SELECT
                + " WHERE id_lead IS NULL AND creado_por_subject = %s"
                + " ORDER BY updated_at DESC LIMIT %s"
            )
            params = (autor_subject, limit)
        with get_db_connection(operation="estudio.list_sin_lead") as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return [dict(row) for row in cur.fetchall()]

    @staticmethod
    def count_by_lead(id_lead: Any) -> int:
        query = "SELECT count(*) AS n FROM tpi.estudios_pension WHERE id_lead = %s"
        with get_db_connection(operation="estudio.count_by_lead") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (str(id_lead),))
                row = cur.fetchone()
                return int(row["n"]) if row else 0

    @staticmethod
    def count_sin_lead(autor_subject: str) -> int:
        query = (
            "SELECT count(*) AS n FROM tpi.estudios_pension "
            "WHERE id_lead IS NULL AND creado_por_subject = %s"
        )
        with get_db_connection(operation="estudio.count_sin_lead") as conn:
            with conn.cursor() as cur:
                cur.execute(query, (autor_subject,))
                row = cur.fetchone()
                return int(row["n"]) if row else 0

    @staticmethod
    def insert(
        conn: Any,
        *,
        id_lead: Any,
        creado_por_subject: str,
        creado_por_nombre: str | None,
        nombre_cliente: str | None,
        datos_fijos: dict[str, Any],
        simulaciones: list[dict[str, Any]],
    ) -> dict[str, Any]:
        query = """
            INSERT INTO tpi.estudios_pension
                (id_lead, creado_por_subject, creado_por_nombre, nombre_cliente,
                 datos_fijos, simulaciones, version_esquema)
            VALUES (%s, %s, %s, %s, %s, %s, 1)
            RETURNING id_estudio, id_lead, creado_por_subject, creado_por_nombre,
                      actualizado_por_subject, nombre_cliente, datos_fijos,
                      simulaciones, version_esquema, created_at, updated_at
        """
        with conn.cursor() as cur:
            cur.execute(
                query,
                (
                    str(id_lead) if id_lead is not None else None,
                    creado_por_subject,
                    creado_por_nombre,
                    nombre_cliente,
                    json.dumps(datos_fijos),
                    json.dumps(simulaciones),
                ),
            )
            return dict(cur.fetchone())

    @staticmethod
    def update(
        conn: Any,
        *,
        id_estudio: Any,
        nombre_cliente: str | None,
        datos_fijos: dict[str, Any],
        simulaciones: list[dict[str, Any]],
        actualizado_por_subject: str,
    ) -> dict[str, Any]:
        query = """
            UPDATE tpi.estudios_pension
            SET nombre_cliente = %s, datos_fijos = %s, simulaciones = %s,
                actualizado_por_subject = %s, updated_at = now()
            WHERE id_estudio = %s
            RETURNING id_estudio, id_lead, creado_por_subject, creado_por_nombre,
                      actualizado_por_subject, nombre_cliente, datos_fijos,
                      simulaciones, version_esquema, created_at, updated_at
        """
        with conn.cursor() as cur:
            cur.execute(
                query,
                (
                    nombre_cliente,
                    json.dumps(datos_fijos),
                    json.dumps(simulaciones),
                    actualizado_por_subject,
                    str(id_estudio),
                ),
            )
            row = cur.fetchone()
            return dict(row) if row else {}

    @staticmethod
    def delete(conn: Any, id_estudio: Any) -> bool:
        query = "DELETE FROM tpi.estudios_pension WHERE id_estudio = %s"
        with conn.cursor() as cur:
            cur.execute(query, (str(id_estudio),))
            return bool(cur.rowcount == 1)

    @staticmethod
    def obtener_para_vincular(cur: Any, id_estudio: Any) -> dict[str, Any] | None:
        """Lee un estudio para vincularlo dentro de la transacción del llamador, con ``FOR UPDATE``.

        El bloqueo evita que dos altas concurrentes sobre el mismo estudio sin lead lo revinculen:
        la primera transacción bloquea la fila; la segunda ve ``id_lead`` ya ocupado tras el commit
        y no lo vincula (CRM-PROD-AJUSTES-A-1, F-4).
        """
        query = """
            SELECT id_lead, creado_por_subject, simulaciones
            FROM tpi.estudios_pension
            WHERE id_estudio = %s
            FOR UPDATE
        """
        cur.execute(query, (str(id_estudio),))
        row = cur.fetchone()
        return dict(row) if row else None

    @staticmethod
    def vincular(conn: Any, *, id_estudio: Any, id_lead: Any) -> bool:
        """Vincula un estudio sin lead a un lead recién creado, condicional (CRM-PROD-AJUSTES-A-1).

        Solo actualiza si ``id_lead IS NULL`` (comprobando ``rowcount``): si otro alta ganó la
        fila, no la revincula. Deja ``nombre_cliente`` en NULL (el nombre de un lead sale de
        ``tpi.personas`` y no se copia), cumpliendo el CHECK
        ``estudios_pension_nombre_solo_sin_lead_chk``. No hace commit: el llamador transacciona.
        """
        query = """
            UPDATE tpi.estudios_pension
            SET id_lead = %s, nombre_cliente = NULL, updated_at = now()
            WHERE id_estudio = %s AND id_lead IS NULL
            RETURNING id_estudio
        """
        with conn.cursor() as cur:
            cur.execute(query, (str(id_lead), str(id_estudio)))
            row = cur.fetchone()
            return row is not None
