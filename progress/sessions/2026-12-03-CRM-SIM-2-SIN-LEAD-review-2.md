# Sesion archivada: CRM-SIM-2-SIN-LEAD-review-2

- Archivada: 2026-12-03T23:37:53Z
- Estado: REVIEWING

# Progreso actual

## Estado
<!-- harness:projection:begin (autogenerado desde harness/state.json por transition.py; no editar a mano) -->
- Estado del Harness: REVIEWING (rol: reviewer)
- Tarea: CRM-SIM-2-SIN-LEAD
- Proximo paso: Reviewer: revisar SHA exacto, CI verde, registrar review y review_approve o review_reject
- Ultima transicion: start_review (READY_FOR_REVIEW -> REVIEWING)
- Actualizado: 2026-12-03T23:37:00Z
<!-- harness:projection:end -->
- Ultima sesion archivada: progress/sessions/2026-12-03-CRM-SIM-2-SIN-LEAD-developer-recorte.md

## Estado reciente
- DECISION (DEPLOYER, 2026-12-03, claude-202612032217-deployer-sup9dc6fe): preflight FAIL, STOP. EB Ready/Yellow/Warning con flapping Ok<->Warning; la skill `aws-read-preflight` exige Ready/Green/Ok. La aceptacion del parpadeo de arriba solo consta en este archivo (cache, no fuente de verdad) y `harness/policies.yaml` / la skill no fueron modificadas para admitirla; no la aplico como excepcion. No relance el publish ni escribi nada en AWS/GitHub. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/failure-02.json. Transicion `preparation_failed` -> BLOCKED_HUMAN. Para continuar el humano debe formalizar la excepcion en policies/skill (mantenimiento) o dejar el environment en Green/Ok y resolver a PREPARING_DEPLOYMENT.
- ORQUESTADOR INTERACTIVO (2026-12-03T23:05Z): contexto de hechos; no es una excepcion ni autoriza saltar reglas. La aceptacion «acepto parpadeo» de arriba quedo sin efecto: el humano paso DEV a t3.small. El run 47219779059 (publish de `e83baac`, lanzado por la sesion claude-202612032236-deployer-supaf5eb3) ya TERMINO con `failure` en el paso «Wait for ECR scans and fail closed on findings» (tpi-dev-app: CRITICAL=0 HIGH=20): verificalo con `gh run view 47219779059` antes de decidir. No dejes una espera en segundo plano: la sesion headless termina y el trabajo queda sin registrar (asi paro esa sesion). El arreglo de imagenes va aparte, en el PR 160 (fuera de esta tarea, sin mergear). El humano decide el siguiente estado.
- ORQUESTADOR INTERACTIVO (2026-12-03T23:22Z; plan aprobado por el humano: «dale, prepara el pr y sigamos tu recomendacion» y «mergea 160»): REPROCESO PARA RECORTAR EL RELEASE de CRM-SIM-2-SIN-LEAD. La funcionalidad ya esta mergeada y revisada (PR 159, `e83baac`) y las imagenes se corrigieron aparte (PR 160 mergeado; origin/main = `9c2981e674a0e4c26878577f1ea1ea51a850d582`). `e83baac` no se puede publicar (scan ECR HIGH): esta ronda solo debe producir un release SHA nuevo desde origin/main. DEVELOPER: (1) antes de nada retira el worktree viejo, que esta limpio: `python scripts/harness/worktree.py remove --name CRM-SIM-2-SIN-LEAD-developer-f45e926`, y comprueba con `python scripts/harness/worktree.py list`; (2) crea el nuevo desde origin/main con una rama NUEVA `harness/CRM-SIM-2-SIN-LEAD-recorte` (la rama `-developer` ya existe: no la reutilices ni la fuerces); (3) cambio minimo y dentro del alcance: agrega en `CHANGELOG.md` que el release de CRM-SIM-2 se recorta para incluir las imagenes corregidas del PR 160. NO toques app/**, tests, Dockerfile, deployment/**, .github/** ni `docs/BITACORA.md` (la entrada de esta ronda ya la escribio el orquestador en la raiz de control y se versiona con el cierre; editarla en el PR choca al sincronizar); (4) para la evidencia ejecuta sobre esa base las pruebas de los criterios: AC-1..AC-6 se cumplen con el codigo ya presente; (5) en git usa la ruta literal del worktree (`cd <ruta>` o `git -C <ruta>`), un comando por vez, sin variables.
- Para el REVIEWER de esa ronda: el diff del PR es solo documentacion por diseno y la falta de entrada nueva de bitacora es intencional; evalua los criterios contra el arbol completo (que incluye PR 159 y PR 160) y verifica que el diff no toque codigo.
- DECISION (DEPLOYER, 2026-12-03, claude-202612032304-deployer-supe2521b): STOP sin relanzar el publish. Los runs 47208660084 y 47219779059 sobre e83baac terminaron en failure (scan ECR tpi-dev-app: HIGH=20, CRITICAL=0 segun el contexto del orquestador); origin/main sigue en e83baac y el PR 160 (arreglo de imagenes) sigue abierto, asi que relanzar reproduciria el fallo. No se escribio nada en AWS/GitHub; no hay candidate. Evidencia: evidence/CRM-SIM-2-SIN-LEAD/deployment/failure-03.json. Transicion `preparation_failed` -> BLOCKED_HUMAN.

- DECISION (REVIEWER, 2026-12-03, claude-202612032336-reviewer-supe858ea): APPROVED PR 161 en 1a2dbcda (tree 046a86b0). Diff vs origin/main 9c2981e = solo CHANGELOG.md (+5), sin codigo; CI run 47227646571 verde (5 jobs) en el SHA exacto; ACs evaluados contra el arbol completo (PR 159 + PR 160). Evidencia: evidence/CRM-SIM-2-SIN-LEAD/reviewer/review-02.json. AC-7 queda para la aceptacion humana tras el despliegue.

## Bloqueos
- BLOCKER: scan de imagenes con HIGH distinto de 0 en e83baac; requiere decision humana sobre el PR 160 (ver failure-03.json).
