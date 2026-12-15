Estado: vigente
Ambiente validado: AWS DEV
Ultima validacion fisica: 2026-08-28
Fuente: PostgreSQL RDS + scripts versionados + init_test_database.py

# 01 Architecture

## Scope

This document describes the conceptual and operational database model used by
the CRM Lite backoffice.

It does not define SQL DDL. It explains the responsibilities of each entity and
the boundaries between operational relations, traceability, and ingestion-only
payloads.

## Data Model

```mermaid
flowchart TD
    PERSONA[PERSONA]
    LEAD[LEAD]
    ASIGNACION[ASIGNACION]
    ASESOR[ASESOR]
    AUDITORIA[AUDITORIA]
    CAT[CATALOGOS]
    CONS[CONSENTIMIENTOS]
    ESTUDIO[ESTUDIO_PENSION]

    PERSONA --> LEAD
    LEAD --> ASIGNACION
    ASIGNACION --> ASESOR
    CONS --> PERSONA
    CONS --> LEAD
    AUDITORIA -. evento .-> PERSONA
    AUDITORIA -. evento .-> LEAD
    AUDITORIA -. evento .-> ASIGNACION
    LEAD --> CAT
    LEAD -. opcional .-> ESTUDIO
```

## Entity Responsibilities

### `tpi.personas`

- stores the physical identity of a person captured by the CRM
- keeps contact and demographic data required by the backoffice
- acts as the parent for lead creation and consent capture

### `tpi.leads`

- stores the current CRM lead record
- owns the lead status lifecycle
- links one lead to one person
- keeps ingestion metadata and auxiliary source payload

### `tpi.asignaciones`

- stores the operational lead-to-advisor relation
- is the formal source of truth for who owns the lead
- supports history naturally by preserving assignment rows
- must not be replaced by `raw_payload`

### `tpi.asesores`

- stores the advisor entity used by the CRM
- is the destination of assignment
- the UI may call this role "Ejecutivo", but the domain and persistence
  layer must remain on `asesor` / `id_asesor`

### `tpi.auditoria`

- stores traceability events for business operations
- captures who performed the action, on which lead, and what changed
- is not a replacement for operational relationships

### `tpi.consentimientos`

- stores consent capture and legal acceptance metadata
- references the person and optionally the lead
- is part of the onboarding/registration flow, not the assignment relation

### `tpi.estudios_pension`

- stores saved pension studies indefinitely (with a history of studies)
- optionally references a lead (`ON DELETE CASCADE`): the study's personal data does not
  survive the lead, while studies without a lead belong to their author and the Socios
- keeps the fixed data (`datos_fijos`) and the simulations (`simulaciones`) as JSONB with
  shape and size constraints, plus the author (`creado_por_subject`) and timestamps
- is the only table on which `tpi_app` receives `DELETE` by design (a study lives until
  someone deletes it)

### `tpi.usuarios`

- stores the backoffice users managed by the CRM (username, display name, Argon2id hash,
  role and optional link to `tpi.asesores`)
- `usuario` is unique case-insensitively; `rol` is constrained to the roles the application
  accepts today (`tester`, `admin`, `advisor`, `coordinator`, `executive`, `operations`,
  `readonly`, `ceo`, `cto`)
- does not replace the current authentication configuration in this task: the application
  keeps authenticating as before, and the module that uses this table arrives next
- applied in AWS DEV on 2026-12-15 and loaded with the 7 current users (hashes preserved); the users module was
  deployed the same day, so the application authenticates against this table and `scripts/dev_usuarios.py` (which
  only edits the secret) no longer changes who can sign in
- `tpi_app` receives `SELECT, INSERT, UPDATE` (no `DELETE`: users are deactivated with
  `activo = false`); the same migration grants `INSERT, UPDATE` on `tpi.asesores` so the
  Socios can create and deactivate advisors

### Operational tables from the data pipeline

The sibling project `tpi-data-pipeline` (`setup_db.py`, `docs/BASE_DE_DATOS_TPI.md`) also creates five operational tables that hang from
`tpi.leads`. The backoffice does not read or write them today:

- `tpi.campanas_atribucion`: UTM attribution, one row per lead.
- `tpi.eventos_lead`: pipeline events for a lead.
- `tpi.citas`: appointments between a lead and an advisor.
- `tpi.fichas_diagnosticas`: diagnostic sheets of a lead.
- `tpi.ingesta_google_sheets`: one row per Google Sheets row ingested, with the lead it generated (nullable).

Columns and the relations map are in [02_PHYSICAL_SCHEMA.md](02_PHYSICAL_SCHEMA.md); the DEV data inventory, FK delete order and the DEV
data reset procedure are in [08_DEV_DATA_INVENTORY.md](08_DEV_DATA_INVENTORY.md).

### Catalog tables

- `tpi.catalogo_afp`
- `tpi.catalogo_genero`
- `tpi.catalogo_estado_civil`

These tables provide controlled reference data used by registration and
health checks.

## Raw Payload Boundary

`leads.raw_payload` may keep original ingestion material or non-operational
metadata that belongs to the source contract.

It must not be used as the operational source of relationships such as:

- advisor assignment
- lead ownership
- assignment history

## Actor vs Advisor

The authenticated actor and the destination advisor are different concepts.

- actor: the authenticated user who performs the operation
- advisor: the selected `id_asesor` that receives the lead

Do not collapse them into a single identity unless a future feature explicitly
requires auto-assignment or advisor mapping.

## Validation Source

- AWS DEV is the physical reference for tables already inspected there.
- `scripts/init_test_database.py` is the contract used to reproduce the schema
  in testing.
- repository SQL scripts declare the versioned target state.

## Pending Definitions

- cross-table analytics model for future reassignment
- formal mapping from auth identity to advisor identity
- catalog governance for lead states

