# feat-uc2-42 · Nueva carpeta en la biblioteca desde el visor (v5.36.0)

## Objetivo
Primer feat de F3 (mover carpetas y cuentas): la base común (plan, vista previa, guardas, deshacer) con la operación más segura, crear una carpeta vacía.

## Resultado de la implementación
* `media_viewer/library_move.py` (`LibraryMover`, sin Qt): identifica carpeta o cuenta del catálogo por ruta, `plan_new_folder` (`FsOperationService.plan_mkdir`), `execute` (diario, `sync_with_location`, espejo `accounts_lite`), `undo` (`fs.undo` + `restore_after_undo`) y guardas (`BUSY` con la marca `.ig_biblioteca`, `OFFLINE`).
* `ui/plan_dialog.py`: vista previa (pasos, conflictos en rojo, cambios de estado). *Ejecutar* se desactiva si el plan tiene bloqueos.
* `ui/window.py`: **Nueva carpeta…** en el clic derecho de carpetas de la biblioteca, `_free_files` (suelta la vista grande antes de operar) y paso de deshacer `mv:`.
* Revisado: `FsOperationService` ya actualiza `catalog_folders` / `catalog_accounts` y `media_index` no guarda ruta; no falta nada al mover.

## Límites
* Una carpeta con ese nombre en disco sin fila en el catálogo sale como conflicto (la app ofrece *adoptarla*; el visor no).
* Sin probar en `G:` real.
