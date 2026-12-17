-- CRM-EMBUDO-1-MIGRACION / migracion 014 vista previa (SOLO LECTURA).
--
-- Muestra cuántos leads pasarían a cada estado y con qué motivo antes de aplicar la
-- migración, para que el humano revise el impacto. No modifica nada: no tiene BEGIN/COMMIT
-- de transacción, no escribe en ninguna tabla y solo ejecuta SELECT (dentro de un bloque
-- DO que emite cada conteo como un NOTICE). Se puede correr cuantas veces se quiera.
--
-- Funciona sobre el esquema PREVIO a 014 (cuando tpi.leads.motivo_perdida todavía no
-- existe) y también DESPUÉS de aplicarla (para la recorrida previa a la tarea del embudo).
-- Detecta si la columna ya existe y ajusta solo la regla 'perdido -> perdido', igual que la
-- migración:
--   - antes de 014: todos los leads en 'perdido' reciben el motivo 'otro';
--   - después de 014: solo los leads en 'perdido' que siguen sin motivo
--     (motivo_perdida IS NULL) recibirían 'otro'.

DO $$
DECLARE
    v_tiene_columna boolean;
    v_fila record;
BEGIN
    SELECT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'tpi'
          AND table_name = 'leads'
          AND column_name = 'motivo_perdida'
    ) INTO v_tiene_columna;

    -- Cinco conversiones que no dependen de motivo_perdida.
    FOR v_fila IN
        SELECT 'sin_contacto -> asignado'          AS conversion,
               'sin_contacto'                      AS estado_actual,
               'asignado'                          AS estado_nuevo,
               NULL::text                          AS motivo_perdida,
               count(*)                            AS leads
        FROM tpi.leads
        WHERE estado_lead = 'sin_contacto'

        UNION ALL

        SELECT 'ficha_generada -> reunion_realizada', 'ficha_generada', 'reunion_realizada', NULL::text, count(*)
        FROM tpi.leads
        WHERE estado_lead = 'ficha_generada'

        UNION ALL

        SELECT 'no_interesado -> perdido', 'no_interesado', 'perdido', 'no le interesa', count(*)
        FROM tpi.leads
        WHERE estado_lead = 'no_interesado'

        UNION ALL

        SELECT 'datos_erroneos -> perdido', 'datos_erroneos', 'perdido', 'datos erróneos', count(*)
        FROM tpi.leads
        WHERE estado_lead = 'datos_erroneos'

        UNION ALL

        SELECT 'no_contactado -> perdido', 'no_contactado', 'perdido', 'no contestó en 14 días', count(*)
        FROM tpi.leads
        WHERE estado_lead = 'no_contactado'
    LOOP
        RAISE NOTICE '%|%|%|%|%',
            v_fila.conversion,
            v_fila.estado_actual,
            v_fila.estado_nuevo,
            COALESCE(v_fila.motivo_perdida, ''),
            v_fila.leads;
    END LOOP;

    -- 'perdido -> perdido (motivo otro)' depende de si la columna ya existe.
    IF v_tiene_columna THEN
        FOR v_fila IN
            SELECT 'perdido -> perdido (motivo otro)' AS conversion,
                   'perdido'                          AS estado_actual,
                   'perdido'                          AS estado_nuevo,
                   'otro'                             AS motivo_perdida,
                   count(*)                           AS leads
            FROM tpi.leads
            WHERE estado_lead = 'perdido'
              AND motivo_perdida IS NULL
        LOOP
            RAISE NOTICE '%|%|%|%|%',
                v_fila.conversion,
                v_fila.estado_actual,
                v_fila.estado_nuevo,
                v_fila.motivo_perdida,
                v_fila.leads;
        END LOOP;
    ELSE
        FOR v_fila IN
            SELECT 'perdido -> perdido (motivo otro)' AS conversion,
                   'perdido'                          AS estado_actual,
                   'perdido'                          AS estado_nuevo,
                   'otro'                             AS motivo_perdida,
                   count(*)                           AS leads
            FROM tpi.leads
            WHERE estado_lead = 'perdido'
        LOOP
            RAISE NOTICE '%|%|%|%|%',
                v_fila.conversion,
                v_fila.estado_actual,
                v_fila.estado_nuevo,
                v_fila.motivo_perdida,
                v_fila.leads;
        END LOOP;
    END IF;
END
$$;
