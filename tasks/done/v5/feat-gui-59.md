# feat-gui-59 · Escaneo del feed «Para ti», fase 1: contrato y núcleo puro (v5.12.0)

## Objetivo
Fase 1 de 5 de `tasks/spikes/spike_foryou_scan.md`: contratos `ig-feed-job/1` / `ig-feed-result/1`, comprobación de posts, conversión a `ig-scan-result/1`, tabla de cuentas candidatas y núcleo puro del script.

## Resultado de la implementación
* `chrome_scan/feed.py` (plan, parse, `check_posts`, `to_scan_result`, `save_candidates`); tabla `feed_candidate_accounts` en `chrome_scan/schema.py`.
* Núcleo puro `feed*` en `userscript/tampermonkey-save-url.js` + pruebas Node.
* Tests: `tests/chrome_scan/test_feed.py`, `userscript/tests/test_pure_core.js`.

## Decisiones
* Controlada = reglas de `plan_job` **sin exigir ficheros** (el feed no usa corte). Revisar si se prefiere exigirlos.
* Estado extra `uncontrolled` y bandera `candidate_known` en `check_posts` (P2 y cuentas en catálogo no controladas).
* K=5, MAX_STEPS=200, T=4 s como valores por defecto del job; su edición en ajustes llega con la fase 4.

## Qué no se hizo
* Endpoint `/check`, runner, botón «▶ Feed», ventanas (fases 2–5). Guardar el job como *run* en `chrome_scan_*` (fase 4).
* Sin probar en Instagram real: texto exacto del aria-label de story «vista» (`FEED_SEL.historia` asume «Historia de X, vista») y paginación de la bandeja.
