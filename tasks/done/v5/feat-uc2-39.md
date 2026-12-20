# feat-uc2-39 · Duplicados por media id y por tamaño (v5.33.0)

## Objetivo
Primer paso de F2b (`spike_media_viewer_funcional.md`, apartado 6.2): ver los duplicados antes de poder borrarlos.

## Decidido (2026-12-20)
* F2b en tres feats: buscar (este), borrar (uc2-40), contenido idéntico (uc2-41).
* En *tamaño y extensión* no habrá «Marcar sobrantes».
* Los hashes irán en `data/media_hashes.sqlite`.

## Resultado de la implementación
* `media_viewer/duplicates.py` (`Finder`), hilo `DuplicateSearch`, vista agrupada en la rejilla y en Detalles.
* Grupo por media id = (media id, foto o vídeo): la portada y el vídeo comparten id.
* La vista no borra, tampoco con `Supr`: el borrado actual anotaría como descartada una copia que se queda en otra cuenta (y siempre en Descargas). Lo corrige uc2-40.
* Sobre `G:` (solo listado): 1.134.518 ficheros; 31.560 grupos por media id; 194.767 por tamaño, 189.113 de varias cuentas (casi todo coincidencias).

## Qué no se hizo
* Borrado, contenido idéntico y parecido visual.
* Comparar Descargas contra la biblioteca.
