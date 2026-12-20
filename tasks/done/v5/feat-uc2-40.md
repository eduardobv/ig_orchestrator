# feat-uc2-40 · Marcar sobrantes y borrar duplicados (v5.34.0)

## Objetivo
Segundo paso de F2b: borrar lo que sobra, confirmando, sin otra vía de borrado.

## Resultado de la implementación
* `duplicates.review`: comprueba en disco, por grupo, la copia que se queda (la propuesta si no está marcada; si no, alguna de las que no lo están), el tamaño de lo marcado y que no sea el mismo fichero.
* `TrashService.delete(kept=...)`: las copias que se quedan, por (media id, foto o vídeo), no se anotan como descartadas; con ellas la biblioteca ya no recorre las cuentas.
* **☑ Marcar sobrantes** solo en *Mismo media id*; nunca en grupos de varias cuentas.

## Límites
* Borrar y deshacer miles de ficheros corre en el hilo de la interfaz (cursor de espera).
* Los descartes van por media id: al borrar la copia de una cuenta quedando otra en otra cuenta, el escaneo de la primera puede volver a bajarlo (decidido en el apartado 6.2 del spike).
* Sin probar en `G:` ni en `Telegram_Desktop` reales.
