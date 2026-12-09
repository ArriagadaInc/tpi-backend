"""Pruebas que sostienen el baseline de calidad (CRM-CALIDAD-1-REGLAS-LINT, AC-5).

Convierten en fallo de CI tres reglas que de otra forma solo vivirian en la
configuracion de lint y podrian aflojarse sin que nadie lo note:

(a) todo ``# noqa`` de complejidad (C901/PLR0912/PLR0915) bajo ``app/`` debe
    llevar una etiqueta ``# CALIDAD:`` con un id de tarea real (backlog o
    completada) o la etiqueta ``motor-validado``;
(b) los umbrales de complejidad no pueden subir en ``pyproject.toml``;
(c) ninguna funcion bajo ``app/`` puede superar 80 lineas salvo las del BASELINE,
    que es deuda conocida y solo puede bajar (nunca crecer).
"""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_ROOT = REPO_ROOT / "app"
TASKS_ROOT = REPO_ROOT / "tasks"

_COMPLEXITY_CODES = {"C901", "PLR0912", "PLR0915"}
_MOTOR_VALIDADO = "motor-validado"

# Deuda conocida al activar CRM-CALIDAD-1-REGLAS-LINT: las funciones que hoy
# superan 80 lineas y el largo que tienen (fin - inicio + 1, con docstring).
# Cada una tiene que pagarla una tarea de refactor; mientras tanto este baseline
# solo puede bajar: si una crece, si una deja de superar 80 lineas o si aparece
# una nueva, esta prueba falla y el mensaje dice que hacer.
BASELINE: dict[str, int] = {
    "app/database/errors.py:classify_database_exception": 111,
    "app/database/healthcheck.py:check_database_connection": 98,
    "app/repositories/executive_dashboard_repository.py:ExecutiveDashboardRepository.get_metricas_operacionales_por_asesor": 85,
    "app/repositories/solicitud_repository.py:SolicitudRepository._build_crm_query_filters": 124,
    "app/repositories/solicitud_repository.py:SolicitudRepository._create_solicitud_in_cursor": 91,
    "app/repositories/solicitud_repository.py:SolicitudRepository._update_lead_status_tx": 92,
    "app/repositories/solicitud_repository.py:SolicitudRepository.assign_lead": 128,
    "app/services/executive_dashboard_service.py:ExecutiveDashboardService._build_snapshot": 120,
    "app/services/solicitud_service.py:SolicitudService.get_crm_bandeja": 108,
    "app/services/solicitud_service.py:SolicitudService.export_leads_xlsx": 102,
    "app/services/solicitud_service.py:SolicitudService.append_lead_comment_with_attachments": 83,
    "app/simulador_pension/api.py:simular": 113,
    "app/web/presentation.py:build_timeline_items": 133,
    "app/web/routes/agenda.py:agenda_page": 98,
    "app/web/routes/dashboard.py:executive_dashboard": 113,
    "app/web/routes/leads.py:_resolve_board_data": 123,
    "app/web/routes/leads.py:lead_assign": 98,
    "app/web/routes/leads.py:lead_status_update": 98,
    "app/web/routes/leads.py:lead_comment_append": 305,
    "app/web/routes/simulador.py:_familia_desde": 96,
}


def _noqa_codes(line: str) -> set[str]:
    """Extrae los codigos de un comentario ``# noqa: ...`` (vacio si no hay)."""
    match = re.search(r"#\s*noqa:\s*([A-Z0-9][A-Z0-9,\s]*)", line)
    if not match:
        return set()
    return {code.strip() for code in match.group(1).split(",") if code.strip()}


def _find_calidad_label(lines: list[str], index: int) -> str | None:
    """Busca la etiqueta ``# CALIDAD:`` en la linea del noqa o en las dos siguientes.

    Cubre el caso de firmas de funcion partidas en varias lineas, donde el
    ``# noqa`` queda en la linea del ``def`` y la etiqueta en la linea del ``):``.
    """
    for offset in range(3):
        position = index + offset
        if position >= len(lines):
            break
        match = re.search(r"#\s*CALIDAD:\s*([^\s#]+)", lines[position])
        if match:
            return match.group(1)
    return None


def _quality_task_ids() -> set[str]:
    """Ids validos para una etiqueta ``# CALIDAD:`` (backlog + tareas completadas)."""
    ids: set[str] = set()
    backlog = TASKS_ROOT / "backlog.yaml"
    if backlog.is_file():
        text = backlog.read_text(encoding="utf-8")
        ids.update(re.findall(r"^- id: ([A-Z0-9][A-Z0-9._-]*)", text, re.MULTILINE))
    completed = TASKS_ROOT / "completed"
    if completed.is_dir():
        ids.update(path.stem for path in completed.glob("*.yaml"))
    return ids


class _FunctionCollector(ast.NodeVisitor):
    """Recolecta funciones con su nombre calificado (``Clase.nombre`` / nombre anidado)."""

    def __init__(self) -> None:
        self.functions: dict[str, int] = {}
        self._scope: list[str] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._scope.append(node.name)
        self.functions[".".join(self._scope)] = node.end_lineno - node.lineno + 1
        self.generic_visit(node)
        self._scope.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)


def _functions_in_tree(tree: ast.AST) -> dict[str, int]:
    """Mapea ``<Clase.nombre>`` (o ``<nombre>`` para funciones de módulo) -> largo en lineas."""
    collector = _FunctionCollector()
    collector.visit(tree)
    return collector.functions


def _functions_under_app() -> dict[str, int]:
    """Mapea ``<ruta>:<Clase.nombre>`` (o ``<ruta>:<nombre>``) -> largo en lineas bajo ``app/``."""
    functions: dict[str, int] = {}
    for path in sorted(APP_ROOT.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        prefix = path.relative_to(REPO_ROOT).as_posix()
        for name, length in _functions_in_tree(tree).items():
            functions[f"{prefix}:{name}"] = length
    return functions


def test_noqa_complejidad_lleva_etiqueta_calidad_real() -> None:
    """(a) Todo noqa de C901/PLR0912/PLR0915 bajo app/ paga su deuda con una tarea."""
    task_ids = _quality_task_ids()
    failures: list[str] = []

    for path in sorted(APP_ROOT.rglob("*.py")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            codes = _noqa_codes(line)
            if not codes & _COMPLEXITY_CODES:
                continue
            label = _find_calidad_label(lines, index)
            if label is None:
                failures.append(
                    f"{path.relative_to(REPO_ROOT)}:{index + 1}: "
                    f"noqa {sorted(codes & _COMPLEXITY_CODES)} sin etiqueta # CALIDAD: "
                    "(agregala con el id de la tarea que paga la deuda, o motor-validado)"
                )
                continue
            if label != _MOTOR_VALIDADO and label not in task_ids:
                failures.append(
                    f"{path.relative_to(REPO_ROOT)}:{index + 1}: "
                    f"# CALIDAD: {label} no es un id de tarea real (backlog o completed) "
                    "ni la etiqueta motor-validado"
                )

    if failures:
        raise AssertionError(
            "Reglas de deuda de complejidad incumplidas:\n- " + "\n- ".join(failures)
        )


def test_umbrales_ruff_no_suben() -> None:
    """(b) max-complexity / max-statements / max-branches no pueden superar 15/60/15."""
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    lint = data["tool"]["ruff"]["lint"]

    mccabe_max = lint["mccabe"]["max-complexity"]
    pylint_statements = lint["pylint"]["max-statements"]
    pylint_branches = lint["pylint"]["max-branches"]

    if mccabe_max > 15:
        raise AssertionError(
            f"max-complexity subio a {mccabe_max}; mantenlo en 15 o bajalo "
            "(subir el umbral esconde deuda de complejidad)"
        )
    if pylint_statements > 60:
        raise AssertionError(
            f"max-statements subio a {pylint_statements}; mantenlo en 60 o bajalo "
            "(subir el umbral esconde funciones demasiado largas)"
        )
    if pylint_branches > 15:
        raise AssertionError(
            f"max-branches subio a {pylint_branches}; mantenlo en 15 o bajalo "
            "(subir el umbral esconde funciones con demasiadas ramas)"
        )


def test_funciones_de_mas_de_80_lineas_no_crecen() -> None:
    """(c) El baseline de funciones >80 lineas solo puede bajar, nunca crecer."""
    actual = _functions_under_app()
    over_80 = {key: length for key, length in actual.items() if length > 80}
    failures: list[str] = []

    for key, length in over_80.items():
        if key not in BASELINE:
            failures.append(
                f"{key} supera 80 lineas ({length}) y no esta en BASELINE; "
                "agregala al BASELINE solo si una tarea paga esa deuda"
            )

    for key, expected in BASELINE.items():
        current = actual.get(key)
        if current is None:
            failures.append(f"{key} ya no existe; sacala de BASELINE (el baseline solo baja)")
            continue
        if current > expected:
            failures.append(
                f"{key} crecio de {expected} a {current} lineas; "
                "refactorizala para volver al largo del baseline (no puede crecer)"
            )
        if current <= 80:
            failures.append(
                f"{key} ya no supera 80 lineas ({current}); sacala de BASELINE "
                "(el baseline solo baja)"
            )

    if failures:
        raise AssertionError(
            "Baseline de funciones >80 lineas incumplido:\n- " + "\n- ".join(failures)
        )


def test_funciones_homonimas_en_clases_distintas_se_miden_por_separado() -> None:
    """Dos métodos homónimos en clases distintas producen claves distintas (hallazgo R1).

    Con la clave ``ruta:nombre`` una función larga podía esconderse detrás de una homónima corta
    (hay 30 nombres repetidos en un mismo archivo de ``app/``). La clave calificada con la clase
    mide ambas por separado.
    """
    source = (
        "class Primera:\n"
        "    def get(self):\n"
        "        return 'primera'\n"
        "\n"
        "class Segunda:\n"
        "    def get(self):\n"
        "        return 'segunda'\n"
    )
    functions = _functions_in_tree(ast.parse(source))
    assert set(functions) == {"Primera.get", "Segunda.get"}
    assert functions["Primera.get"] == 2
    assert functions["Segunda.get"] == 2
