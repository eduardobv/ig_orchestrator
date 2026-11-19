# feat-gui-38 · Agregar lo completado a un package ya publicado (v4.41.0)

## Objetivo
Cuando en INST1 se completa (por bot o http) una cuenta de un lote ya publicado, poder agregar lo descargado al **mismo** package (menos packages) y que MAIN lo importe como una actualización, solo con la diferencia.

## Resultado de la implementación
* `exchange/manifest.py`: `revision` (1 al crear), `manifest_revision`, `file_revision`, `PackageInfo.revision/imported_revision/update_available`.
* `exchange/publish_update.py` (nuevo): `find_published_package`, `update_published_package` (copia primero, manifiesto al final; en fallo no deja huérfanos ni toca el manifiesto).
* `exchange/result_import.py`: `import_package` detecta `revision > importada` y llama a `_import_update` (verifica solo ficheros nuevos, copia solo las cuentas actualizadas, actualiza URLs, deja la cuenta en *Por renombrar*); `ImportResult.is_update/updated_accounts/summary`.
* `exchange/package_filters.py`: `imported_revisions`, `is_package_updated`; «Solo nuevos» y *Limpiar importados* respetan las revisiones.
* `db/gui_migrations.py`: columnas aditivas `exchange_publications.revision`, `exchange_imports.revision/batch_ids`.
* GUI: `publish_dialog._offer_publish_update` (WORKER; enganchada en `bot_complete_actions._finish_bot_complete` y `problem_urls` tras HTTP); `pull_dialog` muestra «Actualizado (rev N)», importa actualizaciones y muestra «Actualizado el package…». Textos `publish.update.*` y `pull.pkg.updated`.
* Tests: `tests/exchange/test_publish_update.py` (6), `tests/gui/test_publish_update_offer.py` (4) y ajuste de `test_bot_complete_actions`.

## No se hizo
* No hay botón manual «Agregar a la publicación» fuera del flujo de completar: la oferta sale tras completar con descargas.
* No se actualiza un package borrado de la compartida (habría que publicar de nuevo).
* Una actualización no cambia el estado de URLs fallidas que siguen fallidas en MAIN: se copia el estado de INST1.
* Sin probar con la carpeta compartida real ni Telegram real; sí con SQLite y carpetas temporales.
