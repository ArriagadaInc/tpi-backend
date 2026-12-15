"""Pruebas de ``scripts/load_usuarios.py`` (carga de usuarios en tpi.usuarios).

Sin AWS ni base de datos: se prueba la extraccion pura de las filas (validada con el parser
real de la app), que la huella se conserve tal cual, que nunca se rehashee ni se imprima, y
el contrato SQL del insert (creado_por = current_user, activo = true, debe_cambiar_clave = false,
huella por parametro).
"""

from __future__ import annotations

from typing import Any

import pytest

from scripts import load_usuarios as mod

ID_ASESOR = "33333333-3333-4333-8333-333333333333"
# Placeholders explicitos (no secretos): el parser de la app no valida el formato de la
# huella, solo que sea un texto no vacio. Asi no se versiona nada que parezca una clave.
HUELLA_CTO = "huella-cto-ficticia"
HUELLA_ADVISOR = "huella-advisor-ficticia"


def _payload() -> dict[str, Any]:
    return {
        "users": [
            {
                "subject": "s1",
                "username": "alvaro.operaciones",
                "display_name": "Alvaro Operaciones",
                "role": "cto",
                "password_hash": HUELLA_CTO,
            },
            {
                "subject": "s2",
                "username": "asesor.desarrollo1",
                "display_name": "Asesor Desarrollo 1",
                "role": "advisor",
                "advisor_id": ID_ASESOR,
                "password_hash": HUELLA_ADVISOR,
            },
        ]
    }


def test_usuarios_a_cargar_extrae_los_campos_y_conserva_la_huella() -> None:
    filas = mod.usuarios_a_cargar(_payload())

    por_usuario = {f["usuario"]: f for f in filas}
    assert set(por_usuario) == {"alvaro.operaciones", "asesor.desarrollo1"}

    cto = por_usuario["alvaro.operaciones"]
    assert cto["nombre"] == "Alvaro Operaciones"
    assert cto["rol"] == "cto"
    assert cto["advisor_id"] is None
    assert cto["password_hash"] == HUELLA_CTO  # se conserva tal cual, nunca se rehashea

    advisor = por_usuario["asesor.desarrollo1"]
    assert advisor["rol"] == "advisor"
    assert advisor["advisor_id"] == ID_ASESOR
    assert advisor["password_hash"] == HUELLA_ADVISOR


def test_usuarios_a_cargar_rechaza_roles_desconocidos_por_la_app() -> None:
    payload = _payload()
    payload["users"][0]["role"] = "superadmin"

    with pytest.raises(ValueError, match="rechazaria el secreto"):
        mod.usuarios_a_cargar(payload)


def test_usuarios_a_cargar_rechaza_configuracion_vacia() -> None:
    with pytest.raises(ValueError, match="rechazaria el secreto"):
        mod.usuarios_a_cargar({"users": []})


class _Cursor:
    """Cursor minimo que registra SQL y parametros para verificar el contrato del insert."""

    def __init__(self) -> None:
        self.ejecutados: list[tuple[str, tuple[Any, ...]]] = []

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> None:
        self.ejecutados.append((sql, params or ()))

    def fetchone(self) -> dict[str, Any]:
        # Suficiente para que ``usuario_existente`` pueda leer la clave "existe".
        return {"existe": True}


def test_insertar_usuario_usa_current_user_y_pasa_la_huella_por_parametro() -> None:
    cur = _Cursor()
    fila = {
        "usuario": "alvaro.operaciones",
        "nombre": "Alvaro Operaciones",
        "password_hash": HUELLA_CTO,
        "rol": "cto",
        "advisor_id": None,
    }

    mod.insertar_usuario(cur, fila)

    sql, params = cur.ejecutados[0]
    # creado_por sale de current_user, activo = TRUE y debe_cambiar_clave = FALSE.
    assert "current_user" in sql
    assert "TRUE" in sql
    assert "FALSE" in sql
    # La huella viaja como parametro, nunca embebida en el texto del SQL.
    assert HUELLA_CTO not in sql
    assert params == (fila["usuario"], fila["nombre"], HUELLA_CTO, fila["rol"], None)


def test_usuario_existente_consulta_sin_distinguir_mayusculas() -> None:
    cur = _Cursor()

    mod.usuario_existente(cur, "Alvaro.Operaciones")

    sql, params = cur.ejecutados[0]
    assert "lower(usuario) = lower(%s)" in sql
    assert params == ("Alvaro.Operaciones",)
