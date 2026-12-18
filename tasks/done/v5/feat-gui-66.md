# feat-gui-66 · Casillas en «Posibles cuentas a seguir» y plan del escaneo de cuentas nuevas (v5.19.0)

## Objetivo
Fase 1 de `tasks/spikes/spike_new_accounts_scan.md`: elegir con casillas qué candidatas escanear y construir el job `ig-newscan-job/1`.

## Resultado de la implementación
* `chrome_scan/newaccounts.py`: `NewScanPlan`, `NewScanOptions`, `plan_from_candidates`, `can_tick`/`tick_by_default`, ruta por defecto en `app_settings` (`chrome.newscan.path`), `save_newscan_job_file`.
* `candidates_dialog.py`: columna de casilla, *Marcar visibles*, *Desmarcar*, *Escanear cuentas nuevas…*; selección por casillas independiente de la de filas; conserva las marcas al recargar.
* *Configuración > Chrome*: ruta por defecto de las cuentas nuevas.
* Decisión: se puede marcar cualquier estado salvo `DISMISSED`/`RENAMED`; las `origin=CATALOG` avisan y no se marcan por defecto.
* Tests: `tests/chrome_scan/test_newaccounts.py`.

## Qué no se hizo
* Runner del script, resultado, verificación y lote: fases 2–4 (feat-gui-67 a 69).
* Ninguna entrada de menú nueva (el botón vive en la ventana ya existente).
