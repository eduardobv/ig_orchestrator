# Módulo: gui/run

## Propósito
Ejecutar lote, cancelar, renombrar, leftovers.

## Archivos
- `controller.py` — save/execute/cancel, callbacks de proceso
- `process_runner.py` — subprocess + comandos
- `run_monitor.py` — (v4.26.0, feat-run-41) `RunMonitor`: avance, tono (ya no cambia el color: desde v4.29.1 solo hay verde claro), Bot/Http, estimación y resumen final; la barra la pinta `chrome/statusbar.py` (`_apply_run_snapshot`)
- `rename.py` — rename manual; pinta la barra (busy / success / warning / error)
- `leftovers.py` — carpetas no movidas, `rename_status_tone`

## Habla con
CLI `run_continue` vía ProcessRunner. SQLite vía draft/resume/queue.

## Tests
`tests/gui/test_run.py`, `tests/gui/test_rename.py`

## v4.0 (feat-gui-26)
- `controller.py`: `_sync_run_pause_buttons` muestra Ejecutar o Pausar/Reanudar en la misma celda.
