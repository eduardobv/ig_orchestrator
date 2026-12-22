# feat-uc4-14 · Las stories sin lote viajan a PC1 (v5.50.0)

## Objetivo
`build_draft` no crea fila para una cuenta sin URLs nuevas y la publicación solo llevaba las cuentas de los lotes: esas stories se quedaban en `inst1`.

## Resultado de la implementación
* `exchange/loose_stories.py` y `publish_batches`: las stories sueltas van en el mismo paquete, o solas con `batches: []`.
* El formato del paquete no cambia: un lector anterior copia las carpetas de `data/` igual.
* Publicación automática también al terminar un escaneo de Chrome; la ventana de publicar permite enviarlas sin lote.

## Decisiones
* Solo `story/`: posts y reels siguen viajando con su lote.
* Solo en instancias que no son `MAIN` (en PC1 esa carpeta es la que se revisa).
* Se excluye la cuenta con un lote sin publicar que descarga sus stories (`download_stories`).

## Límites
* Con *Mover*, una story sale de la carpeta de `inst1` al publicar; queda en el paquete hasta que PC1 lo importe.
* Un lote abandonado sin publicar con `download_stories` retiene las stories de sus cuentas.
* Las stories sueltas fuera de una carpeta de cuenta no se envían.
* Sin probar con `inst1` ni con la compartida real.
