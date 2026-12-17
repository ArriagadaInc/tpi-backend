-- CRM-EMBUDO-1-MIGRACION / migracion 014 vista previa (SOLO LECTURA).
--
-- Muestra cuántos leads pasarían a cada estado y con qué motivo antes de aplicar la
-- migración, para que el humano revise el impacto. No modifica nada: no tiene BEGIN/COMMIT
-- y solo ejecuta SELECT. Se puede correr cuantas veces se quiera.

SELECT 'sin_contacto -> asignado'          AS conversion,
       'sin_contacto'                      AS estado_actual,
       'asignado'                          AS estado_nuevo,
       NULL::text                          AS motivo_perdida,
       count(*)                            AS leads
FROM tpi.leads
WHERE estado_lead = 'sin_contacto'

UNION ALL

SELECT 'ficha_generada -> reunion_realizada',
       'ficha_generada',
       'reunion_realizada',
       NULL::text,
       count(*)
FROM tpi.leads
WHERE estado_lead = 'ficha_generada'

UNION ALL

SELECT 'no_interesado -> perdido',
       'no_interesado',
       'perdido',
       'no le interesa',
       count(*)
FROM tpi.leads
WHERE estado_lead = 'no_interesado'

UNION ALL

SELECT 'datos_erroneos -> perdido',
       'datos_erroneos',
       'perdido',
       'datos erróneos',
       count(*)
FROM tpi.leads
WHERE estado_lead = 'datos_erroneos'

UNION ALL

SELECT 'no_contactado -> perdido',
       'no_contactado',
       'perdido',
       'no contestó en 14 días',
       count(*)
FROM tpi.leads
WHERE estado_lead = 'no_contactado'

UNION ALL

SELECT 'perdido -> perdido (motivo otro)',
       'perdido',
       'perdido',
       'otro',
       count(*)
FROM tpi.leads
WHERE estado_lead = 'perdido'
  AND motivo_perdida IS NULL;
