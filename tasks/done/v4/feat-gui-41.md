# feat-gui-41 · Cuentas repetidas en el lote y campo username (v4.47.0)

## Objetivo
No acumular dos filas de la misma cuenta en *Accounts in current batch* (el aviso llegaba solo al guardar) y no permitir enlaces en los campos de username.

## Resultado de la implementación
* `gui/draft/merge.py`: `find_account_index`, `merge_account_drafts`, `preview_merge` (puro).
* `gui/editor/panel.py`: `_upsert_account` pregunta antes de unir; con **No** no agrega.
* `gui/shared/username_entry.py`: validación de tecleo y pegado, en el Username del Editor y en la búsqueda del Catálogo; los botones de pegar también la aplican.

## No se hizo
* No hay opción de mantener las dos filas: la base no admite dos veces la misma cuenta en un lote.
* La unión no combina datos New account / Update / Renew distintos: mandan los de la fila existente.
* Sin prueba manual en la ventana real.
