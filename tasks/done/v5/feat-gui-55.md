# feat-gui-55 · Abrir en Chrome y quitar del scan (v5.8.0)

## Objetivo
Doble clic en una cuenta de la ventana de escaneo para abrirla en Chrome, y poder quitar cuentas del scan (ventana y Modo scan).

## Resultado de la implementación
* `scan_dialog.py`: doble clic, menú contextual (*Abrir en Chrome*, *Quitar del scan*), `remove_from_scan`.
* `table.removable_usernames`, `store.remove_pending_accounts` (solo filas PENDING).
* `scan_mode.py` + menú del catálogo: *Añadir al scan* / *Quitar del scan*.
* Tests: `tests/chrome_scan/test_scan_edit.py`, `tests/test_scan_mode.py`.

## Qué no se hizo
* Las cuentas ya escaneadas no se pueden quitar. Si la ventana viene de una carpeta, una nueva carga del plan puede volver a incluirlas. No se probó con Chrome real.
