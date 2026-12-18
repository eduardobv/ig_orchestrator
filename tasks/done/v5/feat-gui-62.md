# feat-gui-62 · Escaneo del feed «Para ti», fase 4: ventana «Escanear Para ti…» (v5.15.0)

## Objetivo
Fase 4 de 5 de `tasks/spikes/spike_foryou_scan.md`: ventana de límites y puente, guardado de cuentas candidatas y cierre hacia la modal de escaneo (+ flujo automático).

## Resultado de la implementación
* `gui/chrome_scan/feed_dialog.py` (`FeedScanDialog`), menú *Catálogo > Escanear Para ti…* (`mixin._chrome_feed_open`).
* `ChromeScanDialog.apply_scan_result`: registra un run `mode=feed` y reutiliza `on_result` (tabla, lote, `auto_continue`).
* `feed.py`: `load/save_feed_settings`, `feed_scan_plan`; `job.FEED_KIND` (sin tope de 50).
* *Configuración > Chrome > Escanear Para ti*: K, MAX_STEPS y T (P6).
* Tests: `tests/chrome_scan/test_feed_gui.py` (Tk real, puente HTTP real, flujo automático con `_start_batch` simulado).

## Decisiones
* Las cuentas controladas sin ficheros en disco entran en la tabla con corte 0 (así sus posts no se pierden).
* La ventana del feed se cierra al entregar el resultado; si no hay nada que importar se queda abierta con el resumen.
* Las estadísticas de candidatas se anotan en consola y en el estado de la ventana de escaneo.
* Los límites se recuerdan; la casilla Automático no.

## Qué no se hizo
* «Posibles cuentas a seguir» (revisar/guardar/descartar): fase 5.
* No se probó con Chrome/Instagram reales ni ejecutando el lote con Telegram.
