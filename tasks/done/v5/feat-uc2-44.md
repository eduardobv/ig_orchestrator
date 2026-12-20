# feat-uc2-44 · Mover varias cuentas o carpetas (v5.38.0)

## Objetivo
Tercer feat de F3: la misma operación de «Mover a…» sobre una selección, en un solo plan y un solo deshacer.

## Resultado de la implementación
* `LibraryMover.resolve` (qué es cada ruta en el catálogo, leído una vez), `can_move_all` y `plan_move_many`: junta `plan_move_folders` y `plan_move_accounts` en un plan; quita las cuentas que van dentro de una carpeta seleccionada y los choques de nombre entre una carpeta y una cuenta; `NOTHING_TO_DO` solo si no queda ningún paso. Con un solo elemento delega en `plan_move`.
* `destinations` acepta varios elementos (no ofrece ninguno de ellos ni lo que tienen dentro).
* Ventana: `move_many` (y `move_to` sobre ella), botón **📂 Mover…** en la barra de acciones (activo con carpetas de la biblioteca seleccionadas; la comprobación real es al pulsar) y **Mover a… (N)** en el menú de selección múltiple.

## Decisiones y límites
* Lo que no se puede mover se omite con una nota (como la app), no bloquea el resto.
* Una carpeta que existe en disco sin fila en el catálogo solo se adopta moviéndola de una en una; en una selección se omite.
* Sin probar en `G:` real.
