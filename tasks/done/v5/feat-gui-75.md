# feat-gui-75 · Arrastrar y soltar sobre el árbol (v5.39.0)

## Objetivo
Último feat de F3: soltar cuentas y carpetas sobre una carpeta del árbol, siempre con vista previa y confirmación.

## Resultado de la implementación
* `ui/dragdrop.py`: MIME propio con las rutas, `DropTree` (árbol que acepta y origina arrastres; veredicto por carpeta una vez por arrastre; no mueve nada por dentro) y `decode` / `encode`.
* `EntryModel`: solo las carpetas son arrastrables (`flags`, `mimeTypes`, `mimeData` sin duplicar filas); `Grid` y `Details` en `DragOnly`.
* `LibraryMover.is_destination` (solo lectura: no registra carpetas) y `ViewerWindow.drop_target_ok` / `drop_on`, que reutiliza `_move_into` (el mismo plan, vista previa, guardas y deshacer de «Mover a…»). Se ejecuta tras terminar el arrastre.

## Decisiones y límites
* Soltar nunca ejecuta directamente. Sin arrastrar ficheros (F4).
* No se acepta soltar sobre cuentas, agrupaciones, Descargas, la propia carpeta ni sus subcarpetas.
* Sin probar con el ratón real: los tests mandan los eventos de arrastre de Qt directamente. Sin probar en `G:` real.
