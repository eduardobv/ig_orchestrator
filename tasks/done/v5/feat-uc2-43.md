# feat-uc2-43 · Mover a… una cuenta o carpeta (v5.37.0)

## Objetivo
Segundo feat de F3: mover una cuenta o una carpeta de la biblioteca desde el visor, con vista previa, confirmación y deshacer.

## Resultado de la implementación
* `LibraryMover.plan_move` elige `plan_move_account` o `plan_move_folder` según lo que sea la ruta en el catálogo; `can_move`, `destinations(leaving)` y `Preview.sources/targets`. La vista previa lleva los cambios de estado de `preview_status_changes` y, al ejecutar, `sync_with_location` los aplica; deshacer usa `restore_after_undo`.
* `ui/folder_picker.py`: árbol de destinos con buscador y «Nueva carpeta…» (reutiliza `new_folder`).
* `HashStore.forget_under` (por rango de prefijo de ruta): al mover se olvidan los hashes de la ruta vieja y, al deshacer, los de la nueva.
* Clic derecho: *Mover a…* para cuentas y carpetas (no categorías ni agrupaciones).

## Decisiones y límites
* Un choque de nombre es conflicto (como el catálogo de la app); no hay sufijo.
* Las carpetas contenedoras o de persona que quedan sin cuentas se conservan (apartado 3.4); no hay poda al mover.
* `media_index` no cambia (va por cuenta) y `FsOperationService` ya actualiza el catálogo; no hizo falta tocarlos.
* Sin probar en `G:` real.
