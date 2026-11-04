# feat-gui-32 · Cuenta en descarga resaltada en la tabla (v4.27.0)

## Objetivo
Ver de un vistazo qué cuenta se está descargando, con el color de la barra de progreso.

## Resultado de la implementación
* `StatusBarMixin._update_run_highlight` añade la etiqueta `run_current` (fondo = color de la barra, texto negro/blanco según luminosidad) a la fila de la cuenta en curso; se llama desde `_apply_run_snapshot` y se limpia en `_end_run_monitor`. `tree.see` la mantiene visible al cambiar de cuenta.
* `_refresh_table` conserva la etiqueta en cada sondeo.

## Decisiones (confirmadas con el usuario)
Marca visual aparte (no selección real) · color en vivo con la barra · auto-scroll a la cuenta en curso.

## No se hizo / límites
* Sin probar visualmente la prioridad de etiquetas de Tk (texto de estado coloreado sobre el fondo).
