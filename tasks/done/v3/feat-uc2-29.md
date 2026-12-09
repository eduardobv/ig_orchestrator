# feat-uc2-29 — Mover varias carpetas del catálogo a la vez (v4.28.0)

## Objetivo
Poder mover varias carpetas contenedoras seleccionadas con un solo clic derecho, como ya se podía con cuentas.

## Resultado de la implementación
* `FsOperationService.plan_move_folders(ids, dest)`: un plan con un paso `MOVE_DIR` por carpeta; las no movibles, las anidadas en otra seleccionada y los nombres duplicados se omiten con conflicto no bloqueante (`SKIPPED`); sin pasos → `NOTHING_TO_DO` bloqueante.
* GUI: `_selected_catalog_folder_ids`, `_catalog_move_folder` multi, menú contextual que conserva la selección y rotula «Mover las N carpetas a…» (el resto de entradas se desactivan con varias); el arrastre acepta varias carpetas.

## Qué no se hizo
* Renombrar, crear subcarpeta y eliminar siguen siendo de una carpeta. Selección mixta carpetas+cuentas no se admite (el arrastre avisa).
* No se probó con Tk real ni con `G:` real.
