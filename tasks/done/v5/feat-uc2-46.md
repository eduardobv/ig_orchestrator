# feat-uc2-46 · Renombrar una selección de ficheros con patrón (v5.42.0)

## Objetivo
Segundo feat de F4: la operación de feat-uc2-45 sobre varios ficheros, en una sola vista previa y un solo deshacer.

## Resultado de la implementación
* `media_viewer/file_ops.py`: `pattern_name`, `plan_batch`, `execute_batch`, `undo_batch`; `execute` y `undo` de un fichero usan lo mismo.
* `ui/rename_many_dialog.py`: patrón, extensión, contador y tabla con vista previa (se recalcula 400 ms después de escribir).
* `ui/window.py`: `F2`, botón y menú de selección múltiple.

## Decisiones
* Patrón corto: `{nombre}`/`{name}`, `{id}`, `{n}`; sin buscar y reemplazar (no pedido).
* Lo que no se puede se omite y el resto se hace.
* Sin cadenas ni intercambios: un nombre ocupado ahora sigue ocupado. Es más simple y nunca pisa nada.

## Límites
* Ficheros de un mismo árbol (Descargas o biblioteca); no en Duplicados.
* Muestra 400 filas como máximo (omitidos y con avisos primero).
* La vista previa corre en el hilo de la interfaz.
* Sin probar en `G:` ni `Telegram_Desktop` reales.
