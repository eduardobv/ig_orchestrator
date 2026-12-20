# feat-uc2-36 · Los descartados del visor cuentan como presentes (v5.26.0)

## Objetivo
Que lo borrado en el visor no se vuelva a descargar (spike funcional §3.1 y §3.2).

## Resultado de la implementación
* `chrome_scan/discards.py`: descartes por username (y sus nombres anteriores), sumados al leer.
* Corte: sube hasta el descartado post/reel más nuevo, sin pasar de la URL sin completar más antigua por encima del índice.
* `plan_import`, feed y lote de cuentas nuevas los tratan como ya descargados.
* `media_viewer/arrivals.py`: si vuelven a llegar (bot, HTTP, Chrome) van a la papelera con origen `arrived`.
* Restaurar borra todas las marcas del media id; vaciar la papelera las conserva.

## Decisiones (aprobadas antes de implementar)
* Tope del corte para no saltarse URLs pendientes o fallidas.
* Una cuenta sin índice sigue sin corte: un descarte no crea uno.
* Un fichero borrado fuera de una carpeta de cuenta solo cuenta por media id exacto.

## No hecho
* Los descartes no viajan a otras instancias (F5). No se escribe en v1.
* Las stories del buzón manual (*Organizar stories*) no se filtran.
* La papelera de una cuenta con carpeta de trabajo propia queda junto a esa carpeta.
