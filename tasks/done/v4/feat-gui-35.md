# feat-gui-35 · Run status más grande, URLs totales y Normalizar (v4.38.0)

## Objetivo
Que la ventana Run status muestre sus botones al abrir, ver el total de URLs del lote y recuperar el botón Normalizar.

## Resultado de la implementación
* `gui/shared/log_window.py`: 900×560, barra de botones `side=BOTTOM` empaquetada antes del texto.
* `gui/batch_accounts/panel.py` + `gui/shell/app.py`: `batch_urls_var` (`label.batch_urls`) con la suma de URLs no vacías de todas las cuentas.
* `gui/editor/panel.py`: `normalize_button.pack` encima de *Limpiar editor*.

## No se hizo
* El total de URLs no se recalcula por filtro (siempre es el del lote entero).
