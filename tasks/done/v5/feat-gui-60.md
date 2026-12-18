# feat-gui-60 · Escaneo del feed «Para ti», fase 2: puente `/check` (v5.13.0)

## Objetivo
Fase 2 de 5 de `tasks/spikes/spike_foryou_scan.md`: el puente atiende el feed (`POST /check`, `/progress` y `/result` del feed) y el script tiene su cliente.

## Resultado de la implementación
* `bridge.py`: `ScanBridge(job, checker=…)` acepta `ig-feed-job/1`; `/check` solo para ese job; resultado validado con `parse_feed_result`.
* `feed.database_checker`: conexión SQLite propia por llamada; cerrojo en el puente.
* Userscript: `feedCuerposCheck`, `feedRespuestasCheck`, `feedProgreso`, `feedConsultarPosts`, `feedEnviarProgreso`.
* Tests: `tests/chrome_scan/test_bridge_feed.py`, `userscript/tests/test_pure_core.js`.

## Decisiones
* El GUI no expone la base al servidor: se inyecta un `checker`; el puente nunca toca Tk ni una conexión ajena.
* Tope de 100 posts por `/check`; `/progress` del feed no se valida más que el `job_id`.

## Qué no se hizo
* Runner del script (fase 3), ventana y casilla de límites (fase 4), «Posibles cuentas a seguir» (fase 5). El `/result` del feed aún no lo consume ninguna ventana.
* No se probó `GM_xmlhttpRequest` real contra el servidor.
