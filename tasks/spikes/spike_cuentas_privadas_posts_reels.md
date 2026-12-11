# Spike — descargar posts y reels de cuentas privadas (2026-12-11)

## Pregunta
Las cuentas privadas que sigue la sesión del usuario (`catalog_accounts.is_private = 1`: `irene_fit14`, `amber.exclusive`, `mirashape.live`) se ven y se escanean en Chrome, y sus stories se bajan desde el escaneo, pero sus posts/reels fallan siempre con el bot. ¿Se pueden bajar como las stories, en el mismo escaneo?

## Qué pasa hoy
- Las URLs de una cuenta privada llevan un shortcode largo (~39 caracteres, p. ej. `/p/DVrVbqHDT_Gd25OuRolNqzR9IJ4QSvS70Dim4Y0/`). El bot de Telegram no tiene acceso: responde *Media not found or unavailable* → `FAILED_FINAL` / `MEDIA_NOT_FOUND_OR_UNAVAILABLE` (visto en la base v2 los días 10 y 11-12).
- La descarga HTTP automática (`http_fallback`) **no entra**: solo actúa cuando el bot se queda mudo, y aquí el bot sí contesta.
- La descarga HTTP manual tampoco serviría: `telegram/large_file.shortcode_to_media_id` devuelve `None` si el shortcode tiene más de 11 caracteres → `HttpFallbackError: URL no soportada`.

## Pruebas hechas (Instagram real, sesión del usuario, sin guardar ningún archivo)
1. **Chrome** (pestaña en `instagram.com/irene_fit14/`, `fetch` same-origin con `x-ig-app-id`, igual que `pedirIG` de las stories):
   `GET /api/v1/media/<id>/info/`, con `<id>` = base 64 de los **11 primeros caracteres** del shortcode largo.
   - `DVrVbqHDT_G…` → 200, foto (`media_type 1`, 1440 px), `user.is_private = true`.
   - `CWJtN89KJRv…` → 200, reel (`clips`, `video_versions`, 720 px).
   - El CDN (`*.fbcdn.net`, ya en `@connect` del script) entrega el archivo: 206 `image/jpeg` y `video/mp4`.
2. **Python** (cliente de la app `InstagramHttpClient`, cookie guardada en `run.httpsession.*`, que es **de la misma cuenta** que la sesión de Chrome: mismo `ds_user_id`):
   - Sin cambios: `URL no soportada` en las dos.
   - Cortando el shortcode a 11 caracteres (parche en memoria): devuelve 1 archivo cada una (`<pk>` + URL del CDN), igual que un post público.
   - Script desechable: scratchpad `poc_private_http.py` (no está en el repo).

**Conclusión: sí es viable**, por las dos vías. La clave es que el id del media son los 11 primeros caracteres del shortcode largo y que la sesión sigue a la cuenta.

## Opciones

### A. Bajar en Chrome durante el escaneo (lo pedido literalmente)
En la fase de la cuenta, si el job la marca privada, por cada URL nueva: 1 llamada a `media/<id>/info/` + `GM_download` a `Descargas/<username>/post/<pk>.<ext>` (como las stories).
- Pros: sucede en el mismo momento del escaneo; no depende de la cookie de la app.
- Contras: los archivos quedan **fuera del flujo de la app** (sin `url_jobs` completados, sin `media_index`, sin regla de renombrado ni carpeta de trabajo); habría que añadir un paso de «ingesta» en el importador que duplica lo que ya hace `UrlJobProcessor.process_http`. Más llamadas API en el escaneo → un 429 aborta **todo** el job de Chrome (no solo esa cuenta). Cambio de contrato en los dos lados (`is_private` en el job, `downloads` en el resultado) + tests Python y Node.

### B. Escaneo igual; las URLs privadas van directas a la descarga HTTP de la app (recomendada)
1. `shortcode_to_media_id` / `media_id_from_url`: usar los 11 primeros caracteres de un shortcode largo (fix de una línea + test).
2. Al ejecutar el lote, una URL de cuenta privada (`is_private_post_url` o cuenta con `is_private = 1`) **no se envía al bot**: va directa a `process_http` (sin gastar 2 intentos del bot ni acabar en `FAILED_FINAL`).
3. Opcional: «Descargar por HTTP» manual también para las ya fallidas (ya existe; con el punto 1 funcionaría sobre `FAILED_FINAL`).
- Pros: trazabilidad completa (`url_jobs`, `media_index`, renombrado, reintentos, 429/401 ya gestionados, carruseles ya resueltos); reutiliza código probado; no toca el userscript ni el contrato.
- Contras: la descarga ocurre al ejecutar el lote, no en el escaneo (pero el lote se crea del escaneo, así que en la práctica es el paso siguiente). Depende de que la cookie de la app siga válida y sea de una cuenta que sigue a la privada (hoy sí).

## Avisos
- Endpoint privado de Instagram: puede cambiar sin aviso; la cuenta puede limitarse si se abusa (mismas pausas que `http_fallback`).
- El editor (`gui/editor/panel.py: _block_private_urls`) **bloquea** añadir cuentas con URLs privadas; con B habría que quitar ese bloqueo o cambiarlo por un aviso.
- No probado: carrusel de cuenta privada (se espera igual que público: `carousel_media`), y una privada que la sesión **no** sigue (se espera 4xx o `items` vacío → tratar como no disponible).

## Propuesta
Convertir B en **feat** (`feat-run-<n>`): fix del decodificador + enrutar privadas a HTTP + quitar el bloqueo del editor. A solo si se quiere sin falta que ocurra dentro del escaneo.

## Resultado
El usuario pidió **A + B** combinadas: implementado en `feat-gui-51` (v5.4.0), ver `tasks/done/v5/feat-gui-51.md`.
