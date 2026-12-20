# feat-uc2-37 · Borrar ficheros en la biblioteca desde el visor (v5.31.0)

Cuarto feat de la fase **F2** de `tasks/spikes/spike_media_viewer_funcional.md`.

## Objetivo
Depurar la biblioteca sin salir del visor, sin perder nada y sin que lo borrado vuelva a descargarse.

## Resultado de la implementación
* `LibraryTrash` (subclase de `TrashService`): solo ficheros de carpetas de cuenta del catálogo; papelera `.trash\files` en la biblioteca; el manifiesto guarda la cuenta y la ruta dentro de ella.
* Descartados con origen `library`; no se anota si queda otra copia del mismo media id en la cuenta.
* `LibraryScanner.refresh_accounts` en un hilo (1,5 s de espera para agrupar borrados).
* Marca `.ig_biblioteca` en mover, deshacer, volcar, renombrar y papelera de cuentas.

## Decisiones
* No usa `FsOperationService`: son ficheros sueltos y ya tiene vista previa, manifiesto y deshacer.
* La marca de los lotes no bloquea: un lote descarga, no toca la biblioteca.
* La marca de la biblioteca es aparte de la de los lotes.

## No hecho
* Carpetas vacías y ficha (`feat-uc2-38`).
* La sincronización con el disco no pone la marca.
* La app abierta no se refresca sola: hay que recargar el catálogo.
* No probado sobre `G:` real.
