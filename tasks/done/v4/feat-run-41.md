# feat-run-41 · Barra de estado con progreso y log de ejecución depurado (v4.26.0)

## Objetivo
Mostrar durante una ejecución cuenta en curso, URLs restantes, vía (Bot/Http), tiempo restante y porcentaje, con una línea de progreso coloreada; y limpiar el log de «Estado de ejecución» con configuración y estimación.

## Resultado de la implementación
* `gui/run/run_monitor.py`: `RunMonitor` (línea base al arrancar, `snapshot()` por sondeo de 600 ms), `build_status_text`, `run_config_line`, `format_duration`, colores (`gui.progress_color.*`).
* `statusbar.py`: línea de progreso (`Canvas` 5 px) y texto vivo; `_set_status` no pisa la barra mientras hay monitor.
* `controller.py`: cabecera (batch / cuenta), configuración, estimación, filtrado del stdout, resumen final desde SQLite.
* Ajustes: tres selectores de color en *Configuración > Ejecución*.

## Decisiones (confirmadas con el usuario)
Línea fina encima de la barra · barra = cuenta en curso, % y tiempo = pasada · colores por pasada actual · Bot/Http acumulados del batch · restantes = de la cuenta · estimación con telemetría + ajustes (ritmo real tras 3 URLs) · ruido del log eliminado sin ajuste de «log detallado».

## No se hizo / límites
* Estimación orientativa (asume que todo funciona); no modela esperas futuras de bot caído ni noche.
* El stdout crudo sigue solo en los logs de archivo del CLI.
* Sin probar a mano en Tk ni con Telegram real.

## Fix v4.26.1
La configuración del log pasa de una línea a una variable por línea (`- Nombre (s) = valor`), sin fecha/hora en las líneas de detalle.
