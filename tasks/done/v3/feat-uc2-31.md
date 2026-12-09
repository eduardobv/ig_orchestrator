# feat-uc2-31 · Modos de carpetas -Deleted / -Inactive en el catálogo

**Objetivo:** poder repasar solo las carpetas `-Deleted` / `-Inactive` sin añadir más casillas a la GUI.

## Resultado de la implementación (v4.34.0)
* Las casillas Deleted / Inactive (feat-uc2-23) se sustituyen por un botón de menú «Carpetas: …» con siete modos (normal, +deleted, +inactive, +ambas, solo deleted, solo inactive, solo deleted + inactive); resaltado en rojo/negrita fuera de Normal.
* `gui/catalog/tree.py`: `only_suffix` y `path_has_suffix`. `gui/catalog/panel.py`: menú compartido con el clic derecho de carpeta.
* Ajuste `ui.catalog_suffix_mode`, con migración desde los ajustes antiguos.
* No se hizo: contador de carpetas visibles en el botón; aplicar el modo a la vista lista (no tiene carpetas).


## Fix v4.38.1

*Comprobar estado de las cuentas…* respeta los modos *Only Deleted / Only Inactive / Only both*: solo analiza las cuentas de carpetas con ese sufijo (`create_run(path_filter=…)`).
