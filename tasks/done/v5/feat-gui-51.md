# feat-gui-51 · Posts y reels de cuentas privadas descargados en Chrome durante el escaneo (v5.4.0)

## Objetivo
Las cuentas privadas que sigue la sesión (`catalog_accounts.is_private`, p. ej. `irene_fit14`) se escanean en Chrome y sus stories se bajan, pero el bot no puede con sus posts/reels (siempre «Media not found»). Pedido del usuario: bajarlos en Chrome **en el mismo escaneo** (como las stories, a `<cuenta>\` y `<cuenta>\reels\`); si Chrome no puede, que el lote los intente **por HTTP, sin bot**; lo bajado por Chrome no debe intentarse otra vez (entra en el lote como completado, decisión del usuario, para que la cuenta se renombre y mueva con el lote). Spike previo: `tasks/spikes/spike_cuentas_privadas_posts_reels.md`.

## Resultado de la implementación
* **Userscript 3.7.0:** `jobNormalizar` pasa `private`; `jobPrivadaActiva` (marca del job o códigos > 14 caracteres), `jobPrivadasPendientes` (nuevos con id > corte), `jobPrivadaArchivos` (respuesta de `media/<id>/info/` → archivos de mejor resolución y rutas `<user>/<pk>.<ext>` / `<user>/reels/<pk>.mp4` para reel con vídeo; carrusel: uno por diapositiva, todo en la raíz) en el núcleo puro; `jobDescargarPrivadas` al final de la fase reels (antes de los likes) con `pedirIG` + `descargarArchivoStory`, estado por URL en `cuenta.privadas` (un F5 continúa), pausa entre pasos del modo de velocidad. Resultado con `private_downloads`.
* **`chrome_scan/job.py`:** `Candidate.is_private` (de `list_private_usernames`) y `private` en cada cuenta del job.
* **`chrome_scan/result.py`:** `publication_key` decodifica los 11 primeros caracteres (antes un código largo daba un id gigante y nunca coincidía con el disco); `AccountResult.private_downloaded/private_failed` (rutas validadas: solo `<user>/<dígitos>.<ext>` o `<user>/reels/…`; otra cosa → `failed`); `AccountImport.chrome_files`, `ImportPlan.chrome_downloaded`; `private_downloads_json` (los escaneos guardados lo conservan, `store._account_json`).
* **`chrome_scan/private_downloads.py` (nuevo):** `record_chrome_downloads` tras guardar el lote (ventana de escaneo y *Importar resultado de Chrome…*): URL → COMPLETED + `downloaded_files` (estado clasificado post/reel) + tabla `chrome_downloads` (como `http_downloads`), solo si todos sus archivos existen en `settings.working_folder`; si no, queda pendiente y se avisa.
* **Ejecución:** `HttpFallbackCoordinator.download_private` (URL con código largo → `_http_download`, sin bot; `None` si HTTP no está disponible → bot como antes; fallo → `RETRY_PENDING`) y `AccountOrchestrator._attempt` en la pasada principal y en reintentos (una descarga HTTP no pasa por cuarentena ni por `after_attempt`).
* **`telegram/large_file.media_id_from_url`:** 11 primeros caracteres de un código largo (arregla también *Descargar por HTTP* manual para URLs privadas).
* GUI: textos `chrome.private_done`, `chrome.private_missing`, `chrome.private_n` (vista previa).

## Decisiones
* Se bajan en Chrome solo los de id > corte; fijados antiguos y huecos recuperados van al lote (el importador ya filtra contra el disco) y los baja HTTP.
* La detección por código largo cubre cuentas privadas no marcadas en el catálogo (en el grid de una privada todos los enlaces son largos, comprobado).
* 429/401/403/checkpoint al bajar una privada abortan el job, igual que las stories (la cuenta queda pendiente y se re-escanea).
* No se añadió interruptor en el diálogo (no se pidió; las privadas son 1-2 de 500).
* Sin sesión HTTP o con la descarga HTTP desactivada, las URLs privadas siguen yendo al bot (y fallan como antes): se respeta el ajuste del usuario.

## No hecho / limitaciones
* **No probado de punta a punta en Tampermonkey** (GM_download real) ni ejecutando un lote real con una URL privada. Probado: API y CDN reales con la sesión del usuario (6 publicaciones de `irene_fit14`), la función de rutas del script sobre respuestas reales, el cliente HTTP de la app con la cookie guardada, y tests con base temporal.
* Sin carrusel privado real para probar (cubierto con datos simulados).
* Un carrusel bajado a medias en Chrome deja archivos parciales; la descarga HTTP posterior los repite con sufijo `_1`.
* El editor sigue bloqueando añadir a mano URLs privadas (`_block_private_urls`); con este feat podría relajarse a aviso si hay sesión HTTP (no pedido).
