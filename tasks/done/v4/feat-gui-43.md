# feat-gui-43 · Escaneo desde Chrome, fase 2: runner de job en el userscript (v4.49.0)

## Objetivo
Fase 2 de `tasks/spikes/prompts_chrome_batch_automation.md`. El script se trae al repo (`userscript/`) porque quedará ligado a la app.

## Resultado de la implementación
* Runner con estado en `GM_setValue`, fases `perfil → reels → like → espera`, una pestaña, carga completa por cuenta.
* Núcleo puro entre marcadores `PURE-CORE` probado con Node.
* Desviaciones respecto al prompt: fijados con id > corte se consideran nuevos; fin real del grid = `OK` con nota `FIN_DEL_GRID`; suelos de seguridad en las esperas (1 s entre pasos, 10 s entre cuentas).

## No se hizo
* Puente HTTP (fase 3, ahora feat-gui-44) ni `gaps` / verificar recientes (fase 4).
* Prueba en Chrome real.
