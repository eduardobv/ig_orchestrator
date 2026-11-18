# feat-gui-34 · Sin doble clic para ejecutar en la modal de lotes (v4.37.0)

## Objetivo
Evitar que un doble clic accidental en un lote activo lance el Run.

## Resultado de la implementación
* `gui/batches/dialog.py`: eliminado el bind `<Double-Button-1>` del árbol de activos. Históricos conserva el suyo (abrir solo lectura).
* Lote 276 restaurado con `restart_batch` (PARTIAL → IMPORTED).

## No se hizo
* No se añadió ajuste para reactivar el doble clic.
