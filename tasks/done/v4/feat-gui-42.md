# feat-gui-42 · Escaneo de cuentas desde Chrome, fase 1 (v4.48.0)

## Objetivo
Generar un job para el script de Tampermonkey desde el catálogo e importar su resultado como un lote guardado. Origen: `tasks/spikes/prompts_chrome_batch_automation.md` (fase 1).

## Resultado de la implementación
* `chrome_scan/job.py`, `chrome_scan/result.py` (lógica pura) y `gui/chrome_scan/mixin.py` (diálogos); menús en cuenta, carpeta, Catálogo y Archivo.
* Job por portapapeles (+ copia en `data/chrome_jobs/`), resultado pegado.

## No se hizo
* «Sincronizar con disco» lanza el escaneo existente (carpeta / cuenta / todo) y el usuario reabre el diálogo; no encadena solo.
* `OWNER_MISMATCH` solo lista y sugiere «Username cambiado»; no abre el flujo.
* `recent_check` se serializa (`known_recent_ids`) pero `gaps` lo usa la fase 4.
* Sin prueba con Chrome real ni `G:` real. Los locales viven en `gui/shared/locales` (el prompt decía `gui/locales`).

* v5.7.1 (fix): el importador salta también las publicaciones ya completadas en lotes anteriores de la cuenta (la ventana de carrusel no bastaba; ver `tasks/spikes/spike_duplicados_escaneo_chrome.md`).
* v4.51.1 (fix): el importador reconoce los carruseles ya descargados (ventana de 180 s bajo el id del post; ver CHANGELOG).
