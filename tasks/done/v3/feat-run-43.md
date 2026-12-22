# feat-run-43 · Carpetas sin referencia piden fecha; nada con media id pasa a G: sin permiso (v4.30.0)

## Objetivo
Evitar que carpetas con ficheros solo-id se muevan sin renombrar; ofrecer opciones al usuario (casos 1-3) y mejorar la vista previa.

## Resultado de la implementación
Ver `CHANGELOG.md` v4.30.0. Hecho: casos 1, 2 y 3, fecha sugerida por media id, salvaguarda `NEEDS_DECISION`, mensajes con el nombre de la cuenta, ⚠️/✅ y mensajes copiables, ventana redimensionada. No hecho: modal de pendientes en el renombrado sin vista previa de la CLI; sugerencia de fecha para el índice (`media_index`) usa los ficheros descargados. No probado en `G:` real.

## Fix v5.44.1
La retención usaba la expresión del renombrador (`jpg`, `jpeg`, `mp4`): `{id}.webp` o `{id}.mov` llegaban a la biblioteca sin preguntar. Ahora `ID_ONLY_RE` (cualquier extensión).
