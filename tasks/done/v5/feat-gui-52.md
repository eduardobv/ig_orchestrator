# feat-gui-52 · Modo scan (v5.5.0)

## Objetivo
Casilla «Modo scan» bajo «Modo fácil»: con ella activa, cada cuenta pulsada en el catálogo (lista o árbol) se acumula para un escaneo de Chrome; *Preparar escaneo en Chrome…* usa esas cuentas.

## Resultado de la implementación
* `gui/chrome_scan/scan_mode.py`: `PreparedAccounts` (sin Tk) y `ScanModeMixin` (casilla, captura en `<ButtonRelease-1>`/`<KeyRelease>` del catálogo, pintado, desactivación).
* `catalog/panel.py`: enlaces de captura y color azul (`scan_prepared`) en lista y árbol al refrescar. `chrome_scan/mixin.py`: usa las preparadas si el modo está activo. `run/controller.py`: aviso/desactivación al cargar un lote y al terminar el lote generado. `scan_dialog.py` y `_chrome_scan_apply`: registran el lote creado.

## Decisiones
* Las selecciones se acumulan y nunca se quitan solas; Ctrl+clic quita una. Desmarcar la casilla es la forma de vaciar (con confirmación).
* Cargar el lote creado desde la ventana de escaneo no desactiva el modo; sí cualquier otro. La desactivación por carga avisa (no pide confirmar: la carga ya está decidida).
* Fin de ejecución: no cuenta cancelar/pausar, simulacro ni ejecución por cuentas.
* Las favoritas ignoran las preparadas.

## No hecho / limitaciones
* No probado con ratón real. Las carpetas seleccionadas no se preparan (solo cuentas).
