"""Pruebas del limpiador de texto plano (CRM-ASISTENTE-MCP-2-AJUSTES, AC-1).

Cubren la eliminacion de Markdown residual (negritas, cursivas, encabezados,
backticks, enlaces, tablas y listas) y la preservacion intacta de montos,
porcentajes, fechas, horas y tildes.
"""

from __future__ import annotations

from app.services.assistant.formatting import sanitize_plain_text_reply


def test_texto_vacio_devuelve_vacio() -> None:
    assert sanitize_plain_text_reply("") == ""
    assert sanitize_plain_text_reply("   ") == ""


def test_elimina_negritas_con_doble_asterisco() -> None:
    assert sanitize_plain_text_reply("El embudo está **sano**.") == "El embudo está sano."


def test_elimina_negritas_con_doble_guion_bajo() -> None:
    assert sanitize_plain_text_reply("El embudo está __sano__.") == "El embudo está sano."


def test_elimina_cursivas_con_asterisco() -> None:
    assert sanitize_plain_text_reply("Un dato *referencial*.") == "Un dato referencial."


def test_elimina_encabezados() -> None:
    assert sanitize_plain_text_reply("# Resumen") == "Resumen"
    assert sanitize_plain_text_reply("### Sección") == "Sección"


def test_elimina_backticks_inline() -> None:
    assert sanitize_plain_text_reply("Usa `tools/list`.") == "Usa tools/list."


def test_elimina_bloque_de_codigo() -> None:
    assert sanitize_plain_text_reply("```\nresumen\n```") == "resumen"


def test_convierte_enlace_markdown_a_etiqueta() -> None:
    assert sanitize_plain_text_reply("Mira [el informe](https://x.cl).") == "Mira el informe."


def test_elimina_fila_separadora_de_tabla() -> None:
    assert sanitize_plain_text_reply("|---|---|") == ""


def test_normaliza_filas_de_tabla_a_texto_plano() -> None:
    assert (
        sanitize_plain_text_reply("| Métrica | Valor |\n|---|---|\n| Embudo | Sano |")
        == "Métrica · Valor\nEmbudo · Sano"
    )


def test_normaliza_listas_con_guion_y_asterisco_a_vinetas() -> None:
    assert sanitize_plain_text_reply("- uno\n- dos") == "• uno\n• dos"
    assert sanitize_plain_text_reply("* uno\n* dos") == "• uno\n• dos"


def test_preserva_montos_porcentajes_y_tildes() -> None:
    reply = "El monto referencial es $85.000.000 (100 %) y sube 1,5 % cada año."
    assert sanitize_plain_text_reply(reply) == reply


def test_preserva_fechas_y_horas() -> None:
    reply = "Cita el 2026-12-21 a las 10:30 hrs."
    assert sanitize_plain_text_reply(reply) == reply


def test_colapsa_lineas_en_blanco_excesivas() -> None:
    assert sanitize_plain_text_reply("uno\n\n\n\n\ndos") == "uno\n\ndos"


def test_limpieza_completa_de_respuesta_markdown() -> None:
    raw = (
        "## Resumen\n"
        "El embudo está **sano** y la pensión *referencial* es $85.000.000.\n"
        "\n"
        "| Métrica | Valor |\n"
        "|---|---|\n"
        "| Embudo | Sano |\n"
        "\n"
        "- Citas de hoy: 3\n"
        "- Estimar pensión: lista"
    )
    expected = (
        "Resumen\n"
        "El embudo está sano y la pensión referencial es $85.000.000.\n"
        "\n"
        "Métrica · Valor\n"
        "Embudo · Sano\n"
        "\n"
        "• Citas de hoy: 3\n"
        "• Estimar pensión: lista"
    )
    assert sanitize_plain_text_reply(raw) == expected
