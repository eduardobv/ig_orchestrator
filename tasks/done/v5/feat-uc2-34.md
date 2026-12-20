# feat-uc2-34 · El estado sigue a la carpeta (v5.23.0)

Fase **F0** de `tasks/spikes/spike_media_viewer_funcional.md`.

## Objetivo
Las cuentas en carpetas de eliminadas o inactivas tienen ese estado, también si se movieron fuera de la app.

## Qué se hizo
* `AccountLifecycleService.find_status_mismatches` / `align_statuses`; reemplazan `find_unlabeled_deleted` / `label_deleted`.
* `LibraryScanner.scan` y `accept_finding` aplican la regla (se omiten las cuentas con carpeta movida o ausente: la ruta guardada no vale).
* Vista previa *Corregir estados según carpeta…*; SQL `003` para `inst1`.
* `05.INACTIVE` (ajuste `library.inactive_folder_rel`, sin campo en la GUI) cuenta como inactivas.

## Qué no
* No se quita la marca a las marcadas fuera de esas carpetas.
* No se cambia que un lote real reactive una cuenta Inactiva (`reactivate_if_inactive`).
* El filtro *Carpetas* del catálogo en árbol y la exclusión por nombre del escaneo de Chrome siguen mirando solo los sufijos `-Deleted` / `-Inactive`; el escaneo excluye ya por estado.

## Resultado de la implementación
1210 tests OK. Ensayo en copias de la base: 389 cambios (366 → Eliminada, 23 → Inactiva); quedan 730 Eliminadas y 79 Inactivas.
