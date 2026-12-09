# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: IDLE (rol: human)
- Tarea: ninguna
- Proximo paso: Humano elige tarea: python scripts/harness/approve.py activate --task <ID>
- Ultima transicion: close (DONE -> IDLE)
- Actualizado: 2026-12-09T21:05:31Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-09-CRM-CALIDAD-3-REFACTOR-SIMULADOR-closure.md

## Estado reciente
- (Resuelto) PENDIENTE HUMANO (AC-6): en AWS DEV, desde un lead y sin lead, descargar un PDF simple y uno con aumento temporal y compararlos con los PDF guardados antes (mismo contenido; solo cambia la fecha); Simular muestra el mismo resultado de siempre; el historial del lead registra la simulacion; la linea de tiempo del lead no cambia. Luego el humano ejecuta: python scripts/harness/approve.py accept --decision accept --criteria AC-6. Despues el Deployer registra --kind verification y la transicion verified.
- 2026-12-04: Tarea CRM-SIM-2-SIN-LEAD cerrada; resumen en tasks/completed/CRM-SIM-2-SIN-LEAD.yaml
- 2026-12-09: Tarea CRM-SIM-3-ESTUDIO-MIGRACION cerrada; resumen en tasks/completed/CRM-SIM-3-ESTUDIO-MIGRACION.yaml
- 2026-12-09: Tarea CRM-CALIDAD-1-REGLAS-LINT cerrada; resumen en tasks/completed/CRM-CALIDAD-1-REGLAS-LINT.yaml
- 2026-12-09: Tarea CRM-CALIDAD-3-REFACTOR-SIMULADOR cerrada; resumen en tasks/completed/CRM-CALIDAD-3-REFACTOR-SIMULADOR.yaml

## Bloqueos
- Ninguno.
