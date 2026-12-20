# feat-run-45 · Ejecutar por HTTP una cuenta o todo el lote (v5.40.0)

## Objetivo
Con el bot caído, bajar por HTTP las URLs pendientes de una cuenta (sin ejecutarla antes) o de todo el lote.

## Resultado de la implementación
* `manual.list_http_batch_candidate_ids`, `close_finished_accounts`, `run_manual_http_download(close_accounts=)`.
* *Lote ▸ Ejecutar por HTTP…* (`_run_batch_by_http`) y diálogo compartido `_open_http_download_dialog`; clic derecho renombrado a *Descargar por http…*.
* No se hizo: ejecutar el lote con el bot y HTTP a la vez; selección de varias cuentas; stories por HTTP (imposible). No se pudo reproducir por qué la opción salía desactivada en el lote 435: la habilitación depende de `history_readonly` (lote abierto como histórico) y de que haya URLs sin completar.
* Pruebas: `tests/http_fallback/test_manual.py`. Sin probar contra Instagram real.
