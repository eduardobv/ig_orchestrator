# feat-gui-33 · Tabla de la modal de lotes ordenable y con tiempo estimado (v4.36.0)

## Objetivo
En la modal «Lotes guardados y ejecuciones»: columnas ordenables A→Z, fecha `YYYY-MM-DD HH:MM.SS`, orden Batch ID/Nombre/Estado/URLs/Tiempo Estimado/Fecha/Cuentas, ancho ajustado al contenido y columna nueva «Tiempo Estimado».

## Resultado de la implementación
* `gui/batches/eta.py`: `format_batch_date`, `average_seconds_per_url` (media de `t_total_ms` de los últimos 300 intentos COMPLETED), `pending_url_counts`, `estimate_seconds` (pendientes × (media + `run.bot.between_urls_seconds`)), `format_duration`.
* `gui/batches/dialog.py`: nuevo orden, `fit_columns`, ordenación en ambas pestañas con clave numérica para el estimado; el orden se reaplica al recargar.
* `gui/shared/treeview_sort.py`: `key_for` y función de reaplicar.

## No se hizo
* El estimado es una media global (no distingue posts/reels/stories ni reintentos); sin telemetría muestra `—`.
* Lotes POR RENOMBRAR e históricos muestran `—` (sin URLs pendientes).
