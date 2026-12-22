# feat-uc4-12 · PC1 envía el estado de escaneo por cuenta (v5.48.0)

## Objetivo
Primer paso para que `inst1` escanee sin volver a bajar lo que ya está en `G:` (propuesta aprobada el 2026-12-22, `tasks/spikes/spike_inst1_scan.md`): que PC1 envíe lo que sabe de cada cuenta y `inst1` lo guarde, sin cambiar aún el escaneo.

## Resultado de la implementación
* `exchange/scan_state.py`: `scan_state_<instancia>.json` con la foto completa de las cuentas activas (fuera de cuarentena, `-Deleted` e `-Inactive`), escritura atómica, sustitución al aplicar; más antiguo o roto: no se toca nada.
* Por cuenta: `username`, `former_usernames`, `owner_id`, `folder`, `private`, `favorite`, `cutoff`, `known_ids`, `done_ids`, `story_ids`.
* Tabla `remote_scan_state`; ventana en *Lote ▸ Intercambio y almacén*; envío y aplicación automáticos; la CLI aplica antes de descargar.

## Decisiones
* El corte es el que usa el escaneo de PC1 (índice y descartes propios). Lo que solo está en la carpeta de descargas va en `known_ids` y no mueve el corte.
* `known_ids` mezcla índice y descargas y se queda con los 50 más recientes; `done_ids`, otros 50.
* Una cuenta sin ficheros viaja con `cutoff` nulo: qué hacer con ella se decide en feat-uc4-13.

## Límites (para feat-uc4-13 en adelante)
* El escaneo de `inst1` no lee la tabla.
* La regla de los fijados (id ≤ corte = ya tenido) se aplica en feat-uc4-13.
* Las stories de PC1 llegan, pero el trabajo de Chrome aún no las lleva (feat-uc4-16).
* Sin probar con `inst1`, con la compartida real ni la ventana con ratón.
