# feat-gui-36 · Traer descargas: Renombrar, Solo nuevos y Limpiar importados (v4.39.0)

## Objetivo
Después de importar un paquete poder renombrar sin salir del flujo, y que el listado de la compartida no se llene de paquetes ya importados.

## Resultado de la implementación
* `gui/exchange/pull_dialog.py`: botón **Renombrar** (`state["just_imported"]`, `refresh_rename_button`, `start_rename`, `_open_imported_batch_and_rename`), casilla **Solo nuevos** y botón **Limpiar importados…** (plan en hilo, confirmación en Tk, borrado en hilo).
* `gui/exchange/pull_rename.py`: `renamable_batch_ids` (lote `AWAITING_RENAME` y sin cuentas renombradas).
* `exchange/package_filters.py`: filtro de nuevos, plan y borrado de importados sin datos.
* Textos `pull.only_new` y `pull.pkg.*` en es/en.

## No se hizo
* No se recuerda el último lote importado entre sesiones de la modal: el botón solo vale para lo importado en esa apertura.
* «Limpiar importados…» no borra paquetes importados con «Conservar copia» (aún con archivos).
* Pendiente de los bloques B y C del plan: completar por bot, parar ejecución de cuenta y agregar lo descargado a un paquete ya publicado.
