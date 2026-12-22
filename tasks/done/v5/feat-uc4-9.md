# feat-uc4-9 · Lo descartado no vuelve al traerlo de otra instancia (v5.45.0)

## Objetivo
Primer feat de F5 (spike funcional, apartado 7.1). Solo PC1: tapar el hueco de la importación y no crear marcas falsas antes de enviarlas a `inst1`.

## Resultado de la implementación
* `exchange/pull.copied_files`: los destinos que el plan creó (también tras cancelar o fallar).
* `import_package` (alta y actualización) y el pull de la GUI los pasan por `media_viewer.arrivals.sweep_files`; `ImportResult.discarded` sale en el resumen.
* `TrashService._keep_discards`: un borrado del usuario en Descargas no se anota si la carpeta de la cuenta conserva otra copia del media id. Las llegadas se anotan siempre (restaurarlas necesita su fila).

## Decisiones
* Se filtra antes de salir por error: al reintentar, esos ficheros saldrían como idénticos y se quedarían.
* Solo lo copiado: lo que ya estaba en la carpeta de trabajo no se toca.
* Por media id, sin distinguir foto y vídeo (como en la biblioteca): ante la duda se vuelve a descargar.

## No hecho
* Las marcas no viajan a `inst1` (`feat-uc4-10` y `feat-uc4-11`).

## Límites
* El filtro es por media id, de cualquier cuenta (igual que las demás llegadas); el acotado por cuenta es para las marcas recibidas (`feat-uc4-10`).
* Sin probar con la compartida real ni sobre `Telegram_Desktop` real.
