"""Guarda la excepción ACOTADA de pip-audit para Pillow 13.0.0 (CVE-2026-137940).

El aviso se corrige en Pillow 13.1.0, que aún no está publicada. Solo se explota procesando una imagen
con la división o el módulo de ``ImageMath``, y la aplicación no usa Pillow (llega por ``reportlab``).
Ver ``docs/SEGURIDAD.md``, sección «Excepciones de pip-audit».

Estas pruebas hacen que esas suposiciones estén vigiladas por el CI:

* los dos workflows ignoran exactamente ese ID y nada más;
* la excepción está documentada;
* Pillow sigue en la versión para la que se decidió;
* ni ``app/`` ni ``scripts/`` importan Pillow ni usan ``ImageMath``;
* la excepción vence en la fecha escrita en los workflows.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
WORKFLOWS = (
    RAIZ / ".github" / "workflows" / "ci.yml",
    RAIZ / ".github" / "workflows" / "publish-dev-ecr-images.yml",
)
EXCEPCIONES = frozenset({"CVE-2026-137940"})
PATRONES = {
    r"^\s*(from|import)\s+PIL\b": "importación de PIL",
    r"\bImageMath\b": "uso de ImageMath",
}


def _comando_pip_audit(workflow: Path) -> str:
    datos = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    comandos = [
        str(paso["run"])
        for trabajo in datos["jobs"].values()
        for paso in trabajo.get("steps", [])
        if "pip-audit" in str(paso.get("run", "")) and "install" not in str(paso.get("run", ""))
    ]
    assert len(comandos) == 1, f"{workflow.name}: se esperaba exactamente un paso de pip-audit"
    return comandos[0]


def _hallazgos(texto: str) -> list[str]:
    return [nombre for patron, nombre in PATRONES.items() if re.search(patron, texto, re.M)]


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_cada_workflow_ignora_solo_la_excepcion_documentada(workflow: Path) -> None:
    comando = _comando_pip_audit(workflow)
    assert set(re.findall(r"--ignore-vuln[\s=]+(\S+)", comando)) == set(EXCEPCIONES)
    assert "--requirement requirements/runtime.lock" in comando


def test_la_excepcion_esta_documentada_en_seguridad() -> None:
    texto = (RAIZ / "docs" / "SEGURIDAD.md").read_text(encoding="utf-8")
    assert "Excepción vigente" in texto
    assert all(identificador in texto for identificador in EXCEPCIONES)


def test_pillow_sigue_en_la_version_de_la_excepcion() -> None:
    lock = (RAIZ / "requirements" / "runtime.lock").read_text(encoding="utf-8")
    assert re.search(r"^pillow==13\.0\.0\s*$", lock, re.M), (
        "Pillow cambió de versión: si ya es >= 13.1.0, quita el --ignore-vuln de los dos workflows "
        "y esta prueba."
    )


def test_la_aplicacion_no_usa_pillow_mientras_exista_la_excepcion() -> None:
    encontrados = [
        f"{ruta.relative_to(RAIZ).as_posix()}: {nombre}"
        for carpeta in ("app", "scripts")
        for ruta in (RAIZ / carpeta).rglob("*.py")
        for nombre in _hallazgos(ruta.read_text(encoding="utf-8"))
    ]
    assert not encontrados, (
        "La excepción de pip-audit supone que la aplicación no usa Pillow. Revísala antes de "
        f"seguir (docs/SEGURIDAD.md): {sorted(encontrados)}"
    )


@pytest.mark.parametrize(
    "codigo", ["from PIL import Image", "    import PIL.ImageMath", "x = ImageMath.eval('a/b')"]
)
def test_el_detector_reconoce_un_uso_de_pillow(codigo: str) -> None:
    assert _hallazgos(codigo)


def test_la_excepcion_no_esta_vencida() -> None:
    fechas = set()
    for workflow in WORKFLOWS:
        coincidencia = re.search(
            r"Vence:\s*(\d{4}-\d{2}-\d{2})", workflow.read_text(encoding="utf-8")
        )
        assert coincidencia, f"{workflow.name}: falta la línea «Vence: AAAA-MM-DD»"
        fechas.add(coincidencia.group(1))
    assert len(fechas) == 1, f"los workflows declaran vencimientos distintos: {sorted(fechas)}"
    vence = dt.date.fromisoformat(fechas.pop())
    assert dt.date.today() <= vence, (
        f"La excepción de pip-audit para Pillow venció el {vence}. Si ya existe Pillow 13.1.0, súbela "
        "y quítala; si no, extender la fecha es una decisión del humano."
    )
