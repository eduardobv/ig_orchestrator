# Spike: GUI + Tampermonkey para automatizar «revisar cuentas → URLs nuevas → batch»

Fecha: 2026-12-09 · Sin cambios en `src/` ni en el userscript · Rama `v4/main` (v4.47.0)
Relacionado: `spike_4_5_automated_instagram_scraping.md` (opción B, ya recomendaba Tampermonkey en lote),
`spike_stories_username_con_punto.md`, `feat-download-story.md`.

> **Actualización (misma fecha, tras la Fase 0 en Chrome):** la ruta por API de feed queda **descartada**
> (`feed/user` → 404, `users/<id>/info` → 429); el escaneo es solo DOM. El `fetch` desde la página a loopback
> es bloqueado por la CSP (medido): el puente debe usar `GM_xmlhttpRequest`. Decisiones del usuario, pruebas y
> **prompts por fases** en `prompts_chrome_batch_automation.md`. POC del puente en `poc_bridge/`.

## Veredicto

**Viable, y con tres cambios sobre la idea original sale más simple, más rápido y menos arriesgado.**
La idea de base (GUI genera un «job» → Chrome lo ejecuta → el GUI importa el resultado) es correcta.
Lo que cambiaría:

| Idea original | Propuesta | Por qué |
|---|---|---|
| Saber qué es nuevo abriendo cada post y mirando el corazón (y dando like) | **Cortar por media id**: el GUI manda el último media id que ya tiene en disco; Chrome solo baja el grid hasta encontrarlo | El GUI ya lo sabe; evita abrir N posts por cuenta (N peticiones y N «likes» = patrón de bot); no depende de un estado que vive en Instagram |
| Pasar la info por portapapeles en ambos sentidos | **Puente HTTP local** (127.0.0.1) GUI↔Tampermonkey; el portapapeles queda como modo MVP/respaldo | Instagram bloquea `clipboard-read` y el navegador rechaza `writeText` tras una tarea larga (ambos ya documentados en `script/CLAUDE.md` v2.2/v2.3). El job largo terminaría siempre en el modal «Pulsa Copiar» |
| Un `csv` con `path, owner id, último post, último reel` | **JSON con ids como string** y un solo `cutoff_media_id = max(post, reel)` | Los media id son ~4·10¹⁸ > 2⁵³: `JSON.parse` en JS los redondea. Y el corte por tipo da falsos «nuevos» (ver hallazgo 2) |

## Hallazgos (verificados)

1. **El GUI ya tiene todo lo que el job necesita.** `catalog_accounts.instagram_user_id` (owner id) y
   `media_index_state(account_id, kind, max_media_id, indexed_at)` (kind 0 post, 1 reel, 2 story, 3 highlights).
   Comprobado en lectura sobre `data/orchestrator_gui.sqlite` con las 5 cuentas de `00.MODELS-INFLU`:
   las 5 tienen owner id y max media id de post y reel. En todo el catálogo hay 7 cuentas sin owner id
   (el job puede devolverlo y el GUI guardarlo: bonus).
2. **El corte por tipo falla; hay que usar el máximo de ambos.** Fechas de los max media id (decodificados):
   `aitanaetxeberriaofficial` post 2026-11-07 / reel **2025-11-29**; `paulaetxeberriaofficial` post 2026-11-25 /
   reel **2026-06-07**. Si el corte de reels fuese 2025-11-29, la pestaña Reels devolvería como «nuevos»
   un año de reels que ya están bajados (probablemente como post/root). Se necesita `cutoff = max(kind 0, kind 1)`
   y, como seguro, que la importación descarte URLs cuyo media id ya esté en `media_index`.
3. **El media id sale del shortcode sin abrir nada.** `base64url(code) = media id`; probado con
   `DJryedPJmGk → 3633219519706980772 → 2025-05-15`. Es monótono en el tiempo, así que «¿es más nuevo que el
   corte?» es una comparación `BigInt`. El script ya hace esto (`fechaDesdeMediaCode`, 📆 `buscarPorFecha`,
   🎯 «hasta media code», `profilePostUrls`, `profilePinnedCodes` para ignorar fijados). **El 70 % del
   motor de escaneo ya existe**; falta orquestarlo cuenta a cuenta.
4. **Frescura del índice.** `indexed_at` del max media id va de 2026-11-09 a 2026-12-07 según la cuenta. Si el
   índice está desfasado (alguien bajó cosas sin sincronizar) el corte es antiguo → URLs ya descargadas.
   El GUI debe avisar (`index_age_days`) y ofrecer «Sincronizar con disco» (`scan.account`) antes de generar el job.
5. **El script ya sabe** extraer owner id (`extraerOwnerId`, `profile_id` del HTML), username (`extraerUsername`),
   descargar stories (`descargarStories`, graphql + `GM_download` a `<user>/story/<pk>.<ext>`) y marcar like.
6. **Stories**: el bot falla con `.` en el username; el script ya las baja desde Chrome. Si una cuenta tiene sus
   stories bajadas por Chrome, el batch debe llevar `download_stories = false` para esa cuenta (si no, el bot las
   repite o falla).

## Lo que NO he podido verificar (hay que hacerlo en una Fase 0)

- Que `GM_xmlhttpRequest` a `http://127.0.0.1:<puerto>` funcione desde una pestaña de instagram.com
  (debería: lo ejecuta la extensión, no la página, y la CSP no aplica; requiere `@connect 127.0.0.1` y aceptar el
  aviso una vez). Hoy el script solo usa `@connect cdninstagram.com/fbcdn.net`.
- Endpoints JSON de perfil desde la web actual (`/api/v1/feed/user/<id>/`, `/api/v1/clips/user/`): el spike de
  stories mostró que `reels_media` da 500 desde Chrome y que la web migró a GraphQL con `doc_id` cambiante.
  Por eso la **ruta principal propuesta es el grid del DOM** (ya probado en tu script) y la API queda como
  optimización opcional si el POC la valida.
- Límites de tasa reales de Instagram con una sesión que visita 40-60 perfiles seguidos. No hay forma de
  saberlo sin probar; se mitiga con jitter, tope por sesión y parada ante 429/checkpoint (ver «Seguridad»).
- Throttling de pestañas en segundo plano: Chrome ralentiza timers en pestañas no visibles. El job debe correr
  en una ventana propia visible (o con la pestaña activa). Probar con una ventana minimizada vs. segundo plano.
- Cómo ingiere el watcher los archivos `<user>/story/<pk>.<ext>` que deja Chrome en `Telegram_Desktop`
  (regla de renombrado v4.30.0: solo-media-id exige aceptación). Fuera de este spike, pero condiciona el paso 2.

## Diseño propuesto

### Flujo (2 clics + revisión + Run)

```
GUI  clic derecho en carpeta / cuenta / «favoritos» → «Preparar escaneo en Chrome»
     · expande a cuentas (recursivo, solo ACTIVAS, sin 07.QUARANTINE), calcula cortes
     · muestra resumen: «5 cuentas · 2 con índice > 7 días [Sincronizar]» → [Iniciar]
     · levanta el puente en 127.0.0.1:<puerto> con token de un solo uso y deja el job disponible
Chrome  abrir instagram.com → botón «▶ Escanear job» (botonera A)   ← único clic
     · el script pide el job al puente, ejecuta cuenta a cuenta, envía progreso y resultado
GUI  barra de progreso en vivo; al terminar: «Importar a batch nuevo» (vista previa por cuenta) → Guardar → RUN
```
Respaldo sin puente: el GUI copia el job al portapapeles; el script lo recibe en un textarea (Ctrl+V sí está
permitido); el resultado sale por el modal «Copiar» (ya existe `mostrarModalCopiar`) y se pega en el GUI.

### Contrato `ig-scan-job/1` (GUI → Chrome)
```json
{
  "schema": "ig-scan-job/1",
  "job_id": "20261209-1530-influ",
  "source": {"kind": "folder", "path": "00.MODELS-INFLU"},
  "options": {"stories": true, "mark_like": false, "max_pages": 8, "delay_ms": [4000, 9000], "max_accounts_per_run": 40},
  "accounts": [
    {"username": "murbovision", "owner_id": "11205704550", "path": "00.MODELS-INFLU\\murbovision",
     "last_post_id": "4043975787280418812", "last_reel_id": "4039096151060807848",
     "cutoff_media_id": "4043975787280418812", "cutoff_date": "2026-12-03", "index_age_days": 2,
     "stories_by_browser": true}
  ]
}
```
`stories_by_browser` = `options.stories` y sin `.` en el username (con punto es obligatorio por Chrome;
sin punto se puede elegir: bot o Chrome). `owner_id` puede venir vacío → el script lo resuelve y lo devuelve.

### Contrato `ig-scan-result/1` (Chrome → GUI)
```json
{
  "schema": "ig-scan-result/1", "job_id": "20261209-1530-influ", "aborted": null,
  "accounts": [
    {"username": "murbovision", "status": "OK", "owner_id_seen": "11205704550", "current_username": null,
     "urls": ["https://www.instagram.com/p/DXXXXXXXXXX/", "https://www.instagram.com/reel/DYYYYYYYYYY/"],
     "newest_media_id": "4046000000000000000", "pages_scanned": 2,
     "stories": {"downloaded": 4, "skipped": 0, "dir": "murbovision/story"}, "notes": []}
  ]
}
```
`status`: `OK` · `OWNER_MISMATCH` (el username ahora es de otro id) · `NOT_FOUND` · `PRIVATE_NO_ACCESS` ·
`CUTOFF_NOT_REACHED` (se agotó `max_pages` sin ver el corte: **no** se asume «todo nuevo») · `NO_CUTOFF` · `ERROR`.

### Algoritmo por cuenta (en el script, máquina de estados)
1. Guardar el estado del job con `GM_setValue` (índice de cuenta, resultados parciales). **Navegar con carga
   completa a la URL del perfil**: el script se reinicia en cada carga y retoma desde el estado. Es más robusto
   que navegación SPA y sobrevive a un F5, a una caída o a cerrar Chrome (reanudable).
2. Verificar `owner_id` (`profile_id` del HTML, o `web_profile_info` ya usado por stories). Si no coincide →
   `OWNER_MISMATCH` y siguiente. Mejor aún (a validar en POC): consultar por **id** (`/api/v1/users/<id>/info/`)
   para detectar renombres y devolver `current_username` (el GUI ya tiene el flujo «username cambió»).
3. Stories: `descargarStories()` existente (si `stories_by_browser`).
4. Posts: `escanearPostsDelPerfil()` + scroll hasta ver un shortcode no fijado con `id <= cutoff` o `max_pages`.
   Nuevos = los de `id > cutoff`, sin duplicar carruseles (`?img_index` fuera).
5. Reels: repetir en `/<user>/reels/` (hay reels que no aparecen en el grid de posts). Unir y deduplicar por id.
6. Pausa con jitter; siguiente cuenta. Guardar resultado parcial y enviarlo al puente (cada cuenta, no al final).
7. **Like opcional** (`mark_like`, apagado por defecto): darlo *después* de que el GUI confirme la importación,
   no durante el escaneo; así un fallo a mitad no deja posts marcados que nunca se descargaron (hoy, con el flujo
   manual, ese riesgo existe).

### Puente en el GUI (fase 2)
`http.server` en hilo daemon, `127.0.0.1` únicamente, puerto efímero, token aleatorio por job en cabecera,
endpoints `GET /job`, `POST /progress`, `POST /result`; el hilo no toca Tk: encola y la GUI lee con `after()`.
Valida el esquema, límite de tamaño, se apaga al terminar o a los 2 h. Solo datos: nunca ejecuta nada recibido.
No hay precedente de servidor en el repo (`grep` vacío), pero es ~150 líneas de stdlib.

### Importación en el GUI
Mapea a `AccountDraft(username, urls, download_stories=False|True, owner_id)` dentro de un `BatchDraft` vacío
(la unión de cuentas repetidas de v4.47.0 y el bloqueo de links en el campo username ya existen). Reglas:
`stories.downloaded > 0` o username con punto ⇒ `download_stories=False`; URLs con media id ya en `media_index`
se descartan; cuentas sin URLs ni stories no entran; `OWNER_MISMATCH/NOT_FOUND/...` se listan aparte para decidir.

## Seguridad / riesgo de baneo
- Peticiones por cuenta ≈ perfil + 2-3 páginas de grid + pestaña reels + 1 llamada stories ≈ **6-8** frente a
  **~N posts abiertos + N likes** del flujo manual actual. El nuevo patrón es *más* discreto.
- Delay con jitter por cuenta (4-9 s), tope por ejecución (`max_accounts_per_run`), **parar todo el job** ante
  429 / 401 / 403 / checkpoint / login_required (la lógica `pedirIG` ya lo hace), sin reintentos en bucle.
- Sin cookies ni tokens en el job/resultado/logs. El puente nunca sale de loopback.
- Tiempo estimado: ~10-15 s por cuenta → 5 cuentas ≈ 1 min; 60 favoritas ≈ 15 min sin intervención.

## Alternativas descartadas
- **Selenium/Playwright lanzado desde el GUI** (opción A de spike 4.5): sesión y login propios, chromedriver,
  mayor huella de automatización y más frágil. Tu Chrome real ya tiene sesión y el script.
- **Python con `sessionid`** (probado en el spike de stories): 403/429/400; descartado.
- **Extensión Chrome propia / Native Messaging**: resolvería el puente sin HTTP, pero obliga a empaquetar y
  registrar un host nativo; sin ventaja real sobre `GM_xmlhttpRequest` a loopback.
- **Archivo en disco** (`GM_download` del resultado a `Telegram_Desktop/_jobs/` + watcher en el GUI): válido como
  alternativa al puente para el *resultado*; no sirve para el *job* (Chrome no lee disco). Candidato si el puente HTTP falla en el POC.

## Plan por fases (cada una = feat independiente, con tests)
| Fase | Contenido | Esfuerzo | Valor |
|---|---|---|---|
| 0 · POC (spike, desechable) | En DevTools de tu Chrome: (a) `GM_xmlhttpRequest` a loopback desde un userscript mínimo, (b) `buscarPorFecha` con un corte por media id en 1 cuenta, (c) `users/<id>/info`, (d) ventana minimizada vs. visible | 1-2 h | Cierra las dudas de arriba |
| 1 · MVP portapapeles | GUI: menú «Preparar escaneo» (job → portapapeles) + «Importar resultado» → batch. Script: runner cuenta a cuenta con estado en `GM_setValue`, modal textarea de entrada y modal Copiar de salida | 1-2 días | Ya elimina 90 % del trabajo manual |
| 2 · Puente HTTP | Servidor loopback + progreso en vivo + importación automática | 1 día | 1 solo clic en Chrome, sin pegar nada |
| 3 · Extras | Guardar owner ids faltantes, detectar renombres, `mark_like` post-importación, stories vía Chrome integradas con el watcher | variable | Pulido |

## Preguntas abiertas para ti
1. ¿Quieres seguir marcando like? Con el corte por media id deja de ser necesario para este flujo; si lo usas para
   otros análisis, propongo hacerlo después de importar (opcional).
2. ¿Qué hacer con cuentas **sin** corte (nuevas, sin ficheros)? Propuesta: `NO_CUTOFF` → el GUI exige fecha de inicio o un máximo de N posts.
3. Stories de cuentas sin punto: ¿bot o Chrome? (Chrome es más fiable; el bot es más lento y falla en `.`.)
4. ¿Tope de cuentas por sesión? Propongo 40 por defecto, configurable.

## Cómo probar la Fase 0 (sin riesgo para el repo)
Todo en tu Chrome, solo lectura. Ejemplo para validar la API de feed (si devuelve 200 con `items[].code/pk/taken_at/product_type`
es la optimización opcional; si da 4xx/5xx se usa el grid del DOM):
```js
// DevTools en https://www.instagram.com/murbovision/
fetch('/api/v1/feed/user/11205704550/?count=12', {credentials:'include', headers:{'x-ig-app-id':'936619743392459'}})
  .then(r => (console.log(r.status), r.json())).then(j => console.log(j.items?.map(i => [i.code, i.pk, i.product_type, i.taken_at])));
```
