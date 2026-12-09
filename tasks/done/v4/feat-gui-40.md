# feat-gui-40 · Tiempo estimado del lote en la tabla de cuentas (v4.45.0)

## Objetivo
Ver en *Accounts in current batch*, a la izquierda de URLs, cuánto tardarían en ejecutarse las cuentas agregadas, actualizado al agregar más.

## Resultado de la implementación
* `gui/batch_accounts/estimate.py`: `estimate_batch_seconds`; URLs por tipo (más la story generada); en cuentas ya ejecutadas, la parte abierta (pendientes + reintento + añadidas) en proporción a su mezcla de tipos.
* `gui/run/run_monitor.py`: `telemetry_averages`, `estimate_urls_seconds` y `estimate_accounts_wait_seconds` pasan a funciones compartidas con el log de ejecución.
* Se refresca desde `_update_batch_count` y al guardar la Configuración.

## No se hizo
* No prevé reintentos, FloodWait ni bot caído. La columna del modal de lotes (feat-gui-33) mantiene su cálculo propio, así que puede diferir.
* Sin prueba manual en la ventana real.
