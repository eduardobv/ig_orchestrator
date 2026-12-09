# feat-gui-39 · Modo fácil: hover y un solo clic (v4.42.0)

## Objetivo
Casilla global «Modo fácil» (apagada al arrancar, recordada solo durante la sesión) que acelera el manejo de la GUI.

## Resultado de la implementación
* `gui/shared/easy_mode.py` (nuevo): `bind_all("<Enter>")`; ejecuta `invoke()` en botones y casillas (ttk y tk) de la ventana principal y todos los modales. Salvaguardas: movimiento de ratón reciente, enfriamiento de 0,6 s entre botones, ignora deshabilitados y widgets marcados `mark_easy_exempt` (la propia casilla).
* `gui/shell/app.py`: `easy_mode_var` (False al iniciar), casilla en la barra superior, `_easy_mode_on()`.
* `gui/catalog/panel.py`: clic simple en el árbol pliega/despliega carpetas y abre cuentas; en la lista abre la cuenta; doble clic neutralizado en modo fácil; Ctrl/Shift y arrastre intactos; clic derecho sin cambios.
* Textos `label.easy_mode` y `tooltip.easy_mode` (es/en). Tests: `tests/gui/test_feat_gui_39.py`.

## No se hizo
* Los diálogos nativos (messagebox, selector de archivos) no se pueden enganchar: piden clic.
* Radiobuttons y menubuttons no reaccionan al hover (no pedido).
* No se persiste el modo entre sesiones (por diseño).
* Sin prueba manual en la ventana real.

## v4.43.0 (ajuste)
* Hover restringido a elementos etiquetados con `tag_easy` y activados en *Configuración → Modo fácil* (`ui.easy_mode_items`). Por defecto: Pegar/Agregar, Agregar/Actualizar, Stories. Configurables además: Pegar URLs, Normalizar URLs, Limpiar editor y las casillas Cuenta nueva, Actualizar, Renew, Prioridad. Textos movidos a `gui/shared/locales`.
