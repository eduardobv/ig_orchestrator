# feat-gui-71 · «Mostrar solo» en el visor (v5.27.0)

## Objetivo
Revisar de un vistazo storys, reels, posts o highlights de muchas cuentas (spike visual §4.7).

## Resultado de la implementación
* `media_viewer/collect.py` (sin Qt): recorre por carpeta de cuenta; `origin` = cuenta.
* `ui/collector.py`: hilo que entrega tandas cada 0,5 s y se cancela al navegar.
* Botón de la barra y submenú del clic derecho; orden y búsqueda por cuenta.

## No hecho
* Solo sobre Descargas; las agrupaciones de la biblioteca (Favs, Inactivas, Deleted) llegan con F2.
* Con cientos de miles de ficheros habrá que añadir filas sin rehacer la lista (F2).
