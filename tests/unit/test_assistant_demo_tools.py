"""Pruebas de las herramientas sintéticas del mini MCP Server (CRM-ASISTENTE-MCP-1, AC-3)."""

from __future__ import annotations

import pytest

from app.services.assistant.demo_tools import (
    DEMO_TOOLS,
    DemoToolError,
    call_demo_tool,
)


def test_lista_de_herramientas_demo() -> None:
    names = {tool["name"] for tool in DEMO_TOOLS}
    assert names == {
        "obtener_fecha_hora_chile",
        "calcular_pension_referencial",
        "resumen_demo_embudo",
        "listar_citas_demo",
    }


def test_obtener_fecha_hora_chile() -> None:
    text = call_demo_tool("obtener_fecha_hora_chile")
    assert "Chile" in text
    assert "demo" in text


def test_calcular_pension_referencial_ok() -> None:
    text = call_demo_tool("calcular_pension_referencial", {"saldo_uf": 1000, "edad": 65})
    assert "UF" in text
    assert "CLP" in text
    assert "referencial" in text


def test_calcular_pension_referencial_rechaza_saldo_invalido() -> None:
    with pytest.raises(DemoToolError):
        call_demo_tool("calcular_pension_referencial", {"saldo_uf": 0, "edad": 65})
    with pytest.raises(DemoToolError):
        call_demo_tool("calcular_pension_referencial", {"saldo_uf": -5, "edad": 65})


def test_calcular_pension_referencial_rechaza_edad_invalida() -> None:
    with pytest.raises(DemoToolError):
        call_demo_tool("calcular_pension_referencial", {"saldo_uf": 1000, "edad": 10})
    with pytest.raises(DemoToolError):
        call_demo_tool("calcular_pension_referencial", {"saldo_uf": 1000, "edad": 121})


def test_calcular_pension_referencial_rechaza_valores_no_finitos() -> None:
    with pytest.raises(DemoToolError):
        call_demo_tool("calcular_pension_referencial", {"saldo_uf": float("nan"), "edad": 65})
    with pytest.raises(DemoToolError):
        call_demo_tool("calcular_pension_referencial", {"saldo_uf": 1000, "edad": float("inf")})


def test_resumen_demo_embudo() -> None:
    text = call_demo_tool("resumen_demo_embudo")
    assert "demo" in text


def test_listar_citas_demo() -> None:
    text = call_demo_tool("listar_citas_demo")
    assert "demo" in text


def test_herramienta_desconocida() -> None:
    with pytest.raises(DemoToolError):
        call_demo_tool("no_existe")
