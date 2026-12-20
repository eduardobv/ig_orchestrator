# feat-gui-73 · Agrupaciones y «Mostrar solo» en la biblioteca del visor (v5.29.0)

Segundo feat de la fase **F2** de `tasks/spikes/spike_media_viewer_funcional.md`.

## Objetivo
Revisar por agrupaciones y por tipo en toda la biblioteca (spike visual §4.2 y §4.7), sin escribir en ella.

## Resultado de la implementación
* `library.py`: índice del catálogo; secciones Favs / Inactivas / Deleted (rutas ficticias `?nombre`), filtro «Carpetas» con los modos del catálogo y `library_units` (cuentas que recorre «Mostrar solo»).
* `collect.collect_units`: recorrido por cuenta; la etiqueta es la cuenta y el tipo, su subcarpeta.
* Escala: `EntryModel.append`, bloques crecientes, rejilla en modo lista por lotes y fechas calculadas en el hilo de lectura.

## Medidas (PC1, `G:` en lectura, con posible caché de Windows)
| Caso | Antes de los cambios de escala | Final |
|---|---|---|
| Storys (157.595) | parón 4,1 s | 23 s · parón 0,5 s · 390 MB |
| Posts (551.908) | parón 17,9 s | 38 s · parón 0,8 s · 1,1 GB |

## Decisiones
* «Carpetas» por defecto en *+ Ambas*: se revisa también lo eliminado; lo elegido se recuerda.
* Inactivas y Deleted ignoran el filtro. Abrir a propósito algo oculto lo muestra.
* La biblioteca se recorre por las cuentas del catálogo: fuera quedan `07.QUARANTINE`, `.trash` y los ficheros sueltos.

## No hecho
* La selección de carpetas no se conserva al cambiar de apartado, ni se eligen varias en el árbol.
* Retroceso desde una cuenta abierta por una agrupación sube por la biblioteca.
* Menús y clic derecho de la app (`feat-gui-74`); borrar (`feat-uc2-37` y `feat-uc2-38`).
