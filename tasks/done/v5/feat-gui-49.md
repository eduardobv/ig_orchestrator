# feat-gui-49 · Sincronizar solo las cuentas desfasadas desde «Preparar escaneo en Chrome» (v5.2.0)

## Objetivo
El botón «Sincronizar con disco» del diálogo de escaneo debe sincronizar solo las cuentas del aviso de índice desfasado, sin cerrar el diálogo, con progreso, controles deshabilitados y un estado final (bien / mal + qué hacer); si va bien, el aviso desaparece.

## Situación anterior
* Cerraba el diálogo y lanzaba `_run_scan`: carpeta entera (1 carpeta), la cuenta (1 cuenta) o **toda la biblioteca** (resto, incluidas favoritas).
* La sincronización incremental no relee carpetas cuyo `mtime` no cambió, así que `media_index_state.indexed_at` seguía viejo y el aviso no desaparecía aunque todo fuera bien.

## Resultado de la implementación
* `library/scanner.py`: ámbito `ACCOUNTS` (`account_ids=`) que relee siempre sus carpetas (como `deep` para esas cuentas, sin contaminar la estimación de la sincronización completa, que usa `scope = 'DEEP'`); progreso por cuenta.
* `chrome_scan/stale_sync.py` (sin Tk): `stale_account_ids`, `sync_stale_accounts`, `refresh_plan`, `SyncOutcome` + `outcome_from_report` / `outcome_from_error` (motivos `offline`, `busy`, `process`, `other`).
* `gui/chrome_scan/mixin.py`: sincronización en un hilo con conexión propia; barra de progreso, botón «Detener sincronización», resto de controles y cierre de ventana deshabilitados; estado coloreado con indicaciones; replanifica, oculta el aviso si ya no hay desfasadas, actualiza el tope (favoritas) y recarga el catálogo. `_scan_running` bloquea otras sincronizaciones mientras tanto. Se elimina `_chrome_scan_sync` y el texto `chrome.sync_started`.

## Decisiones
* Se añadió **Detener sincronización** (no pedido explícitamente) para no dejar el diálogo bloqueado si hay muchas cuentas desfasadas (p. ej. favoritas).
* El estado se muestra dentro del diálogo (no en messagebox).
* Los hallazgos de la sincronización (carpeta que falta, movida…) no se abren solos: el estado indica dónde verlos.

## No hecho / limitaciones
* No probado contra `G:` real; sí con carpetas temporales y con el diálogo Tk real (capturas revisadas: en curso, correcto, G: no disponible).
