# feat-run-45 · Ejecutar por HTTP una cuenta o todo el lote (v5.40.0)

## Objetivo
Con el bot caído, bajar por HTTP las URLs pendientes de una cuenta (sin ejecutarla antes) o de todo el lote.

## Resultado de la implementación
* `manual.list_http_batch_candidate_ids`, `close_finished_accounts`, `run_manual_http_download(close_accounts=)`.
* *Lote ▸ Ejecutar por HTTP…* (`_run_batch_by_http`) y diálogo compartido `_open_http_download_dialog`; clic derecho renombrado a *Descargar por http…*.
* No se hizo: ejecutar el lote con el bot y HTTP a la vez; selección de varias cuentas; stories por HTTP (imposible). No se pudo reproducir por qué la opción salía desactivada en el lote 435: la habilitación depende de `history_readonly` (lote abierto como histórico) y de que haya URLs sin completar.
* Pruebas: `tests/http_fallback/test_manual.py`. Sin probar contra Instagram real.

## Fix v5.40.1
La v5.40.0 usaba un hilo propio (sin progreso por cuenta, Run activo y Stop desactivado, orden por alta, cuentas desfasadas). Ahora es `run_continue --http-only` (Run normal sin bot). Cifras de la modal explicadas (lote 435: 37 cuentas/75 URLs = totales; 62 por bajar de 24 cuentas). La opción de clic derecho salía desactivada en cuentas con todas sus URLs completadas pero estado `PENDING`/`PROCESSING`: ahora se cierran como `COMPLETED`.
