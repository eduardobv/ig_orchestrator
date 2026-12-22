# Módulo: `exchange`

Trae carpetas de cuenta que otra instancia dejó en una carpeta compartida hacia `WORKING_FOLDER`. Sin dependencias de Tk.

## Archivos

- `inbox_scan.py` — `scan_exchange(root, stable_seconds=)` → `ExchangeFolder` (ficheros, bytes, `newest_mtime`, `is_stable`); ignora `*.part`; `long_path()` para rutas largas.
- `pull.py` — `plan_pull(folders, dest_root, policy, keep_source=)` y `execute_pull(plan, progress=, cancel_event=)`.
  Por fichero: `COPY`, `SKIP_IDENTICAL` (mismo nombre y tamaño) o `COPY_SUFFIXED` (`_1`, `_2`). Copia a `*.part`, verifica tamaño, `os.replace`, borra origen si es «mover».
- `compare.py` — `compare_with_batch` (recibidas/faltantes/sobrantes, sin mayúsculas), `list_recent_batches`, `probe_path` (existe/escritura/espacio libre con timeout).
- Descartados (feat-uc4-9): lo que `execute_pull` crea (`pull.copied_files`) pasa por `media_viewer.arrivals.sweep_files`, en `result_import` (antes de cualquier salida por error) y en el pull de la GUI.
- `discard_sync.py` (feat-uc4-10) — `build_snapshot` / `send_discards` (solo `MAIN`, a cada `WORKER` con `exchange_path`, `.tmp` + `os.replace`) y `incoming_discards` (vista previa) / `apply_discards`. Lista completa, no cambios: aplicar = sustituir las filas `remote` de ese emisor; al desaparecer una se borran también sus `arrived`. Ventana: `gui/exchange/discards_dialog.py`. `auto_sync` (feat-uc4-11, nunca lanza): `MAIN` envía solo si cambió; el resto aplica. La GUI lo llama en un hilo (`_auto_discards`), `cli/main.py` con `send=False`.
- `scan_state.py` (feat-uc4-12) — mismo patrón que `discard_sync.py`: `build_snapshot` / `send_scan_state` (solo `MAIN`) e `incoming_scan_state` / `apply_scan_state` (tabla `remote_scan_state`, `db/remote_scan_state.py`); `auto_scan_state` nunca lanza. Corte = el de `plan_job` de quien envía. Aplica solo lo más nuevo; no crea cuentas ni toca `media_index`. Ventana: `gui/exchange/scan_state_dialog.py` (reutiliza `_open_sync_window`).
- `loose_stories.py` (feat-uc4-14) — stories de `<cuenta>/story/` que no lleva ningún lote; solo en instancias no `MAIN`. `publish_batches` las añade siempre (con `_LOCK`; `batch_ids` puede ir vacío). La GUI publica también al terminar un escaneo (`_auto_publish_after_run([])`).

## Paquetes (feat 6)

- `manifest.py` — formato `ig_orchestrator.batch_result` `format_version "1"`, `min_reader_version "3.6.0"`. `build_manifest` (lotes, cuentas, URLs con estado/error real, ficheros con tamaño), `write_manifest` (tmp + `os.replace`, **último** en escribirse), `read_package`/`scan_packages` (`problem` explica por qué no es importable: incompleto, versión…).
- `publish.py` — `publish_batches(conn, batch_ids, working, exchange_root, instance=, mode=MOVE|COPY)`: copia verificada a `<paquete>.partial`, manifiesto, **renombra** la carpeta, y solo entonces (MOVE) borra el origen. Registra `exchange_publications`. `unpublished_batches` evita publicar dos veces. `pending_url_counts` / `split_by_pending` (v4.31.0): la auto-publicación solo publica lotes con ≤ `exchange.auto_publish_max_pending` URLs pendientes (def. 10; no cuentan `COMPLETED` ni `FAILED_FINAL`); `PackageInfo.pending_urls` lo muestra el pull. Ajustes: `exchange.auto_publish`, `exchange.publish_mode` (la auto-publicación exige instancia local `WORKER`).
- `result_import.py` — `import_package`: valida versión, verifica tamaños de `files[]`, copia a `WORKING` con `plan_pull/execute_pull`, crea o completa el lote (adjunta si existe como DRAFT/IMPORTED; si existe terminado crea `<lote>_<instancia>`), resuelve cuentas por `instagram_user_id` (si varias lo comparten: mismo username, luego no eliminada/archivada) y luego username, crea `batch_urls` con los estados reales y **un** `batch_runs` («Imported from …»). Idempotente por `package_id` (`exchange_imports`, `imported.json`).

- `publish_update.py` (v4.41.0, feat-gui-38) — `find_published_package(conn, batch_id)` y `update_published_package(...)`: agrega a un package ya publicado los ficheros nuevos de una cuenta (copia verificada, `manifest.json` reescrito al final con `revision` + 1, `rev` por fichero y `updated_revision` por cuenta); `result_import._import_update` importa solo esa diferencia. `package_filters` ya cuenta un paquete actualizado como «nuevo» y no lo limpia.
- `package_filters.py` (v4.39.0, feat-gui-36) — `imported_package_ids`, `is_package_imported` (`imported.json` o `exchange_imports`), `filter_new_packages` (casilla «Solo nuevos»), `plan_cleanup` (importados sin datos = borrables; con datos = se respetan) y `remove_packages` (solo carpetas con `manifest.json`, nunca `.partial`). Toca el disco de la compartida: llamar desde un hilo de trabajo.

## Reglas

- Cancelar deja el origen intacto para lo no procesado y sin `.part` en destino; los `.part` huérfanos se limpian en el siguiente intento.
- Una carpeta «en uso» = algún fichero modificado hace menos de `DOWNLOAD_STABLE_SECONDS × 3`.
- El registro de instancias vive en `db/instances_repository.py` (tabla `instances`); UI en `gui/settings/instances_tab.py` y `gui/exchange/pull_dialog.py`.

## Tests

`tests/exchange/test_pull.py`, `tests/exchange/test_package_filters.py`, `tests/gui/test_pull_dialog.py`, `tests/gui/test_pull_rename.py`.

## Cuarentena (v4.46.0, feat-uc2-33)
`manifest.py` añade `status` por cuenta y la sección `quarantine` (solo entonces `min_reader_version` 4.46.0); `result_import.py` la importa como cuarentena y avisa; `publish.py` la entrega a MAIN (`HANDED_OVER`). Estado importado: sin pendientes y con descargas → `COMPLETED`.

`downloaded.py` (feat-uc4-15): la instancia WORKER envía `downloaded_<inst>.json` (completados en 30 días) y `MAIN` lo guarda en `remote_downloaded` (`db/remote_downloaded.py`).
