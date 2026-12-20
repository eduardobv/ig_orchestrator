# feat-gui-74 · Abrir el visor en una carpeta desde la app (v5.30.0)

Tercer feat de la fase **F2** de `tasks/spikes/spike_media_viewer_funcional.md` (apartado 8: entradas de menú).

## Objetivo
Llegar al visor desde donde ya se está mirando una cuenta o una carpeta.

## Resultado de la implementación
* Clic derecho: cuenta del catálogo y del lote (*Carpeta ▸*) y carpeta del árbol (*Ver / copiar ▸*).
* `--open` al arrancar. Con el visor abierto, la GUI escribe la carpeta en `data/media_viewer_open.txt` (escritura atómica); el visor lo lee cada 0,4 s, lo borra y pasa al frente.
* Descargas de una cuenta: su carpeta de trabajo o `Telegram_Desktop\\<usuario>`; si está fuera de Descargas se avisa.

## Decisiones
* Fichero de petición en vez de socket: la GUI es Tk y el visor Qt, y así no hay puertos.
* Submenús para no pasar de ~9 opciones directas.
* Sin entrada nueva en la barra: ya están *Ver ▸ Visor multimedia…* y el botón.

## No hecho
* Si la app se reinicia con el visor abierto, la siguiente orden abre otro visor (ya pasaba antes).
* Borrar en la biblioteca (`feat-uc2-37` y `feat-uc2-38`).
