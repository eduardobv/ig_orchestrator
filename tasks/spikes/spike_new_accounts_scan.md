# Spike — escaneo de cuentas nuevas desde Chrome

Fecha: 2026-12-18 · Estado: **spike cerrado; plan listo para ejecutar en otra sesión** (sin código de producto salvo el fix v5.18.1 del contador, ya commiteado y con tag).
Pedido: escanear cuentas aprobadas en «Posibles cuentas a seguir» (casillas) → por cuenta: abrir en Chrome, owner id, first post date, ruta (por defecto `G:\4K Stogram\02.NEWS`), URLs de Publicaciones, URLs de Reels, URLs de highlights → modal de verificación → crear lote.

## Pruebas hechas en Chrome real (cuenta pública `linadiaaa`, 619 publicaciones, sesión iniciada)

| Dato | ¿Posible? | Cómo / medida |
|---|---|---|
| Owner id | Sí | `extraerOwnerId` sobre el HTML del perfil (`"profile_id":"…"`): devolvió `971004016` a los 3 s. Es el mismo método que ya usa el runner de jobs (`OWNER_MISMATCH`). |
| URLs de Publicaciones | Sí | Scroll hasta el fondo; el DOM está **virtualizado** (solo ~31 enlaces montados a la vez), por eso hay que acumular mientras se baja (lo que ya hace `escanearPostsDelPerfil`). El contador del script llegó a **619 = nº de publicaciones del perfil**. |
| First post date | Sí | Sin abrir posts: el media code del post más antiguo (el id ordena por fecha) → `fechaDesdeMediaCode`. Mínimo hallado: 2014-06-26 (los fijados salen arriba y no sirven para esto: se toma el id mínimo, no el último de la lista). |
| URLs de Reels | Sí | Pestaña `/usuario/reels/` por clic SPA; mismos enlaces `a[href*="/reel/"]`. |
| Duplicados posts/reels | Confirmado | La pestaña Publicaciones ya incluye los reels (24 de 256 en mi muestra eran `/reel/`); la pestaña Reels solo añadió **1** URL nueva. Hay que normalizar por **media code** (el shortcode es el mismo en `/p/CODE/` y `/reel/CODE/`; `escanearPostsDelPerfil` ya guarda `https://www.instagram.com/p/CODE/`). |
| **Bug del contador** | Reproducido | Al pasar de Publicaciones a Reels el contador pasó de 619 a **620** (no se reinicia). Arreglado en v5.18.1 (`perfilCambioDePestana`). |
| Highlights: URLs | Sí | Enlaces `a[href*="/stories/highlights/<id17>/"]` en la bandeja del perfil (esta cuenta tiene 1: «❤️»). Con muchos highlights la bandeja es un carrusel: habrá que pulsar «Siguiente» hasta que no aparezcan más (sin probar con una cuenta con varios). |
| Highlights: descargar desde Chrome | **No demostrado** | `www.instagram.com/api/v1/feed/reels_media/?reel_ids=highlight:<id>` → 500; en `i.instagram.com` → 200 pero `reels: {}`; `highlights_tray` → 404/403. El script de stories usa GraphQL (`doc_id` leídos en vivo de los módulos de IG); un highlight necesitaría su propia consulta (`PolarisStoriesV3HighlightsPage…`) sin verificar. |

## Conclusiones

1. **Todo lo del escaneo es viable** con el DOM y lo que el script ya tiene (owner id, scroll con acumulación, fecha por media code, enlaces de highlights).
2. **Highlights: usar el bot.** La app ya los soporta (`PublicationType.HIGHLIGHTS`, `url_classifier`: `stories/highlights/<id>`, `media_index.kind = 3`). El escaneo solo recoge sus URLs; no hace falta descargarlos desde Chrome. Descarga desde Chrome = línea futura aparte (necesita otro spike con el `doc_id` real).
3. El tope de seguridad del scroll (cuentas de miles de posts) debe ser parámetro del job (`max_pages`, como en `ig-scan-job/1`).
4. Cuentas privadas sin acceso: el escaneo debe devolver `PRIVATE_NO_ACCESS` (ya existe en `jobEsperarPagina`).

## Decisiones del usuario (mandan sobre cualquier otra idea)

1. **Catálogo:** igual que hoy. Una cuenta nueva en un lote es una `AccountDraft` con `is_new_account=True`, `owner_id`, `start_init_date` (= first post date) y `destination_path`; al **guardar el lote** `save_new_account_to_catalog` la registra en el catálogo (`account_history`). El escaneo no inventa otro camino.
2. **Formato de URLs:** como hoy: `/p/CODE/` para publicaciones y `/reel/CODE/` para reels (formas canónicas de `result.publication_key`). Cada URL debe poder **identificarse como reel o post** (ver «Tipado» abajo).
3. **Entrega:** **varios commits** (un feat por fase, versión minor cada uno), no una sola versión.
4. **Este documento es lo único que se hace en esta sesión;** nada de `src/` hasta la siguiente.

Ruta por defecto: `G:\4K Stogram\02.NEWS` (editable por cuenta y para todas). En el editor del lote la «Ruta» es la carpeta contenedora de la biblioteca donde irá la cuenta (`destination_path`); **verificar al implementar** si el valor guardado es la contenedora (`02.NEWS`) o la ruta completa (mirar `validate_new_account_details`, `account_history_repository.update_rename_metadata` y `docs/manual-usuario.md` §New account) y usar lo mismo.

## Tipado reel/post y normalización (regla común script ↔ GUI)

- Clave de duplicado = **media code** (11 primeros caracteres; los códigos largos de cuentas privadas ya se tratan así en `publication_key`).
- Si un código sale en la pestaña **Reels**, o su enlace en el grid es `/reel/…`, es **reel** → URL `https://www.instagram.com/reel/CODE/`. Si solo sale en Publicaciones con `/p/…` → **post** → `https://www.instagram.com/p/CODE/`. Un código nunca está en las dos listas (el reel gana).
- Hoy `escanearPostsDelPerfil` convierte todo a `/p/CODE/` (por eso sirve para Get URLs). El runner nuevo **no** reutiliza ese Set tal cual: lleva dos mapas `codigo → tipo`, o amplía el Set para recordar el tipo del enlace. Cuidado: el clasificador de la app trata `/p/CODE/` sin `?img_index` como REEL (`url_classifier.classify_instagram_url`), así que el tipado «reel vs post» del escaneo es **información propia del resultado** (`posts[]`/`reels[]`) y de la verificación; no cambies el clasificador.
- Los fijados salen arriba del grid: para `first_post_date` se usa el **id mínimo** de todo lo recogido (no el último ni el primero).
- Highlights: `https://www.instagram.com/stories/highlights/<id>/` (se descargan con el bot; `kind 3`). Sin duplicados por id.

## Plan de implementación por commits

Convención: cada fase = feat con su `tasks/done/v5/feat-gui-NN.md`, CHANGELOG, `docs/manual-usuario.md`, `docs/tutorial-v5.md`, `docs/arquitectura-v3.md`, `MODULE.md`/`CLAUDE.md` del paquete y la skill `cerrar-cambio`. Siguiente número libre: **feat-gui-66** (última entrega v5.18.0 = feat-gui-65; el fix v5.18.1 no creó feat). Versiones esperadas: v5.19.0, v5.20.0, v5.21.0, v5.22.0. **Menús (CLAUDE.md raíz):** la opción nueva va en el menú *Escaneo* (o su submenú de Chrome), no suelta al final; máx. ~9 opciones directas — hoy `menubar.py` tiene «Posibles cuentas a seguir» en `scan_menu`; agrupa lo nuevo en un submenú ▸ «Cuentas nuevas» si no cabe. Antes de empezar, `git status`: el árbol puede traer cambios sin commitear del usuario en `menubar.py`, locales y `gui/CLAUDE.md`; **no los mezcles** en tus commits (`git add` por archivo / `git apply --cached` de tus hunks).

### Fase 1 — v5.19.0 · casillas en «Posibles cuentas a seguir» y bloque de escaneo
- `gui/chrome_scan/candidates_dialog.py` (Treeview, columnas `COLUMNS`/`WIDTHS`): columna de casilla (patrón de `gui/chrome_scan/table.py`, que ya tiene casillas con `JobPlan.chosen`). Selección por casillas **independiente** de la selección de filas y de los botones Guardar/Descartar. Botones «Marcar visibles», «Desmarcar», y «Escanear cuentas nuevas…» (activo si hay ≥1 marcada).
- Qué se puede marcar: candidatas `APPROVED` (y `NEW` si el usuario quiere escanear sin aprobar: decidir al implementar; propuesta: cualquier estado salvo `DISMISSED`/`RENAMED`). Las de `origin=CATALOG` se avisan («ya está en el catálogo»; no son nuevas) y no se marcan por defecto.
- Nuevo módulo sin Tk `chrome_scan/newaccounts.py` (solo la parte de plan): `NewScanPlan` con `accounts[{username, path, ...}]`, `default_path = r"G:\4K Stogram\02.NEWS"` guardado en `app_settings` (`chrome.newscan.path`, ajuste en *Configuración > Chrome*), tope de cuentas, velocidad (`speed.py`), `max_pages`. `to_dict()` → **`ig-newscan-job/1`**; guardado en `data/chrome_jobs/<job_id>.json` (como `save_job_file`).
- Tests: plan (cuentas, ruta por defecto/por cuenta, tope), diálogo (casillas) sin Tk real donde sea posible, ajustes. Aún sin script.

### Fase 2 — v5.20.0 · contrato `ig-newscan-result/1` y runner del userscript (script 3.11.0)
- **Job** `ig-newscan-job/1`: `schema`, `job_id`, `options{max_pages, delay_between_accounts_s, delay_between_steps_ms, speed_mode…}`, `accounts[{username, path}]`.
- **Resultado** `ig-newscan-result/1`: `schema`, `job_id`, `aborted`, `started_at`, `finished_at`, `accounts[{username, status, owner_id, current_username, first_post_date (YYYY-MM-DD), first_post_media_id, path, posts[urls /p/], reels[urls /reel/], highlights[urls], private, pages_scanned, notes}]`. `status`: `OK`, `NOT_FOUND`, `PRIVATE_NO_ACCESS`, `RATE`, `ERROR`, `USERNAME_CHANGED` (la URL redirige/`current_username` ≠ `username`). Ids siempre **string**.
- Python: `chrome_scan/newaccounts.py` — `parse_newscan_result` (valida esquema, `job_id` conocido, tipado y normalización de la sección «Tipado», rechaza URLs de otro usuario), `verify_account` (qué falta: `owner_id` sin validar con `owner_id_problem`, fecha, ruta, cero URLs, status ≠ OK → lista de problemas por cuenta), `save/load` en SQLite (tablas nuevas en `schema.py`: `chrome_newscan_runs`, `chrome_newscan_accounts`, que se reconstruyen sola como las demás), `bridge.py` acepta el schema nuevo en `/job`, `/progress`, `/result` (como ya acepta el feed).
- Userscript (`userscript/tampermonkey-save-url.js`, ver `userscript/CLAUDE.md`): botón **▶ Cuentas nuevas** en botonera A grupo automático (tabla de botones + regla CSS de color oscuro + historial), runner `newscan*` con estado `tm_newscan_job_state`, **una cuenta por vez**, fases con navegación SPA/completa como `jobIr`: `perfil` (carga, `jobEsperarPagina`, owner id con `extraerOwnerId`, descarta `NOT_FOUND`/`PRIVATE`/`RATE`) → `posts` (scroll con acumulación hasta el fin real del grid = 3 scrolls sin novedades y sin spinner; **reiniciar contador al cambiar de pestaña** — ya arreglado en 3.10.1 — fecha del id mínimo con `fechaDesdeMediaCode`) → `reels` (clic SPA en la pestaña o navegar a `/usuario/reels/`, misma acumulación) → `highlights` (volver al perfil, leer `a[href*="/stories/highlights/"]`; si el carrusel tiene botón Siguiente, pulsarlo hasta que no aparezcan nuevos; **probar con una cuenta con varios highlights**) → `espera` (aleatoria) → siguiente. Núcleo puro (`PURE-CORE`) con: `newscanNormalizar` (job), `newscanClasificarUrls` (códigos → posts/reels sin duplicados), `newscanPrimerPost`, `newscanCuentaAResultado`, `newscanConstruirResultado`, `newscanProgreso`; añadirlos a `nombres` de `userscript/tests/test_pure_core.js`.
- Abortos y parada: igual que el job normal (429/401/403/checkpoint → aborta todo; 🛑 → resultado parcial `user_stop` por el puente).
- Cero descargas desde Chrome; **solo lectura**. Sin llamadas API salvo ninguna (todo es DOM; owner id del HTML).
- Pruebas: Node (núcleo puro) + pytest de `parse_newscan_result`/`verify_account`/store/bridge con fixtures; el DOM real **solo a mano** (anotarlo en CHANGELOG).

### Fase 3 — v5.21.0 · ventana «Escaneo de cuentas nuevas» y verificación
- `gui/chrome_scan/newscan_dialog.py` (clon de `feed_dialog.py`/`scan_dialog.py`; reutiliza el puente, el código de enlace `puerto:token`, el estado en la propia ventana sin messagebox, parar/continuar). Opciones: ruta para todas (por defecto `G:\4K Stogram\02.NEWS`, editable; override por cuenta en la tabla), velocidad.
- Tabla de verificación (una fila por cuenta escaneada): casilla, usuario, **Owner id**, **Primer post** (fecha), **Ruta**, **Posts**, **Reels**, **Highlights**, estado y **Motivo/Falta** (`verify_account`). Doble clic abre el perfil; menú contextual: reescanear, quitar, abrir. Una cuenta con algún dato faltante o `status ≠ OK` queda **no seleccionable** para el lote (aviso rojo en la fila); el usuario puede editar a mano ruta/fecha/owner id si falta alguno.
- No hay «Crear lote» hasta que ≥1 cuenta esté completa. Texto de resumen: «N cuentas completas, M con problemas».

### Fase 4 — v5.22.0 · crear el lote
- `build_newscan_draft(plan, batch_name, start_date)` → `BatchDraft`: por cuenta `AccountDraft(username, download_stories=False (o el ajuste del usuario), urls=[posts + reels + highlights canónicas], is_new_account=True, owner_id, start_init_date=first_post_date, destination_path=ruta)`. Nombre del lote por defecto: `suggest_batch_name` (variante «NEWS»).
- Reutiliza el flujo «Preparar lote» de `ChromeScanDialog.create_batch()` → `_load_persisted_draft` (sin duplicar la persistencia); `save_batch_draft` + `save_new_account_to_catalog` ya registran la cuenta en el catálogo **al guardar**. `plan_import` no se usa (cuentas nuevas = no hay nada en `media_index`), pero sí se mantiene el filtrado por `batch_urls COMPLETED` de otros lotes por si la cuenta ya hubiese pasado por uno.
- Marcar las candidatas escaneadas como tratadas: nuevo estado `ADDED` (o reutilizar `APPROVED` + marca `batch_id`; decidir al implementar con migración como la de feat-gui-65) para que no vuelvan a aparecer como pendientes.
- Flujo automático opcional (casilla como `auto_var` de feat-gui-58) **fuera de alcance** de las 4 fases.

## Riesgos y cosas a verificar al implementar
- **Rate limit / cuentas grandes:** una cuenta con miles de posts tarda minutos; `max_pages`, esperas con los suelos `JOB_PASO_MIN_MS`/`JOB_CUENTA_MIN_S`, y resultado parcial al parar. Guardar cada cuenta al llegar por `/progress` (como `record_account`).
- **Highlights con varias burbujas:** el carrusel monta pocas; no probado (la cuenta de prueba tenía 1). Probar con ≥ 8.
- **Fecha del primer post:** solo es fiable tras llegar al **fin real** del grid; si se corta por `max_pages` la cuenta queda `CUTOFF_NOT_REACHED` y **no entra al lote** (no se puede inventar la fecha).
- **Fijados** (ver «Tipado»), **carruseles** (un código por post; el `img_index` no aparece en el grid) y **cuentas privadas** (códigos largos: nunca llegan al bot; avisar en la verificación y no incluir hasta decidir).
- Highlights desde Chrome: línea futura (otro spike), no bloquea nada.
- `tests/filesystem/test_file_watcher.py::test_watch_downloaded_files_returns_new_stable_files` es intermitente en la suite completa (pasa solo): no es de este feat.
