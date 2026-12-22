# feat-uc4-11 · Envío y aplicación automáticos de descartes (v5.47.0)

## Objetivo
Último feat de F5 (spike funcional, apartado 7.1): no depender de acordarse de pulsar *Enviar* y *Aplicar*.

## Resultado de la implementación
* `discard_sync.auto_sync`: `MAIN` envía (solo si cambió la lista o falta el archivo); el resto aplica. Nunca lanza.
* GUI: `_auto_discards` en un hilo al abrir la app, al abrir *Traer descargas…* y al cerrar el visor; `_discards_before_scan` hace esperar solo a un `WORKER` antes de preparar el escaneo o el feed.
* `cli/main.py`: `run` y `run_continue` aplican antes de descargar (no envían).
* El visor se vigila hasta que se cierra.

## Decisiones
* `MAIN` no espera a la compartida para preparar un escaneo.
* Sin ajuste para desactivarlo (no pedido).

## Límites
* Un borrado por error viaja al cerrar el visor; restaurarlo lo corrige en el siguiente envío.
* Si la app se cierra con el visor abierto, se envía al volver a abrirla.
* Escanear desde un escaneo guardado o importar un resultado usa lo aplicado al abrir la app o en la última ejecución.
* Sin probar con `inst1` ni con la compartida real; el cierre real del visor, sin probar con ratón.
