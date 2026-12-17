# feat-gui-58 · Flujo automático escanear → crear lote → ejecutar (v5.11.0)

## Objetivo
Una casilla que encadena escaneo, lote nuevo y ejecución, parando ante cualquier problema.

## Resultado de la implementación
* `scan_dialog.py`: `auto_var`, `auto_run`/`run_sent` fijados en `start_bridge`, `auto_continue`/`auto_stop`, `create_batch() -> bool`.
* `table.auto_flow_failures`. Test: `tests/chrome_scan/test_retry.py`.

## Decisiones (usuario)
* Cualquier cuenta no OK del run (incluida «No existe») detiene el flujo.

## Qué no se hizo
* Solo aplica a escaneos por puente. La casilla no se recuerda entre sesiones. Flujo completo con Chrome/Telegram reales sin probar.
