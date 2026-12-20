# feat-gui-70 · Visor multimedia de las descargas, solo lectura (v5.24.0)

Primer feat de la fase **F1** de `tasks/spikes/spike_media_viewer_funcional.md`.

## Objetivo
Revisar `Telegram_Desktop` en una ventana propia, con el aspecto aprobado en el prototipo (`spike_media_viewer_visual.md`), sin tocar ningún fichero.

## Qué se hizo
* Paquete `media_viewer/`: lógica sin Qt con tests y `ui/` en PySide6, reescrita (no se importa ni se copia el prototipo).
* Proceso propio, una sola instancia por GUI; salida en `data/media_viewer.log`.
* Refresco con `watchdog` (como mucho cada 0,8 s), sin perder selección ni posición; las miniaturas de un fichero que cambia se vuelven a leer.
* Dependencias opcionales (`requirements-viewer.txt`), decidido para no obligar a `inst1`.

## Qué no
* Nada que escriba: borrar, papelera (`feat-uc2-35`), descartados (`feat-uc2-36`), «Mostrar solo» (`feat-gui-71`).
* Casillas de selección (entran con el borrado), *Abrir en Instagram*, arrastrar y soltar.
* Biblioteca, Favs, Inactivas, Deleted y la entrada por clic derecho del catálogo (F2).

## Resultado de la implementación
`python -m pytest -q` con el `.venv`: 1228 OK. Revisado en capturas sobre una copia de parte de las descargas reales. Sin probar a mano: ratón, sonido, pantalla completa, carpeta grande y un lote en marcha.
