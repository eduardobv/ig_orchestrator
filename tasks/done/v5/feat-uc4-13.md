# feat-uc4-13 · `inst1` escanea con el estado recibido (v5.49.0)

## Objetivo
Que `inst1` escanee sin biblioteca y sin volver a bajar lo que PC1 ya tiene (spike `tasks/spikes/spike_inst1_scan.md`, aprobado con la regla de los fijados).

## Resultado de la implementación
* `chrome_scan/remote.py`: estado recibido y descargas propias, leídos encima de `media_index`, solo si la instancia no es `MAIN`.
* `plan_job`: candidatas también las cuentas con corte recibido; corte = máx(índice, recibido), descartes y completadas propias; id de Instagram y privada se completan con lo recibido.
* `recent_media_ids`, `plan_import` (y con ello el feed y las cuentas nuevas) cuentan lo recibido como presente.
* Aviso aparte para un estado de más de 7 días.

## Decisiones
* Las completadas propias solo suben un corte que ya existe (índice o recibido); nunca se escanea desde cero.
* Una URL fallida definitiva no frena el corte propio; una pendiente sí.
* Las cuentas de `inst1` sin estado pero con índice propio se siguen escaneando con sus datos.
* No se crean fichas: falta saber cómo es el catálogo de `inst1`.

## Límites
* Cuentas que no están en el catálogo de `inst1`: no se escanean.
* El escaneo del feed puede pedir un fijado antiguo (la regla ≤ corte está solo al importar).
* Stories de PC1: feat-uc4-16.
* Sin probar con `inst1` ni con Chrome real.

## Fix v5.53.1

La instancia solo escanea las cuentas que la principal envía como activas (`JobPlan.not_in_main`). Detectado en la fase 0: 72 cuentas de más en `inst1`.
