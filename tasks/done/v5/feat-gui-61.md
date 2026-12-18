# feat-gui-61 · Escaneo del feed «Para ti», fase 3: runner del userscript y botón «▶ Feed» (v5.14.0)

## Objetivo
Fase 3 de 5 de `tasks/spikes/spike_foryou_scan.md`: que el script ejecute el escaneo (stories por API, posts por DOM + `POST /check`, contadores, parada limpia).

## Resultado de la implementación
* Userscript 3.9.0: runner del feed (`feedContinuar` y fases), botón «▶ Feed», `descargarStories(..., {username})`, `bridgeConectar({soloFeed})`.
* Sin cambios en Python: el contrato y el puente son los de las fases 1-2.

## Decisiones
* Espera entre cuentas de stories = `delay_between_accounts_s` del modo de velocidad (como pide el spike); puede alargar el escaneo si la bandeja tiene muchas cuentas controladas sin stories nuevas.
* Un F5 durante el escaneo lo continúa con el feed recién cargado (`ctx.vistos` evita repetir); sin «Reanudar» propio. Parada y errores → resultado parcial por `/result` (o modal Copiar).
* Sin puente o `/check` caído → se detiene (P4).

## Qué no se hizo / no se pudo probar
* Nada del DOM real: aria-label de «vista», paginación con «Siguiente», `<article>`, botón «Seguir», PageDown real, `GM_xmlhttpRequest`, stories por username sin navegar. Solo se validó la sintaxis y el núcleo puro.
* Ventana del GUI que crea el job y recibe el resultado (fase 4); «Posibles cuentas a seguir» (fase 5).
