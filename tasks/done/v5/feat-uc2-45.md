# feat-uc2-45 · Renombrar y cambiar extensión de un fichero desde el visor (v5.41.0)

## Objetivo
Primer feat de F4 (ficheros): la base (vista previa, guardas, diario, deshacer) con un solo fichero. Permite que `.webp`, `.jfif` o `.mov` pasen a extensiones que admite el renombrador.

## Resultado de la implementación
* `media_viewer/file_ops.py` (`FileRenamer`, sin Qt): `plan` → `execute` → `undo`. `execute` vuelve a comprobar el plan.
* `ui/rename_dialog.py`: vista previa en vivo en el mismo diálogo en que se escribe el nombre.
* `ui/window.py`: `F2`, clic derecho (grupo propio), **Cambiar extensión ▸**, botón **✏ Renombrar** y paso de deshacer `fr:`.

## Decisiones
* Diario propio (manifiesto por operación), no `FsOperationService`: este solo entiende carpetas de la biblioteca y extenderlo exigía una raíz nueva en `fs_operations` y tocar `recover()` / `undo()`.
* Choque de nombre: en Descargas se omite (un `{id} (1).jpg` se saltaría la retención); en la biblioteca, sufijo.
* 30 s para considerar un fichero a medio descargar (el borrado sigue con 5 s).

## Límites
* Un fichero cada vez (la selección es feat-uc2-46). No convierte (feat-uc2-47).
* No se renombra desde la vista grande ni desde Duplicados.
* `Ctrl+Z` es de la sesión; **Vaciar papelera** borra también esos pasos.
* Fallo ya existente, sin corregir: la retención solo reconoce `{id}.jpg/jpeg/mp4`; un `{id}.webp` o `{id}.mov` puede llegar a `G:`.
* Sin probar en `G:` ni `Telegram_Desktop` reales.
