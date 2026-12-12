# feat-gui-54 · Marcar eliminadas tras el escaneo de Chrome (v5.7.0)

## Objetivo
Después de un escaneo, poder marcar como eliminadas las cuentas que ya no existen y moverlas a `-Deleted`, `09.DELETED` u otra carpeta (existente o nueva).

## Resultado de la implementación
* Botón «Marcar como eliminadas (N)…» en `gui/chrome_scan/scan_dialog.py` y en la ventana de importar resultado (`mixin.py`).
* Candidatas: estado `NOT_FOUND`; en la tabla, las filas seleccionadas con fallo tienen preferencia (`table.deletion_targets`).
* Destino, vista previa, movimiento y estado: los del catálogo (`_mark_deleted_for`, ahora con `parent` y resultado booleano).
* Después se rehace el plan del escaneo: la cuenta eliminada deja de ser candidata.

## Qué no se hizo
* No se marca nada automáticamente (*No existe* también puede ser un cambio de nombre).
* No se probó sobre `G:` real ni con un escaneo real.
