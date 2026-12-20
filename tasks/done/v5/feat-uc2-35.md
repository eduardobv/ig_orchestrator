# feat-uc2-35 · Borrar y papelera en el visor multimedia (v5.25.0)

## Objetivo
Depurar Descargas desde el visor sin riesgo: borrar a una papelera, deshacer, y dejar anotado lo descartado (spike funcional §3).

## Resultado de la implementación
* `media_viewer/trash.py` (sin Qt): cada borrado es `.papelera_visor/<operación>/<n>/<nombre>` con `manifest.json`; la papelera se lee sin base de datos. Nunca sobrescribe; solo *Vaciar* borra de verdad.
* Carpetas vacías: `story`/`reels`/`highlights` y la de la cuenta; solo se eliminan los residuales del sistema y después `rmdir`. Nunca la raíz.
* `media_discarded`: username, tipo, media id, nombre, origen, fecha, instancia y referencia a la papelera. Restaurar borra la fila; vaciar la conserva.
* Ejecución en marcha: cada lote (`cli/main.py`) y el renombrado integrado mantienen un fichero bloqueado en `.ig_ejecuciones`; si el proceso muere, el sistema libera el bloqueo.
* Renombrado: cuenta nueva sin carpeta y con descartes = `NO_FILES` (no es un problema).

## Decisiones
* **Ficha del catálogo:** la regla de borrarla con la carpeta es para carpetas de la biblioteca. Descargas no forma parte del catálogo, así que aquí no se borra ninguna ficha; queda para cuando el visor muestre la biblioteca.
* Se descarta por cada foto o vídeo con media id, también al borrar carpetas enteras.

## No hecho
* El escaneo, el importador y las descargas de Chrome no consultan `media_discarded` (`feat-uc2-36`).
* El motor de renombrado externo (heredado) no pone la marca de ejecución.
