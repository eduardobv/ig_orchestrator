# feat-uc4-10 · Enviar y aplicar descartes entre instancias (v5.46.0)

## Objetivo
Segundo feat de F5 (spike funcional, apartado 7.1): lo borrado en PC1 no se vuelve a descargar en `inst1`. A mano.

## Resultado de la implementación
* `exchange/discard_sync.py` (sin Tk): lista completa en `discards_<instancia>.json`; aplicar sustituye las filas `origin='remote'` del emisor. Sin cambios de esquema.
* `gui/exchange/discards_dialog.py`: *Lote ▸ Intercambio y almacén ▸ Descartes entre instancias…*, con vista previa; disco y red en un hilo.
* `Discarded.cutoff`: las marcas `remote` y `arrived` no mueven el corte.
* `DiscardedRepository.is_discarded(media_id, carpeta)`: `remote` y `arrived` solo actúan en la carpeta de su cuenta (cualquier nombre).

## Decisiones
* Solo `MAIN` envía; cualquier otra aplica.
* Al quitarse una marca recibida se borran también las `arrived` de ese media id.
* Mismo username con otro id de Instagram: se guarda sin cuenta (solo media id exacto).

## No hecho
* Envío y aplicación automáticos (`feat-uc4-11`).

## Límites
* Una URL que ya está en un lote de `inst1` se descarga igual y va a su papelera.
* Lo que `inst1` ya mandó a la papelera no vuelve solo al restaurar en PC1.
* El índice de PC1 (lo que **tiene**) no viaja.
* Sin probar con `inst1` ni con la compartida real; el clic en la ventana solo en una base de prueba.
