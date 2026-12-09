"""Servicio de aplicación del estudio de pensión (CRM-SIM-3-ESTUDIO-PENSION).

Guarda, lista, abre y elimina estudios de pensión. La escritura de la fila y su evento de
auditoría van en una sola transacción (AC-12): si falla una, no queda ninguna. La decisión de
actualizar o guardar una copia propia es del servidor y se calcula con la fila de la base y el
rol del usuario (AC-8, AC-11), nunca con el formulario.
"""

from __future__ import annotations

from typing import Any

from app.auth.models import AuthenticatedUser, is_superuser
from app.database.connection import get_db_connection
from app.repositories.estudio_pension_repository import EstudioPensionRepository
from app.services.simulador_auditoria import (
    ACCION_ESTUDIO_ACTUALIZADO,
    ACCION_ESTUDIO_ELIMINADO,
    ACCION_ESTUDIO_GUARDADO,
    record_estudio_event,
)

MAX_ESTUDIOS_POR_LEAD = 20
MAX_ESTUDIOS_SIN_LEAD = 50

_AVISO_ORIGINAL_INEXISTENTE = "El estudio original ya no existía; se guardó como uno nuevo."


class EstudioPensionError(ValueError):
    """Error de negocio del estudio de pensión con mensaje en español."""


class EstudioPensionService:
    """Servicio de orquestación del estudio de pensión (persistencia + auditoría)."""

    def __init__(self, repository: EstudioPensionRepository | None = None) -> None:
        self.repository = repository or EstudioPensionRepository()

    def listar_por_lead(self, id_lead: Any) -> list[dict[str, Any]]:
        return self.repository.list_by_lead(id_lead, MAX_ESTUDIOS_POR_LEAD)

    def listar_sin_lead(
        self, *, autor_subject: str | None = None, incluir_todos: bool = False
    ) -> list[dict[str, Any]]:
        return self.repository.list_sin_lead(
            autor_subject=autor_subject, incluir_todos=incluir_todos, limit=MAX_ESTUDIOS_SIN_LEAD
        )

    def obtener(self, id_estudio: Any) -> dict[str, Any] | None:
        return self.repository.get_by_id(id_estudio)

    @staticmethod
    def puede_actualizar(estudio: dict[str, Any] | None, actor: AuthenticatedUser) -> bool:
        """True si el usuario es el autor del estudio o un Socio (puede actualizar/eliminar)."""
        if estudio is None:
            return False
        return estudio.get("creado_por_subject") == actor.subject or is_superuser(actor.role)

    @staticmethod
    def pertenece_a_ruta(estudio: dict[str, Any] | None, id_lead: Any) -> bool:
        """True si el ``id_lead`` del estudio coincide con el de la ruta (AC-11).

        El ``id_lead`` sale de la ruta y se comprueba contra la fila guardada: ambos
        ``None`` en la ruta sin lead, o el mismo id en una ruta de lead. Un estudio de
        otro lead (o de lead en la ruta sin lead, o sin lead en la ruta de un lead) no
        pertenece a la ruta y nunca se actualiza desde ella.
        """
        if estudio is None:
            return False
        estudio_lead = estudio.get("id_lead")
        if id_lead is None:
            return estudio_lead is None
        return estudio_lead is not None and str(estudio_lead) == str(id_lead)

    def guardar(
        self,
        *,
        id_lead: Any,
        nombre_cliente: str | None,
        datos_fijos: dict[str, Any],
        simulaciones: list[dict[str, Any]],
        actor: AuthenticatedUser,
        estudio_id: Any = None,
    ) -> tuple[dict[str, Any], str | None]:
        """Inserta o actualiza un estudio y registra su evento en una sola transacción.

        Devuelve ``(fila, aviso)``; ``aviso`` solo se informa cuando el estudio abierto ya no
        existía y se guardó como uno nuevo.
        """
        existing = self.repository.get_by_id(estudio_id) if estudio_id else None
        aviso: str | None = None

        # El estudio abierto solo se actualiza si pertenece a la ruta actual (AC-11) y el
        # usuario es su autor o un Socio (AC-8). Un estudio_id de otra ruta se ignora y se
        # guarda como copia propia de la ruta, sin sobrescribir el estudio ajeno.
        if (
            existing is not None
            and self.pertenece_a_ruta(existing, id_lead)
            and self.puede_actualizar(existing, actor)
        ):
            return (
                self._actualizar(existing, nombre_cliente, datos_fijos, simulaciones, actor),
                aviso,
            )

        if estudio_id is not None and existing is None:
            aviso = _AVISO_ORIGINAL_INEXISTENTE
        self._verificar_tope(id_lead, actor)
        return self._insertar(id_lead, nombre_cliente, datos_fijos, simulaciones, actor), aviso

    def eliminar(self, id_estudio: Any) -> None:
        """Borra un estudio y registra su evento en una sola transacción (AC-12)."""
        estudio = self.repository.get_by_id(id_estudio)
        if estudio is None:
            return
        n_simulaciones = len(estudio.get("simulaciones") or [])
        sin_lead = estudio.get("id_lead") is None
        with get_db_connection(operation="estudio.eliminar") as conn:
            try:
                borrado = self.repository.delete(conn, id_estudio)
                if not borrado:
                    return
                with conn.cursor() as cur:
                    record_estudio_event(
                        cur,
                        accion=ACCION_ESTUDIO_ELIMINADO,
                        id_lead=estudio.get("id_lead"),
                        id_estudio=id_estudio,
                        n_simulaciones=n_simulaciones,
                        sin_lead=sin_lead,
                    )
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def _verificar_tope(self, id_lead: Any, actor: AuthenticatedUser) -> None:
        if id_lead is not None:
            if self.repository.count_by_lead(id_lead) >= MAX_ESTUDIOS_POR_LEAD:
                raise EstudioPensionError(
                    "Alcanzaste el máximo de estudios guardados. Elimina alguno para guardar otro."
                )
        elif self.repository.count_sin_lead(actor.subject) >= MAX_ESTUDIOS_SIN_LEAD:
            raise EstudioPensionError(
                "Alcanzaste el máximo de estudios guardados. Elimina alguno para guardar otro."
            )

    def _insertar(
        self,
        id_lead: Any,
        nombre_cliente: str | None,
        datos_fijos: dict[str, Any],
        simulaciones: list[dict[str, Any]],
        actor: AuthenticatedUser,
    ) -> dict[str, Any]:
        sin_lead = id_lead is None
        with get_db_connection(operation="estudio.insertar") as conn:
            try:
                row = self.repository.insert(
                    conn,
                    id_lead=id_lead,
                    creado_por_subject=actor.subject,
                    creado_por_nombre=actor.display_name,
                    nombre_cliente=nombre_cliente if sin_lead else None,
                    datos_fijos=datos_fijos,
                    simulaciones=simulaciones,
                )
                with conn.cursor() as cur:
                    record_estudio_event(
                        cur,
                        accion=ACCION_ESTUDIO_GUARDADO,
                        id_lead=id_lead,
                        id_estudio=row["id_estudio"],
                        n_simulaciones=len(simulaciones),
                        sin_lead=sin_lead,
                    )
                conn.commit()
                return row
            except Exception:
                conn.rollback()
                raise

    def _actualizar(
        self,
        existing: dict[str, Any],
        nombre_cliente: str | None,
        datos_fijos: dict[str, Any],
        simulaciones: list[dict[str, Any]],
        actor: AuthenticatedUser,
    ) -> dict[str, Any]:
        sin_lead = existing.get("id_lead") is None
        with get_db_connection(operation="estudio.actualizar") as conn:
            try:
                row = self.repository.update(
                    conn,
                    id_estudio=existing["id_estudio"],
                    nombre_cliente=nombre_cliente if sin_lead else None,
                    datos_fijos=datos_fijos,
                    simulaciones=simulaciones,
                    actualizado_por_subject=actor.subject,
                )
                with conn.cursor() as cur:
                    record_estudio_event(
                        cur,
                        accion=ACCION_ESTUDIO_ACTUALIZADO,
                        id_lead=existing.get("id_lead"),
                        id_estudio=existing["id_estudio"],
                        n_simulaciones=len(simulaciones),
                        sin_lead=sin_lead,
                    )
                conn.commit()
                return row
            except Exception:
                conn.rollback()
                raise
