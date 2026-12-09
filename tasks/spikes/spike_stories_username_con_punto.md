# Spike: descargar stories de cuentas con punto en el username (sin el bot)

Fecha: 2026-12-09 · Sin cambios en `src/` · Rama `v4/main` (v4.47.0)
POC aislado: `tasks/spikes/poc_ig_stories/poc_stories.py` (no entra en el producto).

## Pregunta
El bot de Telegram falla siempre con stories de usernames con `.` (p. ej. `lau.barreirooo`).
¿Se pueden bajar por HTTP desde la GUI, o solo desde Chrome con Tampermonkey?

## Hallazgos

### 1. sssinstagram (api-wh.sssinstagram.com) — NO sirve para la GUI
- Con el mismo payload copiado (username + ts + `_s`) desde curl: **422 `CAPTCHA_REQUIRED`, challenge Cloudflare Turnstile**.
- Sin firma: 401 `REQUEST_SIGNATURE_MISSING_REQUIRED_PARAMETERS`.
- Por tanto: la firma `_s` la genera el JS de la web y el Turnstile solo lo resuelve un navegador real.
  Automatizarlo desde Python implica saltarse un captcha: descartado. Además es un tercero (puede cambiar,
  limitar o cobrar) y el `{"success":false,"link not found"}` intermitente que ves es el mismo servicio fallando.
- Desde Tampermonkey en `sssinstagram.com` sí funcionaría (el navegador resuelve el captcha), pero obliga a
  automatizar la web de un tercero: frágil. Tampoco es necesario (ver 2).

### 2. Instagram directo — es el camino correcto, pero NO verificado
Las stories salen de Instagram, no de sss (las URLs `scontent...cdninstagram.com` vienen de ahí). El punto
no importa si se pide por **user id** (el id numérico), no por username. sss lo muestra: `owner.userId`.
- Resolver username → id: `/api/v1/users/web_profile_info/?username=` (el punto es válido) o, mejor, el id
  que ya tengamos guardado en el catálogo.
- Pedir stories: `GET /api/v1/feed/reels_media/?reel_ids=<id>` (en `items`: `video_versions` / `image_versions2.candidates`).
- Descargar del CDN sin cookies, justo después (URLs firmadas que caducan), igual que `http_fallback`.

Pruebas realizadas (resultado honesto, no concluyente):
| Prueba | Resultado |
|---|---|
| Python + `sessionid` guardada, `web_profile_info` | 429 |
| Python + `sessionid`, `reels_media` (i.instagram.com) | 400 genérico |
| Python + `sessionid`, `accounts/current_user` | **403** → la cookie guardada parece caducada/marcada; no se pudo validar el endpoint por esta vía |
| Chrome (sesión real, mismo origen) `reels_media` para `lau.barreirooo` (id 33460659749), `instagram` y el id propio | **500 en las tres** (también en una cuenta sin punto) |
| Chrome `feed/user/<id>/story/` | 404 (página «not-logged-in», no existe en web) |

Lectura: el 500 en cuentas sin punto descarta que el problema sea el punto; lo que falla es la forma de la
petición. La web actual de Instagram probablemente pide las stories por **GraphQL** (`/graphql/query` con
`doc_id`) o con cabeceras extra (`x-ig-www-claim`, `x-asbd-id`, `x-fb-lsd`…). No lo pude observar: hacerlo
exige abrir las stories con tu sesión, lo que **las marca como vistas** en tu cuenta; no lo hice sin tu OK.

## Actualización: petición real de la web CAPTURADA y reproducida (con OK del usuario)
Abrir `instagram.com/stories/lau.barreirooo/` en el Chrome del usuario (sesión real; las stories quedaron vistas):
- La web usa **GraphQL**: `POST https://www.instagram.com/api/graphql`, `Content-Type: application/x-www-form-urlencoded`.
- Consulta `PolarisStoriesV3ReelPageStandaloneQuery`, `doc_id=39989351314045574` (cambia con los despliegues de IG;
  se lee en vivo con `require('PolarisStoriesV3ReelPageStandaloneQuery.graphql').params.id`).
  Variables: `{"reel_ids_arr":["<user_id>"],"media_id":"<pk de una story>","is_highlight":false,
  "__relay_internal__pv__PolarisCommunityNoteStoriesLabelEnabledrelayprovider":false}`.
  También existe `PolarisStoriesV3ReelPageGalleryQuery` (doc_id 30276333305287704; vars `initial_reel_id, reel_ids, first…`).
- Campos del cuerpo: `av` (id del usuario logueado), `__a=1`, `__comet_req=7`, `fb_dtsg` y `lsd` (tokens de la página:
  `require('DTSGInitialData').token`, `require('LSD').token`), `fb_api_caller_class=RelayModern`,
  `fb_api_req_friendly_name`, `variables`, `doc_id`. Cabeceras: `x-fb-lsd`, `x-ig-app-id=936619743392459`, `x-fb-friendly-name`.
- **Resultado: HTTP 200, 11 items** (1 foto + 10 vídeos) = exactamente lo que devolvió sss. Respuesta en
  `data.xdt_api__v1__feed__reels_media` (items con `pk`, `video_versions` / `image_versions2.candidates`).
- Hecho desde dentro de la pestaña (same-origin). **No probado desde Python**: faltaría obtener `fb_dtsg`/`lsd` de
  `GET /` con la `sessionid` y que IG no lo rechace por huella; la `sessionid` guardada da 403, hay que renovarla.
- Sin tocar el punto del username: se usa el `user_id`. El `reels_media` REST antiguo da 500 en todo (no sirve).

## Conclusión
- **sss por HTTP desde la GUI: inviable** (Turnstile + firma).
- **HTTP directo a Instagram desde la GUI: posible en principio** (mismo mecanismo que `http_fallback`, que ya
  usa `sessionid`), pero **hoy sin demostrar**: falta descubrir la petición exacta que usa la web para stories y
  una cookie vigente. Riesgo: endpoint privado y cambiante; stories son más sensibles (vista visible al dueño).
- **Tampermonkey en instagram.com: la opción más robusta.** Corre same-origin con tu sesión real (sin extraer
  cookies, sin 403 por huella), puede copiar exactamente la petición que hace la web, y el usuario ya tiene un
  script ahí (spike 4.5). El script bajaría las stories (`<pk>.jpg|mp4`) con la carpeta de descarga o las
  emitiría a la app (JSON/clipboard) para que `process_http` las trate como una descarga normal.
  Cuenta con punto → ruta TM; el resto sigue por el bot.

## Siguiente paso propuesto (decide el usuario)
1. En tu Chrome, abrir F12 → Network, abrir las stories de `lau.barreirooo` a mano y copiar como cURL la petición
   que devuelve los items (probablemente GraphQL). Con eso: (a) corregir el POC y probarlo con una `sessionid`
   nueva; (b) escribir el userscript. Esa petición no contiene secretos si quitas las cookies.
2. O autorizarme a abrir yo esa story en tu Chrome (se marcará como vista) para capturarla.
3. Si funciona por HTTP con cookie nueva → feat: «stories por HTTP para usernames con punto» (reusa
   `http_fallback`, tests con cliente simulado). Si no → feat TM + importador.

## Pendiente / no probado
- Nada se descargó ni se movió; no se tocó `G:` ni se llamó a Telegram.
- La cookie guardada en `run.httpsession.sessionid` da 403: conviene renovarla antes de cualquier prueba.
- No se resolvió ni se intentó resolver el captcha de sss.
