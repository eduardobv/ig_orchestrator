# Prompt: botón «Download story» en mi script de Tampermonkey

> Para pasar a otro agente de Claude Code. Contexto técnico ya investigado y probado (ver
> `spike_stories_username_con_punto.md`). **No investigues cómo funciona Instagram: implementa lo de abajo.**
> Responde en español. Tipo de tarea: feat sobre un userscript (no toca el proyecto Python `ig_orchestrator`).

## Objetivo
Añadir a **mi userscript de Tampermonkey existente** (archivo `tampermonkey-save-url.js`, en la carpeta donde te abres; léelo entero primero y respeta su
estilo, su panel flotante de botones a la derecha —ya tiene botones como «Username», «URL», «Story», «Altas»— y su
manera de guardar estado) un botón **«Download story»** que descargue a disco **todos los items de las stories activas**
de la cuenta que estoy viendo. Motivo: el bot de Telegram falla siempre con cuentas cuyo username lleva punto
(p. ej. `lau.barreirooo`). No rompas ninguna función existente.

## Comportamiento esperado (UX)
1. Estoy en `https://www.instagram.com/<username>/` (perfil) o en `/stories/<username>/...`. Pulso **Download story**.
2. El script obtiene las stories de esa cuenta, y las descarga **una a una** (secuencial, pausa 1,5–2,5 s aleatoria
   entre descargas). Muestra en el panel progreso: «3/11 descargada», y al final «11 items (1 foto, 10 vídeos)».
3. Si la cuenta no tiene stories activas: aviso «sin stories», sin error.
4. Si falla algo (HTTP 429, 401/403, `checkpoint`, `login_required`, JSON inesperado): **parar**, mostrar el motivo
   en el panel y no reintentar en bucle. 429 → mensaje «Instagram pide esperar, reintenta en unos minutos».
5. No volver a bajar lo ya bajado: guarda en `localStorage` (o como haga mi script) un set de `pk` ya descargados;
   los salta y lo informa («5 ya descargadas, omitidas»). Añade un botón o atajo «forzar» (ignorar el set).
6. Máximo **1 llamada de datos por pulsación** (los items vienen todos juntos). Nada de pulsar solo.

## Ubicación y nombre de los archivos (decidido)
- Carpeta de descargas de Chrome (ya configurada por mí, el script **no** puede cambiarla):
  `C:\Users\eduba\Downloads\DW\Telegram_Desktop`.
- Estructura final: `C:\Users\eduba\Downloads\DW\Telegram_Desktop\<username>\story\<pk>.<ext>`
  → ruta relativa para `GM_download`: `name: '<username>/story/<pk>.<ext>'`.
  Ejemplo: `lau.barreirooo/story/4047721565880885260.mp4`.
- Nombre del archivo = **media id (`pk`) del item + extensión**: `4047721565880885260.mp4` / `.jpg`.
  **No añadas prefijo ni sufijo al nombre**: mi app solo reconoce `^\d{10,}\.(jpg|jpeg|mp4)$` y un prefijo
  `username-` rompería su reconocimiento.
- Para saber de qué cuenta es cada archivo se usan las subcarpetas `<username>/story/` (ver arriba). Si el modo de descarga de Tampermonkey no
  permite subcarpetas, usa `downloadMode` «browser API» (hay que declararlo en el `@grant`/ajustes) y documenta en un
  comentario del script qué ajuste cambiar; solo si es imposible, deja `<pk>.<ext>` sin subcarpeta y dilo en el informe.
- Extensión: `mp4` si el item tiene `video_versions`, `jpg` si solo imagen. Elige la versión de **mayor
  resolución** (`width*height`) de `video_versions` o de `image_versions2.candidates`.

## Cómo pedir las stories (verificado el 2026-12-09 en mi Chrome, HTTP 200, 11 items)
Es la petición que hace la propia web de Instagram. Se hace desde la página (same-origin) con `fetch`, con mi sesión
(`credentials: 'include'`). **No uses `sssinstagram` ni otros terceros (tienen captcha). No leas ni guardes cookies.**

```
POST https://www.instagram.com/api/graphql
Content-Type: application/x-www-form-urlencoded
Cabeceras: x-fb-lsd: <lsd>, x-ig-app-id: 936619743392459, x-fb-friendly-name: PolarisStoriesV3ReelPageStandaloneQuery
Cuerpo (URLSearchParams):
  av=<id del usuario logueado>   __a=1   __comet_req=7
  fb_dtsg=<token>   lsd=<token>
  fb_api_caller_class=RelayModern
  fb_api_req_friendly_name=PolarisStoriesV3ReelPageStandaloneQuery
  doc_id=<id de la consulta>
  variables={"reel_ids_arr":["<user_id>"],"media_id":"<pk>","is_highlight":false,
             "__relay_internal__pv__PolarisCommunityNoteStoriesLabelEnabledrelayprovider":false}
```

Datos que hay que obtener en tiempo de ejecución (no los hardcodees salvo `doc_id` como último recurso):
- `doc_id`: **cambia cuando Instagram despliega**. Valor visto hoy: `39989351314045574`. Léelo en vivo con
  `require('PolarisStoriesV3ReelPageStandaloneQuery.graphql').params.id` (el userscript debe correr en el contexto de la
  página: `@grant none` o `unsafeWindow.require`). Usa el valor en vivo y, si falla, el de arriba.
- `fb_dtsg` = `require('DTSGInitialData').token`; `lsd` = `require('LSD').token`;
  `av` = `require('CurrentUserInitialData').ACCOUNT_ID`.
  Alternativa si `require` no está disponible: extraerlos del HTML/scripts de la página
  (`"DTSGInitialData",[],{"token":"..."}` y `"LSD",[],{"token":"..."}`). Implementa ambos caminos.
- `user_id` (numérico) del username: **este paso NO está verificado**. El punto del username no importa; solo hace falta
  el id numérico. Orden de intentos, anota cuál funcionó: (a) si ya está en una URL/almacén de mi script o en el
  catálogo, úsalo; (b) `GET /api/v1/users/web_profile_info/?username=<u>` same-origin con `x-ig-app-id` (en Python
  daba 429, desde el navegador no está probado); (c) extraerlo del HTML de la página de perfil (`"profile_id":"..."`
  / `"id":"..."` cerca del username). Cachea el id por username en `localStorage`.
- `media_id`: en la prueba fue el `pk` de una story concreta (la de la URL `/stories/<u>/<pk>/`). **Con `null`/ausente no
  está probado.** Si estoy en la URL de una story úsalo; si estoy en el perfil, prueba `media_id: null`; si no funciona,
  prueba la consulta alternativa `PolarisStoriesV3ReelPageGalleryQuery` (`doc_id` en vivo con
  `require('PolarisStoriesV3ReelPageGalleryQuery.graphql').params.id`, hoy `30276333305287704`; variables
  `initial_reel_id, reel_ids, first, last, after, before, is_highlight` + el mismo `__relay_internal__...`).
  Deja en un comentario cuál quedó.

### Leer la respuesta
Respuesta JSON (puede venir con prefijo `for (;;);`: quítalo). Está bajo `data.xdt_api__v1__feed__reels_media`, pero **no
dependas de la ruta exacta**: recorre el JSON recursivamente y recoge los objetos que tengan `pk` y
(`video_versions` o `image_versions2`). Deduplica por `pk` y ordena por `taken_at` ascendente. Cada item da la URL del CDN
(`scontent...cdninstagram.com` / `fbcdn.net`), **firmada y con caducidad**: descarga justo después, no guardes las URLs.
Descarga del CDN sin cabeceras ni cookies propias (usa `GM_download`).

## Tiempos configurables (obligatorio)
El objetivo es **no ser baneado por Instagram**, así que todos los tiempos deben poder cambiarse sin editar el código:
- Ajustes persistentes (`GM_setValue`/`GM_getValue` o el mecanismo que ya use mi script) con una mini-UI en el panel
  (un botón «⚙ Story» que abra un pequeño formulario) y valores por defecto razonables:
  | Ajuste | Por defecto | Significado |
  |---|---|---|
  | `waitBeforeApiMs` (mín–máx) | 1500–3500 | espera aleatoria entre pulsar el botón y hacer la llamada a Instagram |
  | `waitBetweenItemsMs` (mín–máx) | 2500–6000 | espera aleatoria entre la descarga de un item y la del siguiente |
  | `waitAfterVideoExtraMs` | 1000 | espera extra tras un vídeo (pesa más) |
  | `maxItemsPerClick` | 30 | tope de items por pulsación (el resto se informa como pendiente) |
  | `cooldownBetweenAccountsMs` | 30000 | tiempo mínimo entre dos pulsaciones sobre cuentas distintas; si pulso antes, avisa y espera o rechaza |
  | `stopOnError` | true | parar ante 429/401/403/checkpoint |
- Cada espera es `random(mín, máx)`; valida que mín ≤ máx y límites sanos (mín 500 ms para items, no permitir 0).
- Un botón «restaurar valores por defecto». Muestra en el panel la cuenta atrás de la espera actual.

## Reglas de seguridad / no baneo
- Secuencial, con las pausas configurables de arriba; nunca descargas en paralelo; nunca más de una cuenta por pulsación.
- Ante 429/401/403/checkpoint: parar y avisar. Cero reintentos automáticos.
- No imprimas ni almacenes tokens (`fb_dtsg`, `lsd`) ni cookies en consola, `localStorage` ni en el JSON de salida.
- No uses endpoints de terceros ni intentes resolver captchas.

## Criterios de aceptación (pruébalos y dime el resultado de cada uno)
1. En `https://www.instagram.com/lau.barreirooo/` con stories activas: se descargan N archivos
   `C:\Users\eduba\Downloads\DW\Telegram_Desktop\lau.barreirooo\story\<pk>.<ext>`
   y N coincide con el número de stories que muestra Instagram.
2. Misma prueba con una cuenta **sin** punto en el username: mismo resultado.
3. Cuenta sin stories → mensaje «sin stories», sin errores en consola.
4. Segunda pulsación seguida → «todas ya descargadas», 0 llamadas de descarga; con «forzar» las vuelve a bajar.
5. Cambiar un tiempo en el panel cambia de verdad la espera (compruébalo con valores grandes y pequeños) y persiste tras recargar.
6. Los nombres cumplen `^\d{10,}\.(jpg|jpeg|mp4)$`.
7. El resto de botones del script siguen funcionando igual.
8. Si no puedes probar en el navegador, dilo explícitamente en vez de afirmar que funciona.

## Entrega
Script modificado completo (un solo archivo `.user.js`), con comentarios breves en español en la parte nueva, y un
resumen de: qué estrategia de `user_id` y `media_id` funcionó, si hubo subcarpeta, y qué quedó sin probar. No cambies
la versión ni el `@match` más de lo necesario (añade `https://www.instagram.com/*` solo si falta). No hagas commit.
