# feat-uc2-32 — Alternar post/reel en Preview y «Move to…» más alta

## Objetivo
Cambiar entre último post y último reel dentro de la modal Preview, y que el árbol de «Move to…» se vea completo.

## Resultado de la implementación (v4.35.0)
* `media_preview.py`: el tipo vive en `state["kind"]`; `switch_kind()` reinicia la vista y relanza el listado; `loaded()` ignora listados de un tipo ya abandonado.
* `folder_picker.py`: geometría 520x860 limitada a `screenheight - 90`.
* No se hizo: recordar el último tipo elegido entre aperturas.
