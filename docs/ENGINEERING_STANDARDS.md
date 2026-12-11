# Engineering Standards

## Definition of Done

A feature is not complete merely because it works locally. Before a pull request is approved, apply the controls that match its risk and scope:

- Unit tests for changed behavior and error handling.
- Integration tests for database, service, or external-boundary behavior.
- E2E tests for critical user flows.
- Full regression suite with global coverage at or above 80 percent.
- Ruff, Black, and MyPy.
- Ruff with the security (`S`), bugbear (`B`) and complexity (`C901`, `PLR0912`, `PLR0915`) rules, at the fixed thresholds described in [Static Quality: Security and Complexity Lint](#static-quality-security-and-complexity-lint).
- Bandit at medium severity and confidence or higher.
- `pip-audit` against the versioned runtime dependency lock.
- Secret scan (`detect-secrets` in CI) against the versioned baseline (`.github/secrets.baseline`); a pull request that introduces a new secret fails.
- Docker image build when the change affects the deployable application.
- No secrets in code, logs, test data, or documentation.
- Externalized environment configuration and safe stdout/stderr logging.
- Updated operational documentation and `docs/BITACORA.md`.
- Pull request opened against the target branch with all CI jobs green.

Tests must validate behavior and risk. Do not add tests solely to raise coverage.

## Static Quality: Security and Complexity Lint

`ruff` runs the security rules `S` (only under `app/`), the bugbear rules `B` (everywhere), and the
complexity rules `C901` (McCabe), `PLR0912` (branches) and `PLR0915` (statements). The thresholds
are fixed and must never go up (guarded by `tests/unit/test_quality_gates.py`):

- McCabe complexity (`max-complexity`): 15.
- Statements per function (`max-statements`): 60.
- Branches per function (`max-branches`): 15.
- A function under `app/` must not exceed 80 lines (end - start + 1, docstring included).

The functions that today exceed 80 lines are known debt. They live in the `BASELINE` dict of
`tests/unit/test_quality_gates.py`, and that baseline may only shrink (never grow). A function is
added to the baseline only with a task id that pays for its refactor, and is removed as soon as it
drops back under the limit.

A `# noqa` for a complexity rule (`C901` / `PLR0912` / `PLR0915`) is only allowed together with a
`# CALIDAD:` label naming the task that will remove the debt (a real backlog or completed task id),
or the label `motor-validado` for the validated mathematical engine. `tests/unit/test_quality_gates.py`
fails the build when a complexity `noqa` has no label or references a non-existent task.

## Dependency Reproducibility

- `requirements/runtime.lock` is the exact runtime dependency set used by Docker and audited by CI.
- `requirements/dev.lock` extends the runtime lock with exact test and quality-tool versions used by CI.
- `pyproject.toml` expresses the supported dependency contract; the lock files choose the approved concrete versions.
- Update lock files only in a dedicated or clearly described pull request and run the full quality suite before merge.
- Docker installs the runtime lock first and installs the application with `--no-deps`, preventing accidental dependency upgrades during image builds.
