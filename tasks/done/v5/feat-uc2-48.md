# feat-uc2-48 · Mover ficheros entre carpetas (v5.44.0)

## Objetivo
Último feat de F4: mover ficheros sueltos, sin optimizar (no será habitual).

## Resultado de la implementación
* `media_viewer/file_move.py` (`FileMover`, sin Qt): `plan`, `emptied`, `execute`, `undo`.
* `ui/move_dialog.py`: destino y vista previa en un diálogo.
* Los ficheros se pueden arrastrar al árbol; soltar abre el mismo diálogo.

## Decisiones
* Solo dentro del mismo árbol: de Descargas a `G:` lo hace la app, con su retención.
* En la biblioteca, solo a carpetas de cuenta y sus `reels` / `story` / `highlights`.
* Carpetas vacías y ficha como al borrar (apartado 3.4 del spike), por `FsOperationService`.

## Límites
* En Descargas el destino ofrece la raíz y las carpetas de primer nivel (arrastrando, cualquiera del árbol). No crea carpetas de cuenta nuevas.
* No se escribe `media_discarded`: la cuenta de origen puede volver a descargar lo movido (se avisa).
* La vista previa y el movimiento corren en el hilo de la interfaz.
* Sin probar en `G:`, `Telegram_Desktop` real ni con ratón real.
