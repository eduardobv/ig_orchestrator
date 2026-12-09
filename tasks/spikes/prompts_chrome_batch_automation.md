# Prompts: escaneo automático de cuentas (GUI ↔ Tampermonkey)

Resultado del spike `spike_chrome_batch_automation.md` (2026-12-09). Cuatro fases, cada una un prompt
independiente para pasar a un agente. Orden recomendado: **1 (GUI) → 2 (script) → 3 (puente, GUI + script) → 4 (verificación de recientes)**.
Las fases 1 y 2 funcionan solas, sin red, pegando JSON; la 3 quita el pegado.

## Decisiones del usuario (cierran las preguntas del spike)
1. **Like**: por defecto **NO** se da. Opción en el diálogo «Preparar escaneo» (casilla «Dar like a las URLs nuevas», desmarcada).
   Si el modo corte-por-media-id deja huecos (post archivado y desarchivado después), lo cubre la **fase 4** (comparar los últimos 24/48 del grid con el disco), no el like.
2. **Cuentas sin ficheros en disco** (sin filas de kind 0/1 en `media_index`/`media_index_state`) **no entran** al job; el GUI las lista en un modal.
3. **Stories: siempre desde Chrome**, inmediatamente al abrir cada cuenta (caducan), sin esperar al final del escaneo.
4. **Tope** de cuentas por job elegible en el diálogo (1–50, por defecto 50).
5. **Eficiencia, no rapidez**: el job puede tardar horas. Se respetan los tiempos de stories ya existentes en el script y hay esperas largas entre cuentas.

## Hallazgos de la Fase 0 (hechos en tu Chrome, solo lectura, 2026-12-09)
| Prueba | Resultado | Consecuencia |
|---|---|---|
| `GET /api/v1/feed/user/<id>/?count=12` | **404** (devuelve la página «not-logged-in») | La API de feed no existe para la web: **descartada** |
| `GET /api/v1/users/<id>/info/` (2,5 s después) | **429** | Cualquier llamada API extra arriesga rate-limit. **Cero llamadas API en el escaneo**; solo DOM |
| Grid de `/murbovision/` (DOM) | 12 enlaces `/p/` `/reel/`; 3 fijados (ids antiguos, icono «Fijado»); `profile_id` en el HTML = `11205704550` = owner id del GUI | Owner id y corte salen **de la propia página**, sin pedir nada más |
| Primer post no fijado `DgfFo15IUf8` | decodifica a `4043975787280418812` = `max_media_id` kind 0 de murbovision en la base | El corte por media id **coincide al dígito** con el GUI (ids como string/BigInt) |
| `/murbovision/reels/` | 15 reels, sin fijados; el más nuevo (`DgHt7pQIS_-`) **también sale en el grid de posts** | Reels y posts se solapan: unir y deduplicar por id |
| El reel más nuevo en disco (kind 1) `…807848` es **mayor** que cualquier reel visible hoy | El disco puede ir por delante de Instagram (borrado/archivado) | Un corte mayor nunca produce falsos «nuevos»; es seguro |
| `fetch('http://127.0.0.1:8765/job')` **desde la página** de instagram.com | `Failed to fetch`; el servidor **no recibió la petición** | La CSP de Instagram lo bloquea: **solo `GM_xmlhttpRequest`** (contexto de la extensión) puede hablar con el GUI |
| `GM_xmlhttpRequest` a loopback | **No probado** (requiere instalar un userscript) | POC listo: ver «Prueba pendiente del puente» |

## Respuestas a tus preguntas
- **¿Pestañas o misma pestaña?** **Una sola pestaña dedicada**, navegando con carga completa (`location.href`) de cuenta en cuenta.
  Razones: una pestaña por cuenta multiplicaría sesiones/memoria y Chrome las pone en segundo plano (timers ralentizados); la carga completa
  reinicia el script, así que el estado vive en `GM_setValue` y el job **se reanuda** tras un F5, un cuelgue o cerrar Chrome.
  El job debe ir en una **ventana propia visible** (Chrome acelera/duerme pestañas ocultas); conviene evitar que Windows suspenda el equipo.
- **¿El puente deja el batch listo para RUN?** Sí: al terminar, Chrome envía el resultado, el GUI crea un batch **vacío nuevo**, lo rellena y
  **lo guarda**, y solo falta pulsar RUN (con una vista previa/confirmación antes de guardar, activable/desactivable). Se **probó** lo que se puede
  sin instalar nada: servidor loopback real (`poc_bridge/bridge_server.py`) y bloqueo CSP medido. La prueba de punta a punta necesita instalar
  `poc_bridge/poc_bridge.user.js` (la instalación de userscripts la dejo en tus manos).

### Prueba pendiente del puente (2 minutos, la haces tú)
1. En una terminal: `python -I tasks\spikes\poc_bridge\bridge_server.py 8765` (ya hay una copia corriendo desde este spike; si no, lánzala).
2. Tampermonkey → Crear script → pega `tasks/spikes/poc_bridge/poc_bridge.user.js` → guardar.
3. Abre cualquier página de instagram.com; aparece un botón verde «POC puente» abajo a la izquierda. Púlsalo y acepta el aviso de Tampermonkey («Permitir siempre» para 127.0.0.1).
4. El botón debe poner `GET 200 / POST 200`, y la consola del servidor mostrar el JSON recibido con `cutoff_roundtrip` = `4043975787280418812` (comprueba que el id grande sobrevive entero).
5. Si falla: la Fase 3 cambia a «resultado como archivo»: `GM_download` a `…\Telegram_Desktop\_jobs\<job>.json` + vigilancia de carpeta en el GUI.

---

# FASE 1 — GUI: preparar escaneo e importar resultado (sin red)

> Tipo: **feat** (`feat-gui-42`, versión minor, rama `v4/main`). Sigue `CLAUDE.md` del repo (tests, documentación completa, `cerrar-cambio`).
> No toques el userscript. Responde en español.

## Objetivo
En el árbol del catálogo, dar clic derecho a una carpeta/cuenta (o usar los favoritos) → **«Preparar escaneo en Chrome»**, que genera un *job* JSON
para el script de Tampermonkey; y un menú **«Importar resultado de Chrome»** que recibe el JSON de resultado y crea un batch nuevo listo para RUN.
En esta fase el job sale por **portapapeles** y el resultado entra **pegando** (diálogo con área de texto).

## Dónde
- Menú contextual del catálogo: `gui/catalog/panel.py` (~línea 233, `self.catalog_menu`); elección de cuentas desde el árbol/favoritos: `gui/catalog/service.py`, `gui/catalog/tree.py`.
- Lógica nueva y testeable **fuera** de Tk, en un subpaquete pequeño `src/ig_orchestrator/chrome_scan/` (`job.py` construye el job, `result.py` valida y mapea el resultado, `MODULE.md`).
- Draft/batch: `gui/draft/models.py` (`AccountDraft`, `BatchDraft`), `gui/draft/merge.py` (unión de cuentas repetidas, feat-gui-41), `gui/draft/service.py` (`save_batch_draft`, `normalize_url_lines`).
- Datos: `catalog_accounts` (`instagram_user_id`, `folder_id`, `status_id`, `is_favorite`), `media_index_state(account_id, kind, max_media_id, indexed_at)`, `media_index`.
- Textos en `gui/locales` (es/en) con `t()`; tiempos/ajustes nuevos en settings si aplica (`docs/arquitectura-v3.md` §ajustes).

## Comportamiento — «Preparar escaneo en Chrome»
1. **Selección → cuentas**: carpeta contenedora (recursiva), carpeta de cuentas, una cuenta, o «favoritos». Solo cuentas **activas**; excluye `07.QUARANTINE`, eliminadas e inactivas.
2. **Cuentas sin ficheros en disco** (sin kind 0 ni kind 1 en `media_index_state`): **no entran al job**. Al final del diálogo, un modal las lista («N cuentas omitidas: no tienen ficheros en disco…»).
3. **Diálogo previo** con: número de cuentas candidatas; **tope de cuentas** (spinbox 1–50, por defecto 50; si hay más, entran las primeras N en el orden del árbol y se dice cuántas quedan fuera);
   casilla **«Dar like a las URLs nuevas»** (desmarcada por defecto); **«Descargar stories desde Chrome»** (marcada por defecto);
   **«Verificar los últimos N del perfil contra el disco»** (0/24/48, por defecto 0; solo se serializa, lo implementa la fase 4);
   avisos de **índice desfasado** (`indexed_at` > 7 días) con botón «Sincronizar con disco» (reutiliza `scan.account` / `_sync_account`) antes de generar.
4. **Corte por cuenta** `cutoff_media_id = max(max_media_id kind 0, kind 1)` (NO por tipo: reels y posts se solapan y el kind 1 suele ir años por detrás; evidencia en el spike).
5. **Job** (`ig-scan-job/1`), **todos los media id como string** (superan 2⁵³; JS los redondearía):
```json
{
  "schema": "ig-scan-job/1", "job_id": "20261209-1530-00.MODELS-INFLU", "created_at": "2026-12-09T15:30:00",
  "source": {"kind": "folder", "path": "00.MODELS-INFLU"},
  "options": {"stories": true, "mark_like": false, "recent_check": 0,
              "max_accounts": 50, "max_pages": 8,
              "delay_between_accounts_s": [20, 60], "delay_between_steps_ms": [2500, 6000]},
  "accounts": [
    {"username": "murbovision", "owner_id": "11205704550", "path": "00.MODELS-INFLU\\murbovision",
     "cutoff_media_id": "4043975787280418812", "cutoff_date": "2026-12-03", "index_age_days": 2,
     "known_recent_ids": []}
  ]
}
```
   `owner_id` puede ir vacío (7 cuentas del catálogo no lo tienen): el script lo devolverá y el GUI lo guardará al importar.
   `known_recent_ids`: los últimos `recent_check` media ids de disco de la cuenta (vacío si `recent_check` = 0).
6. Copia el JSON al portapapeles y muestra un resumen («5 cuentas, tope 50, like: no, stories: sí»). Guarda también una copia en `data/chrome_jobs/<job_id>.json` (carpeta ignorada por git).

## Comportamiento — «Importar resultado de Chrome» (menú Archivo/Lote)
Diálogo con área de texto + «Pegar»; valida `ig-scan-result/1` (esquema, `job_id` conocido en `data/chrome_jobs/`, ids string) y muestra **vista previa por cuenta** (estado, nº de URLs, stories bajadas, avisos). Al confirmar:
- Crea un **batch vacío nuevo** (nombre sugerido: `Chrome_<fecha>_<carpeta>`), rellena `AccountDraft(username, urls, download_stories=False, owner_id=…)` y lo deja **guardado** (`save_batch_draft`) y listo para RUN.
- `download_stories` **siempre False** (las stories ya las bajó Chrome). Si `stories.downloaded > 0`, muestra la cifra en la vista previa.
- Descarta URLs cuyo media id (shortcode → id, `BigInt`) ya esté en `media_index` de la cuenta; deduplica carruseles (`?img_index` fuera); orden = el que trae el resultado.
- `status` ≠ `OK`: `OWNER_MISMATCH`, `NOT_FOUND`, `PRIVATE_NO_ACCESS`, `CUTOFF_NOT_REACHED`, `ERROR` → no entran al batch; se listan en un modal final para decidir (ofrecer el flujo «username cambiado» en `OWNER_MISMATCH`).
- `owner_id_seen` distinto de vacío y catálogo sin owner id → guardarlo en `catalog_accounts.instagram_user_id` (con confirmación).
- Cuentas repetidas: reutiliza `draft/merge.py`.
- Resultado parcial (`"aborted": "429"`, etc.) también se puede importar: se importa lo recibido y se avisa de las cuentas pendientes.

## Contrato `ig-scan-result/1` (Chrome → GUI)
```json
{
  "schema": "ig-scan-result/1", "job_id": "20261209-1530-00.MODELS-INFLU", "aborted": null,
  "started_at": "...", "finished_at": "...",
  "accounts": [
    {"username": "murbovision", "status": "OK", "owner_id_seen": "11205704550", "current_username": null,
     "urls": ["https://www.instagram.com/p/DXXXXXXXXXX/", "https://www.instagram.com/reel/DYYYYYYYYYY/"],
     "newest_media_id": "4046000000000000000", "pages_scanned": 2,
     "stories": {"downloaded": 4, "skipped": 0, "dir": "murbovision/story"},
     "liked": false, "gaps": [], "notes": []}
  ]
}
```
`gaps` = URLs encontradas por `recent_check` (fase 4) que están en el grid pero no en disco; se importan igual que `urls`, marcadas.

## Tests (sin Telegram ni Chrome)
- `job.py`: corte = máximo de kind 0/1 con las 5 cuentas de ejemplo; exclusión de cuentas sin ficheros; exclusión de inactivas/QUARANTINE; tope; ids siempre `str`; `index_age_days`.
- `result.py`: validación de esquema; media id desde shortcode (`DJryedPJmGk → 3633219519706980772`); descarte de URLs ya en disco; carruseles; estados no-OK; resultado parcial.
- Repositorio SQLite temporal para `media_index`/`catalog_accounts`; sin Tk en los tests de lógica.
Docs: `CHANGELOG.md`, `docs/manual-usuario.md` (menú contextual + menú de importación), `docs/tutorial-v3.md`, `docs/arquitectura-v3.md`, `MODULE.md` del subpaquete, `README` si aplica.
Criterio de aceptación: con un resultado JSON a mano (fixture) se crea un batch guardado, sin duplicados contra disco, con stories=False y los avisos de cuentas omitidas.

---

# FASE 2 — Script Tampermonkey: runner de job (sin red; entrada y salida por pegado)

> Carpeta `D:\Archivos\Scripts\IG\ManualRenameFiles\script`, archivo `tampermonkey-save-url.js`. Lee primero su `CLAUDE.md` (reglas: **nunca git**,
> subir `@version`, historial, tabla de botones, `node --check`, preguntar si hay duda de ubicación de botones). Responde en español.

## Objetivo
Botón **«▶ Escanear job»** (botonera A) que recibe un job `ig-scan-job/1` (modal con textarea; Ctrl+V sí está permitido, `clipboard-read` no), y recorre **sus cuentas una a una en esta misma pestaña**,
con esperas largas, hasta producir un `ig-scan-result/1` que se muestra en el modal «Copiar» existente (`mostrarModalCopiar`). El job puede tardar horas: **eficiencia, no velocidad**.

## Diseño (obligatorio)
- **Máquina de estados persistente** en `GM_setValue` (añadir `@grant GM_setValue GM_getValue GM_deleteValue`): `{job, indice, resultados[], fase, iniciadoEn, parada}`. Cada carga de página, el script mira si hay job activo y **continúa**; así sobrevive a la navegación completa y a un F5. Botón **🛑** (ya existe) = parada limpia + resultado parcial; botón «Reanudar job».
- **Navegación**: carga completa con `location.href = https://www.instagram.com/<username>/` (nunca abrir pestañas nuevas). Reels: `/<username>/reels/` en la misma pestaña.
- **Cero llamadas a la API** salvo las de stories que ya hace `descargarStories()` (Fase 0: `users/<id>/info` dio 429 y `feed/user` dio 404). Owner id = `extraerOwnerId(html)` del perfil ya cargado (coincidió con el GUI).
- **Media id**: usar `BigInt` y los códigos del DOM; `id(shortcode)`; los ids del job son strings.

## Algoritmo por cuenta
1. Cargar el perfil; esperar al grid (reintentos con tope; si no aparece → `NOT_FOUND` o `PRIVATE_NO_ACCESS` según el DOM).
2. **Owner id**: si el job lo trae y `profile_id` ≠ → `OWNER_MISMATCH` (guardar `current_username` si se deduce), siguiente cuenta. Si el job no lo trae, devolver `owner_id_seen`.
3. **Stories primero**, si `options.stories`: `descargarStories()` existente, **respetando sus tiempos y ajustes (`⚙ Story`)**; si hay 429/401/403/checkpoint → **abortar todo el job** (`aborted`), sin reintentos.
4. **Posts**: `escanearPostsDelPerfil()` + scroll hasta ver un shortcode **no fijado** con `id <= cutoff` o llegar a `max_pages` (→ `CUTOFF_NOT_REACHED`, **nunca** asumir «todo nuevo»). Fijados fuera (`profilePinnedCodes`). Nuevos = `id > cutoff`, sin `?img_index`.
5. **Reels**: repetir en `/<username>/reels/`; unir y deduplicar por id (se solapan con el grid; evidencia en el spike).
6. **Like** solo si `options.mark_like`: abrir cada URL nueva (pocas) y dar like con el flujo existente (`darMeGustaEIrASiguiente`/`encontrarBotonMeGusta`), con esperas.
7. Guardar resultado parcial en `GM_setValue`; esperar `delay_between_accounts_s` (aleatorio; mostrar cuenta atrás en `#tm-story-status`); siguiente.
8. Al terminar: construir `ig-scan-result/1` y mostrarlo en el modal Copiar (botón con gesto de usuario); además guardar copia en `GM_setValue` y ofrecer «Descargar .json» (`GM_download` blob) por si se cierra el modal.

## Seguridad / pacing
- Esperas aleatorias (jitter) entre pasos y entre cuentas; tope `max_accounts`; parar el job entero ante 429/401/403/checkpoint/login_required; sin bucles de reintento.
- `navigator.wakeLock.request('screen')` mientras corre el job (para que Windows no apague pantalla; avisar si no está disponible). Avisar en el panel de que la **ventana debe estar visible**.
- No guardar ni imprimir cookies/tokens; el job y el resultado no los contienen.
- Atajo de parada global (Escape largo o 🛑) siempre operativo.

## Cierre
`node --check tampermonkey-save-url.js`; `@version`; fila nueva en la tabla de la botonera A (botón «▶ Escanear job», «Reanudar job»); entrada en «Historial de cambios».
Prueba manual guiada (no se puede ejecutar aquí): job de 1 cuenta (murbovision, corte `4043975787280418812` → debe devolver `urls: []`, `status: OK`); luego job con corte más antiguo para ver URLs; luego F5 a mitad para comprobar la reanudación.

---

# FASE 3 — Puente HTTP local (GUI + script)

> Solo después de que la Fase 0 pendiente (botón «POC puente») haya dado `GET 200 / POST 200`. Si falla, usar la variante «archivo» indicada abajo.

## GUI (feat nuevo, `feat-gui-44`)
- Subpaquete `src/ig_orchestrator/chrome_scan/bridge.py`: `ThreadingHTTPServer` en **127.0.0.1** (nunca 0.0.0.0), puerto efímero, **token aleatorio por job** (`secrets.token_urlsafe`) exigido en cabecera `X-Token`; endpoints `GET /job`, `POST /progress`, `POST /result`, `GET /health`. Límite de tamaño del cuerpo (p. ej. 5 MB), validación de esquema, **solo datos: nunca ejecutar nada recibido**. Se apaga al recibir el resultado final, con «Cancelar» o a las 12 h.
- El hilo **no toca Tk**: encola eventos y la ventana los lee con `after()`. Progreso en vivo (cuenta N/M, última URL, stories bajadas) en una ventana de estado con «Cancelar» y «Detener el puente».
- Al llegar `POST /result` final: ejecuta la importación de la Fase 1 en modo «crear y guardar» (con la confirmación previa activable en ajustes) y avisa («Batch `Chrome_…` listo: 5 cuentas, 12 URLs»). Resultado parcial/aborted: importa lo recibido y avisa.
- El diálogo de la Fase 1 añade el botón **«Iniciar y esperar a Chrome»** (puente) junto al de portapapeles. Se guarda en el job la URL del puente (`http://127.0.0.1:<puerto>`) y el token; el script los recibe **pegando el job** o mediante un pequeño «código de enlace» (`puerto:token`) si el job se pide por red.
- Tests con `http.client` contra el servidor en un puerto libre: token incorrecto = 401; cuerpo gigante = 413; JSON inválido = 400; resultado válido llega a la cola; sin dependencias de Tk.
- Docs como la Fase 1 + `inst_sync/CAMBIOS.md` si hace falta un paso manual en otras instancias.

## Script
- `@grant GM_xmlhttpRequest` y `// @connect 127.0.0.1` en la cabecera (Tampermonkey pedirá permiso una vez).
- Botón **«🔌 Conectar con el GUI»**: pide el «código de enlace» (puerto:token) o lo lee del job pegado, hace `GET /job`, arranca el runner de la Fase 2.
- Reporta `POST /progress` tras cada cuenta y `POST /result` al terminar o abortar; si el puente no responde, **no pierde datos**: deja el resultado en el modal Copiar (modo Fase 2).
- Todos los `GM_xmlhttpRequest` con `timeout`, token en cabecera, y sin `anonymous:false`/cookies.

## Variante «archivo» (si el puente HTTP falla en la prueba)
El script baja `ig-scan-result` con `GM_download` a `...\Telegram_Desktop\_jobs\<job_id>.json` y el GUI vigila esa carpeta; el job sigue entrando por pegado. Mismo resto del flujo.

---

# FASE 4 — Verificar recientes (cubre posts archivados/desarchivados)

> Feat aparte. Resuelve el temor del usuario: un post archivado y desarchivado después queda *por debajo* del corte y nunca se vuelve a ver.

- GUI: `recent_check` (0/24/48) en el diálogo; el job lleva `known_recent_ids` = los media ids de disco más recientes de la cuenta (kind 0 y 1, hasta N, strings).
- Script: tras el escaneo normal, recorrer los **N primeros elementos no fijados** del grid (y de Reels) y devolver en `gaps` los que **no** están en `known_recent_ids` y son `<= cutoff` (los `> cutoff` ya van en `urls`). Un post desarchivado reaparece en el grid en su posición original por fecha, así que cae dentro de esos N.
- GUI: importar `gaps` como URLs normales del batch; en la vista previa marcarlas «recuperadas (antes ocultas)».
- Opcional: acción suelta del menú contextual de cuenta «Verificar últimos 48» que genera un job de una sola cuenta con `recent_check=48` y `cutoff` = 0.
- Tests: grid simulado con un id intermedio ausente de disco → aparece en `gaps`; id presente → no aparece.
