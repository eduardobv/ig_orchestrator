# feat-gui-57 · Añadir el escaneo a un lote existente; Abrir lote cierra la ventana (v5.10.0)

## Objetivo
Poder añadir las cuentas escaneadas a un lote guardado sin ejecutar, y que «Abrir lote» cierre la ventana.

## Resultado de la implementación
* `manage.list_appendable_batches` (DRAFT + `is_batch_unstarted`), `merge.append_accounts`.
* `scan_dialog.py`: selector Lote nuevo / existente, `create_batch` ramifica (recarga el borrador, une y regraba con `batch_id`), `open_batch` termina con `on_close()`.
* Tests: `tests/chrome_scan/test_append_batch.py`.

## Qué no se hizo
* Lotes con URLs ya completadas (p. ej. descargas privadas de Chrome de un escaneo anterior) no son destino: regrabar el borrador reiniciaría esas URLs. El orden final de las cuentas lo decide el guardado del lote (prioridad). Sin probar a mano con Chrome real.
