# feat-gui-64 · Informe del feed «Para ti»: todo lo visto, qué se descargó y por qué (v5.17.0)

## Objetivo
Que todo lo que el usuario ve en el feed (hasta el corte) aparezca en un informe con qué se descargó, qué no y por qué (ya descargado, límite, cuenta no controlada, cuenta que no está en la base de datos). Diseño: `tasks/spikes/spike_feed_report.md`.

## Resultado de la implementación
* Userscript 3.10.0: `seen[]` en `ig-feed-result/1` (`feedAnotarBandeja`, registro en `feedRegistrarStory/Post`); bandeja perezosa (`feedAvanzarBandeja`); el límite de posts manda (`feedPostsLlenos`); `/robots.txt` como página ligera con Automatic activo.
* `chrome_scan/feed.py`: `FeedSeen`, `FeedResult.seen`/`already`, `already_by_account`. `chrome_scan/feed_report.py` (lógica) y tablas `feed_reports`/`feed_report_rows`.
* `gui/chrome_scan/feed_report_dialog.py`, menú *Catálogo > Informes del feed…*, `mixin._chrome_feed_report_open`; `FeedScanDialog.on_result` guarda el informe y lo abre (con *Automático* prepara y ejecuta el lote, informe abierto).
* Tests: `tests/chrome_scan/test_feed_report.py`, `test_feed.py`, `userscript/tests/test_pure_core.js`; raíz de Tk de sesión en `tests/chrome_scan/conftest.py`.

## Decisiones (usuario)
Alcance hasta donde se cortó el escaneo · informe primero, lote después · cuenta nueva: informar + Guardar/Descartar candidata · informes guardados en SQLite.

## Qué no se hizo
* Anuncios (artículos sin enlace) no salen como filas: no se sabe de quién son.
* «Descargar todo» de una cuenta nueva (futuro escáner de nuevas cuentas).
* Un resultado de un script < 3.10.0 no genera informe (camino anterior).
* No se probó el escaneo completo con el userscript instalado en Instagram real; solo se midió el DOM a mano (3 posts al cargar, ~7 tras PageDown, ~12 historias montadas).
