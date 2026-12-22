# Arquitectura y guía técnica (v3.12)

Documento de referencia para quien (persona o IA) abra el proyecto sin contexto previo. Complementa `CLAUDE.md` (reglas), `docs/manual-usuario.md` (qué hace cada opción de la GUI), `docs/tutorial-v5.md` (serie v5: lotes desde Chrome y cada feat v5), `docs/tutorial-v3.md` (cada feat v3/v4 con cómo probarlo) y `CHANGELOG.md` (historial exacto).
**Si cambias algo relevante, actualiza este documento.**

---

## 1. Estado del proyecto

| | |
|---|---|
| Versión | **v5.43.0** (serie v5, rama `master`; la serie v4 se cerró en `v4.53.0` —rama `v4/main`— y la v3 en `v3.26.0`) |
| Rama de trabajo | `master` (v5.0.0 = merge de `v4/main`; las series v3 y v4 están cerradas) |
| Serie | v1.x CLI/Tk + SQLite v1 (rollback) · v2.x GUI modular + SQLite v2 · **v3.x** integra los procesos manuales en la app |
| Base de datos única (**bdapp**) | `data/orchestrator_gui.sqlite` (esquema v2 + parches aditivos v3). Es la fuente de verdad. |
| Base v1 | `data/orchestrator.sqlite`: solo CLI y rollback. No escribir en ella desde la GUI. |
| Plataforma | Windows, Python 3.11+, Tkinter. Rutas con `pathlib`/`os.path`. |

Objetivo de v3 (todo hecho, falta validar en uso real): la app, con su única base, carga el catálogo completo como `G:`, mueve/renombra/elimina cuentas y carpetas con efecto real en disco, tiene registro de instancias, **renombra sin scripts externos ni `G:`**, y se sincroniza con el disco.

### Glosario

| Término | Significado |
|---|---|
| **bdapp** | La base de datos de la app (`orchestrator_gui.sqlite`). |
| **Biblioteca / LIBRARY / G:** | `G:\4K Stogram` (`path_roots.LIBRARY`): `categoría\grupo\cuenta`. Todas las rutas en la base son **relativas** a ella (`rel_path`). |
| **sc1** | `GenerateDirMap` (script antiguo que generaba `accounts_lite`/`accounts_complete`). Sustituido por la sincronización incremental (feat 8). |
| **sc2** | `ManualRenameFiles` (renombrado externo). Sustituido por `renaming/` (feat 9); sigue disponible como motor `legacy_sc2`. |
| **bdsc1** | `accounts_lite.sqlite` / `accounts_complete.sqlite` en `G:`. Solo se importan una vez (feat 3) y, si `compat.lite.enabled`, se mantiene un espejo de `accounts_lite`. |
| **inst1** | Laptop 24/7 (servidor tipo «nube») que ejecuta lotes/procesos con el PC apagado o sin supervisión; **sin `G:`**. **pc1** = PC principal, único con `G:`. Se registran en `instances`. Meta a largo plazo: escanear y descargar en `inst1`, y traer archivos y lotes a `pc1` para revisarlos y borrar lo que sobre antes de renombrar. |
| **Estado de cuentas** | `account_status/`: `profile_id` en el HTML anónimo de `instagram.com/<cuenta>/` (UA `curl`) = existe; 200 sin él o 404 = no existe; red/otro HTTP = `UNKNOWN`. Una página de login o un cambio de HTML de Instagram daría falsos «no existe»: revisar antes de mover cuentas en masa. Un 429 detiene el análisis (un 429 real no se ha probado). |
| **Almacén (staging)** | Carpeta local opcional con cuentas renombradas pendientes de volcar a `G:`. |
| **Papelera** | `LIBRARY\.trash`. |
| **Índice** | `media_index`: por cada fichero de la biblioteca guarda `(account_id, kind, media_id, taken_at, owner_id, ext, suffix)`; permite renombrar sin `G:`. |

---

## 2. Mapa de módulos (`src/ig_orchestrator/`)

| Paquete | Responsabilidad | Piezas clave |
|---|---|---|
| `cli/` | Entrada `python -m ig_orchestrator` (`gui`, `init-db`, `run_continue`, `audit`, `scan`, `import`, `--input/--run`). | `cli/main.py` |
| `settings.py` | Lectura de `.env`. | |
| `input/` | Parser/importador de lotes JSON y clasificador de URLs. | |
| `db/` | Conexión, esquema v2, **migraciones aditivas** (`gui_migrations.py`), repositorios (`instances_repository.py`…), adaptadores v2. | `_patch_gui_schema`, `_patch_library_schema`, `_add_column_if_missing` |
| `orchestration/` | Orquestadores de descarga, reintentos, política (`processing_policy`), comprobación anónima de existencia de posts (`post_availability`, v4.3.0: `Media not found` + página de error de Instagram → `MEDIA_REMOVED` sin reintentos; si no, máx. 3). | |
| `http_fallback/` | Respaldo HTTP (v4.20.0): `client.py` (API `/media/<id>/info/`), `coordinator.py` (reglas de cuenta, aparcado, modo final, bot caído, 401/403/429), `schedule.py` (franja nocturna, variación), `probe.py` (URL de prueba), `manual.py` (hilo de la GUI: *Descargar por HTTP* de las modales y *Completar por http…*, v4.21.0), `store.py` (tabla `http_downloads`). Enganche: `AccountOrchestrator`/`BatchOrchestrator` reciben `fallback=`; `UrlJobProcessor.process_http`. | |
| `telegram/` | Telethon y parser de respuestas del bot. Desde v4.16.0: pausa entre URLs (`between_urls_seconds`) y guarda de bot sin respuesta (`stall_guard_enabled`): `BotConversationService` recuerda la URL muda (`_unanswered`), la siguiente espera `stall_probe_delay_seconds`; si también es muda entra en modo espera (`_wait_for_bot_recovery`, `status_callback` → marcador `[GUI_BOT_STATUS]`), recoge la respuesta tardía de la anterior (`_collect_late_answer` → `BotConversationResult.late_results`, que cierra `UrlJobProcessor`) y la de la actual; atribución por `reply_to`. Desde v4.4.0 las respuestas llegan por eventos `NewMessage` (con sondeo de respaldo cada 1,5 s) y Telethon usa `cryptg`. Desde v4.10.0: `telemetry/report.py` genera el informe de ejecución de un lote (SQL sobre `url_job_attempts` + reglas de recomendación) y `gui/batches/execution_report.py` lo muestra (menú *Lote* y clic derecho en el modal de lotes). Desde v4.9.0: con `run.retry.global_queue` las URLs fallidas quedan `RETRY_PENDING` con `next_retry_at` y el lote las reintenta al final en una ronda global (`BatchOrchestrator._process_retry_round`, `AccountOrchestrator.process_account(only_job_id=)`); `NO_BOT_RESPONSE` tiene tope propio. Desde v4.8.0: una URL termina por conteo de items / descripción / silencio breve (`completion_mode`), con plazos de primera respuesta por tipo y plazo total renovable, y se ignoran los mensajes del bot con id menor que el enviado (rezagados de la URL anterior). Desde v4.7.0: ajustes `run.*` (ver «Claves de `app_settings`»). Desde v4.6.0: telemetría (`telemetry/`, tablas `url_job_attempts`, `bot_message_events`, `run_wait_events` en la base de la GUI; `TELEMETRY_LEVEL`, `TELEMETRY_RETENTION_DAYS`). Desde v4.5.0: reels > 50 MB por enlace directo (`large_file.py`, error `FILE_TOO_LARGE_DOWNLOAD_FAILED`). Desde v4.4.1: un fichero por `(nombre, tamaño)`, miniaturas sin nombre solo como respaldo, descargas en paralelo, carpeta propia (`TELEGRAM_DOWNLOAD_TEMP_FOLDER`) y vigilante opcional (`TELEGRAM_WATCHER_FALLBACK`, off). | |
| `quarantine/` | Cuarentena de cuentas (v4.46.0): `verify` (existe / no existe / dudoso con cuenta de control), `guard` (comprobación en la ejecución), `service` (registro y URLs), `disk` (carpeta `07.QUARANTINE`), `actions` (continuar, renombrado, paso previo a renombrar), `exchange` (package). GUI en `gui/quarantine/`. | |
| `filesystem/` | Watcher, clasificación y movimiento de descargas, `story_inbox`. | |
| `reports/` | Reporte Markdown. | |
| `library/` | **Catálogo = disco**: rutas, escáner, operaciones de disco con diario, ciclo de vida, renombre de usernames, fusión, papelera, ficha, auditoría, importación bdsc1, espejo lite. | ver §3 |
| `renaming/` | Renombrado integrado (port de `sc2 --newRename`) y mover a biblioteca. | `service.py`, `planner.py`, `timeline.py`, `consult.py`, `mover.py`, `settings.py` |
| `staging/` | Almacén y volcado verificado. | `service.py` |
| `exchange/` | Intercambio entre instancias: manifiestos, publicar, traer, importar resultados, comparar con lote. | |
| `media_viewer/` | Visor multimedia (v5.24.0; borrado y papelera v5.25.0, `trash.py`; descartados v5.26.0, `arrivals.py`; «Mostrar solo» v5.27.0, `collect.py`; biblioteca de solo lectura v5.28.0, agrupaciones y «Mostrar solo» v5.29.0, `library.py`; borrado en la biblioteca v5.31.0, `library_trash.py` y `ui/reindex.py`; abrir en una carpeta v5.30.0: `--open` y, con el visor abierto, la GUI escribe `data/media_viewer_open.txt` y él lo lee). Sin Qt: `files`, `view`, `tree`, `texts`, `launch`, `trash`, `library`; interfaz PySide6 en `ui/`, en **proceso propio** (`python -m ig_orchestrator.media_viewer --folder …`). En la base escribe `media_discarded` y, tras borrar o restaurar en la biblioteca, el índice y los contadores (`LibraryScanner.refresh_accounts`). Dependencias opcionales (`requirements-viewer.txt`). | `media_viewer/MODULE.md` |
| `gui/` | Tkinter. `shell/app.py` compone **mixins** (la clase vive ahí; `gui/app.py` es solo un shim). Subpaquetes: `chrome` (menú/toolbar), `catalog`, `editor`, `batch_accounts`, `run` (ejecutar/renombrar), `library` (acciones de disco, escaneo, almacén, papelera…), `settings`, `shared` (i18n, helpers), `draft`. | |

Cada paquete importante tiene `MODULE.md` con sus interfaces. Leer el del paquete antes de tocarlo.

### 2.1 `library/` en detalle

| Módulo | Qué hace |
|---|---|
| `paths.py` | `to_rel`, `to_abs`, `rel_key` (comparación sin mayúsculas/barras), `parent_rel`. **Nunca** guardar rutas absolutas de `G:` en la base. |
| `fsops.py` + `fsops_plan.py` | **Único punto de entrada** para cambiar carpetas de la biblioteca (disco + bdapp). Contrato: `plan_*` (sin efectos) → vista previa → `execute(plan)`. Cada paso se registra en `fs_operations` (`PLANNED → DISK_DONE → COMMITTED`) para `recover()` tras un corte y `undo(grupo)`. Un cerrojo global evita dos operaciones de disco a la vez. Tipos: `MKDIR`, `MOVE_DIR`, `RENAME_DIR`, `RMDIR` (solo deshacer MKDIR), `MERGE_DIR`, `UNMERGE_DIR`. Planes: `plan_mkdir`, `plan_rename_folder`, `plan_move_folder`, `plan_move_account`, `plan_move_accounts` (varias, omite las bloqueadas). |
| `scanner.py` | Sincronización incremental por fecha de carpeta (`dir_mtime_*`). Ámbitos: `ALL`, `CATEGORY`, `ACCOUNT`, `DEEP` y `ACCOUNTS` (lista de cuentas que **siempre se relee**, aunque la carpeta no haya cambiado, para renovar `media_index_state.indexed_at`; lo usa el diálogo de escaneo de Chrome, feat-gui-49). Genera **hallazgos** (`scan_findings`): `NEW_FOLDER`, `MOVED_FOLDER`, `MISSING_FOLDER`, `OWNER_CHANGED`, `USERNAME_DUP`. Reemplaza `media_index` de cada `(cuenta, kind)` que relee. `scan_findings.accept_finding` hace que la app siga al disco. |
| `rules.py` | Reglas de sc1 configurables (`library.*`): carpetas no-cuenta (incluye `.trash`), subcarpetas de medios, extensiones, profundidad. |
| `filenames.py` | Parser de nombres `AAAA-MM-DD HH.MM.SS {media_id}_{owner}{sufijo}.{ext}`. |
| `account_lifecycle.py` | «Eliminada en Instagram»: mover a carpeta `-Deleted`/eliminadas con destino editable; restaurar; sugerir. **Estado según la carpeta donde ya está** (v5.23.0): `find_status_mismatches` / `align_statuses` (`09.DELETED` o `-Deleted` → DELETED, que manda; `05.INACTIVE` o `-Inactive` → INACTIVE; ajustes `library.deleted_folder_rel` / `library.inactive_folder_rel`; no toca el disco ni las marcadas fuera; journal `LABEL`/`INACTIVATE`); lo aplican `LibraryScanner.scan`, `accept_finding` y la vista previa *Corregir estados según carpeta…*. **El estado sigue a la carpeta** tras un `MOVE_DIR` hecho desde la app: `location_kind` (deleted/inactive/normal), `_transition` (reglas: a `-Deleted` → DELETED; a `-Inactive` → INACTIVE; de `-Deleted`/`-Inactive` a normal → estado previo, según el **origen**), `preview_status_changes` (vista previa), `sync_with_location` (aplica; filas `DELETE`/`INACTIVATE`/`RESTORE` en `account_lifecycle`), `affected_accounts(grupo)`; se llama desde `gui/library/fsops_actions._run_plan` y tras deshacer. |
| `account_rename.py` | «Cambió de username»: renombrar la cuenta (misma PK) o fusionarla con otra; reasigna `media_index`; une las filas de un mismo lote (gana la URL completada); si la base falla, deshace el cambio en disco. `plan_remove_leftover` quita del catálogo una cuenta ya fusionada en disco cuya fila quedó. |
| `merge.py` | Fusión de carpetas sin sobrescribir (idéntico → omitir; mismo `media_id` → `_duplicates`; mismo nombre distinto tamaño → sufijo) con manifiesto para deshacer. |
| `owner_groups.py` | Detección y resolución de ids de Instagram repetidos. |
| `folder_suggestions.py` | Sugerencias de carpeta destino (inversas `X ↔ X-Deleted/-Inactive`, hasta 3; crea la hermana si falta) y búsqueda de carpetas por nombre. Usado por `gui/library/folder_picker.pick_folder`. |
| `account_card.py` | Ficha: validar y guardar id, fecha del primer post, notas, favorita. |
| `trash.py` | Papelera: cuarentena (caducidad según `trash.retention_days`), restaurar, vaciar con palabra `ELIMINAR`, `remove_from_catalog` (borra las filas de cuentas purgadas que no estén en un lote), `expired()`. Tabla `trash_items` (se crea sola). |
| `import_bdsc1.py` / `import_cli.py` | Importación única desde `accounts_lite/complete` (simulación + aplicar, con copia de seguridad). |
| `audit*.py` | Auditoría bdapp ↔ bdsc1 ↔ disco (códigos y gravedad; exporta MD/CSV). |
| `compat_lite.py` | Espejo `accounts_lite`: `mirror_to_lite`, `add_to_lite`, `lite_path_from_settings` (respeta `compat.lite.enabled`). |

### 2.2 `renaming/` en detalle

- `files.py`: regex (`^\d{10,}\.(jpg|jpeg|mp4)$` para descargas), listados con `os.listdir` (el **orden importa** para reproducir `sc2`).
- `timeline.py`: asignación de fechas e id de propietario. `TimelineContext(rng, now, forced_user_id, flag_new)`. **El orden de llamadas al generador aleatorio es el de `sc2`**; no reordenar.
- `planner.py`: `process_folder_tree` recursivo; `ConsultProvider` (`DiskConsultProvider` o `IndexConsultProvider`); `RealOps`/`DryOps` → vista previa y ejecución comparten código.
- `consult.py`: proveedor desde `media_index`, `write_through`, `verify_index`, `has_index`, `index_status`.
- `mover.py`: `move_renamed_folder` (semántica sc2: carpeta padre de la cuenta + nombre de la carpeta descargada), `move_folder_to` (destino explícito), `preview_move[_to]`. Fusiona sin sobrescribir; un choque aborta esa cuenta.
- `service.py`: `RenameService(conn).preview(job, seed, now)` / `.run(preview)`. `RenameJob(source_folder, start_now_date, new_accounts, no_duplicated, move_renamed, reference='auto|index|disk', destination='library|staging')`. Estados por cuenta: `RENAMED`, `NEW`, `SKIPPED`, `MOVE_CONFLICT`, `NO_FILES`, `ERROR`, `RENAMED_PENDING_MOVE`, `STAGED`. `move_pending()` mueve lo pendiente. Historial en `rename_runs` / `rename_run_accounts`.
- Cuentas «registradas» = `catalog_accounts.rel_path IS NOT NULL`. Cuenta nueva: se registra (id, fecha de inicio, ruta, carpeta) **solo tras mover con éxito** (o al volcar).
- `settings.py`: `renaming.engine`, `renaming.preview`, `staging.*`, `compat.lite.enabled` (con valores por defecto y tolerancia a base v1).

### 2.3 `staging/`
`StagingService`: `record`, `plan` (NUEVA/FUSIONAR/CONFLICTO/FALTA), `dump` (copia → comprueba tamaño → `os.replace` → borra origen; reanudable; sin sobrescribir), `summary`, `forget_dumped`. Destino recalculado al volcar desde `rel_path`.

---

- **`chrome_scan/` (feat-gui-42, v4.48.0):** `job.py` construye el job `ig-scan-job/1` (sin Tk) y `result.py` valida `ig-scan-result/1` y lo convierte en un `BatchDraft`; `gui/chrome_scan/mixin.py` solo dibuja los diálogos. Contrato y límites en `chrome_scan/MODULE.md`.
- **`userscript/` (feat-gui-43, v4.49.0):** el userscript de Tampermonkey vive en el repo (`userscript/tampermonkey-save-url.js`, reglas en `userscript/CLAUDE.md`). Incluye el **runner de job** (fase 2): máquina de estados en `GM_setValue`, una sola pestaña con carga completa por cuenta, stories primero, posts+reels con corte por media id (BigInt), aborta todo el job ante 429/401/403/checkpoint. Entrada del job y salida del resultado por pegado, o por el **puente HTTP local** (feat-gui-44, v4.50.0): `chrome_scan/bridge.py` (`ThreadingHTTPServer` solo en 127.0.0.1, puerto efímero, token por job en `X-Token`, cuerpo ≤ 5 MB, solo datos, se apaga con el resultado final / Cancelar / a las 12 h; el hilo solo encola eventos y la ventana los lee con `after()`) y el botón «🔌 Conectar» del script (grupo «Automatic» del panel, feat-gui-46) (`GM_xmlhttpRequest` a 127.0.0.1, código de enlace `puerto:token`). **Verificar recientes (feat-gui-45, v4.51.0):** con `recent_check` 24/48 el script sigue escaneando hasta ver N no fijados por grid (posts y Reels) y devuelve en `gaps` los que están en el grid, son `<=` corte y no están en `known_recent_ids`; el importador los trata como URLs (marcadas «recuperadas»). **Modos de velocidad (feat-gui-47, v4.53.0):** `chrome_scan/speed.py` (Intenso/Medio/Moderado; rangos de espera entre cuentas y entre pasos/likes editables en *Configuración > Chrome*, claves `chrome.speed.<modo>.*` y `chrome.speed.default` en `app_settings`); el modo elegido en el diálogo viaja en el job (`options.speed_mode` + los dos rangos). Chrome no configura nada; en un job el script ignora el enfriamiento de stories de «⚙ Story». Ajuste `chrome.confirm_before_save` (Configuración > Chrome, por defecto sí). **Favoritas sin tope (feat-gui-48, v5.1.0):** *Catálogo > Preparar escaneo en Chrome (favoritos)…* hace `plan_job(favorites=True)`; el job (`source.kind = "favorites"`) no tiene el tope de 50: `JobPlan.account_limit` = número de favoritas candidatas, `JobOptions.clamped(limit)` y el script (v3.5.0, `jobNormalizar`) solo levantan el tope con ese `source.kind`. Limitación: el puente caduca a las 12 h; un job más largo acaba en el modal Copiar e importación manual. **Sincronizar solo las desfasadas (feat-gui-49, v5.2.0):** el botón «Sincronizar con disco» del diálogo ya no cierra la modal ni lanza una sincronización de carpeta/completa: `chrome_scan/stale_sync.py` relee en un hilo (conexión propia) solo `plan.stale` con `LibraryScanner.scan(ACCOUNTS, account_ids=…)`, el diálogo deshabilita controles y muestra progreso, rehace el plan (`refresh_plan`) y enseña el resultado (`SyncOutcome`: ok / parcial / falló / detenido) con indicaciones; mientras tanto `_scan_running` bloquea otras sincronizaciones. **Tabla de cuentas y escaneos guardados (feat-gui-50, v5.3.0):** la ventana es `gui/chrome_scan/scan_dialog.py` (`ChromeScanDialog`; filas sin Tk en `gui/chrome_scan/table.py`): lista todas las candidatas con casillas (`JobPlan.chosen`, que sustituye al «primeras N»; tope 50 salvo favoritas), opciones, puente y creación del lote en la misma ventana, sin messagebox durante el escaneo. `chrome_scan/store.py` guarda el escaneo en SQLite al enviarlo (`create_scan_job`, `start_run` con id `<job_id>-rN` y su propio fichero de job), registra cada cuenta **al llegar** (`record_account` desde el `account` del `POST /progress`, script v3.6.0) y el resultado final o parcial (`record_result`; la cuenta interrumpida por 🛑/aborto —`ERROR` + nota «Job detenido/abortado»— vuelve a PENDING, `result.is_interrupted`, también en `plan_import`); la tabla solo se redibuja al terminar/parar. «Crear lote» sale de lo guardado (`stored_scan`, solo cuentas sin lote) y `mark_batch` lo apunta. Con el puente, 🛑 Parar en Chrome hace `POST /result` con `aborted = user_stop` (si llega, el script da su job por terminado y se continúa desde el GUI). *Catálogo > Escaneos de Chrome guardados…* reabre un escaneo con cortes recalculados. «Escaneada recientemente» (`recently_scanned`, `last_scans`: estados distintos de PENDING/ERROR en las últimas `chrome.scanned_hours`): texto azul en catálogo (lista y árbol, tag `scanned`) y tabla, y no se marca por defecto. La lista del catálogo admite selección múltiple (`selectmode=EXTENDED`; `_selected_catalog_usernames` devuelve todas). **Modo scan (feat-gui-52, v5.5.0):** casilla «Modo scan» bajo «Modo fácil» (`gui/chrome_scan/scan_mode.py`: `PreparedAccounts` sin Tk + `ScanModeMixin`; solo sesión, apagada al arrancar). Con ella activa, cada cuenta que se selecciona en el catálogo (lista o árbol; al soltar el ratón o la tecla) se acumula en `scan_prepared` y se pinta de azul (`SCAN_PREPARED_COLOR`; Ctrl+clic sobre una preparada la quita); *Preparar escaneo en Chrome…* usa esas cuentas en vez de la selección. Se desactiva al desmarcarla (confirma si hay cuentas), al cargar un lote distinto de los creados con ellas (`_load_persisted_draft`/`_load_historical_batch`, con aviso) y al terminar de ejecutarse (sin cancelar ni simulacro) un lote creado desde esa ventana (`_scan_mode_register_batch`). **Marcar eliminadas tras el escaneo (feat-gui-54, v5.7.0):** la ventana de escaneo y la de *Importar resultado* ofrecen «Marcar como eliminadas…» sobre las cuentas `NOT_FOUND` (en la tabla, también las filas marcadas con otro fallo; `gui/chrome_scan/table.deletion_targets`). No hay lógica nueva de disco: llaman a `_mark_deleted_for` (diálogo de destino + `AccountLifecycleService`), y después rehacen el plan (la cuenta `DELETED` deja de ser candidata; la fila queda gris, `store.deleted_usernames`).

**Cuentas privadas (feat-gui-51, v5.4.0):** el job lleva `private` (catálogo `is_private`); el script 3.7.0 (`jobPrivadaActiva`: marca o códigos largos > 14) baja en Chrome los posts/reels de id > corte con `media/<id>/info/` + `GM_download` (`<user>/<pk>.<ext>`, `<user>/reels/<pk>.mp4`) y devuelve `private_downloads`; `chrome_scan/private_downloads.record_chrome_downloads` (tras guardar el lote) marca esas URLs COMPLETED con `downloaded_files` y tabla `chrome_downloads` si los archivos existen en la carpeta de trabajo; en la ejecución `AccountOrchestrator._attempt` pasa primero por `HttpFallbackCoordinator.download_private` (URL privada → HTTP, nunca el bot; sin sesión → bot). `media_id_from_url` y `publication_key` decodifican los 11 primeros caracteres de un código largo. Núcleo puro probado con `node userscript/tests/test_pure_core.js`.

## 3. Modelo de datos (bdapp)

Tablas principales (los parches viven en `db/gui_migrations.py`; todos son **aditivos e idempotentes**):

| Grupo | Tablas |
|---|---|
| Lotes y descargas (v2) | `batches`, `batch_accounts`, `batch_urls`, `batch_runs`, `batch_queues`, `batch_queue_items`, `downloaded_files`, `bot_errors`, `duplicate_urls`, tablas de estados (`*_statuses`), `url_sources`, `media_types`, `publication_types` |
| Estado de cuentas (v4.13) | `account_check_runs` (`folder_id`, `folder_rel`, `state` RUNNING/STOPPED/RATE_LIMITED/COMPLETED, `stop_reason`, `total`), `account_check_results` (`run_id`, `account_id`, `username`, `rel_path`, `status` PENDING/AVAILABLE/UNAVAILABLE/UNKNOWN, `http_status`, `detail`, `checked_at`, `source_run_id` = respuesta copiada de otro análisis reciente, ver `accountcheck.reuse_hours` en `app_settings`, 48 h por defecto); creadas por `account_status/schema.py`; `rel_path` es donde estaba la cuenta al analizar y «movida» se deduce de la ruta actual del catálogo |
| Catálogo | `catalog_accounts` (`username`, `instagram_user_id`, `folder_id`, `status_id`, `is_favorite`, `start_init_date`, `rel_path`, contadores, `last_media_at`, `disk_state`, `scan_state`, `dir_mtime_*`, `notes`, `is_private` (cuenta privada de Instagram; columna añadida en caliente como `notes`), `previous_rel_path`, `deleted_at`, `legacy_lite_id`), `catalog_folders` (`rel_path`, `kind`), `catalog_account_statuses` (ENABLED, INACTIVE, DISABLED, CHANGED, ARCHIVED, DELETED), `account_usernames`, `account_lifecycle`, `owner_dup_ignored`, `path_roots` (`LIBRARY`, `WORKING`, `TELEGRAM_DESKTOP`, `FINAL_BASE`) |
| Cuarentena (v4.46.0) | `quarantine_entries` (una `ACTIVE` por cuenta; estados ACTIVE/RELEASED/DELETED/HANDED_OVER; `disk_state` PENDING_MOVE/IN_QUARANTINE/RETURNED/TRASHED; caso A sin descargas, B con descargas), `quarantine_urls`, `quarantine_events`; estado de cuenta de lote `QUARANTINED`, error interno `ACCOUNT_QUARANTINED`, `trash_items.quarantine_entry_id`. Esquema en `quarantine/schema.py` |
| Disco | `fs_operations` (diario), `scan_runs`, `scan_findings`, `library_import_issues`, `trash_items` |
| Ajustes del feed (v5.15.0) | `app_settings`: `chrome.feed.stories/posts/new_accounts/skip_seen_stories` (últimos límites usados) y `no_news_presses`/`max_steps`/`wait_new_s` (*Configuración > Chrome*) |
| Cuentas candidatas del feed (v5.12.0) | `feed_candidate_accounts` (`username` único, `status` NEW/APPROVED/DISMISSED, `times_seen`, `example_shortcode/url`, `follow_seen`, `first/last_seen_at`, `first/last_run_job_id`): «posibles cuentas a seguir» del escaneo del feed «Para ti» (`chrome_scan/feed.py`, feat-gui-59; se crea con `ensure_chrome_scan_schema`) |
| Candidatas del feed (v5.18.0) | `feed_candidate_accounts`: estado `NEW`/`APPROVED`/`DISMISSED`/`RENAMED` y `origin` (`UNKNOWN` = no está en el catálogo; `CATALOG` = está pero no se controla: borrada/inactiva/cuarentena, puede haber vuelto). `ensure_chrome_scan_schema` reconstruye la tabla antigua. Pistas de renombrado: `feed.candidate_hint` (solo datos locales; el owner id no viene en el feed y exigiría HTTP; feat-gui-65) |
| Lote de cuentas nuevas (v5.22.0) | `feed_candidate_accounts.batch_id`/`batch_name` (se añaden solas): el lote al que fue la candidata; una `NEW` pasa a `APPROVED` y sale de *Pendientes* (no hay estado `ADDED`: evita reconstruir la tabla). Cada cuenta del lote es un `AccountDraft` `is_new_account` (`owner_id`, `start_init_date` = primer post, `destination_path` = carpeta contenedora, p. ej. `G:\4K Stogram\02.NEWS`, como el campo *Ruta* de «New account») y `save_batch_draft` la registra en el catálogo |
| Escaneo de cuentas nuevas (v5.20.0) | `chrome_newscan_runs` (`job_id` PK, `started_at`, `finished_at`, `aborted`, `accounts_planned`, `plan_json`) y `chrome_newscan_accounts` (`job_id`, `username`, `status`, `owner_id`, `first_post_date`, `path`, contadores `posts`/`reels`/`highlights`, `account_json` = la entrada normalizada; única por `(job_id, username)`: reescanear reemplaza). Contratos `ig-newscan-job/1` → `ig-newscan-result/1` en `chrome_scan/newaccounts.py`; se crean solas con `ensure_chrome_scan_schema` |
| Informes del feed (v5.17.0) | `feed_reports` (`job_id`, `created_at`, `stopped_by`, `aborted`, `steps`, `result_json` = el `ig-feed-result/1` crudo para repetir «Preparar lote») y `feed_report_rows` (`report_id`, `position`, `kind` story/post, `username`, `shortcode`, `verdict`, `count`): todo lo que el feed mostró hasta el corte y su veredicto (`chrome_scan/feed_report.py`, feat-gui-64; se crean con `ensure_chrome_scan_schema`). El estado de candidata se lee en vivo de `feed_candidate_accounts` |
| Descargas de Chrome (v5.4.0) | `chrome_downloads` (`url_job_id` PK, `files_count`, `downloaded_at`): URLs de cuentas privadas que bajó Chrome (como `http_downloads`; se crea sola, solo base v2). Esquema en `chrome_scan/private_downloads.py` |
| Escaneos de Chrome (v5.3.0) | `chrome_scan_jobs` (`job_id` del primer envío, `source_kind/path`, `state` PREPARED/RUNNING/STOPPED/FINISHED, `runs`, `options_json`), `chrome_scan_job_accounts` (una fila por cuenta candidata: `selected`, `status` PENDING o el del resultado, `run_job_id`, `scanned_at`, `stories_downloaded/skipped`, `urls_post/urls_reel` nuevas, `on_disk`, `notes`, `result_json` = la entrada del `ig-scan-result/1`, `batch_id/batch_name`), `chrome_scan_runs` (cada envío: `run_job_id` = `<job_id>` o `<job_id>-rN`, `mode` bridge/clipboard, `aborted`). Esquema en `chrome_scan/schema.py` |
| Índice | `media_index`, `media_index_state` |
| Renombrado | `rename_runs`, `rename_run_accounts` (incluye columnas de pendiente: `manual_path`, `destination`, `account_id`, `spec`, `resolved`) |
| Almacén | `staged_accounts`, `dump_runs` |
| Instancias / intercambio | `instances`, `exchange_publications`, `exchange_imports` |
| Ajustes | `app_settings(key, value, value_type, updated_at)` |

`disk_state`: `PRESENT`, `MISSING`, `TRASHED`, `UNKNOWN`. `media_index.kind`: 0 raíz, 1 reels, 2 story, 3 highlights; `ext`: 0 jpg, 1 jpeg, 2 mp4; `taken_at`: fecha del nombre como segundos naive.
Cambiar el esquema: añade el parche en `gui_migrations.py` (`CREATE TABLE IF NOT EXISTS` / `_add_column_if_missing`) y comprueba que una base antigua se actualiza. Se hace copia de seguridad antes de la migración de biblioteca v3.

### Intercambio: revisiones del paquete (v4.41.0, feat-gui-38)

Un package publicado crece **en el sitio**: `manifest.json` lleva `revision` (1, 2…), cada entrada de `files[]` añadida después lleva `rev` y cada cuenta actualizada `updated_revision`. `publish_update.update_published_package` copia primero los ficheros y reescribe el manifiesto **al final** (atómico), así MAIN nunca ve un manifiesto sin sus ficheros. `exchange_publications.revision` y `exchange_imports.revision/batch_ids` (columnas aditivas, `_patch_library_schema`) dicen qué revisión hay en cada lado; `import_package` con `revision > importada` aplica solo la diferencia (verifica y copia solo las cuentas con `updated_revision` nuevo, actualiza las URLs de esas cuentas en el lote importado, las deja en *Por renombrar* y no repite los ficheros de revisiones previas). Un paquete sin `revision` vale 1. Limitaciones: la actualización se aplica al lote que se importó (necesita `exchange_imports.batch_ids` o el `imported.json`); no se puede actualizar un paquete borrado de la compartida ni uno que MAIN importó bajo otro nombre sin esos datos.

### Claves de `app_settings`

| Clave | Para qué |
|---|---|
| `ui.*` | Idioma, tema, vista del catálogo, colores, posición de ventana, paneles visibles |
| `processing.stories_first` | Barridas de stories. Orden (v4.3.0): stories por prioridad y luego orden del lote (máx. 2 reintentos por story, `STORY_MAX_RETRIES`); resto de menor a mayor número de URLs pendientes (empate: más reels, menos posts, cuenta no nueva, orden del lote). Lógica en `processing_policy.stories_sweep_accounts` / `non_story_sweep_accounts`; prioridad y «cuenta nueva» se leen de `batch_accounts` (`load_account_order_info`) |
| `run.*` (v4.7.0) | Ajustes de ejecución (`orchestration/run_settings.py`, pestaña *Ejecución*): reintentos, bot/descargas, vigilante, enlace grande, comprobación de Instagram, Telethon, telemetría. Precedencia GUI > `.env` > defecto; solo se guardan las diferencias; `RunSettings.apply_to(Settings)` los aplica al arrancar `run_continue`/`--run`. La base v1 los ignora |
| `notify.*` | Aviso al terminar lote / error del bot. `notify.bot_token` + `notify.bot_chat_id` (v4.27.0): si ambos están rellenos se envía por la Bot API (suena en el móvil); si no, por Telethon al `notify.target` (a «me» nunca suena). El token vive solo en SQLite `data/` (no se commitea ni se loguea). |
| `stories.inbox_path`, `stories.accounts_db_path` | Stories Inbox y ruta de `accounts_lite` (usada por el espejo) |
| `retention.downloaded_files` | Retención de la tabla de ficheros |
| `compat.lite.enabled` | Mantener actualizado `accounts_lite` (1/0) |
| `library.deleted_folder_rel`, `library.deleted_keep_group`, `library.*` (reglas) | Carpeta de eliminadas y reglas del escáner |
| `renaming.engine` (`integrated`/`legacy_sc2`), `renaming.preview` | Motor y vista previa |
| `trash.retention_days` | Días de retención de la papelera (0 = sin límite) |
| `run.quarantine.*`, `library.quarantine_folder_rel` | Cuarentena: automática, URLs para comprobar antes (30), errores seguidos (3), lista de errores, cuenta de control; carpeta (`07.QUARANTINE`, sin ajuste en la GUI) |
| `staging.root`, `staging.after_rename` (`ASK`/`STAGING`/`LIBRARY`) | Almacén |
| `chrome.speed.*`, `chrome.confirm_before_save`, `chrome.scanned_highlight`, `chrome.scanned_hours` (12), `ui.color_scanned_fg` (`#1565c0`) | Escaneo de Chrome (*Configuración > Chrome*): modos de velocidad, confirmar antes de guardar el lote y «escaneada recientemente» (resaltado, horas, color del texto en catálogo y tabla; v5.3.0) |

---

## 4. Invariantes y reglas de diseño (no romper)

- **Regla de renombrado (v4.30.0):** ningún archivo descargado que solo tenga media id (`{id}.ext`) pasa al destino (`G:`/almacén) sin que el usuario lo haya aceptado o permitido. La app ofrece modales (fecha de inicio por carpeta, «solo mover» con confirmación) para decidir; si no hay decisión, la carpeta no se mueve (`NEEDS_DECISION`).

1. **bdapp es la fuente de verdad.** Nada se lee de `accounts_lite` para decidir; el espejo es solo de salida y se puede apagar.
2. **Toda operación sobre carpetas de la biblioteca pasa por `FsOperationService`** (plan → vista previa → ejecutar, con diario y deshacer). Excepciones documentadas: renombrado/mover de descargas (`renaming/`), volcado (`staging/`) papelera (`trash.py`) y las carpetas de cuarentena (`quarantine/disk.py`: nunca sobrescribe y el escáner no entra en `07.QUARANTINE`), que tienen su propia lógica de seguridad.
3. **Nunca sobrescribir.** Choques de nombre → conflicto o sufijo, nunca reemplazo.
4. **Rutas relativas** a `LIBRARY` en la base. La letra de unidad cambia sin migrar nada.
5. **Una cuenta = una PK.** Renombrar el username no cambia el id; el índice usa `account_id`.
6. **Vista previa = ejecución**: mismo código (`DryOps`/`RealOps`), misma semilla y reloj.
7. **Sin `G:`** las acciones de disco se desactivan o avisan; renombrar sigue funcionando con el índice.
8. **No se escribe en la base v1 desde la GUI.**
9. **No commitear** `.env`, `*.session*`, bases SQLite reales, secretos.
10. Cada cambio actualiza **CHANGELOG, manual de usuario, tutorial (si v3 en curso), MODULE.md y este documento** (ver `CLAUDE.md`).

---

## 5. Flujos principales

| Flujo | Recorrido |
|---|---|
| **Descargar un lote** | Editor → *Registrar lote* → *Ejecutar* → orquestador envía URLs al bot (Telethon) → watcher detecta ficheros → mueve a `WORKING\usuario\…` → reporte. |
| **Renombrar** | *Lote → Renombrar* → modal → `RenameService.preview` (árbol, semilla) → `run` en hilo con su propia conexión → mueve a `G:` o al almacén o deja pendiente → refresca contadores/índice (`LibraryScanner.scan(ACCOUNT)` o escritura inmediata en el índice). |
| **Sin G:** | `reference=index` + `RENAMED_PENDING_MOVE` → `Mover renombradas pendientes…` al volver `G:`. |
| **Almacén** | `destination=staging` → `staged_accounts` → `Pendiente de volcar a G:…` → `StagingService.dump`. |
| **Sincronizar** | `LibraryScanner` → hallazgos → *Aceptar/Ignorar*. |
| **Mover/renombrar carpetas, arrastrar** | `FsOperationService.plan_*` → `confirm_plan` (modal) → `execute` → `_after_fsops_change` (espejo lite, recarga del catálogo). |
| **Preview** | `library/last_media.py` (`list_media` ordena por fecha del nombre, si no hay por mtime; `find_last_media` = el último; navegación `<`/`>`/←/→ desde v4.33.0) + `gui/library/media_preview.py` (modal; disco y decodificación en hilos). Dependencias nuevas: `pillow`, `opencv-python-headless`. v4.32.0. |
| **Instancias** | `exchange`: `publish` (paquete + manifiesto en la compartida) → `pull`/`result_import` en el PC principal. Desde v4.31.0 la auto-publicación exige `pendientes ≤ exchange.auto_publish_max_pending` (def. 10; pendiente = URL que no está `COMPLETED` ni `FAILED_FINAL`; `publish.split_by_pending`). Un lote ya `PUBLISHED` no se republica (`unpublished_batches`); para reabrirlo, SQL en `inst_sync/sql/`. |

---

## 6. Cómo añadir cosas (recetas)

**Una opción de menú / menú contextual:** crea el método en un *mixin* de `gui/` (o en el existente), regístralo en `gui/chrome/menubar.py` y/o en el menú contextual de `gui/catalog/panel.py`; añade las claves en **`gui/shared/locales/es.json` y `en.json`** (no en `gui/locales`); añade el mixin a la lista de `gui/shell/app.py`; documenta en `docs/manual-usuario.md`.
**Una operación de disco sobre la biblioteca:** añade un `plan_*` en `fsops.py` (con `Conflict`s) y, si necesita un tipo nuevo, en `fsops_plan.OpType` + `_disk`/`_apply_db`/`undo`; muéstralo con `gui/library/plan_dialog.confirm_plan`.
**Una tabla o columna:** parche aditivo en `db/gui_migrations.py` + test con una base antigua.
**Un ajuste:** `write_setting`/`_value` (`renaming/settings.py` o `gui/settings/dialog.py`), tolerando base v1.
**Ventanas:** cualquier `tk.Toplevel` se centra solo en el monitor de la ventana principal (`gui/shared/window_position.install_auto_centering`, instalado en `gui/shell/app.py`); no hace falta código por diálogo. Las ventanas sin borde (`overrideredirect`) no se mueven.
**Colores del catálogo:** `gui/catalog/colors.py` (*Eliminada* comparte el color de *Disabled*).
**Tareas largas en la GUI:** hilo con su propia conexión (`connect(settings.sqlite_gui_db_path)`), cola `queue.Queue` + `root.after` para el progreso; nunca tocar Tk desde el hilo.

---

## 7. Pruebas

- `python -m pytest -q` (≈530 pruebas, ~25 s). `tests/filesystem/test_file_watcher.py::test_watch_downloaded_files_returns_new_stable_files` es **intermitente** (tiempos): repetir antes de investigar.
- `tests/renaming/test_parity_sc2.py` carga `sc2` desde `D:\Archivos\Scripts\IG\ManualRenameFiles` y se **omite** si no está.
- Usar SQLite temporal (`init_gui_database(tmp)`), bibliotecas falsas en `tmp_path`, nada de Telegram real.
- Pruebas de GUI: instanciar `InstagramOrchestratorApp` con una copia de la base y parchear `messagebox`/`confirm_plan`.
- Versión: al subir de versión actualizar `src/ig_orchestrator/__init__.py`, `pyproject.toml` y los asserts de `tests/test_package_smoke.py`.

### Trampas conocidas (Windows)
- Los *heredocs* de Bash corrompen barras invertidas: escribir scripts con la herramienta de ficheros o usar `Edit`.
- Salida de consola cp1252: usar `PYTHONIOENCODING=utf-8` al imprimir Unicode.
- `catalog_accounts` solo admite una fila por `rel_path` (índice único).
- `parse_instagram_filename` (sc1) exige separador (`_`, `-` o espacio) tras el owner; `parse_media_name` (índice) es más permisivo: nombres como `…_5000(1).jpg` entran al índice pero no al escáner.

---

## 8. Limitaciones conocidas y pendiente

| Tema | Estado |
|---|---|
| Visor multimedia (v5.43.0) | Convertir (`media_viewer/convert.py`): imagen a JPEG con Pillow y vídeo a MP4 con `ffmpeg` del PATH (opcional; primero `-c copy`, si falla libx264/aac). `produce` corre en un hilo y escribe solo en la carpeta del diario; `commit` corre en el hilo de la base: original a la papelera del visor (sin descarte y sin podar carpetas) y el nuevo a su sitio, con la fecha del original. Deshacer: el convertido a la papelera y el original de vuelta. Varios ficheros a la vez (`plan_batch` / `execute_batch` / `undo_batch`): un solo manifiesto y un solo deshacer; cada fichero se vuelve a comprobar antes de moverlo, un nombre que existe ahora cuenta como ocupado aunque su fichero también se vaya a renombrar (sin cadenas ni intercambios) y lo que no se puede deshacer queda en el manifiesto para reintentarlo. Ficheros (F4, `media_viewer/file_ops.py`, `FileRenamer`): renombrar un fichero sin pasar por `FsOperationService` (solo entiende carpetas), con diario propio: un `manifest.json` por operación escrito antes de tocar el disco, en `.trash\ops` (biblioteca) o `.visor_ops` (junto a Descargas). Rutas relativas a la raíz. Nunca sobrescribe (Descargas: se omite; biblioteca: sufijo). Guardas: ejecución (`.ig_biblioteca`; raíz de Descargas), ficheros de menos de 30 s y parciales. Después se olvidan los hashes de las dos rutas y se reindexa la cuenta; `media_discarded` no cambia. Operaciones en la biblioteca (F3, `media_viewer/library_move.py`): el visor no mueve nada por su cuenta; pide un plan a `FsOperationService` (`plan_mkdir`, luego `plan_move_*`), lo muestra en `ui/plan_dialog.py` y lo ejecuta con el mismo servicio (diario `fs_operations`, filas de `catalog_folders` / `catalog_accounts`, espejo `accounts_lite`). El estado según carpeta (`-Inactive` / `-Deleted`) lo aplica `AccountLifecycleService` (`preview_status_changes` / `sync_with_location`). `media_index` no guarda ruta (va por cuenta): no hay que tocarlo al mover. «Mover a…» (v5.37.0): `plan_move_account` o `plan_move_folder`; una carpeta de primer nivel (categoría) no se mueve (`IS_ROOT`) y un nombre repetido en el destino es conflicto, sin sufijo. Al mover se olvidan los hashes de `media_hashes.sqlite` de lo que se va (`HashStore.forget_under`; por prefijo de ruta) y, al deshacer, los del destino. Mover varias (v5.38.0, `plan_move_many`): cuentas y carpetas juntas en un solo plan y un solo deshacer; lo que va dentro de otra carpeta seleccionada viaja con ella, lo que no se puede mover (categorías, no catalogado, nombre repetido en el destino) se omite con una nota que no bloquea el resto, y si no queda nada, `NOTHING_TO_DO` bloquea. Arrastrar y soltar (v5.39.0, `ui/dragdrop.py`): el centro y el árbol arrastran rutas (MIME propio `application/x-ig-viewer-paths`; solo carpetas) y `DropTree` solo acepta soltar sobre una carpeta del catálogo (`LibraryMover.is_destination`, lectura sin registrar nada; no cuentas, agrupaciones ni Descargas, ni la propia carpeta ni lo que tiene dentro); el veredicto se pide una vez por carpeta en cada arrastre. Soltar no mueve nada: emite `dropped`, y la ventana (tras terminar el arrastre, con `QTimer.singleShot(0)`) hace el mismo plan, vista previa y confirmación que «Mover a…». El arrastre real con el ratón no se ha probado (los tests envían los eventos de Qt directamente). Mover una carpeta no vacía las carpetas contenedoras que se quedan sin cuentas se conservan (la regla de carpetas vacías no las toca). No se opera si `execution_running` de la marca `.ig_biblioteca` o la biblioteca no está montada; antes de ejecutar se suelta lo abierto en la vista grande. Deshacer (`Ctrl+Z`) usa `fs.undo` + `restore_after_undo`, igual que el historial de la app. Duplicados por contenido (`media_viewer/content.py`): tamaño → hash de los primeros 64 KB → hash entero (blake2b, 2 hilos), con los hashes en `data/media_hashes.sqlite` (ruta absoluta, tamaño, fecha; caché regenerable, fuera de git y de `inst_sync`; mover una carpeta los recalcula; borrar un duplicado olvida sus filas). En `G:` real: una cuenta de 6.657 ficheros (223 con tamaño repetido) tardó 7 s y la 2.ª pasada 0,1 s; la biblioteca entera tiene 574.750 ficheros con tamaño repetido (de 35 GB a 278 GB por leer): del orden de horas, por partes. Duplicados (`media_viewer/duplicates.py`): borran con `TrashService` / `LibraryTrash` tras `review` (comprueba en disco la copia que se queda); las copias que se quedan van en `kept` y no se anotan como descartadas. El borrado y el deshacer corren en el hilo de la interfaz (8.000 ficheros en disco local: 18 s y 12 s; en `G:` sin medir); foto y vídeo nunca van en el mismo grupo (comparten media id la portada y el vídeo). En la biblioteca solo recorre las cuentas del catálogo. Con la biblioteca entera (~1,13 millones de ficheros): ~30 s de lectura, ~20 s de agrupado por media id y ~60 s por tamaño (515.000 elementos en la lista; la ventana se detiene ~4 s al mostrarlos). En la biblioteca solo se borran ficheros (papelera `.trash\files`, fuera de `FsOperationService`: tiene su propio manifiesto y deshacer). Las carpetas vacías y la ficha sí pasan por `FsOperationService` (`library/prune.py`; v5.32.0) y no hay vigilancia de la biblioteca (tecla F5). La marca `.ig_biblioteca` (junto a Descargas) impide borrar mientras la app mueve carpetas; la sincronización con el disco no la pone. El árbol de la biblioteca y las cuentas que recorre «Mostrar solo» salen del catálogo (contadores del último escaneo) y los ficheros, del disco. Con la biblioteca entera (~550.000 posts) usa ~1,1 GB; reordenar tarda ~1 s. La rejilla coloca por lotes y añade en bloques crecientes: no volver a `IconMode` ni rehacer el modelo por tanda. Lo que sigue vale para Descargas: Borra a la papelera `.papelera_visor` (junto a ella) y anota en `media_discarded` (base de la GUI), que el escaneo y el importador suman al leer (`chrome_scan/discards.py`; nunca a `media_index`) y que, si vuelve a descargarse, va a la papelera (`media_viewer/arrivals.py`). Las marcas no viajan entre instancias; con una carpeta de trabajo propia por cuenta, su papelera queda junto a esa carpeta y el visor no la lista; las stories del buzón manual no se filtran. Durante una ejecución (marca en `.ig_ejecuciones`, `filesystem/run_lock.py`) la raíz es de solo lectura y no se quitan carpetas de cuenta. Mientras lee un fichero (un instante), un lote no puede moverlo. Los vídeos se cargan enteros en memoria. |
| PR `v3/integration` → `master` | Abierto al cerrar la serie (v3.26.0). |
| «Eliminar carpeta vacía» | Hecho en v3.16 (`plan_delete_empty_folder`). |
| inst_sync (v4.18.0; dos partes desde v4.18.1) | `inst_sync/` (fuera del paquete). Parte 1 `empujar.bat` (en el PC principal, `sync.py --empujar`, destino en `destino.txt`): espeja por red `src`, `tools`, `inst_sync`, `pyproject.toml` y `requirements.txt` hacia la instancia y avisa si hace falta la parte 2 (sin tocar su Python ni su base). Parte 2 `sincronizar.bat` (en la instancia): `pip`, `sql/*.sql` y migraciones; los SQL no se ejecutan por red porque la base usa WAL. Nunca toca `.env`, `data`, `logs`, `reports`, `config`, `.venv` ni sesiones. El estado (hash de requirements, SQL aplicados, versión) vive en `inst_sync/estado.json` de la instancia. No probado en `inst1` real; el batch debe estar detenido (se pregunta, no se detecta). |
| Renew (v4.17.0) | Solo probado con bibliotecas temporales. Renombra **en sitio** ficheros de `G:` (irreversible; probar con una copia). Necesita `G:` accesible (no usa el índice) y el Owner Id en el catálogo. Los ficheros ya renombrados de la carpeta no se usan como referencia: los solo-id se reparten entre el primer post y la fecha del lote. Se guarda sin columna nueva (`is_new_account=0` + `rename_start_init_date`, sin owner/ruta) y se infiere al recargar. |
| Cuarentena (v4.46.0) | La existencia se deduce de la página pública del perfil sin sesión: Instagram puede cambiarla o limitarla (entonces el resultado es dudoso y no se actúa). El cambio de username no se detecta solo. La revisión es manual. El tratamiento específico de los casos A y B queda para otro feat (el dato ya se guarda). La base v1/CLI no tiene cuarentena. Los movimientos de carpetas de cuarentena no están en el diario de `fs_operations` (no tienen *Deshacer*; se revierten con *Sacar de cuarentena* o la papelera). No probado con Instagram, `G:` ni dos instancias reales. |
| Descarga HTTP / bot caído (v4.20.0) | `http_fallback/` (ver su `CLAUDE.md`). Usa un endpoint privado de Instagram: puede cambiar sin aviso, la cuenta de la sesión puede limitarse y la cookie se guarda en claro en `app_settings` (base local). Solo posts y reels. Los contadores viven en memoria (se pierden al reanudar). **Estado del bot (v4.30.1):** `http_fallback/bot_health.py` (UP/SUSPECT/DOWN) y compuerta en `UrlJobProcessor.process` (DOWN no envía; solo la comprobación del coordinador, `health.checking()`). En la BD v2, `url_jobs.last_error_type` es FK a `bot_errors`: todo código que escribe el código debe tener fila (códigos internos con `is_active=0`; `lookups.optional_id_for` avisa si falta; test que recorre los `last_error_type="…"`). Solo probado contra Instagram real en la POC; bot caído, franja nocturna y 429 solo con simulados. Un 403 en el CDN se trata como URL caducada (se pide la info otra vez). |
| Bot sin respuesta (v4.16.0) | Solo probado con un bot simulado. La atribución de respuestas desordenadas usa `reply_to`; sin él, los mensajes se asignan a la URL más antigua. El modo espera no tiene límite de tiempo (se sale con Pausar/Detener); una URL muda de hace más de 5 min ya no cuenta como sospecha. |
| Probar con `G:` real | Renombrado sin `G:`, almacén/volcado, publicar/importar con inst1 y papelera **solo probados con copias/datos sintéticos**. |
| Fusión genérica carpeta↔carpeta | **Descartada** por riesgo (reasignar cuentas de grupos fusionados); solo existe la fusión de cuentas (feat 7). |
| Papelera | Hecho en v3.16: retención configurable (avisa, nunca borra sola) y «quitar también del catálogo». |
| Almacén | Solo estructura `by_target`; segundo renombrado de una cuenta nueva ya almacenada queda sin ruta hasta volcar. Indicador en la barra de estado hecho en v3.16. |
| Auditoría | `INDEX_STALE`/`INDEX_MISSING` hechos en v3.16. |
| Arrastrar y soltar | Probado por llamada directa al manejador, no con ratón. |
| `compareProcess` de sc2 | Aparcado (feat propio si se quiere). |

---

## 9. Dónde mirar cada cosa

| Pregunta | Documento |
|---|---|
| ¿Qué hace esta opción/menú/botón? ¿Qué abre? | `docs/manual-usuario.md` |
| ¿Cómo uso/pruebo el feat X? | `docs/tutorial-v5.md` (serie v5) o `docs/tutorial-v3.md` (v3/v4) |
| ¿Qué cambió y cuándo? ¿Qué se probó? | `CHANGELOG.md` |
| ¿Por qué se diseñó así / qué se decidió y qué no se hizo? | `tasks/done/v3/feat-*.md` (sección «Resultado de la implementación») y `docs/v3-status.md`, `docs/plan-v3-features.md` |
| ¿Cómo está organizado el código y la base? | este documento + `MODULE.md` de cada paquete + `docs/modularizacion_v2.md` |
| Reglas de trabajo y comandos | `CLAUDE.md` (globales) y `CLAUDE.md` del paquete (por área); `Agents.md` para otras IAs |
| Plan inicial del proyecto | `tasks/done/PLAN.md` (histórico) |
