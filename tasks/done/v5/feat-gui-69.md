# feat-gui-69 · Crear el lote de cuentas nuevas (v5.22.0)

## Objetivo
Fase 4 de `tasks/spikes/spike_new_accounts_scan.md`: de las cuentas verificadas al lote, registrando las cuentas en el catálogo como siempre.

## Resultado de la implementación
* `build_newscan_draft` + `batch_urls` (filtra COMPLETADAS de otros lotes) + `suggest_newscan_batch_name`.
* Ventana: nombre del lote, **Crear lote con las marcadas**, **Abrir lote**; filas del lote en azul y no marcables.
* `feed_candidate_accounts.batch_id/batch_name` (+ migración por `ALTER TABLE`): `mark_candidates_batched`; columna **Lote** en *Posibles cuentas a seguir*.
* Decisión: `destination_path` = carpeta contenedora (`G:\4K Stogram\02.NEWS`): verificado en `update_rename_metadata` (`_ensure_folder_path` crea esa carpeta como `folder_id` de la cuenta) y en el campo *Ruta* de «New account» del manual.
* Decisión: `APPROVED` + marca de lote en vez de un estado `ADDED` (el CHECK de la tabla obligaría a reconstruirla otra vez).
* Tests: `test_newscan_batch.py`.

## Qué no se hizo
* Flujo automático «escanear → lote → ejecutar» (fuera de alcance del spike).
* Descarga de highlights desde Chrome (línea futura; el bot los baja, `kind 3`).
* Añadir las cuentas a un lote existente (solo lote nuevo).
* No se probó con `G:` real ni con el script en Chrome real.
