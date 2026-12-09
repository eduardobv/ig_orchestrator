# feat-gui-44 · Escaneo desde Chrome, fase 3: puente HTTP local (v4.50.0)

## Objetivo
Quitar el copiar/pegar del job y del resultado entre el GUI y el userscript de Tampermonkey.

## Resultado de la implementación
* `chrome_scan/bridge.py` (`ScanBridge`): solo 127.0.0.1, puerto efímero, token por job (`X-Token`), `GET /health|/job`, `POST /progress|/result`, tope 5 MB (413), 400/401/404, TTL 12 h, apagado al resultado final; eventos por `queue.Queue`.
* GUI (`gui/chrome_scan/mixin.py`): botón «Iniciar y esperar a Chrome», ventana de estado con código de enlace y progreso, importación automática («crear y guardar») con confirmación activable (`chrome.confirm_before_save`, Configuración > General).
* Userscript v3.1.0: «🔌 Conectar con el GUI», progreso por cuenta, resultado final; si el puente falla, modal Copiar.
* Tests: `tests/chrome_scan/test_bridge.py`, `userscript/tests/test_pure_core.js`.

## Qué no se hizo
* No se probó `GM_xmlhttpRequest` real (POC `tasks/spikes/poc_bridge/` pendiente del usuario).
* Variante «archivo» (`GM_download` + vigilancia de carpeta): solo si el POC falla.
* El job pegado no lleva URL/token del puente: se usa solo el código de enlace `puerto:token`.
* Sin entrada en `inst_sync/CAMBIOS.md`: no hay paso manual en otras instancias.
