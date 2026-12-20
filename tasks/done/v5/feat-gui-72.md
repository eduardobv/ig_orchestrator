# feat-gui-72 · La biblioteca en el visor multimedia, solo lectura (v5.28.0)

Primer feat de la fase **F2** de `tasks/spikes/spike_media_viewer_funcional.md`.

## Objetivo
Ver la biblioteca (`G:`) en el visor sin escribir nada en ella.

## Resultado de la implementación
* `media_viewer/library.py`: árbol desde `catalog_folders` y `catalog_accounts` (todas las que tienen carpeta, también con `deleted_at`); tonos favorita / inactiva / eliminada según estado y carpeta (`location_kind`).
* El contenido se lista del disco, sin las carpetas ocultas.
* Solo lectura: `window.delete` rechaza todo lo que no esté en Descargas antes de leerlo; sin *Eliminar* ni *Mostrar solo* en botones y menús.
* `--library` para probar sobre una copia.

## Decisiones
* Listar desde disco y no desde `media_index`: el índice tiene 141.775 storys frente a 154.353 de los contadores, no guarda nombre ni tamaño y excluye los nombres fuera de formato.
* Árbol desde el catálogo: es inmediato (0,34 s con 1.305 cuentas) y no recorre el disco.
* La biblioteca no se vigila (**F5**): vigilar `G:` entero y relistar en cada cambio no compensa.

## No hecho
* Favs, Inactivas, Deleted, filtro de carpetas y «Mostrar solo» en la biblioteca (`feat-gui-73`).
* Entradas de menú y clic derecho (`feat-gui-74`); borrar (`feat-uc2-37` y `feat-uc2-38`).
