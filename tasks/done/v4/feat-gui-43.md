# feat-gui-43 · Escaneo desde Chrome, fase 2: runner de job en el userscript (v4.49.0)

## Objetivo
Fase 2 de `tasks/spikes/prompts_chrome_batch_automation.md`. El script se trae al repo (`userscript/`) porque quedará ligado a la app.

## Resultado de la implementación
* Runner con estado en `GM_setValue`, fases `perfil → reels → like → espera`, una pestaña, carga completa por cuenta.
* Núcleo puro entre marcadores `PURE-CORE` probado con Node.
* v4.49.1 (fix): todos los fijados entran en `urls` (el importador filtra contra `media_index`); fijado no detectado en las 3 primeras posiciones se infiere por orden; documentación con mapa del código (`userscript/CLAUDE.md`, `chrome_scan/CLAUDE.md`) y test pytest que lanza Node.
* Desviaciones respecto al prompt: los fijados no se excluyen (antes solo los nuevos); fin real del grid = `OK` con nota `FIN_DEL_GRID`; suelos de seguridad en las esperas (1 s entre pasos, 10 s entre cuentas).

## No se hizo
* Idea futura (no pedida): tabla propia con los últimos 20-30 items descargados por cuenta, alimentada por cada batch, para filtrar sin depender de `media_index` y leer disco solo cuando falte información.
* Puente HTTP (fase 3, ahora feat-gui-44) ni `gaps` / verificar recientes (fase 4).
* Prueba en Chrome real.
