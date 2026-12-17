# feat-gui-56 · Motivo del fallo de escaneo y reintento (v5.9.0)

## Objetivo
Aclarar por qué una cuenta no se pudo escanear y poder reintentarla sin crear ni ejecutar un lote.

## Resultado de la implementación
* `table.py`: columna `reason` (`reason_text`), `retry_targets`.
* `scan_dialog.py`: botón *Reintentar fallidas*, clic derecho *Reintentar escaneo* (`retry_failed`: marca y llama a `start_bridge`; `start_run` y `record_account` ya sustituyen el resultado anterior).
* Tests: `tests/chrome_scan/test_retry.py`.

## Qué no se hizo
* El motivo de `ERROR` se deduce de las notas actuales del script; no se cambió el userscript. Sin probar con Chrome real.
