# chrome_scan — escaneo de cuentas desde Chrome (GUI ↔ userscript)

Cuándo se carga: al leer o editar `src/ig_orchestrator/chrome_scan/` (lógica sin Tk). Ventana de escaneo: `gui/chrome_scan/scan_dialog.py` (filas: `table.py`); menús, escaneos guardados e importar: `gui/chrome_scan/mixin.py`. Script del navegador: `userscript/CLAUDE.md`. Plan por fases: `tasks/spikes/prompts_chrome_batch_automation.md`.

## Reparto de responsabilidades
| Quién | Qué hace |
|---|---|
| `job.py` (GUI) | `plan_job` elige cuentas (ENABLED, fuera de `07.QUARANTINE`/`-Deleted`/`-Inactive`, con ficheros en disco), corte = `max(max_media_id kind 0/1)`, tope 1–50 salvo favoritas (`source.kind = "favorites"`: tope = número de favoritas candidatas, `JobPlan.account_limit`, `JobOptions.clamped(limit)`; feat-gui-48); `JobPlan.to_dict` = **`ig-scan-job/1`**; `save_job_file` → `data/chrome_jobs/<job_id>.json`; `recent_media_ids` (fase 4) |
| userscript | Recorre el job, aplica el corte, devuelve **`ig-scan-result/1`** (ver `userscript/CLAUDE.md`) |
| `result.py` (GUI) | `parse_result` valida esquema y `job_id` conocido; `plan_import` **filtra contra `media_index` (SQLite, nunca el disco `G:`)**, pliega carruseles, separa estados no OK; `build_draft` (stories siempre off, repetidas unidas con `gui/draft/merge.py`); `save_owner_ids`; `suggest_batch_name` |
| `bridge.py` (GUI, fase 3) | `ScanBridge`: servidor HTTP en 127.0.0.1 (token por job en `X-Token`, cuerpo ≤ 5 MB, solo datos); `/health`, `/job`, `/progress`, `/result`; eventos en `queue.Queue`, **nunca toca Tk**; se apaga con el resultado final, `stop()` o a las 12 h |
| `speed.py` (GUI) | Modos de velocidad (Intenso/Medio/Moderado): rangos entre cuentas (s) y entre pasos/likes (ms), editables en *Configuración > Chrome* (`gui/settings/chrome_tab.py`), validados con los suelos del script; el job lleva `options.speed_mode` y los rangos |
| `stale_sync.py` (GUI) | «Sincronizar con disco» del diálogo (feat-gui-49): `stale_account_ids(plan)` = solo `plan.stale`; `sync_stale_accounts` (scanner ámbito `ACCOUNTS`, relee siempre); `refresh_plan` rehace candidatos en el mismo `JobPlan`; `outcome_from_report`/`outcome_from_error` → `SyncOutcome` (`ok`/`partial`/`failed`/`cancelled` + motivo `offline`/`busy`/`process`/`other`); los textos e indicaciones los pone el mixin (`_chrome_sync_outcome_text`) |
| `store.py` + `schema.py` (GUI, feat-gui-50) | Escaneos guardados en SQLite: `chrome_scan_jobs`, `chrome_scan_job_accounts`, `chrome_scan_runs`. `create_scan_job` (todas las candidatas + `selected`), `start_run` (id `<job_id>` o `<job_id>-rN`, ajusta `plan.job_id`), `record_account` (al llegar cada cuenta por `/progress`), `record_result`/`finish_run` (estado STOPPED/FINISHED), `stored_scan` + `mark_batch` (lote desde lo guardado), `last_scans`/`recently_scanned`/`default_selection`, ajustes «escaneada recientemente» (`chrome.scanned_*`, `ui.color_scanned_fg`) |
| `gui/chrome_scan/scan_dialog.py` | `ChromeScanDialog`: tabla con casillas (`JobPlan.chosen`), opciones, sincronizar desfasadas, puente, estado en la ventana (sin messagebox), lote y continuar |
| `gui/chrome_scan/mixin.py` | Menús «Preparar escaneo en Chrome…», «Escaneos de Chrome guardados…», «Importar resultado de Chrome…» (que también registra el resultado en su escaneo) |

## Contrato (resumen; ejemplos completos en el prompt de la fase 1)
- Job: `schema`, `job_id`, `options{stories, mark_like, recent_check, max_accounts, max_pages, delay_between_accounts_s, delay_between_steps_ms}`, `accounts[{username, owner_id, path, cutoff_media_id, cutoff_date, index_age_days, known_recent_ids}]`.
- Resultado: `schema`, `job_id`, `aborted`, `started_at`, `finished_at`, `accounts[{username, status, owner_id_seen, current_username, urls, newest_media_id, pages_scanned, stories{downloaded, skipped, dir}, liked, gaps, notes}]`. `status`: `OK`, `OWNER_MISMATCH`, `NOT_FOUND`, `PRIVATE_NO_ACCESS`, `CUTOFF_NOT_REACHED`, `ERROR`.
- **Todos los media id son string** (superan 2^53). shortcode→id: base 64 `A-Za-z0-9-_` sobre los 11 primeros caracteres.
- `urls` puede incluir **fijados antiguos** y posts ya descargados: **el filtrado contra disco es solo del importador** (`plan_import`); el script no conoce el disco (salvo `known_recent_ids`, fase 4).
- Progreso del puente (`POST /progress`, script ≥ 3.6.0): además de los totales lleva `account` = la entrada completa de la última cuenta (mismo formato que `accounts[]` del resultado); el GUI la guarda con `record_account`.
- Cuenta interrumpida: en un resultado con `aborted`, la cuenta en curso viene como `ERROR` con nota «Job detenido…»/«Job abortado…»; `result.is_interrupted` la trata como **pendiente** (no rechazada) en `plan_import` y en `store`.
- Tope de cuentas: 50 en ambos lados (`MAX_ACCOUNTS_LIMIT`, `JOB_MAX_CUENTAS`) **excepto** `source.kind = "favorites"`, donde el script toma como máximo el número de cuentas del job (v3.5.0). Si cambias esa regla, cambia los dos lados.
- Cambiar un campo del contrato = tocar `job.py`/`result.py`, el userscript (`jobNormalizar`, `jobCuentaAResultado`), `tests/chrome_scan/` y `userscript/tests/test_pure_core.js`.

## Reglas
- «Sincronizar con disco» del diálogo: **nunca** sincroniza carpeta/biblioteca entera ni cierra la modal; solo las cuentas de `plan.stale`, en un hilo con su propia conexión. El aviso de desfasado depende de `indexed_at`: por eso el ámbito `ACCOUNTS` relee aunque el `mtime` no cambie.
- Sin Tk en este paquete; la única red es el puente loopback de `bridge.py` (nunca 0.0.0.0); `result.py` importa `gui.draft` dentro de `build_draft` (evita import circular).
- **Carruseles:** los ficheros llevan los ids de las diapositivas, no el del post; `plan_import`/`on_disk` aceptan un post como ya descargado si hay un post/reel (kind 0/1) hasta 180 s por debajo de su id. No cambiar a comparación solo por id exacto.
- `download_stories` del lote importado **siempre False** (las stories las baja Chrome).
- Tests: `tests/chrome_scan/` (Python) y `tests/userscript/` (lanza el test Node del script).
- Puente (fase 3): el script lo usa con `GM_xmlhttpRequest` (`bridgeLlamar`, `bridgeConectar`); desde v3.6.0 🛑 envía el resultado parcial (`aborted = user_stop`) por `/result` y, si el GUI lo recibe, el job del script queda en `fin` (se continúa desde el GUI con un run nuevo). Pendiente: variante «archivo» si el POC falla, . Fase 4 hecha: `gaps` los calcula el script (`jobCalcularGaps`); el importador ya los une a `urls` como `recovered`. Idea futura anotada en `tasks/done/v4/feat-gui-43.md`.
- **Escaneos guardados (feat-gui-50):** cada envío a Chrome es un *run* con su propio `job_id` y fichero en `data/chrome_jobs/`, para que un resultado pegado a mano encuentre su escaneo (`scan_job_for_run`). La tabla de la ventana se redibuja solo al terminar/parar (requisito del usuario), pero cada cuenta se guarda al llegar. «Escaneada recientemente» excluye `PENDING` y `ERROR`.
