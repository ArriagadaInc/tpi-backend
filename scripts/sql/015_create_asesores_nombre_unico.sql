-- CRM-BD-AMBIENTE-NUEVO-1 / migracion 015: indice unico ux_asesores_nombre sobre
-- lower(nombre) de tpi.asesores, para impedir asesores con nombre repetido sin
-- distinguir mayusculas.
--
-- Objetivo: versionar el indice unico que en DEV ya existe con el nombre
-- ux_asesores_nombre, para que una base nueva (por ejemplo produccion) se arme
-- con los scripts y quede igual que DEV. Es repetible e idempotente:
--   - si ux_asesores_nombre ya existe (como en DEV) y es el indice esperado, no
--     hace nada;
--   - si existe otro indice unico equivalente sobre lower(nombre) con distinto
--     nombre, no crea un duplicado;
--   - aborta sin cambios si hay nombres de asesor repetidos sin distinguir
--     mayusculas, o si ux_asesores_nombre existe con otra definicion.
--
-- Preflight (aborta con mensaje claro):
--   - falta el esquema tpi
--   - falta tpi.asesores
--   - ux_asesores_nombre existe con otra definicion
--   - hay nombres de asesor repetidos sin distinguir mayusculas
--
-- No toca privilegios, filas ni ninguna otra tabla o indice.
--
-- Rollback: scripts/sql/015_drop_asesores_nombre_unico.sql

BEGIN;

DO $$
DECLARE
    v_schema boolean;
    v_table boolean;
    v_idx boolean;
    v_idx_ok boolean;
    v_equiv boolean;
    v_dup bigint;
BEGIN
    SELECT to_regnamespace('tpi') IS NOT NULL INTO v_schema;
    IF NOT v_schema THEN
        RAISE EXCEPTION '015 preflight failed: falta el esquema tpi';
    END IF;

    SELECT to_regclass('tpi.asesores') IS NOT NULL INTO v_table;
    IF NOT v_table THEN
        RAISE EXCEPTION '015 preflight failed: falta tpi.asesores';
    END IF;

    -- 1) ux_asesores_nombre ya existe: no hacer nada si la definicion es la
    --    esperada; abortar si es otra definicion. La definicion esperada es un
    --    unico indice UNIQUE btree, no parcial, sobre lower(nombre) (que al
    --    desparsearse queda lower((nombre)::text) porque nombre es varchar).
    SELECT to_regclass('tpi.ux_asesores_nombre') IS NOT NULL INTO v_idx;
    IF v_idx THEN
        SELECT (
            i.indisunique
            AND i.indnatts = 1
            AND i.indkey[0] = 0
            AND pg_get_expr(i.indexprs, i.indrelid) = 'lower((nombre)::text)'
            AND i.indpred IS NULL
            AND c.relam = (SELECT oid FROM pg_am WHERE amname = 'btree')
        ) INTO v_idx_ok
        FROM pg_index i
        JOIN pg_class c ON c.oid = i.indexrelid
        WHERE i.indexrelid = 'tpi.ux_asesores_nombre'::regclass;

        -- v_idx_ok puede quedar NULL si el nombre existe pero no es un indice
        -- (por ejemplo una tabla o vista): tambien es "otra definicion".
        IF v_idx_ok IS DISTINCT FROM true THEN
            RAISE EXCEPTION
                '015 preflight failed: tpi.ux_asesores_nombre existe con otra definicion';
        END IF;
        RETURN;  -- idempotente
    END IF;

    -- 2) ya hay un indice unico equivalente sobre lower(nombre) con otro nombre:
    --    no crear un duplicado.
    SELECT EXISTS (
        SELECT 1
        FROM pg_index i
        JOIN pg_class c ON c.oid = i.indexrelid
        WHERE i.indrelid = 'tpi.asesores'::regclass
          AND i.indisunique
          AND i.indnatts = 1
          AND i.indkey[0] = 0
          AND pg_get_expr(i.indexprs, i.indrelid) = 'lower((nombre)::text)'
          AND i.indpred IS NULL
          AND c.relam = (SELECT oid FROM pg_am WHERE amname = 'btree')
    ) INTO v_equiv;
    IF v_equiv THEN
        RAISE NOTICE
            '015: ya existe un indice unico equivalente sobre lower(nombre); no se crea ux_asesores_nombre';
        RETURN;
    END IF;

    -- 3) sin indice equivalente: abortar si hay nombres repetidos y crear el indice.
    SELECT count(*) INTO v_dup
    FROM (
        SELECT lower(nombre)
        FROM tpi.asesores
        GROUP BY lower(nombre)
        HAVING count(*) > 1
    ) duplicados;
    IF v_dup > 0 THEN
        RAISE EXCEPTION
            '015 preflight failed: hay % nombre(s) de asesor repetido(s) sin distinguir mayusculas',
            v_dup;
    END IF;

    CREATE UNIQUE INDEX ux_asesores_nombre
        ON tpi.asesores (lower(nombre));
END
$$;

COMMIT;
