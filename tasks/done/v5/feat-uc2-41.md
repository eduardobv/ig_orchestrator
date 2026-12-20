# feat-uc2-41 · Contenido idéntico con hashes guardados (v5.35.0)

## Objetivo
Último paso de F2b: duplicados fiables por contenido, sin repetir lecturas caras.

## Resultado de la implementación
* `media_viewer/content.py`: `HashStore` (`data/media_hashes.sqlite`), `plan` (coste antes de leer) y `compare` (tamaño → 64 KB → entero; blake2b; 2 hilos; guarda cada ~2 s y al cancelar).
* `DuplicateSearch` en dos fases: recorre y planifica; tras la pregunta (si hay más de 256 MB por leer), compara.
* `review` exige también la misma fecha en el criterio de contenido. Al borrar se olvidan los hashes.
* «Marcar sobrantes» vale para media id y contenido; no para tamaño y extensión.

## Medido en `G:` real (solo lectura)
* Una cuenta: 6.657 ficheros, 223 con tamaño repetido, 7 s; segunda pasada 0,1 s.
* Biblioteca entera: 574.750 ficheros con tamaño repetido; entre 35 GB y 278 GB por leer. No se ha ejecutado entera.

## Límites
* La clave es la ruta absoluta: mover una carpeta recalcula sus hashes.
* Se lee con el fichero abierto mientras dura la lectura; en Descargas se saltan los de los últimos 30 s.
* No compara el contenido byte a byte antes de borrar (hash de 160 bits y misma fecha y tamaño).
* El parecido visual no entra: feat aparte («Más adelante»).
