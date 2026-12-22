# Changelog

## v5.54.0 - No repetir las stories que el PC principal ya tiene (feat-uc4-16)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* El trabajo de escaneo de una instancia lleva `known_story_ids` por cuenta (las stories de las últimas 48 h que envió el PC).
* Script **3.13.0**: las salta, igual que las ya bajadas en ese Chrome.
* El PC principal reenvía su estado también al terminar un escaneo o un lote, no solo al abrir la app, renombrar o volcar.

### Archivos
* Modificados: `chrome_scan/remote.py`, `job.py`, `gui/exchange/publish_dialog.py`, `userscript/tampermonkey-save-url.js`, `userscript/tests/test_pure_core.js`, `tests/chrome_scan/test_remote_state.py`.

### Pruebas
* `python -m pytest -q`: 1403 pasan y 1 se omite porque Tk no abrió pantalla. `node userscript/tests/test_pure_core.js`: 53 OK.
* **Sin probar** con Chrome real ni con `inst1`.

## v5.53.1 - La instancia solo escanea las cuentas activas del PC principal (fix de feat-uc4-13)

Fecha: 2026-12-22 · Rama: `master`

### Corregido
* Una instancia que ya recibió el estado de escaneo seguía escaneando cuentas que el PC principal tiene eliminadas, archivadas o inactivas. Ahora solo entran las que el PC envía como activas; la ventana nombra las que quedan fuera. Sin estado recibido, y en el PC principal, no cambia nada.
* Las cuentas creadas en la instancia no se escanean allí hasta que el PC las tiene y vuelve a enviar el estado.

### Archivos
* Modificados: `chrome_scan/remote.py`, `job.py`, `feed.py`, `stale_sync.py`, `gui/chrome_scan/scan_dialog.py`, `mixin.py`, textos es/en, `tests/chrome_scan/test_remote_state.py`.

### Pruebas
* `python -m pytest -q`: 1402 pasan y 1 fallaba en una prueba de `uc4-13` que describía el comportamiento anterior; actualizada, pasan las de escaneo e intercambio. Sin probar en `inst1`.

## v5.53.0 - El PC principal se entera de lo que la instancia ya bajó (feat-uc4-15)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* La instancia escribe en la carpeta compartida `downloaded_<instancia>.json`: los posts y reels completados en los últimos 30 días (al abrir la app, antes de escanear o ejecutar y al terminar un lote o escaneo).
* El PC principal lo lee solo y deja esas publicaciones fuera de los lotes nuevos. En la ventana del escaneo aparece **Incluir N publicación(es) que ya bajó otra instancia**.

### Archivos
* Nuevos: `exchange/downloaded.py`, `db/remote_downloaded.py`, `tests/exchange/test_downloaded.py`.
* Modificados: `chrome_scan/result.py`, `db/gui_migrations.py`, `cli/main.py`, `gui/chrome_scan/scan_dialog.py`, `gui/chrome_scan/mixin.py`, `gui/exchange/discards_dialog.py`, `gui/exchange/publish_dialog.py`, textos es/en.

### Pruebas
* `python -m pytest -q`: 1399 pasan; en esa pasada falló la prueba de tiempos de `test_file_watcher` y se omitió una por Tk, y ambas pasan al repetirlas.
* **Sin probar** con `inst1` ni con la carpeta compartida real.

## v5.52.0 - Escaneo programado por tandas (feat-gui-77)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* **Escaneo ▸ Escaneo programado…:** horas del día, cuentas por tanda (1-50, 25 por defecto), todas las activas o solo favoritas, *Lanzar una tanda ahora*. Apagado hasta que lo actives.
* Cada tanda coge las cuentas que llevan más tiempo sin escanear, abre Chrome, escanea, crea el lote y lo ejecuta sin preguntar (las que fallan se saltan).
* Se desactiva solo si el escaneo se aborta (429, sesión, checkpoint, 🛑) o si Chrome no responde en 2 tandas seguidas. Deja una nota con el motivo.

### Archivos
* Nuevos: `chrome_scan/schedule.py`, `gui/chrome_scan/schedule_dialog.py`, `tests/chrome_scan/test_schedule.py`.
* Modificados: `gui/chrome_scan/scan_dialog.py`, `gui/shell/app.py`, `gui/chrome/menubar.py`, textos es/en.

### Pruebas
* `python -m pytest -q`: 1396 pasan. En una primera pasada falló la prueba de tiempos de `test_file_watcher` y se omitieron 16; al repetir no hubo ni fallos ni omisiones.
* **Sin probar:** Chrome real, `inst1`, la app abierta durante horas, la ventana a ratón y los avisos que pueda sacar la ejecución del lote sin nadie delante.

## v5.51.0 - Chrome conecta solo y un fallo no detiene la cadena (feat-gui-76)

Fecha: 2026-12-22 · Rama: `master`

### Añadido (ventana del escaneo de Chrome; las dos casillas se recuerdan y empiezan apagadas)
* **Abrir Chrome y conectar solo:** al pulsar *Iniciar*, la app abre Chrome con el código de enlace en la URL y el script conecta sin pegar nada. Si en 60 s no conecta, avisa.
* **Seguir aunque fallen cuentas:** en la cadena automática, las cuentas que no salgan OK se anotan en la consola y se sigue con las demás. Un aborto (429, sesión, checkpoint o 🛑) la sigue parando.
* **Script 3.12.0:** con `#tm-bridge=puerto:token` en la URL conecta solo y no pregunta por trabajos sin terminar.

### Cambiado
* Las casillas de la ventana pasan a una fila propia, encima de los botones.

### Archivos
* Nuevos: `chrome_scan/launch.py`, `tests/chrome_scan/test_auto_connect.py`.
* Modificados: `gui/chrome_scan/scan_dialog.py`, textos es/en, `userscript/tampermonkey-save-url.js`, `userscript/tests/test_pure_core.js`, `tests/chrome_scan/test_scan_jobs.py`.

### Pruebas
* `python -m pytest -q`: 1385 pasan y 1 falló en `tests/filesystem/test_file_watcher.py` (prueba de tiempos, módulo no tocado); repetida sola, pasa. `node userscript/tests/test_pure_core.js`: 52 OK.
* **Sin probar en un Chrome real:** que el script arranque en esa página y conecte solo.

## v5.50.0 - Las stories sin lote también viajan a PC1 (feat-uc4-14)

Fecha: 2026-12-22 · Rama: `master`

### Cambiado (solo en instancias que no son `MAIN`)
* Cada publicación incluye además las stories de `<cuenta>/story/` de las cuentas del catálogo que no van en ese paquete. Antes, las de una cuenta sin publicaciones nuevas se quedaban en la instancia.
* Se puede publicar aunque no haya ningún lote: a mano (*Publicar descargas…*) o, con la publicación automática, al terminar un escaneo de Chrome.
* Quedan fuera: cuentas con un lote sin publicar que descarga sus propias stories, ficheros de menos de 5 segundos y carpetas que no son de una cuenta del catálogo.
* En modo *Copiar* no se envía dos veces la misma story.
* En *Traer descargas…* un paquete sin lote sale como «stories sin lote». Se importa como cualquier otro, pero no crea lote.

### Archivos
* Nuevos: `exchange/loose_stories.py`, `tests/exchange/test_loose_stories.py`.
* Modificados: `exchange/publish.py`, `exchange/manifest.py`, `gui/exchange/publish_dialog.py`, `gui/exchange/pull_dialog.py`, `gui/chrome_scan/scan_dialog.py`, textos es/en.

### Pruebas
* `python -m pytest -q`: 1380 pasan.
* Publicar e importar un paquete solo de stories, con carpetas temporales. Sin probar con `inst1`, con la compartida real ni las ventanas con ratón.

## v5.49.0 - inst1 escanea con lo que envía PC1 (feat-uc4-13)

Fecha: 2026-12-22 · Rama: `master`

### Cambiado (solo en instancias que no son `MAIN`)
* Una cuenta del catálogo con estado recibido se puede escanear aunque no tenga índice propio. Sin estado ni índice se omite, como antes.
* Corte = el mayor entre su índice, el recibido y sus propias publicaciones completadas; una URL pendiente lo frena y una fallida definitiva no.
* Al importar el resultado, lo que PC1 ya tiene no entra en el lote. Lo no posterior al corte recibido (p. ej. un fijado antiguo) cuenta como ya tenido, salvo que venga como hueco de «verificar recientes».
* La cuenta se reconoce por id de Instagram o por nombre actual o anterior; un nombre igual con otro id no.
* La ventana del escaneo dice cuántas cuentas usan el estado recibido y avisa si tiene más de 7 días (ahí «Sincronizar con disco» no se ofrece).

### Sin cambios
* `MAIN` escanea igual. No se escribe en `media_index` ni se crean fichas en el catálogo.

### Archivos
* Nuevos: `chrome_scan/remote.py`, `tests/chrome_scan/test_remote_state.py`.
* Modificados: `chrome_scan/job.py`, `chrome_scan/result.py`, `gui/chrome_scan/scan_dialog.py`, `gui/exchange/scan_state_dialog.py`, textos es/en.

### Pruebas
* `python -m pytest -q`: 1376 pasan.
* Sobre copias de la base de PC1: una «inst1» sin índice ni historial saca el mismo corte que PC1 en las 436 cuentas.
* Sin probar con `inst1` ni con Chrome real.

## v5.48.0 - PC1 envía a inst1 lo que sabe de cada cuenta (feat-uc4-12)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* *Lote ▸ Intercambio y almacén ▸ Estado de escaneo entre instancias…*: en `MAIN`, **Enviar ahora** deja `scan_state_<instancia>.json` en la compartida de cada `WORKER`; en `WORKER`, **Aplicar ahora** lo guarda en la tabla nueva `remote_scan_state`.
* Por cuenta activa: nombre y anteriores, id de Instagram, carpeta, privada, favorita, corte de escaneo, 50 ids recientes (índice y carpeta de descargas), 50 ids de publicaciones completadas y stories de las últimas 48 h.
* Se envía y se aplica solo en los mismos momentos que los descartes, y además tras renombrar y tras volcar el almacén.
* La ventana del `WORKER` dice cuántas cuentas llegaron, cuántas están en su catálogo y cuántas tienen índice propio.

### Sin cambios
* **El escaneo todavía no usa estos datos** (feat-uc4-13). No se escribe en `media_index` ni se crean cuentas.

### Archivos
* Nuevos: `exchange/scan_state.py`, `db/remote_scan_state.py`, `gui/exchange/scan_state_dialog.py`, `tests/exchange/test_scan_state.py`.
* Modificados: `db/gui_migrations.py`, `gui/exchange/discards_dialog.py` (ventana común y envío automático), `gui/shell/app.py`, `gui/chrome/menubar.py`, `gui/run/integrated_rename.py`, `gui/library/staging_panel.py`, `cli/main.py`, textos es/en, `tests/gui/test_discards_dialog.py`.

### Pruebas
* `python -m pytest -q`: 1370 pasan.
* Sobre dos copias de la base de PC1 y una carpeta compartida temporal: 437 cuentas, 0,97 MB, 1,8 s en generar y escribir.
* Sin probar con `inst1`, con la compartida real ni la ventana con ratón.

## v5.47.0 - Los descartes se envían y se aplican solos (feat-uc4-11)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* `MAIN` envía al abrir la app, al abrir *Traer descargas…* y al cerrar el visor. Solo escribe si la lista cambió o falta el archivo.
* `WORKER` aplica al abrir la app, al ejecutar o continuar un lote (GUI o línea de comandos) y antes de preparar un escaneo de Chrome o del feed.
* La consola dice lo enviado o aplicado. Una compartida no disponible no detiene nada.
* La ventana *Descartes entre instancias* sigue sirviendo para hacerlo a mano y ver el estado.

### Cambiado
* Aplicar una lista que no cambia nada ya no reescribe filas.
* El visor se vigila hasta que se cierra (antes, solo al arrancar).

### Archivos
* `exchange/discard_sync.py`, `gui/exchange/discards_dialog.py`, `gui/shell/app.py`, `gui/exchange/pull_dialog.py`, `gui/library/media_viewer_actions.py`, `gui/chrome_scan/mixin.py`, `cli/main.py`, textos es/en.
* Tests: `tests/exchange/test_discard_sync.py`, `tests/gui/test_discards_dialog.py`.

### Pruebas
* `python -m pytest -q`: 1364 pasan. Sin probar con `inst1`, con la compartida real ni cerrando el visor con ratón.

## v5.46.0 - Enviar los descartes a otra instancia (feat-uc4-10)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* *Lote ▸ Intercambio y almacén ▸ Descartes entre instancias…*: en `MAIN`, **Enviar ahora** deja `discards_<instancia>.json` en la compartida de cada `WORKER`; en `WORKER`, **Aplicar ahora** sustituye lo recibido por esa lista. Muestra cuántas marcas hay y cuántas se añaden o quitan.
* Restaurar en `MAIN` quita la marca en el `WORKER` al siguiente envío y aplicación.
* Las marcas viajan con username, nombres anteriores e id de Instagram. No se crean cuentas.

### Comportamiento
* No se envían las marcas cuyo media id `MAIN` todavía tiene en esa cuenta (índice de la biblioteca o Descargas).
* Una marca recibida **no mueve el corte** del escaneo y, cuando algo llega, solo lo manda a la papelera en la carpeta de su cuenta.
* Un archivo más antiguo que el aplicado, ilegible o de otra versión no cambia nada.

### Archivos
* Nuevos: `exchange/discard_sync.py`, `gui/exchange/discards_dialog.py`, `tests/exchange/test_discard_sync.py`, `tests/gui/test_discards_dialog.py`.
* Modificados: `db/discarded.py`, `chrome_scan/discards.py`, `chrome_scan/job.py`, `media_viewer/arrivals.py`, `gui/chrome/menubar.py`, `gui/shell/app.py`, textos es/en.
* Sin cambios de esquema ni SQL. `inst1` necesita el código nuevo (`inst_sync/CAMBIOS.md`).

### Pruebas
* `python -m pytest -q`: 1361 pasan. Sin probar con `inst1` ni con la compartida real.
* Sobre dos copias de la base de PC1 y una compartida temporal: 311 marcas enviadas y aplicadas; la segunda lectura no cambia nada.

## v5.45.0 - Lo descartado no vuelve al traerlo de otra instancia (feat-uc4-9)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* *Traer descargas* e *Importar paquetes* (también las actualizaciones): lo que ya habías descartado va a la papelera del visor. El resumen dice cuántos. Se puede restaurar.
* Solo se revisa lo que se copia; lo que ya estaba en la carpeta de trabajo no se toca.

### Cambiado
* Visor, Descargas: borrar un fichero **no** lo marca como descartado si la carpeta de esa cuenta conserva otra copia con el mismo media id (también entre foto y vídeo). Los ficheros sueltos de la raíz se comparan solo con la raíz. En la biblioteca ya era así.

### Archivos
* `exchange/pull.py` (`copied_files`), `exchange/result_import.py`, `gui/exchange/pull_dialog.py`, `media_viewer/arrivals.py` (`sweep_files`), `media_viewer/trash.py`.
* Tests: `tests/exchange/test_import_discarded.py` (nuevo), `tests/media_viewer/test_viewer_trash.py`.

### Pruebas
* `python -m pytest -q`: 1353 pasan. Sin probar con la carpeta compartida real ni sobre `Telegram_Desktop` real.

## v5.44.1 - fix: la retención antes de la biblioteca ve `{id}` con cualquier extensión (feat-run-43)

Fecha: 2026-12-22 · Rama: `master`

### Corregido
* Un `{id}.webp`, `{id}.mov` (o cualquier extensión que no sea `jpg`, `jpeg`, `mp4`) llegaba a la biblioteca o al almacén sin renombrar y sin preguntar. Una carpeta con solo esos ficheros se movía entera (`NO_FILES`, `moved=True`, reproducido en test).
* Ahora se retienen como los demás: la carpeta no se mueve (`NEEDS_DECISION`) salvo «solo mover», y el aviso dice cuántos tienen una extensión que el renombrador no admite (se convierten o se cambia en el visor).
* Visor: los avisos de retención de Renombrar y Convertir siguen la misma regla.

### Cambia en el uso
* Una cuenta con alguno de esos ficheros ya no se renombra hasta que los conviertas o elijas «solo mover» (antes se renombraba el resto y los otros viajaban con la carpeta).
* Las carpetas que ya estaban **pendientes de mover** (biblioteca desconectada) no se vuelven a comprobar.
* Lo que ya llegó antes a la biblioteca no se toca.

### Pruebas
* `python -m pytest -q`: 1348 pasan, 1 omitida (Tk sin pantalla). Sin probar en `G:` real.

## v5.44.0 - Mover ficheros entre carpetas desde el visor (feat-uc2-48)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* Visor: **Mover a…** sobre uno o varios ficheros (clic derecho, botón **📂 Mover…**) y arrastrándolos sobre el árbol.
* Selector con buscador y subcarpeta (`reels`, `story`, `highlights`, que se crea si falta) y vista previa en el mismo diálogo.
* Solo dentro del mismo árbol. En la biblioteca, índice y contadores al día y aviso al pasar a otra cuenta.
* Las carpetas que quedan vacías se eliminan (y la ficha, si la cuenta no está en lotes); `Ctrl+Z` las devuelve. Nunca sobrescribe.

### Archivos
* Nuevos: `media_viewer/file_move.py`, `media_viewer/ui/move_dialog.py`, `tests/media_viewer/test_viewer_move_files.py`, `tasks/done/v5/feat-uc2-48.md`.
* Modificados: `media_viewer/ui/window.py`, `center.py` y `dragdrop.py` (los ficheros se arrastran), `file_ops.py`, locales, documentación y versión.

### Pruebas
* `python -m pytest -q`: 1343 pasan. Sin probar en `G:`, en `Telegram_Desktop` real ni el arrastre con ratón real.

## v5.43.0 - Convertir imágenes a JPEG y vídeos a MP4 desde el visor (feat-uc2-47)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* Visor: **Convertir…** en el clic derecho de uno o varios ficheros. Imágenes (también las que dicen `.jpg` y son WEBP o PNG) a JPEG; vídeos a MP4, copiando sin recodificar cuando se puede.
* Vista previa con lo que se omite (ya está en ese formato, animada, sin `ffmpeg`, nombre ocupado) y avisos; barra de progreso con **Cancelar**.
* El original va a la papelera del visor (no se anota como descartado) y el nuevo conserva su fecha. `Ctrl+Z` deshace.

### Archivos
* Nuevos: `media_viewer/convert.py`, `media_viewer/ui/convert_dialog.py`, `tests/media_viewer/test_viewer_convert.py`, `tasks/done/v5/feat-uc2-47.md`.
* Modificados: `media_viewer/ui/window.py`, `trash.py` y `library_trash.py` (`delete(prune=False)`), `file_ops.py`, locales, `requirements-viewer.txt`, documentación y versión.

### Pruebas
* `python -m pytest -q`: 1337 pasan, 1 omitida (Tk sin pantalla). Vídeo probado con `ffmpeg` real sobre clips generados de 1 s. Sin probar con ficheros reales grandes, en `G:`, en `Telegram_Desktop` real ni con ratón.

## v5.42.0 - Renombrar una selección de ficheros con patrón desde el visor (feat-uc2-46)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* Visor: con varios ficheros seleccionados, **Renombrar… (N)** (`F2`, clic derecho, botón **✏ Renombrar**) y **Cambiar extensión ▸**.
* Patrón `{nombre}` (o `{name}`), `{id}`, `{n}` / `{nnn}`, extensión aparte y contador inicial; vista previa de cada nombre con omitidos y avisos primero.
* Todo en una sola operación con un solo `Ctrl+Z`. Lo que no se puede renombrar se omite y se dice; el resto se hace.
* Si un deshacer no puede con algún fichero, `Ctrl+Z` se puede volver a pulsar (también con uno solo).

### Archivos
* Nuevos: `media_viewer/ui/rename_many_dialog.py`, `tasks/done/v5/feat-uc2-46.md`.
* Modificados: `media_viewer/file_ops.py`, `media_viewer/ui/window.py`, locales, `tests/media_viewer/test_viewer_rename.py`, documentación y versión.

### Pruebas
* `python -m pytest -q`: 1330 pasan. Sobre 5.000 ficheros temporales en disco local: vista previa 1,1 s (7,5 s si cambia la extensión, la primera vez), renombrar 10 s, deshacer 8 s. Sin medir ni probar en `G:`, `Telegram_Desktop` real ni con ratón y teclado reales.

## v5.41.0 - Renombrar y cambiar extensión de un fichero desde el visor (feat-uc2-45)

Fecha: 2026-12-22 · Rama: `master`

### Añadido
* Visor multimedia: **Renombrar…** (`F2`, clic derecho y botón **✏ Renombrar**) y **Cambiar extensión ▸** sobre un fichero, en Descargas y en la biblioteca.
* Diálogo con vista previa en vivo: nombre nuevo, motivos que lo impiden y avisos (retención antes de `G:`, formato de la biblioteca, media id, extensiones que la app no admite, contenido distinto de la extensión).
* Nunca sobrescribe (Descargas: se omite; biblioteca: sufijo ` (1)`). `Ctrl+Z` deshace. Diario en `.trash\ops` / `.visor_ops`.
* No se renombra durante una ejecución (biblioteca, o la raíz de Descargas), ni ficheros de menos de 30 s o a medio descargar, ni en la vista de Duplicados.

### Archivos
* Nuevos: `media_viewer/file_ops.py`, `media_viewer/ui/rename_dialog.py`, `tests/media_viewer/test_viewer_rename.py`, `tasks/done/v5/feat-uc2-45.md`.
* Modificados: `media_viewer/ui/window.py`, `gui/shared/locales/es.json` y `en.json`, documentación y versión.

### Pruebas
* `python -m pytest -q`: 1319 pasan, 1 omitida. Sin probar en `G:` real, ni en `Telegram_Desktop` real, ni con el ratón y teclado reales.

## v5.40.1 - fix: «Ejecutar por HTTP» pasa a ser un Run normal sin bot (feat-run-45)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript

### Corregido
* **Mismo Run que con el bot, pero por HTTP.** *Lote ▸ Ejecutar por HTTP…* y *Descargar por http…* (clic derecho) ya no usan un hilo propio: lanzan `run_continue --http-only` (nuevo, con `--http-interval` y `--http-limit`). Así tienen el mismo orden, la misma barra de estado (cuenta actual, restantes, `Http[n]`, tiempo, %), la tabla de cuentas en vivo con la cuenta en curso resaltada, **Run desactivado y Detener/Pausar activados**, y el cierre del Run (*Por renombrar*, etc.).
* **Orden.** Antes iba por orden de alta; ahora usa la política del Run normal (`non_story_sweep_accounts`): de menos a más URLs abiertas, más reels primero, etc.
* **Cuentas con estado desfasado.** Cuentas con todas sus URLs completadas pero en `PENDING`/`PROCESSING` (por descargas manuales anteriores o un Run interrumpido) se cierran como `COMPLETED` al ejecutar; ya se cierran también tras cada URL de una descarga manual.
* **Cifras de la modal.** Ahora explica: cuentas y URLs del lote, cuántas ya están completadas, cuántos posts/reels se bajan y de cuántas cuentas, y cuántas stories quedan fuera (lote 435: 37 cuentas y 75 URLs son los totales; 62 por bajar de 24 cuentas).

### Comportamiento del modo `--http-only`
* No abre Telegram ni usa cuarentena. Stories y highlights se saltan y quedan pendientes (la cuenta no se completa) para un Run con bot.
* Un fallo HTTP deja la URL en `RETRY_PENDING` y entra en la ronda de reintentos como siempre. Sin sesión, sesión rechazada, 429 repetido o límite alcanzado: la ejecución se detiene (reanudable) sin marcar nada como fallido.

### Archivos
* `http_fallback/coordinator.py` (`http_only`), `http_fallback/manual.py` (`http_batch_summary`, `accounts_downloaded_since`; sin `list_http_batch_candidate_ids`), `orchestration/account_orchestrator.py`, `orchestration/batch_orchestrator.py`, `cli/main.py`, `gui/run/process_runner.py`, `gui/run/controller.py`, `gui/batch_accounts/problem_urls.py`, locales, tests (`tests/orchestration/test_http_only_run.py` nuevo), documentación.

### Pruebas
* `python -m pytest -q` completo. Prueba real del CLI sobre una copia de la base del lote 435 y sin sesión HTTP (no se tocó Instagram): arranca sin Telegram, empieza por la cuenta con menos URLs, cierra las cuentas desfasadas y se detiene con el aviso de sesión.
* Sin probar: descarga real contra Instagram y la GUI con el ratón.

## v5.40.0 - feat: descargar por HTTP una cuenta o todo el lote sin pasar por el bot (feat-run-45)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript

### Añadido
* **Lote ▸ Ejecutar por HTTP…** (con el bot caído): descarga por HTTP todos los posts y reels no completados del lote abierto, cuenta por cuenta, sin tocar el bot. Misma ventana que «Completar por http» (todas o primeras N, espera entre URLs solo para esa ejecución, estimación de tiempo).
* Las cuentas que quedan con **todas** sus URLs completadas se cierran solas (`COMPLETED`); si todo el lote queda completo pasa a *Por renombrar*. Las cuentas con stories/highlights pendientes quedan abiertas para el bot.
* Clic derecho de una cuenta: *Completar por http…* pasa a **Descargar por http…** (`Completar cuenta ▸`). Descarga sus URLs en cualquier estado, también *Pendientes* sin haberse ejecutado.

### Archivos
* Modificados: `http_fallback/manual.py` (`list_http_batch_candidate_ids`, `close_finished_accounts`, `close_accounts=`), `gui/batch_accounts/problem_urls.py`, `gui/batch_accounts/panel.py`, `gui/chrome/menubar.py`, locales es/en, tests, documentación y versión. Nuevo: `tasks/done/v5/feat-run-45.md`.

### Pruebas
* `python -m pytest -q tests/http_fallback tests/gui` (nuevo test de candidatos del lote y cierre de cuentas, con coordinador simulado). Sin probar: descarga real contra Instagram.

## v5.39.0 - feat: arrastrar y soltar cuentas y carpetas sobre el árbol del visor (feat-gui-75)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Cuarto y último feat de la fase F3 del visor

### Añadido
* Se pueden arrastrar cuentas y carpetas (desde el centro o desde el árbol) y soltarlas sobre una carpeta de la biblioteca en el árbol. Soltar abre la misma vista previa que «Mover a…»: nada se mueve hasta pulsar **Ejecutar**; `Ctrl+Z` lo deshace.

### Comportamiento
* Solo las carpetas se arrastran (no los ficheros). El árbol solo acepta soltar sobre carpetas del catálogo: no sobre cuentas, *Favs* / *Inactivas* / *Deleted*, Descargas, la propia carpeta ni sus subcarpetas.
* Mismo plan, guardas (marca `.ig_biblioteca`, `G:` desconectado), cambios de estado y olvido de hashes que «Mover a…» y «Mover varias». La acción se ejecuta cuando termina el arrastre.

### Archivos
* Nuevos: `media_viewer/ui/dragdrop.py`, `tasks/done/v5/feat-gui-75.md`.
* Modificados: `media_viewer/library_move.py`, `ui/window.py`, `ui/center.py`, `ui/panels.py`, `MODULE.md`, `tests/media_viewer/test_viewer_library_move.py`, documentación y versión.

### Pruebas
* `python -m pytest -q` (con `.venv`); nuevo: arrastre y soltar con los eventos de Qt enviados al árbol (qué se arrastra, dónde se acepta, vista previa, cancelar, ejecutar y deshacer).
* Sin probar: el arrastre con el ratón real, y mover en `G:` real.

## v5.38.0 - feat: mover varias cuentas o carpetas de la biblioteca desde el visor (feat-uc2-44)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Tercer feat de la fase F3 del visor

### Añadido
* Botón **📂 Mover…** en la barra de acciones y **Mover a… (N)** en el clic derecho de una selección de cuentas o carpetas de la biblioteca. Una sola vista previa, un solo `Ctrl+Z`.

### Comportamiento
* Cuentas y carpetas se pueden mezclar. Lo que va dentro de otra carpeta seleccionada viaja con ella. Lo que no se puede mover (categorías, lo que no está en el catálogo, un nombre ya existente en el destino, una cuenta en un lote en ejecución) se omite con una nota y no bloquea el resto; si no queda nada, no se ejecuta.
* El selector de destino no ofrece ninguno de los elementos que se mueven ni lo que tienen dentro.
* Mismas guardas, cambios de estado en la vista previa y olvido de hashes que en «Mover a…».

### Archivos
* Nuevo: `tasks/done/v5/feat-uc2-44.md`.
* Modificados: `media_viewer/library_move.py`, `ui/window.py`, `MODULE.md`, `gui/shared/locales/`, `tests/media_viewer/test_viewer_library_move.py`, documentación y versión.

### Pruebas
* `python -m pytest -q` (con `.venv`); nuevos: plan de varios (mezcla, anidado, categoría), choques y «nada que mover», y la ventana con el botón y el menú.
* Sin probar: mover en `G:` real y los diálogos con el ratón.

## v5.37.0 - feat: mover una cuenta o carpeta de la biblioteca desde el visor (feat-uc2-43)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Segundo feat de la fase F3 del visor

### Añadido
* Clic derecho en una cuenta o carpeta de la biblioteca → **Mover a…**: selector de destino (árbol del catálogo, buscador y **Nueva carpeta…**), vista previa con los cambios de estado y confirmación. `Ctrl+Z` lo deshace.

### Comportamiento
* Usa `plan_move_account` / `plan_move_folder` de `FsOperationService`; el estado según carpeta (`-Inactive` / `-Deleted`) lo aplica `AccountLifecycleService` y la vista previa lo dice antes. Un nombre repetido en el destino es conflicto (sin sufijo); las categorías de primer nivel no se mueven; una cuenta en un lote en ejecución, tampoco.
* Se olvidan los hashes de duplicados de lo movido (`HashStore.forget_under`) y, al deshacer, los del destino.
* Las carpetas contenedoras que se quedan sin cuentas se conservan.
* Mismas guardas que «Nueva carpeta…»: marca `.ig_biblioteca`, `G:` desconectado y vista grande soltada antes de mover.

### Archivos
* Nuevos: `media_viewer/ui/folder_picker.py`, `tasks/done/v5/feat-uc2-43.md`.
* Modificados: `media_viewer/library_move.py`, `content.py`, `ui/window.py`, `MODULE.md`, `gui/shared/locales/`, `tests/media_viewer/test_viewer_library_move.py`, documentación y versión.

### Pruebas
* `python -m pytest -q` (con `.venv`); nuevos: mover cuenta (estado y deshacer), mover carpeta con cuentas, choque de nombre, destinos, `forget_under`, ventana con el selector sustituido y selector.
* Sin probar: mover en `G:` real y los diálogos con el ratón.

## v5.36.0 - feat: nueva carpeta en la biblioteca desde el visor (feat-uc2-42)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Primer feat de la fase F3 del visor

### Añadido
* Clic derecho en una carpeta de la biblioteca (grupo o carpeta de persona, no una cuenta) → **Nueva carpeta…**: pide el nombre, enseña la vista previa (pasos, conflictos, cambios de estado) y solo crea al ejecutar.
* **Ctrl+Z** deshace la creación (la carpeta vuelve a quitarse si sigue vacía).

### Comportamiento
* Todo pasa por `FsOperationService` (`plan_mkdir` → `execute` → `undo`): diario, filas del catálogo y espejo `accounts_lite`, igual que en el catálogo de la app. Nunca sobrescribe: un nombre repetido o inválido es un conflicto y *Ejecutar* queda desactivado.
* No se opera con la marca `.ig_biblioteca` (la app o un lote mueve carpetas) ni con `G:` desconectado. Antes de ejecutar se suelta la vista grande.
* Revisado para los feats siguientes: `media_index` va por cuenta (no guarda ruta) y `FsOperationService` ya actualiza `catalog_folders` y `catalog_accounts`; no falta nada al mover.

### Archivos
* Nuevos: `media_viewer/library_move.py`, `media_viewer/ui/plan_dialog.py`, `tests/media_viewer/test_viewer_library_move.py`, `tasks/done/v5/feat-uc2-42.md`.
* Modificados: `media_viewer/ui/window.py`, `media_viewer/MODULE.md`, `gui/shared/locales/`, documentación y versión.

### Pruebas
* `python -m pytest -q` (con `.venv`); nuevos: `tests/media_viewer/test_viewer_library_move.py` (lógica, guardas y ventana con diálogos sustituidos).
* Sin probar: creación real en `G:` y la ventana con el ratón.

## v5.35.0 - feat: duplicados por contenido idéntico con hashes guardados (feat-uc2-41)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Tercer y último feat de la fase F2b del visor

### Añadido
* **Duplicados ▾ → Contenido idéntico** (y clic derecho → Duplicados ▸). Compara por etapas: tamaño, hash de los primeros 64 KB y hash del fichero entero (solo si coinciden los dos anteriores).
* Los hashes (ruta, tamaño, fecha, hash) se guardan en `data/media_hashes.sqlite`: un fichero sin cambios no se vuelve a leer, y una búsqueda cancelada conserva lo calculado.
* Antes de leer, si pueden ser más de 256 MB, se pregunta cuántos ficheros y cuántos GB (mínimo y máximo) se leerán.
* Avance visible (etapa, ficheros y GB leídos) y cancelable; **☑ Marcar sobrantes** también sirve aquí.

### Comportamiento
* No se leen los ficheros modificados en los últimos 30 s (pueden estar descargándose); salen contados como «no leídos».
* Antes de borrar se comprueba además la fecha (no solo el tamaño), porque un hash solo vale para esa fecha. Al borrar, se olvidan los hashes de lo eliminado.
* Si lo borrado tiene otro media id que el que se queda, sí se anota como descartado.
* Una caché corrupta se aparta como `.bad` y se empieza otra. Nunca bloquea la búsqueda.
* Lectura con 2 hilos: en disco duro más hilos solo añaden desplazamientos.

### Archivos
* Nuevos: `media_viewer/content.py`, `tests/media_viewer/test_viewer_content.py`, `tasks/done/v5/feat-uc2-41.md`.
* Modificados: `media_viewer/` (`duplicates.py`, `ui/collector.py`, `ui/window.py`, `MODULE.md`), `gui/shared/locales/`, documentación y versión.

### Pruebas
* `python -m pytest -q` (con `.venv`).
* `G:` real, solo lectura y con la caché fuera del proyecto: una cuenta de 6.657 ficheros (223 con tamaño repetido) tardó 7 s (63 grupos, 72 sobrantes); la segunda pasada, 0,1 s. Biblioteca entera, solo el plan: 574.750 ficheros con tamaño repetido, entre 35 GB y 278 GB por leer.
* Sin probar: la biblioteca entera por contenido (horas) y el borrado real en `G:`.

## v5.34.0 - feat: marcar sobrantes y borrar duplicados en el visor (feat-uc2-40)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Segundo feat de la fase F2b del visor

### Añadido
* La vista de duplicados permite eliminar (botón, `Supr`, clic derecho y vista grande), con la misma papelera, deshacer, índice, carpetas vacías y ficha.
* **☑ Marcar sobrantes** (solo *Mismo media id*): selecciona todos menos el que se queda, nunca en grupos de varias cuentas. Activa **Seleccionar** para que un clic no pierda las marcas.

### Comportamiento
* Antes de mover se comprueba en disco que la copia que se queda sigue ahí con el mismo tamaño; si no, ese grupo no se toca. Tampoco un fichero cambiado desde la búsqueda ni un enlace al mismo fichero.
* La confirmación avisa de los grupos que se quedarían sin ninguna copia.
* Si queda una copia con el mismo media id (también en otra cuenta o en Descargas), no se anota como descartado.
* Tras borrar, los ficheros que se quedan solos salen de la lista; deshacer los devuelve.

### Archivos
* Nuevo: `tasks/done/v5/feat-uc2-40.md`.
* Modificados: `media_viewer/` (`duplicates.py`, `trash.py`, `library_trash.py`, `ui/window.py`, `MODULE.md`), `gui/shared/locales/`, tests, documentación y versión.

### Pruebas
* `python -m pytest -q` (con `.venv`).
* Biblioteca de mentira: 400 cuentas, 8.000 sobrantes marcados, borrados (18 s) y restaurados (12 s).
* Sin probar en real: borrado de duplicados en `G:` y en `Telegram_Desktop`.

## v5.33.0 - feat: duplicados por media id y por tamaño en el visor (feat-uc2-39)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Primer feat de la fase F2b del visor

### Añadido
* Botón **Duplicados ▾** y submenú **Duplicados ▸** del clic derecho: *Mismo media id* y *Mismo tamaño y extensión*.
* Busca en las carpetas seleccionadas o en lo que se está viendo (cuenta, agrupación o biblioteca entera), con sus `reels`, `story` y `highlights`; desde «Mostrar solo», solo ese tipo.
* Resultados agrupados con cuenta, ruta, número de grupo y cuál se queda (el mayor; a igualdad, el más antiguo). Los grupos de varias cuentas no proponen ninguno.
* Búsqueda en un hilo, con avance y botón **Cancelar búsqueda**.

### Comportamiento
* Solo lectura: en la vista de duplicados no se puede eliminar (llega con el siguiente feat).
* Una foto y un vídeo con el mismo media id (portada y vídeo) no forman grupo.
* Los ficheros sin media id no se comparan por media id; el número sale en la barra de estado.

### Corregido
* Cierre ocasional con violación de acceso: un hilo de lectura que terminaba podía destruir su objeto Qt fuera del hilo de la interfaz. Al parar, ahora se espera a los hilos (ya fallaba antes de este feat: 8 de 25 ejecuciones de los tests de ventana).

### Archivos
* Nuevos: `media_viewer/duplicates.py`, `tests/media_viewer/test_viewer_duplicates.py`, `tasks/done/v5/feat-uc2-39.md`.
* Modificados: `media_viewer/` (`collect.py`, `files.py`, `view.py`, `ui/window.py`, `ui/center.py`, `ui/collector.py`, `MODULE.md`), `gui/shared/locales/`, documentación y versión.

### Pruebas
* `python -m pytest -q` (con `.venv`).
* `G:` real, solo listado: 1.134.518 ficheros en 30 s; por media id 31.560 grupos (sobrarían 7.575, 6,5 GB; 24.012 de varias cuentas).
* La vista se ha revisado con capturas sobre datos de prueba. Sin probar a mano con el ratón sobre `G:`.

## v5.32.0 - feat: carpetas vacías y ficha en la biblioteca (feat-uc2-38)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Quinto y último feat de la fase F2 del visor

### Añadido
* Al borrar en la biblioteca se eliminan las carpetas que quedan vacías (`reels`, `story`, `highlights`, `tagged`, `.thumb.stogram` y la de la cuenta). La confirmación las lista antes.
* **Eliminar** sobre una carpeta de cuenta o subcarpeta ya vacía (clic derecho, botón o `Supr`).
* Si desaparece la carpeta de la cuenta, su **ficha se elimina**, salvo que la cuenta esté en algún lote: entonces se conserva, sin carpeta.
* **Deshacer** y **Restaurar** recuperan carpetas y ficha.

### Comportamiento
* Pasa por `FsOperationService` (diario `fs_operations`, deshacer y recuperación). Tipos nuevos: `PRUNE_DIR`, `UNPRUNE_DIR`, `CARD_OFF`, `CARD_ON`.
* `Thumbs.db`, `desktop.ini`, `.DS_Store` y `._*` no impiden que una carpeta cuente como vacía. Cualquier otra carpeta o fichero la mantiene.
* La carpeta de la cuenta se conserva si tiene un lote sin terminar, datos en el almacén, cuarentena activa u otra cuenta dentro.
* La ficha también se conserva si tiene registros de papelera de cuentas, almacén o cuarentena. Las carpetas contenedoras nunca se tocan.
* No se restauran ficheros en una ficha distinta que haya reutilizado el número de la borrada.

### Archivos
Nuevos: `library/prune.py`, `tasks/done/v5/feat-uc2-38.md`. Modificados: `library/{fsops,fsops_plan}.py`, `media_viewer/{library_trash.py,ui/window.py}`, textos, tests, docs y versión.

### Pruebas
`python -m pytest -q` con el `.venv`: 1267 OK. Sobre una copia de dos cuentas reales y de la base: 230 ficheros borrados, una ficha conservada sin carpeta y otra eliminada; al restaurar, ficheros, carpetas y fichas iguales que al principio. No probado: `G:` real, el ratón ni carpetas abiertas en el Explorador.

## v5.31.0 - feat: borrar ficheros en la biblioteca desde el visor (feat-uc2-37)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Cuarto feat de la fase F2 del visor

### Añadido
* En la biblioteca del visor, **Eliminar** ficheros (botón, `Supr`, clic derecho y vista grande), también desde Favs, Inactivas, Deleted y *Mostrar solo*.
* Confirmación con vista previa: cuántos ficheros, tamaño, cuentas, nombres y a dónde van.
* Papelera en el mismo disco (`.trash\files` dentro de la biblioteca), con *Deshacer*, *Restaurar* y *Vaciar*. La *Papelera* del visor muestra las dos.

### Comportamiento
* Tras borrar o restaurar se actualizan el índice, los contadores y la fecha del último contenido de la cuenta.
* Lo borrado se anota en `media_discarded` (origen `library`): no se vuelve a descargar. No se anota si la cuenta conserva otra copia.
* Restaurar sigue a la cuenta si cambió de carpeta; si ya no tiene carpeta, el fichero se queda en la papelera.
* No se eliminan carpetas, ni vacías. No se borra fuera de las carpetas de cuenta ni en cuarentena, ni mientras la app mueve carpetas de la biblioteca (mover, deshacer, volcar, renombrar, papelera de cuentas).
* La sincronización con el disco no entra en `.trash`.
* El corte del escaneo de Chrome se mantiene aunque a una cuenta no le quede ningún fichero.

### Archivos
Nuevos: `media_viewer/library_trash.py`, `media_viewer/ui/reindex.py`, `tests/media_viewer/test_viewer_library_delete.py`, `tasks/done/v5/feat-uc2-37.md`. Modificados: `media_viewer/{trash.py,ui/{window,center,panels,trash_dialog}.py}`, `library/{scanner,fsops,trash}.py`, `staging/service.py`, `filesystem/run_lock.py`, `chrome_scan/{discards,job}.py`, `gui/run/integrated_rename.py`, textos, tests, docs y versión.

### Pruebas
`python -m pytest -q` con el `.venv`: 1262 OK, 1 omitida (antes de subir la versión). Sobre una copia de dos cuentas reales y de la base: 273 stories eliminadas (0,6 s) y restauradas (0,5 s), ficheros y contadores iguales que al principio. No probado: borrar en `G:` real, el ratón ni miles de ficheros repartidos.

## v5.30.0 - feat: abrir el visor en una carpeta desde la app (feat-gui-74)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Tercer feat de la fase F2 del visor

### Añadido
* Clic derecho de una cuenta del catálogo, **Carpeta ▸ Ver en el visor: biblioteca / descargas**.
* Clic derecho de una cuenta del lote, **Carpeta ▸ Ver en el visor: descargas / biblioteca** (no exige que la cuenta esté Completada).
* Clic derecho de una carpeta del árbol del catálogo, **Ver / copiar ▸ Ver en el visor: biblioteca**.
* Con el visor ya abierto, va a esa carpeta y pasa al frente.

### Comportamiento
* *Abrir carpeta* de las cuentas del lote y *Copiar ruta* de las carpetas pasan a esos submenús.
* *Ver ▸ Visor multimedia…* con el visor abierto lo trae al frente en vez de avisar.

### Archivos
Nuevos: `tasks/done/v5/feat-gui-74.md`. Modificados: `gui/library/media_viewer_actions.py`, `gui/library/fsops_actions.py`, `gui/catalog/panel.py`, `gui/batch_accounts/panel.py`, `media_viewer/{launch,__main__}.py`, `media_viewer/ui/{app,window}.py`, textos, tests, docs y versión.

### Pruebas
`python -m pytest -q` con el `.venv`: 1256 OK, 1 omitida (una prueba de menús que se salta cuando Tk no arranca; ejecutada aparte, pasa). No probado: los menús con el ratón ni que Windows traiga la ventana al frente.

## v5.29.0 - feat: Favs, Inactivas, Deleted y «Mostrar solo» en la biblioteca del visor (feat-gui-73)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Segundo feat de la fase F2 del visor

### Añadido
* Árbol: **★ Favs**, **Inactivas** y **Deleted**, con la carpeta real de cada cuenta como etiqueta.
* Filtro **Carpetas** (Normal, + Deleted, + Inactive, + Ambas y los «Solo»), como en el catálogo. Por defecto *+ Ambas*; se recuerda.
* **Mostrar solo** sobre la biblioteca, una categoría, una cuenta, varias carpetas seleccionadas o las agrupaciones. Sigue siendo solo lectura.

### Comportamiento
* *Mostrar solo* ordena por **Cuenta** (A a Z, lo más nuevo primero) y al salir devuelve el orden anterior.
* La rejilla aguanta cientos de miles de ficheros: añade filas sin rehacer la lista, coloca por lotes y calcula las fechas fuera del hilo de la interfaz.

### Archivos
Nuevos: `tasks/done/v5/feat-gui-73.md`. Modificados: `media_viewer/{library,collect,view}.py`, `media_viewer/ui/{window,center,panels,collector}.py`, textos, tests, docs y versión.

### Pruebas
`python -m pytest -q` con el `.venv`: 1254 OK. Con una copia de la base y `G:` real en lectura: storys 157.595 ficheros en 23 s (parón máximo 0,5 s, 390 MB); posts 551.908 en 38 s (0,8 s, 1,1 GB). Los tiempos pueden llevar caché de Windows. No probado: uso a mano, arranque en frío ni `G:` desconectado.

## v5.28.0 - feat: la biblioteca en el visor multimedia, solo lectura (feat-gui-72)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Primer feat de la fase F2 del visor

### Añadido
* El árbol del visor muestra **Biblioteca (G:)** con las categorías, carpetas de persona y cuentas del catálogo (también las eliminadas), con número de elementos y color de favorita, inactiva o eliminada.
* Navegar la biblioteca, ver en grande, *Ver todo junto* y buscar carpetas o cuentas en el árbol.
* Sin `G:` la biblioteca se ve deshabilitada.
* `--library <carpeta>` para probar sobre una copia.

### Comportamiento
* La biblioteca es de **solo lectura**: no hay *Eliminar* ni *Mostrar solo*. No se listan las carpetas ocultas (`.trash`, `.thumb.stogram`); `07.QUARANTINE` no sale en el árbol.
* La biblioteca no se vigila: **F5** la vuelve a leer.

### Archivos
Nuevos: `media_viewer/library.py`, `tests/media_viewer/test_viewer_library.py`, `tasks/done/v5/feat-gui-72.md`. Modificados: `media_viewer/tree.py`, `media_viewer/__main__.py`, `media_viewer/ui/{app,window,panels,large}.py`, textos, docs y versión.

### Pruebas
`python -m pytest -q` con el `.venv`: 1250 OK, 1 omitida. Comprobado con una copia de la base y `G:` real en lectura: árbol de 1.305 cuentas en 0,34 s y captura de pantalla. No probado: uso a mano, `G:` desconectado de verdad ni la carpeta de una cuenta muy grande.

## v5.27.0 - feat: «Mostrar solo» en el visor multimedia (feat-gui-71)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Cuarto y último feat de la fase F1 del visor

### Añadido
* **Mostrar solo** storys / reels / posts / highlights (botón de la barra y clic derecho de carpeta, también con varias seleccionadas): junta en una rejilla los ficheros de todas las cuentas de debajo, con la etiqueta de la cuenta.
* Orden por **Cuenta**, búsqueda por cuenta, carga por tandas con «carpeta N de M»; navegar la cancela.

### Archivos
Nuevos: `media_viewer/collect.py`, `media_viewer/ui/collector.py`, `tests/media_viewer/test_viewer_show_only.py`, `tasks/done/v5/feat-gui-71.md`. Modificados: `media_viewer/ui/window.py`, `media_viewer/ui/center.py`, textos, docs y versión.

### Pruebas
`python -m pytest -q` con el `.venv`: 1249 OK. Pantalla revisada en una captura sobre una copia. No probado: uso a mano, `Telegram_Desktop` real ni con un lote en marcha.

## v5.26.0 - feat: los descartados en el visor cuentan como presentes (feat-uc2-36)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Tercer feat de la fase F1 del visor

### Cambiado
* Escaneo de Chrome: los posts y reels descartados entran en el corte y en `known_recent_ids`. El corte nunca pasa de una URL de la cuenta que siga sin completar. Una cuenta sin índice sigue como antes.
* Importar el resultado, feed «Para ti» y lote de cuentas nuevas: lo descartado cuenta como ya descargado. De un carrusel de cuenta privada descartado en parte entran los ficheros que quedan.
* Si un descartado vuelve a descargarse (bot, HTTP o Chrome) va a la papelera del visor y se anota (origen `arrived`).
* Restaurar borra todas las marcas de ese media id, también las de copias anteriores.
* Renombrado: una cuenta nueva cuya carpeta quedó vacía porque todo estaba descartado sale como *sin ficheros*.

### Archivos
Nuevos: `chrome_scan/discards.py`, `media_viewer/arrivals.py`, `tests/chrome_scan/test_discarded.py`, `tasks/done/v5/feat-uc2-36.md`. Modificados: `chrome_scan/` (`job`, `result`, `feed`, `newaccounts`), `db/discarded.py`, `media_viewer/trash.py`, `orchestration/url_job_processor.py`, `cli/main.py`, `http_fallback/manual.py`, `gui/chrome_scan/`, `renaming/service.py`, textos, docs y versión.

### Pruebas
`python -m pytest -q` con el `.venv`: 1246 OK. No probado: escaneo real en Chrome, lote real con Telegram, `Telegram_Desktop` ni `G:` reales.

## v5.25.0 - feat: borrar, papelera y deshacer en el visor multimedia (feat-uc2-35)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Segundo feat de la fase F1 del visor

### Añadido
* Borrar ficheros y carpetas de Descargas (botón, **Supr**, clic derecho, vista grande) y casillas **Seleccionar**.
* Papelera `.papelera_visor` junto a la carpeta de descargas: restaurar (sin sobrescribir), **Vaciar…** con confirmación y **Ctrl+Z**.
* Se quitan las carpetas multimedia y de cuenta que queden vacías; el catálogo no se toca.
* Tabla nueva `media_discarded` (base de la GUI) con los descartes por username y media id. El escaneo aún no la consulta (`feat-uc2-36`).
* Marca de ejecución (`.ig_ejecuciones`): con un lote o renombrado en marcha la raíz es de solo lectura.

### Cambiado
* Renombrado: una cuenta nueva cuya carpeta desapareció porque se descartaron sus ficheros sale como *sin ficheros* y no deja el lote pendiente.

### Archivos
Nuevos: `media_viewer/trash.py`, `media_viewer/ui/trash_dialog.py`, `db/discarded.py`, `filesystem/run_lock.py`, `tests/media_viewer/test_viewer_trash.py`, `tasks/done/v5/feat-uc2-35.md`. Modificados: `media_viewer/` (ventana, vista grande, rejilla, arranque), `cli/main.py`, `gui/run/integrated_rename.py`, `gui/library/media_viewer_actions.py`, `db/gui_migrations.py`, `renaming/service.py`, textos, docs y versión.

### Pruebas
`python -m pytest -q` con el `.venv`: 1239 OK (en pasadas anteriores, `test_theme` se saltó una vez por falta de pantalla Tk y un test temporal de `file_watcher` falló una vez; ambos OK al repetir). Borrado, papelera y deshacer revisados en capturas sobre una copia. No probado: uso a mano, `Telegram_Desktop` real, ni con un lote real en marcha.

## v5.24.0 - feat: visor multimedia de la carpeta de descargas, solo lectura (feat-gui-70)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Primer feat de la fase F1 del visor

### Añadido
* **Ver → Visor multimedia…** y botón en la barra: abre en proceso propio (PySide6) una ventana sobre `Telegram_Desktop`: árbol con número de elementos, miniaturas o detalles, orden, filtro, búsqueda, *Ver todo junto*, vista previa, vista grande (foto con zoom, vídeo con sonido, tira) y refresco en vivo.
* **Solo lectura**: no borra, mueve ni renombra. Lee cada fichero entero y lo cierra.
* Dependencias **opcionales**: `requirements-viewer.txt` (extra `viewer` en `pyproject.toml`); `inst1` no necesita instalarlas. Si faltan, el menú dice cómo instalarlas.

### Archivos
Nuevos: `src/ig_orchestrator/media_viewer/`, `gui/library/media_viewer_actions.py`, `gui/shared/static/icons/viewer.png`, `requirements-viewer.txt`, `tests/media_viewer/`, `tasks/done/v5/feat-gui-70.md`. Modificados: `gui/chrome/menubar.py`, `gui/shell/app.py`, `gui/shared/icons.py`, `locales/es.json`/`en.json`, `pyproject.toml`, `.gitignore`, docs y versión.

### Pruebas
`python -m pytest -q` con el `.venv`: 1228 OK. Vista grande y miniaturas revisadas en capturas sobre una copia de parte de `Telegram_Desktop` (fotos y vídeos reales; los fotogramas llegan al reproductor) y arranque del proceso comprobado. No probado: uso a mano con ratón, sonido audible, imagen del vídeo en pantalla, pantalla completa, carpeta grande, y refresco durante un lote real.

## v5.23.0 - feat: el estado de la cuenta sigue a la carpeta donde está (feat-uc2-34)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript · Fase F0 del visor multimedia

### Cambiado
* Regla única: una cuenta dentro de `09.DELETED` o de una carpeta `-Deleted` es **Eliminada**; dentro de `05.INACTIVE` o `-Inactive` es **Inactiva**. Eliminada manda. Las marcadas fuera de esas carpetas no cambian.
* **Sincronizar con el disco** (y aceptar un hallazgo de carpeta nueva o movida) aplica la regla; la consola lista cada cambio. También la aplican las sincronizaciones de una cuenta que siguen a renombrar y volcar.
* *Catálogo > Cuentas eliminadas de Instagram ▸ **Corregir estados según carpeta…*** (sustituye a *Etiquetar 09.DELETED…*): tabla con cuenta, carpeta, estado actual y nuevo; **Aplicar** / **Cancelar**. No mueve ni borra nada; guarda el estado anterior.
* `05.INACTIVE` cuenta como carpeta de inactivas también al mover desde la app.

### Instancias
`inst_sync/sql/003_status_follows_folder.sql` hace la misma corrección en `inst1` (ver `inst_sync/CAMBIOS.md`).

### Archivos
Nuevos: `tests/library/test_status_alignment.py`, `inst_sync/sql/003_status_follows_folder.sql`, `tasks/done/v5/feat-uc2-34.md`. Modificados: `library/account_lifecycle.py`, `library/scanner.py`, `gui/library/lifecycle_actions.py`, `scan_actions.py`, `gui/chrome/menubar.py`, `locales/es.json`/`en.json`, `tests/library/test_account_lifecycle.py`, docs y versión.

### Pruebas
`python -m pytest -q` (1210 OK en cuatro ejecuciones seguidas; en una, 16 de GUI se omitieron; el SQL se compara con el servicio). `tests/conftest.py` (nuevo) recoge basura tras cada prueba: la suite abortaba a veces (`Windows fatal exception 0x80000003`, objetos Tk liberados desde un hilo secundario; ya pasaba en v5.22.1) y tarda ~40 s más. `test_file_watcher` falló de forma intermitente por tiempos. Ensayo sobre dos copias de la base real: 389 cambios (350 Archivada y 16 Oculta a Eliminada; 19 Archivada y 4 Activa a Inactiva), servicio y SQL idénticos; la ventana se construyó con esas 389 filas. No probado: clics a mano en la ventana, SQL en `inst1`, aplicación sobre la base real.

## v5.22.1 - fix: menús reorganizados por temas (barra y clic derecho)

Fecha: 2026-12-20 · Rama: `master` · Sin cambios en el userscript

### Cambiado
* Barra: *Catálogo* queda con las acciones de la cuenta (y *Cuentas eliminadas de Instagram ▸*); nuevos menús **Escaneo** (disco, Chrome, feed «Para ti») y **Biblioteca** (auditoría, índice, ids repetidos, importar, operaciones de disco, papelera). *Lote* agrupa en *Renombrar ▸* e *Intercambio y almacén ▸*.
* Clic derecho del catálogo: submenús *Marcas ▸ / Estado ▸ / Carpeta ▸ / Escaneo ▸*. Clic derecho de cuentas del lote: *Completar cuenta ▸ / Sacar del lote ▸ / Ver URLs ▸ / Cuarentena ▸*; sus entradas se registran por clave, no por texto.
* Textos y documentación que citaban las rutas antiguas, actualizados. Regla de organización de menús en `CLAUDE.md` y `gui/CLAUDE.md`.

### Archivos
Nuevo: `tests/gui/test_menu_structure.py`. Modificados: `gui/chrome/menubar.py`, `gui/catalog/panel.py`, `gui/batch_accounts/panel.py`, `progress.py`, `locales/es.json`/`en.json`, `docs/manual-usuario.md`, `docs/tutorial-v5.md`, `README.md`, versión.

### Pruebas
`python -m pytest -q` (1205 OK, incluido el test de estructura de menús). No probado a mano con el ratón en la ventana real.

## v5.22.0 - feat: crear el lote de cuentas nuevas desde el escaneo (feat-gui-69)

Fecha: 2026-12-18 · Rama: `master` · Sin cambios en el userscript · Fase 4 (última) de `tasks/spikes/spike_new_accounts_scan.md`

### Añadido
* **Crear lote** en la ventana *Escaneo de cuentas nuevas*: nombre propuesto `Chrome_<fecha>_NEWS` (con sufijo `_2`… si existe), botón **Crear lote con las marcadas** y **Abrir lote** (`app._load_persisted_draft`, como el diálogo de escaneo). `newaccounts.build_newscan_draft` crea un `AccountDraft` **cuenta nueva** por fila completa (`owner_id`, `start_init_date` = primer post, `destination_path` = ruta de la fila —la carpeta contenedora, igual que el campo *Ruta* de «New account»—, stories off) con las URLs de posts y reels más nuevas primero y luego los highlights; `save_batch_draft` registra cada cuenta en el catálogo (`account_history`) al guardar, sin otro camino. Se filtran las URLs ya COMPLETADAS en otros lotes (`batch_urls`); una cuenta sin URLs nuevas se deja fuera y se avisa.
* **Candidatas tratadas:** `feed_candidate_accounts.batch_id`/`batch_name` (columnas añadidas solas, también a tablas antiguas). `mark_candidates_batched`: una candidata `NEW` pasa a `APPROVED` y sale de *Pendientes*; descartadas/renombradas conservan su estado. *Posibles cuentas a seguir* muestra la columna **Lote**; una candidata ya en un lote no se marca con *Marcar visibles*. Se reutiliza `APPROVED` + marca de lote en vez de un estado `ADDED` (evita reconstruir la tabla).
* Las filas del escaneo que entraron en un lote pasan a azul y no se pueden marcar otra vez.

### Archivos
Nuevos: `tests/chrome_scan/test_newscan_batch.py`, `tasks/done/v5/feat-gui-69.md`. Modificados: `chrome_scan/newaccounts.py`, `feed.py`, `schema.py`, `gui/chrome_scan/newscan_dialog.py`, `candidates_dialog.py`, `locales/es.json`/`en.json`, docs.

### Pruebas
`python -m pytest -q` (1205 OK; el lote se crea contra una base SQLite real con `save_batch_draft` y se comprueba el registro en el catálogo). No probado de punta a punta con el script en Chrome real ni con `G:` real. Fuera de alcance (spike): flujo automático opcional «escanear → lote → ejecutar» y descarga de highlights desde Chrome.

## v5.21.0 - feat: ventana «Escaneo de cuentas nuevas» con verificación (feat-gui-68)

Fecha: 2026-12-18 · Rama: `master` · Sin cambios en el userscript · Fase 3 de `tasks/spikes/spike_new_accounts_scan.md`

### Añadido
* **`gui/chrome_scan/newscan_dialog.py`** (clon de `feed_dialog.py`): ruta para todas, velocidad y tope de páginas; puente y código de enlace; cada cuenta se guarda al llegar por `/progress` y el resultado (completo o parcial) se valida contra el `.json` del job. Tabla con casilla, **Owner id**, **Primer post**, **Ruta**, **Posts**, **Reels**, **Highlights**, estado y **Falta / motivo** (`verify_account`). Una cuenta con algo que falta (o no escaneada) queda **no seleccionable**; la que llega completa se marca sola. Resumen «N completas, M con problemas, P pendientes». Doble clic abre el perfil; clic derecho: abrir, editar ruta / owner id / fecha (con validación), reescanear (nuevo job con esas filas) y quitar. La cuenta interrumpida por 🛑 queda *Pendiente*.
* **`newaccounts.py`:** `ScanRow`, `rows_from_plan`, `apply_account`, `is_interrupted`, `summary_counts`, `plan_for_rows`, `edit_owner_id`/`edit_first_post_date`/`edit_path`.
* «Escanear cuentas nuevas…» de *Posibles cuentas a seguir* abre esta ventana (`_chrome_newscan_open`, sin entrada de menú propia: no toca la barra).
* Aún sin «Crear lote»: llega en v5.22.0.

### Archivos
Nuevos: `gui/chrome_scan/newscan_dialog.py`, `tests/chrome_scan/test_newscan_window.py`, `tasks/done/v5/feat-gui-68.md`. Modificados: `chrome_scan/newaccounts.py`, `gui/chrome_scan/candidates_dialog.py`, `gui/chrome_scan/mixin.py`, `locales/es.json`/`en.json`, `tests/chrome_scan/test_newaccounts.py`, docs.

### Pruebas
`python -m pytest -q` (la ventana se prueba con Tk real y con un `ScanBridge` real recibiendo `/progress` y `/result` por HTTP). No probado con el script en Chrome real.

## v5.20.0 - feat: contrato `ig-newscan-result/1` y runner «▶ Cuentas nuevas» del userscript (feat-gui-67)

Fecha: 2026-12-18 · Rama: `master` · Userscript 3.11.0 · Fase 2 de `tasks/spikes/spike_new_accounts_scan.md`

### Añadido
* **Userscript 3.11.0:** botón **▶ Cuentas nuevas** (botonera A, grupo automático) → código de enlace → job `ig-newscan-job/1` del puente. Por cuenta, **solo lectura**: perfil (owner id con `extraerOwnerId`, `NOT_FOUND`/`PRIVATE_NO_ACCESS`/`RATE`, `USERNAME_CHANGED`, highlights con «Siguiente» del carrusel) → scroll de Publicaciones hasta el fin real del grid acumulando enlaces → `/usuario/reels/` igual → espera aleatoria → siguiente. Tope `max_pages` → `CUTOFF_NOT_REACHED` (sin fecha del primer post). Abortos 429/401/403/checkpoint y 🛑 (resultado parcial `user_stop` por el puente) como el job normal. Núcleo puro: `newscanNormalizar`, `newscanClasificarUrls`, `newscanPrimerPost`, `newscanFechaDeId`, `newscanHighlights`, `newscanCuentaAResultado`, `newscanConstruirResultado`, `newscanProgreso`.
* **`chrome_scan/newaccounts.py`:** `parse_newscan_result`/`parse_newscan_account` (esquema, `job_id` conocido y cuentas del job, ids string, fecha AAAA-MM-DD, **tipado**: clave = media code, el reel gana, sin duplicados; descarta URLs de otro usuario o no válidas con nota), `verify_account` (códigos: `status:<S>`, `owner_id[:motivo]`, `first_post_date`, `path`, `no_urls`, `private`), almacén `create_newscan_run`/`record_newscan_account`/`record_newscan_result`/`load_newscan_accounts` (tablas `chrome_newscan_runs`/`chrome_newscan_accounts`, creadas solas).
* **Puente:** `ScanBridge` acepta `ig-newscan-job/1` y valida `ig-newscan-result/1` en `/result` (`/progress` y `/job` como siempre; `/check` sigue siendo solo del feed).
* Aún sin ventana: la GUI no arranca este escaneo hasta v5.21.0 (el job se prepara con el botón de v5.19.0 y su `.json` se puede servir con un `ScanBridge`).

### Archivos
Nuevos: `tests/chrome_scan/test_newscan_result.py`, `tasks/done/v5/feat-gui-67.md`. Modificados: `chrome_scan/newaccounts.py`, `bridge.py`, `schema.py`, `userscript/tampermonkey-save-url.js`, `userscript/tests/test_pure_core.js`, `userscript/CLAUDE.md`, docs.

### Pruebas
`node --check`, `node userscript/tests/test_pure_core.js` (51 OK), `python -m pytest -q`. **El DOM de Instagram (grid, reels, carrusel de highlights con ≥ 8 burbujas, navegación) no se pudo probar aquí**: hay que reinstalar el script 3.11.0 en Tampermonkey y probarlo a mano.

## v5.19.0 - feat: casillas en «Posibles cuentas a seguir» y plan del escaneo de cuentas nuevas (feat-gui-66)

Fecha: 2026-12-18 · Rama: `master` · Sin cambios en el userscript · Fase 1 de `tasks/spikes/spike_new_accounts_scan.md`

### Añadido
* **Casillas** en *Posibles cuentas a seguir* (primera columna, independientes de la selección de filas y de Guardar/Descartar; se conservan al recargar). **Marcar visibles**, **Desmarcar** y **Escanear cuentas nuevas…** (activo con ≥ 1 marcada). Descartadas y Renombradas no se pueden marcar; las de origen catálogo no se marcan con «Marcar visibles» y avisan si se marcan a mano.
* **`chrome_scan/newaccounts.py`** (sin Tk): `NewScanPlan` (cuentas con ruta propia, ruta por defecto, tope 50, `max_pages`, velocidad), `to_dict()` = **`ig-newscan-job/1`**, `plan_from_candidates`, `save_newscan_job_file` (→ `data/chrome_jobs/<job_id>.json`), `can_tick`/`tick_by_default`.
* Ajuste `chrome.newscan.path` (por defecto `G:\4K Stogram\02.NEWS`) en *Configuración > Chrome > Cuentas nuevas: ruta por defecto*.
* Por ahora «Escanear cuentas nuevas…» solo guarda el plan y lo dice en la ventana: el runner del script llega en v5.20.0.

### Archivos
Nuevos: `chrome_scan/newaccounts.py`, `tests/chrome_scan/test_newaccounts.py`, `tasks/done/v5/feat-gui-66.md`. Modificados: `gui/chrome_scan/candidates_dialog.py`, `gui/settings/chrome_tab.py`, `locales/es.json`/`en.json`, docs.

### Pruebas
`python -m pytest -q`. Ventana con Tk real en pytest; no probado a mano con el escaneo real (aún no existe).

## v5.18.1 - fix: «Get URLs» reinicia el contador al cambiar de pestaña del perfil

Fecha: 2026-12-18 · Rama: `master` · Userscript 3.10.1

### Corregido
* El contador de **🔗 Get URLs** (y de 🎯) seguía acumulando al pasar de *Publicaciones* (`/usuario/`) a *Reels* (`/usuario/reels/`): solo se reiniciaba al cambiar de cuenta. Ahora `escanearPostsDelPerfil` guarda la pestaña (`obtenerCategoriaPerfil`) y, si cambia (`perfilCambioDePestana`, núcleo puro), vacía `profilePostUrls`/`profilePinnedCodes` y actualiza el contador. Abrir un post no cuenta como cambio. Prerrequisito del escaneo de cuentas nuevas (spike `tasks/spikes/spike_new_accounts_scan.md`).
* Medido en Chrome real antes del arreglo: 619 en posts → 620 tras abrir Reels de la misma cuenta.

### Archivos
Modificados: `userscript/tampermonkey-save-url.js`, `userscript/tests/test_pure_core.js`, `userscript/CLAUDE.md`

### Pruebas
`node --check`, `node userscript/tests/test_pure_core.js` y `python -m pytest -q`. El reinicio real al cambiar de pestaña no se pudo comprobar con el script nuevo en Chrome (hay que reinstalarlo en Tampermonkey).

## v5.18.0 - feat: «Posibles cuentas a seguir», estado «Renombrada» y avisos de cuentas que no son nuevas (feat-gui-65)

Fecha: 2026-12-18 · Rama: `master` · Sin cambios en el userscript

Algunas «cuentas nuevas» del feed no lo eran: la cuenta había **cambiado de usuario** o estaba en la app como **borrada / inactiva / en cuarentena** y volvió a aparecer.

### Añadido
* **Estado «Renombrada»** (`CANDIDATE_RENAMED`): botón y menú contextual en *Posibles cuentas a seguir* y en el *Informe del feed*. La saca de la lista de pendientes (no es «Descartar»: no es nueva) y nunca vuelve como nueva. Filtro *Renombradas (n)*.
* **Cuentas del catálogo no controladas que salen en el feed** (estado ≠ ENABLED o carpeta `07.QUARANTINE`/`-Deleted`/`-Inactive`): antes se ignoraban; ahora, al guardar el informe, pasan a ser candidatas con `origin = CATALOG` y se muestran con ⚠ («ya está en la app como X (DELETED): puede haber vuelto a la actividad; actualízala»). Nueva columna **Aviso** y nuevo filtro del informe *En la app sin controlar (n)*; sobre ellas también valen Guardar / Descartar / Renombrada.
* **Pistas de renombrado con datos locales** (`feed.candidate_hint`, sin consultar Instagram): usuario ya presente en el catálogo en cualquier estado; antiguo nombre de una cuenta (`account_usernames`); el post de ejemplo ya está en `media_index` bajo otra cuenta; nombre casi igual a uno del catálogo (`difflib`, ≥ 0,88, ≥ 5 letras). El *owner id* no viene en la página del feed, así que compararlo exigiría una petición a Instagram y no se hace.
* Migración: `feed_candidate_accounts` se reconstruye sola (el CHECK no admitía `RENAMED`; nueva columna `origin`), conservando los datos.

### Archivos
Modificados: `chrome_scan/feed.py`, `feed_report.py`, `schema.py`, `gui/chrome_scan/candidates_dialog.py`, `feed_report_dialog.py`, `locales/es.json`/`en.json`, `tests/chrome_scan/test_feed_report.py`, `test_feed_gui.py`; documentación y versión. Nuevo: `tasks/done/v5/feat-gui-65.md`.

### Pruebas
`python -m pytest -q`: 1157 passed (3 nuevos: candidatas del catálogo + Renombrada, pistas, migración de la tabla). No se probó con Instagram real ni con Tk a mano.

## v5.17.0 - feat: informe del feed «Para ti» (todo lo visto, qué se descargó y por qué) (feat-gui-64)

Fecha: 2026-12-18 · Rama: `master` · Userscript 3.10.0 · Diseño: `tasks/spikes/spike_feed_report.md`

Al escanear el feed el usuario no sabe qué hay en él: si veía un post «interesante» y no aparecía en la modal de escaneo, no sabía por qué. Ahora todo lo que el feed mostró hasta el corte va a un informe, con su veredicto y su explicación.

### Añadido
* **Informe del feed** (`gui/chrome_scan/feed_report_dialog.py`, `FeedReportDialog`): se abre solo al terminar un *Escanear Para ti…* y desde **Catálogo > Informes del feed…** (los guardados). Una fila por historia de la bandeja o post visto, en orden del feed: tipo, cuenta, post, **resultado** (descargada/añadida al lote, ya existente, no descargada, cuenta nueva…), estado de candidata y **por qué** (también en una línea de detalle al seleccionar). Filtros *Todo / Descargado-al lote / Ya existente-sin novedad / No descargado / Cuentas nuevas* con contadores, columnas ordenables, doble clic abre el perfil, clic derecho abre el post.
* Cuentas que no están en la base de datos (de posts **o de historias**): **Guardar cuenta** / **Descartar cuenta** (las crea como candidatas si no lo eran, aunque el límite de cuentas nuevas estuviera lleno).
* **Preparar lote…** abre la ventana de escaneo de siempre solo con lo importable (`apply_scan_result`); con *Automático* se prepara y ejecuta solo y el informe queda abierto. Un informe guardado puede volver a preparar su lote (se vuelve a filtrar contra `media_index`).
* Persistencia: tablas `feed_reports` / `feed_report_rows` (con el resultado crudo) en `chrome_scan/schema.py`; lógica sin Tk en `chrome_scan/feed_report.py` (`save_report`, `list_reports`, `load_report`, `resolve_verdicts` —separa «cuenta desconocida» de «en el catálogo pero no controlada»—, `mark_unknown_accounts`, `report_counts`).
* `ig-feed-result/1`: nuevo campo opcional `seen[]` (`kind`, `username`, `shortcode`, `verdict`, `count`) y `already_downloaded[]`. Un resultado sin `seen` (script antiguo) sigue el camino anterior (directo a la ventana de escaneo).
* **Userscript 3.10.0**: registra cada historia de la bandeja y cada post visto con su veredicto (`feedAnotarBandeja`, `feedRegistro`); la **bandeja se lee de forma perezosa** (solo pulsa «Siguiente» si no queda ninguna cuenta controlada sin tratar entre las montadas: con límite 2 y 6 visibles ya no navega); **el límite de posts manda** (con posts > 0 el escaneo se corta al llegar a él; con 0 manda el de cuentas nuevas); en `https://www.instagram.com/robots.txt` (página ligera, «pestaña en blanco») el modo Automatic va siempre activo para ver los botones sin cargar el feed (▶ Feed navega a instagram.com).

### Medido en Instagram real (Chrome, 2560 px)
Al cargar el feed hay 3 posts montados (+ un hueco de anuncio); tras un PageDown, unos 7; la bandeja monta ~12 historias. La primera historia que «no se bajaba» era de una cuenta no controlada (no era un fallo).

### Archivos
Nuevos: `chrome_scan/feed_report.py`, `gui/chrome_scan/feed_report_dialog.py`, `tests/chrome_scan/test_feed_report.py`, `tests/chrome_scan/conftest.py` (raíz de Tk de sesión: una por módulo era intermitente en Windows), `tasks/done/v5/feat-gui-64.md`, `tasks/spikes/spike_feed_report.md`. Modificados: `chrome_scan/{feed,schema}.py`, `gui/chrome_scan/{feed_dialog,mixin}.py`, `gui/chrome/menubar.py`, locales es/en (`fr.*`, `feed.already_downloaded`), `userscript/tampermonkey-save-url.js` (+ test Node), `tests/chrome_scan/{test_feed,test_feed_gui}.py`, manual, tutorial, arquitectura, MODULE/CLAUDE y versión.

### Pruebas
`python -m pytest -q`: 1154 passed (incluye los 6 nuevos del informe) y `node userscript/tests/test_pure_core.js` (39 OK). Ventana con Tk real (filtros, marcar cuentas, preparar lote, flujo automático, informes guardados). **No se probó** el escaneo completo con el userscript instalado ni abrir Chrome de verdad; el DOM de la bandeja y del feed solo se midió a mano en Instagram real.

## v5.16.0 - feat: escaneo del feed «Para ti», fase 5: «Posibles cuentas a seguir» (feat-gui-63)

Fecha: 2026-12-18 · Rama: `master`

Última fase (5 de 5) de `tasks/spikes/spike_foryou_scan.md`: con ella el escaneo del feed queda completo.

### Añadido
* Menú **Catálogo > Posibles cuentas a seguir…** (y botón del mismo nombre en la ventana *Escanear Para ti*): ventana `gui/chrome_scan/candidates_dialog.py` con la lista de `feed_candidate_accounts` (cuenta, estado, veces vista, «Seguir» visto, última vez, post de ejemplo), filtro **Pendientes / Guardadas / Descartadas / Todas** (con contadores) y columnas ordenables.
* **Doble clic** (o *Abrir en Chrome*) abre el perfil en una pestaña de Chrome, como en la ventana de escaneo (feat-gui-55); clic derecho: *Abrir post de ejemplo*, **Guardar** (`APPROVED`, queda para el futuro «escáner de nuevas cuentas», que no es este trabajo), **Descartar** (`DISMISSED`: no vuelve a salir como nueva) y *Volver a pendiente*. Admite varias cuentas a la vez.
* `chrome_scan/feed.py`: `list_candidates`, `candidate_counts`, `set_candidate_status` (sin distinguir mayúsculas, `decided_at`), `CandidateAccount`.

### Archivos
Nuevos: `gui/chrome_scan/candidates_dialog.py`, `tasks/done/v5/feat-gui-63.md`. Modificados: `chrome_scan/feed.py`, `gui/chrome_scan/{mixin,feed_dialog}.py`, `gui/chrome/menubar.py`, locales es/en, `tests/chrome_scan/test_feed_gui.py` (raíz de Tk compartida por módulo: crear varias era intermitente en Windows), manual, tutorial, arquitectura, MODULE/CLAUDE, spike y versión.

### Pruebas
`python -m pytest -q`: 1147 passed (en otra ejecución 1146 + 1 salto: otro test con Tk intermitente de Windows). Ventana con Tk real (filtros, contadores, cambio de estado de varias cuentas, apertura de perfiles con `_open_chrome_tab` simulado). **No se probó** abrir Chrome de verdad ni el escaneo del feed con Instagram real.

## v5.15.0 - feat: escaneo del feed «Para ti», fase 4: ventana «Escanear Para ti…» y cierre hacia la modal de escaneo (feat-gui-62)

Fecha: 2026-12-18 · Rama: `master`

Fase 4 de 5 de `tasks/spikes/spike_foryou_scan.md`. Con el userscript 3.9.0 ya se puede escanear el feed de punta a punta desde la GUI.

### Añadido
* Menú **Catálogo > Escanear Para ti…** → ventana `gui/chrome_scan/feed_dialog.py` (`FeedScanDialog`): límites de **stories**, **posts/reels sin descargar** y **cuentas nuevas** (0–500; se recuerdan), casilla *Saltar stories ya vistas*, velocidad (Intenso/Medio/Moderado) y casilla *Automático: escanear → crear lote → ejecutar* (no se guarda). *Iniciar* crea el `ig-feed-job/1`, lo guarda en `data/chrome_jobs/`, levanta el puente (`POST /check` con `database_checker`) y muestra el código de enlace; el progreso (stories/posts/cuentas nuevas/pasos) se ve en la ventana.
* Al llegar el `ig-feed-result/1` (completo o parcial por 🛑): las cuentas desconocidas se guardan en `feed_candidate_accounts` («posibles cuentas a seguir») y las cuentas controladas pasan a la **ventana de escaneo** de siempre: `feed.feed_scan_plan` arma su `JobPlan` (tipo `feed`, sin tope de 50; las cuentas sin ficheros en disco entran con corte 0) y `ChromeScanDialog.apply_scan_result` registra un run (`mode = feed`) y procesa el resultado como el de cualquier escaneo (`plan_import`, `build_draft`, crear lote, *Abrir lote*). Con *Automático* sigue el flujo de feat-gui-58 (crea el lote y lo ejecuta; se detiene ante cualquier problema).
* **Configuración > Chrome > Escanear Para ti**: pulsaciones seguidas sin posts nuevos = fin del feed (5), máximo de pasos (200) y segundos de espera a posts nuevos (4); *Restaurar valores por defecto* los repone.
* `chrome_scan/feed.py`: `load_feed_settings` / `save_feed_settings` (`app_settings`, claves `chrome.feed.*`) y `feed_scan_plan`; `job.FEED_KIND`.

### Archivos
Nuevos: `gui/chrome_scan/feed_dialog.py`, `tests/chrome_scan/test_feed_gui.py`, `tasks/done/v5/feat-gui-62.md`. Modificados: `chrome_scan/{feed,job}.py`, `gui/chrome_scan/{mixin,scan_dialog}.py`, `gui/chrome/menubar.py`, `gui/settings/chrome_tab.py`, locales es/en, manual, tutorial, arquitectura, MODULE/CLAUDE y versión.

### Pruebas
`python -m pytest -q`: 1144 passed, 1 skipped. Tests con Tk real: ventana → puente (HTTP `/check`, `/progress`, `/result`) → ventana de escaneo y flujo automático (con `_start_batch` simulado). **No se probó** con Chrome/Instagram reales ni ejecutando el lote con Telegram.

## v5.14.0 - feat: escaneo del feed «Para ti», fase 3: runner del userscript y botón «▶ Feed» (feat-gui-61)

Fecha: 2026-12-18 · Rama: `master` · Userscript **3.9.0**

Fase 3 de 5 de `tasks/spikes/spike_foryou_scan.md`. El script ya puede hacer el escaneo; el GUI todavía no lo prepara (fase 4), así que para usarlo de punta a punta falta esa ventana.

### Añadido
* Botón **▶ Feed** (botonera A, grupo automático, tras 🔌 Conectar): pide el código `puerto:token`, descarga el job del puente (`ig-feed-job/1`), guarda el estado en `GM_setValue` (`tm_feed_job_state`) y **recarga instagram.com** (ese feed queda fijo). 🔌 Conectar también reconoce un job de feed.
* Runner (`feedContinuar`, `feedFaseStories`, `feedFasePosts`, `feedTerminar`):
  * **Stories**: lee la bandeja (`[aria-label^="Historia de "]`, pagina con «Siguiente» sin confundirlo con el de un carrusel), filtra con `feedElegirStories` (solo controladas; salta «vista» según la casilla) y llama a `descargarStories(false, {job:true, username})` **sin navegar ni abrir la story**. Solo cuenta la cuenta si bajó ≥ 1 story. Espera `delay_between_accounts_s` entre cuentas.
  * **Posts**: lee los `<article>` montados (`feedLeerArticulos`: anuncios = sin enlace), consulta al GUI `POST /check`, aplica los contadores independientes (posts / cuentas nuevas) y avanza con **una** pulsación de `simularPageDown` por paso, esperando hasta `wait_new_s` a artículos nuevos y, entre pasos, el rango `delay_between_steps_ms`. Fin: límites llenos, `K` pulsaciones sin posts nuevos (`FIN_DEL_FEED`) o `MAX_STEPS`.
  * Sin puente o si `/check` falla se detiene (`bridge`, P4). 🛑 Parar, 429/401/403/checkpoint/login y errores inesperados terminan con el resultado parcial por `POST /result`; si el GUI no responde sale el modal Copiar.
  * Los vídeos del feed se pausan al leerlos.
* `descargarStories` acepta `opciones.username` (hasta ahora siempre lo deducía de la URL).

### Limitaciones conocidas
* Tras un F5 durante el escaneo el runner continúa con el feed recién cargado (los contadores y los posts vistos se conservan); no hay «Reanudar» propio para el feed.
* **Sin probar en Instagram real** (ver Pruebas).

### Archivos
Modificados: `userscript/tampermonkey-save-url.js`, `userscript/CLAUDE.md`, documentación y versión. Nuevo: `tasks/done/v5/feat-gui-61.md`.

### Pruebas
`python -m pytest -q`: 1139 passed; `node --check` / `node userscript/tests/test_pure_core.js` (38 OK). **No se pudo probar** (solo a mano): lectura de la bandeja y del texto de «vista», paginación con «Siguiente», lectura de `<article>`, `PageDown` real, `GM_xmlhttpRequest` a `/check`, descarga de stories por username sin navegar y el flujo completo con el GUI.

## v5.13.0 - feat: escaneo del feed «Para ti», fase 2: puente con /check (feat-gui-60)

Fecha: 2026-12-18 · Rama: `master`

Fase 2 de 5 de `tasks/spikes/spike_foryou_scan.md`. **Sin cambios visibles** (ni menú ni botón; el runner es la fase 3).

### Añadido
* `ScanBridge` acepta también un `ig-feed-job/1` (con `checker` obligatorio). Para ese job existe **`POST /check`** `{job_id, posts:[{shortcode, username}]}` → `{results:[{shortcode, state[, candidate_known]}]}`: token y `job_id` como el resto, hasta 100 posts por llamada (`MAX_CHECK_POSTS`), solo se pasan al `checker` `shortcode` y `username`; un fallo interno responde `500` sin detalles. Un job de escaneo normal sigue sin `/check` (404).
* `POST /result` de un job de feed valida con `parse_feed_result` (esquema, ids string…); `/progress` se admite tal cual (el script envía `phase`, `counters`, `limits`, `steps`, `username`).
* `feed.database_checker(db_path)`: el `checker` para la GUI; cada llamada abre **su propia conexión** SQLite (el servidor corre en otros hilos) y las llamadas se serializan con un cerrojo.
* Userscript (núcleo puro): `feedCuerposCheck` (lotes de 100), `feedRespuestasCheck`, `feedProgreso`; cliente `feedConsultarPosts` / `feedEnviarProgreso` sobre `bridgeLlamar`. Sin puente o con respuesta inválida, `feedConsultarPosts` devuelve `{ok:false}` (P4: el runner parará). `@version` sin cambio (3.8.0).

### Archivos
Nuevos: `tests/chrome_scan/test_bridge_feed.py`, `tasks/done/v5/feat-gui-60.md`. Modificados: `chrome_scan/{bridge,feed}.py`, `userscript/tampermonkey-save-url.js`, `userscript/tests/test_pure_core.js`, documentación y versión.

### Pruebas
`python -m pytest -q`: 1138 passed y 1 fallo intermitente ajeno (`tests/filesystem/test_file_watcher.py::test_watch_downloaded_files_returns_new_stable_files`, de tiempos; pasa suelto, con y sin este cambio); `node --check` y `node userscript/tests/test_pure_core.js`: 38 OK. `GM_xmlhttpRequest` real con Tampermonkey y el servidor del GUI no se probó (fase 3).

## v5.12.0 - feat: escaneo del feed «Para ti», fase 1: contrato y núcleo puro (feat-gui-59)

Fecha: 2026-12-18 · Rama: `master`

Fase 1 de 5 de `tasks/spikes/spike_foryou_scan.md`. **Sin cambios visibles**: no hay menú, puente, runner ni botón todavía (fases 2–5).

### Añadido
* `chrome_scan/feed.py`: contratos **`ig-feed-job/1`** (`plan_feed_job`, `save_feed_job_file`) e **`ig-feed-result/1`** (`parse_feed_result`); `check_posts` (estado `downloaded`/`pending`/`unknown_account`/`uncontrolled`/`invalid` por post, con la lógica de `plan_import`: `media_index` + `batch_urls COMPLETED` + carruseles de 180 s); `to_scan_result` (feed → `ig-scan-result/1`, reutiliza `plan_import`/`build_draft`); `save_candidates`/`candidate_usernames`.
* Tabla `feed_candidate_accounts` (NEW/APPROVED/DISMISSED, `times_seen`, post de ejemplo, «Seguir» visto) creada con `ensure_chrome_scan_schema` (sin subir `user_version`).
* Núcleo puro del userscript (`feedNormalizar`, `feedPostDeDatos`, `feedHistoriaDeAria`, `feedElegirStories`, `feedCrearContexto`, `feedRegistrarStory`/`Post`/`Paso`, `feedMotivoFin`, `feedConstruirResultado`, constante `FEED_SEL`). Aún no lo llama el runner; `@version` del script sin cambio (3.8.0).

### Decisiones al implementar
* Cuenta **controlada** = ENABLED fuera de `07.QUARANTINE`/`-Deleted`/`-Inactive` (reglas de `plan_job`) **sin exigir ficheros en disco** (el feed no usa corte).
* `check_posts` añade el estado `uncontrolled` (en el catálogo pero no controlada: ni se descarga ni cuenta como nueva) y `candidate_known` en `unknown_account` (P2: una candidata ya guardada no suma).
* El resultado lista **todas** las cuentas desconocidas vistas; `save_candidates` solo inserta las nunca vistas y a las conocidas les sube `times_seen` sin tocar su estado (una descartada no vuelve).

### Archivos
Nuevos: `chrome_scan/feed.py`, `tests/chrome_scan/test_feed.py`, `tasks/done/v5/feat-gui-59.md`. Modificados: `chrome_scan/schema.py`, `userscript/tampermonkey-save-url.js` (núcleo puro), `userscript/tests/test_pure_core.js`, documentación y versión.

### Pruebas
`python -m pytest -q`: 1131 passed, 1 skipped; `node --check` y `node userscript/tests/test_pure_core.js`: 36 OK. El DOM real del feed no se probó (fase 3).

## v5.11.0 - feat: flujo automático escanear → crear lote → ejecutar (feat-gui-58)

Fecha: 2026-12-17 · Rama: `master`

### Añadido
* Casilla **Automático: escanear → crear lote → ejecutar** (abajo en la ventana de escaneo, desmarcada por defecto, no se guarda). Con ella, al terminar el escaneo por el puente: si todas las cuentas del run salieron OK y hay URLs nuevas, crea un lote nuevo con el nombre propuesto (sin pedir confirmación), carga el lote, cierra la ventana y lo ejecuta en la ventana principal.
* El flujo se **detiene** (mensaje rojo en la zona de estado) si el escaneo se interrumpe, si cualquier cuenta del run no salió OK (también «No existe»), si no hay URLs nuevas, si falla la creación del lote o si ya hay un lote ejecutándose (en ese caso el lote queda creado). Las cuentas fallidas de runs anteriores no cuentan.
* `create_batch` devuelve éxito/fallo (lo usa el flujo).

### Archivos
Modificados: `gui/chrome_scan/{table,scan_dialog}.py`, locales es/en, docs. Nuevos: `tasks/done/v5/feat-gui-58.md`; test en `tests/chrome_scan/test_retry.py`.

### Pruebas
`python -m pytest -q`: 1122 passed. El flujo completo (puente real + ejecución con Telegram) no se probó.

## v5.10.0 - feat: añadir el escaneo a un lote guardado sin ejecutar y «Abrir lote» cierra la ventana (feat-gui-57)

Fecha: 2026-12-17 · Rama: `master`

### Añadido
* Recuadro *Lote con lo escaneado*: elige **Lote nuevo** o **Añadir a un lote guardado sin ejecutar** (lista de lotes GUARDADO sin runs ni URLs procesadas). Si la cuenta ya está en ese lote se le suman solo las URLs nuevas; el resto de cuentas se añaden al final. El botón pasa a **Añadir al lote**.
* **Abrir lote** carga el lote en la ventana principal y **cierra** la ventana de escaneo.

### Archivos
Modificados: `gui/chrome_scan/scan_dialog.py`, `gui/batches/manage.py` (`list_appendable_batches`), `gui/draft/merge.py` (`append_accounts`), locales es/en, docs. Nuevos: `tests/chrome_scan/test_append_batch.py`, `tasks/done/v5/feat-gui-57.md`.

### Pruebas
`python -m pytest -q`: 1120 passed, 1 skipped. Interfaz no probada a mano con Chrome real.

## v5.9.0 - feat: motivo del fallo de escaneo y «Reintentar fallidas» (feat-gui-56)

Fecha: 2026-12-17 · Rama: `master`

### Añadido
* Ventana de escaneo: columna **Motivo** con la causa en claro de cada cuenta no escaneada (no existe, privada sin acceso, owner distinto, corte no alcanzado, Chrome no pudo abrir el perfil, página sin cargar, escaneo detenido, error del script).
* Botón **Reintentar fallidas** y clic derecho **Reintentar escaneo**: marca las cuentas fallidas seleccionadas (o todas las fallidas si no hay selección) y lanza un nuevo run en el mismo escaneo guardado. Ya no hace falta crear y ejecutar el lote para repetir una cuenta. Se excluyen las marcadas como eliminadas.

### Archivos
Modificados: `gui/chrome_scan/{table,scan_dialog}.py`, locales es/en, docs. Nuevos: `tests/chrome_scan/test_retry.py`, `tasks/done/v5/feat-gui-56.md`.

### Pruebas
`python -m pytest -q`: 1118 passed, 1 skipped. No probado con Chrome real.

## v5.8.0 - feat: abrir cuentas del escaneo en Chrome (doble clic) y añadir/quitar cuentas del scan (feat-gui-55)

Fecha: 2026-12-15 · Rama: `master`

### Añadido
* Ventana de escaneo: doble clic en una cuenta abre su perfil en Chrome; clic derecho: *Abrir en Chrome* y *Quitar del scan* (solo sin escanear; sale también del escaneo guardado y del Modo scan).
* Catálogo: *Añadir al scan* / *Quitar del scan* en el clic derecho (Modo scan activo).

### Archivos
Modificados: `chrome_scan/store.py`, `gui/chrome_scan/{scan_dialog,scan_mode,table}.py`, `gui/catalog/panel.py`, locales es/en, docs. Nuevos: `tests/chrome_scan/test_scan_edit.py`, `tasks/done/v5/feat-gui-55.md`.

### Pruebas
`python -m pytest -q`: 1114 passed, 1 skipped. No probado con Chrome real.

## v5.7.2 - fix: «Probar sesión» y la descarga por HTTP fallaban con una cookie válida

Fecha: 2026-12-15 · Rama: `master`

### Corregido
* `i.instagram.com` (API móvil) ya no acepta la cookie `sessionid` del navegador: responde `200 {"status":"fail"}` igual que a una cookie falsa. El cliente lo leía como «sin contenido» y mostraba un consejo de cookie caducada que no ayudaba.
* Servidor por defecto (`run.httpsession.api_host`) → `www.instagram.com`, que con la misma cookie devuelve el post. Allí hace falta la cabecera `sec-fetch-site: same-origin`; se envían también `sec-fetch-mode: cors` y `sec-fetch-dest: empty`.
* Un `200` con `status: "fail"` y sin `items` se trata ya como sesión rechazada (`KIND_SESSION`, con el consejo de renovar la cookie).

### Archivos
* Modificados: `http_fallback/{client.py,config.py,CLAUDE.md}`, `orchestration/run_settings.py`, `gui/shared/locales/{es,en}.json`, `tests/http_fallback/test_client_and_schedule.py`, versión, `docs/{manual-usuario,arquitectura-v3}.md`, `tasks/done/v4/feat-run-31.md`.

### Pruebas
* `python -m pytest -q`: 1111 passed; `test_file_watcher` falló una vez por tiempos y pasa en aislado (no relacionado).
* Contra Instagram real con la sesión guardada: `check_session` → 1 archivo y descarga de un `.jpg` (542 KB). No se probó una descarga completa de un lote real.

## v5.7.1 - fix: el escaneo de Chrome volvía a pedir publicaciones ya descargadas

Fecha: 2026-12-13 · Rama: `master`

### Corregido
* Al importar el escaneo se descartan las URLs que ya están **completadas** en un lote anterior de la misma cuenta (se cuentan como *ya en disco*). Antes, los fijados antiguos y algunos carruseles se volvían a bajar en cada escaneo: en disco quedan los ids de las diapositivas y la ventana de 180 s no siempre alcanza (lote 398: 69 archivos duplicados de 14 publicaciones).
* Contrapartida: si esos archivos se borran o se pierden, el escaneo ya no los vuelve a pedir; hay que añadir la URL a mano.

### Archivos
* Modificados: `chrome_scan/{result.py,CLAUDE.md,MODULE.md}`, `tests/chrome_scan/test_chrome_scan.py`, versión, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v5,arquitectura-v3}.md`, `tasks/done/v4/feat-gui-42.md`.
* Nuevo: `tasks/spikes/spike_duplicados_escaneo_chrome.md` (análisis y medidas).

### Pruebas
* `python -m pytest -q`. **No probado:** un escaneo real de Chrome posterior al cambio.

## v5.7.0 - feat-gui-54: marcar como eliminadas las cuentas que el escaneo de Chrome no encuentra

Fecha: 2026-12-12 · Rama: `master`

### Añadido
* Botón **Marcar como eliminadas (N)…** en la ventana de escaneo (también en escaneos reabiertos) y en *Importar resultado de Chrome…*. Actúa sobre las cuentas *No existe*; en la ventana de escaneo, las filas seleccionadas con fallo tienen preferencia.
* Reutiliza el flujo del catálogo: destino sugerido (`-Deleted` / `09.DELETED`), cambiar o crear carpeta, diario y deshacer. La fila queda como *No existe · marcada eliminada* y deja de ser candidata.

### Archivos
* Modificados: `chrome_scan/store.py`, `chrome_scan/MODULE.md`, `gui/chrome_scan/{scan_dialog,mixin,table}.py`, `gui/library/lifecycle_actions.py`, `gui/shared/locales/{es,en}.json`, versión, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v5,arquitectura-v3,plan-v3-features}.md`.
* Nuevos: `tests/chrome_scan/test_deleted.py`, `tasks/done/v5/feat-gui-54.md`.

### Pruebas
* `python -m pytest -q` (incluye mover una carpeta en una biblioteca temporal). **No probado:** sobre `G:` real ni con un escaneo real de Chrome.

## v5.6.0 - feat-gui-53: botón «Copiar username» en el feed «Para ti» de Instagram

Fecha: 2026-12-11 · Rama: `master`

### Añadido
* Userscript 3.8.0: en la página principal de Instagram, la botonera de cada post/reel (Me gusta, Comentar, Republicar, Compartir) lleva al final un botón pequeño con icono de copiar. Al pulsarlo copia el username del autor (toast «Copiado a portapapeles»).
* Username: del `aria-label` «Compartir publicación de X» del botón Compartir; respaldo: primer enlace de perfil del `article`. Se reinyecta al hacer scroll (MutationObserver con debounce).

### Archivos
* Modificados: `userscript/tampermonkey-save-url.js`, `userscript/CLAUDE.md`, versión (`pyproject.toml`, `__init__.py`, `tests/test_package_smoke.py`), `CLAUDE.md`, `docs/{arquitectura-v3,tutorial-v5,plan-v3-features}.md`. Nuevo: `tasks/done/v5/feat-gui-53.md`.

### Pruebas
* `python -m pytest -q`: 1108 pasan. `node --check` y `test_pure_core.js` OK. Extracción del username comprobada en el DOM real del feed (4 posts). **No probado:** el botón instalado en Tampermonkey (hay que copiar el script de nuevo).

## v5.5.0 - feat-gui-52: Modo scan, preparar cuentas para escanear con clics en el catálogo

Fecha: 2026-12-11 · Rama: `master`

### Añadido
* Casilla **Modo scan** bajo *Modo fácil* (solo sesión). Cada cuenta seleccionada en el catálogo (lista o árbol, clic, Mayús/Ctrl o teclado) se acumula como «preparada» (fondo azul, contador en la casilla; Ctrl+clic la quita). *Preparar escaneo en Chrome…* usa las preparadas en lugar de la selección.
* Se desactiva al desmarcarla (confirma si hay cuentas), al cargar un lote (aviso; salvo el creado desde la ventana de escaneo) y al terminar de ejecutarse ese lote (no si se cancela, es simulacro o es una ejecución por cuentas).

### Archivos
* Nuevos: `src/ig_orchestrator/gui/chrome_scan/scan_mode.py`, `tests/test_scan_mode.py`, `tasks/done/v5/feat-gui-52.md`.
* Modificados: `gui/shell/app.py`, `gui/catalog/panel.py`, `gui/chrome_scan/{mixin,scan_dialog}.py`, `gui/run/controller.py`, locales en/es, `tests/chrome_scan/test_scan_jobs.py` (la app falsa usa el mixin), versión, `docs/{manual-usuario,tutorial-v5,arquitectura-v3,plan-v3-features}.md`.

### Pruebas
* `python -m pytest -q`: 1107 pasan; `test_window_position::test_new_windows_open_centred_on_the_monitor` falló una vez dentro de la suite completa (temporización de ventanas) y pasa solo y sin el cambio.
* **No probado:** la ventana real con clics de ratón y Mayús/Ctrl (solo lógica con objetos falsos y el diálogo de escaneo existente).

## v5.4.0 - feat-gui-51: posts y reels de cuentas privadas descargados en Chrome durante el escaneo (y por HTTP si Chrome no puede)

Fecha: 2026-12-11 · Rama: `master`

### Antes
* Las URLs de una cuenta privada (que la sesión sigue) llevan un código largo (~39 caracteres). El bot no puede abrirlas: siempre «Media not found» → `FAILED_FINAL`. La descarga HTTP tampoco servía: el decodificador rechazaba los códigos de más de 11 caracteres («URL no soportada»), y la HTTP automática solo actúa cuando el bot calla.

### Ahora
* **En Chrome (script 3.7.0):** al escanear una cuenta privada (marcada *Privada* en el catálogo —el job lleva `private`— o detectada porque sus posts tienen código largo), los posts/reels **nuevos** (id > corte) se descargan en el momento con la sesión del navegador (misma API que las stories): `<cuenta>\<pk>.jpg` y `<cuenta>\reels\<pk>.mp4` en la carpeta de descarga de Chrome (= carpeta de trabajo). Carruseles: un archivo por diapositiva. 429/401/403/checkpoint abortan el job como en stories; otro fallo deja la URL para HTTP. El resultado lleva `private_downloads {downloaded[{url, files}], failed[{url, error}]}`.
* **Al crear el lote** (ventana de escaneo o *Importar resultado de Chrome…*): las URLs bajadas por Chrome entran **COMPLETADAS**, con sus archivos registrados (`downloaded_files`) y apuntadas en la tabla nueva `chrome_downloads`; si sus archivos no están en la carpeta de trabajo quedan pendientes y se avisa. La vista previa muestra «N bajadas en Chrome (privada)».
* **Al ejecutar:** una URL privada pendiente **no se envía al bot**: va directa a la descarga HTTP con la cookie de *Configuración > Ejecución > Sesión HTTP* (`HttpFallbackCoordinator.download_private`), con sus pausas; un fallo la deja en reintento. Sin sesión o con HTTP desactivado, va al bot como antes.
* El decodificador de la app (`telegram/large_file.media_id_from_url`) y el del importador (`result.publication_key`) usan los 11 primeros caracteres de un código largo: *Descargar por HTTP* manual también sirve ya para URLs privadas.

### Archivos
* Nuevos: `src/ig_orchestrator/chrome_scan/private_downloads.py`, `tests/chrome_scan/test_private_downloads.py`, `tasks/done/v5/feat-gui-51.md`, `tasks/spikes/spike_cuentas_privadas_posts_reels.md`.
* Modificados: `src/ig_orchestrator/chrome_scan/{job,result,store}.py`, `src/ig_orchestrator/gui/chrome_scan/{mixin,scan_dialog}.py`, `src/ig_orchestrator/gui/shared/locales/{es,en}.json`, `src/ig_orchestrator/http_fallback/coordinator.py`, `src/ig_orchestrator/orchestration/account_orchestrator.py`, `src/ig_orchestrator/telegram/large_file.py`, `userscript/{tampermonkey-save-url.js,CLAUDE.md,tests/test_pure_core.js}`, `tests/http_fallback/test_coordinator.py`, `tests/telegram/test_large_file.py`, `src/ig_orchestrator/chrome_scan/{CLAUDE,MODULE}.md`, `src/ig_orchestrator/http_fallback/CLAUDE.md`, `inst_sync/CAMBIOS.md`, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v5,arquitectura-v3,plan-v3-features}.md`, versión (`pyproject.toml`, `__init__.py`, `tests/test_package_smoke.py`).

### Pruebas
* pytest `tests/chrome_scan/test_private_downloads.py` (6): marca `private` en el job; código largo → media id real; parseo con rutas sospechosas (pasan a `failed`) y conservación en escaneos guardados; lote con URLs bajadas COMPLETED + archivos + `chrome_downloads` (idempotente); archivos ausentes o sin carpeta de trabajo → pendientes. `tests/http_fallback/test_coordinator.py` (+5): privada por HTTP sin bot, pública/story no, sin sesión → bot, fallo → reintento, enrutado del bucle de cuenta. `tests/telegram/test_large_file.py` (+1). Suite completa `python -m pytest -q`: 1103 passed.
* Node `test_pure_core.js` (29): marca `private`, detección por código largo, pendientes > corte, archivos de la API (mejor resolución, rutas, carrusel, reel sin vídeo), `private_downloads` en el resultado. `node --check` del script.
* **Contra Instagram real (sesión del usuario, sin guardar archivos):** API `media/<id>/info/` con 6 publicaciones de `irene_fit14` (foto y reel; códigos de 39 caracteres en el grid) y la función de rutas del script sobre esas respuestas; CDN devuelve `image/jpeg`/`video/mp4`. Cliente HTTP de la app con la cookie guardada: 1 archivo por URL. **No probado:** el script instalado en Tampermonkey de punta a punta (GM_download real), un carrusel privado y una ejecución real del lote con una URL privada.

## v5.3.0 - feat-gui-50: tabla de cuentas en «Preparar escaneo en Chrome», escaneos guardados (parar, lote y continuar) y cuentas escaneadas recientemente

Fecha: 2026-12-10 · Rama: `master`

### Añadido / cambiado
* **Tabla de cuentas** en *Preparar escaneo en Chrome* (ventana redimensionable, como *Estado de las cuentas*): casilla ✓ para elegir qué cuentas entran, Usuario, Estado (Pendiente / En el job en curso / Procesada / No existe / Privada / Owner distinto / Corte no alcanzado / Error), Hecha, Stories (✔ N bajadas, ✔ (N) ya bajadas, —), URLs post, URLs reels (nuevas, sin lo que ya hay en disco), Ya en disco, Último escaneo, Lote, Carpeta y Notas; cabeceras ordenables. Sustituye al campo «Tope de cuentas».
* **Selección:** por defecto se marcan las primeras hasta el máximo (50; favoritas: todas) **saltando las escaneadas en las últimas 12 h**; *Marcar las primeras N*, *Marcar/Desmarcar seleccionadas* (o barra espaciadora / clic en la casilla), *Ninguna* y contador. No deja pasar del máximo.
* **Todo en la ventana:** el puente (código de enlace, progreso con barra) ya no abre *Esperando a Chrome*; progreso, fallos, éxito y lote creado salen en la zona de estado con colores, sin messagebox durante el escaneo. La tabla se redibuja **al terminar o al parar**, no con cada cuenta.
* **Escaneos guardados** (tablas nuevas `chrome_scan_jobs`, `chrome_scan_job_accounts`, `chrome_scan_runs`): cada cuenta se guarda al llegar; **🛑 Parar en Chrome** entrega lo escaneado (la cuenta a medias vuelve a pendiente); **Crear lote** con lo escaneado (solo cuentas sin lote; casilla para guardar owner ids nuevos) y **Abrir lote**; **Continuar con las marcadas** lanza un job nuevo (`<id>-r2`…) solo con las pendientes marcadas. Nuevo menú **Catálogo > Escaneos de Chrome guardados…** (abrir, borrar). *Archivo > Importar resultado de Chrome…* también rellena el escaneo y apunta el lote.
* **Cuentas sueltas:** la **lista** del catálogo admite selección múltiple (Ctrl/Mayús; el clic derecho la conserva), igual que el árbol, para preparar el escaneo de 1, 2, 20… cuentas.
* **Escaneadas recientemente:** texto azul en el catálogo (lista y árbol) y en la tabla; si además están en el lote cargado conservan el fondo naranja. *Configuración > Chrome > Cuentas escaneadas recientemente*: resaltar sí/no, horas (12; 0–720) y color del texto.
* Una cuenta interrumpida por 🛑/aborto ya no sale como `ERROR` rechazada al importar: queda pendiente.
* **Userscript v3.6.0:** el progreso del puente incluye la cuenta completa (`account`); 🛑 Parar con puente envía el resultado parcial al GUI y da el job por terminado en Chrome si llega.

### Archivos
* Nuevos: `src/ig_orchestrator/chrome_scan/{store,schema}.py`, `src/ig_orchestrator/gui/chrome_scan/{scan_dialog,table}.py`, `tests/chrome_scan/test_scan_jobs.py`, `tasks/done/v5/feat-gui-50.md`.
* Modificados: `src/ig_orchestrator/chrome_scan/{job,result}.py`, `src/ig_orchestrator/db/gui_migrations.py`, `src/ig_orchestrator/gui/chrome_scan/mixin.py`, `src/ig_orchestrator/gui/chrome/menubar.py`, `src/ig_orchestrator/gui/catalog/panel.py`, `src/ig_orchestrator/gui/library/catalog_advanced.py`, `src/ig_orchestrator/gui/settings/chrome_tab.py`, `src/ig_orchestrator/gui/shared/locales/{es,en}.json`, `userscript/{tampermonkey-save-url.js,CLAUDE.md,tests/test_pure_core.js}`, `tests/chrome_scan/test_stale_sync.py`, `src/ig_orchestrator/chrome_scan/{CLAUDE,MODULE}.md`, `src/ig_orchestrator/gui/MODULE.md`, `inst_sync/CAMBIOS.md`, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v5,arquitectura-v3,plan-v3-features}.md`, versión (`pyproject.toml`, `__init__.py`, `tests/test_package_smoke.py`).

### Pruebas
* pytest `tests/chrome_scan/test_scan_jobs.py` (13): selección explícita del job; selección por defecto (recientes, procesadas, tope); escaneo con dos runs, parada con cuenta interrumpida pendiente y estados STOPPED/FINISHED; resultado de job desconocido ignorado; puente cerrado sin resultado; lote desde lo guardado y `mark_batch`; ids de job únicos en el mismo minuto; recientes y ajustes; `plan_import` con cuenta interrumpida; filas de la tabla; **ventana Tk real** con el puente HTTP real (progreso guardado sin redibujar, resultado parcial, crear y abrir lote, reabrir con pendientes marcadas); selección múltiple de la lista. `test_stale_sync.py` adaptado a la nueva ventana. Suite completa `python -m pytest -q`.
* Node `test_pure_core.js` (24): progreso con `account`. `node --check` del script.
* Captura de la ventana revisada (base temporal). **No probado en Chrome real ni con `G:` real.**

## v5.2.0 - feat-gui-49: «Sincronizar con disco» del escaneo de Chrome solo para las cuentas desfasadas, sin cerrar el diálogo

Fecha: 2026-12-10 · Rama: `master`

### Antes
* El botón cerraba *Preparar escaneo en Chrome* y lanzaba una sincronización de la carpeta, de la cuenta o **de toda la biblioteca** (varias cuentas o favoritas). Y como la sincronización incremental no relee carpetas sin cambios, el aviso «N cuentas con el índice de disco desfasado» podía seguir saliendo.

### Ahora
* Sincroniza **solo las cuentas del aviso** y las relee siempre (nuevo ámbito `ACCOUNTS` del scanner), así el índice queda al día.
* El diálogo **no se cierra**: barra de progreso «x/N», opciones y botones deshabilitados (también la X), botón **Detener sincronización**.
* Al terminar muestra el estado dentro del diálogo: ✔ correcta (el aviso desaparece y se recalculan las candidatas), ⚠ con avisos (cuentas que siguen desfasadas, carpetas ilegibles o que faltan + qué hacer), ✖ falló (G: no disponible, otra sincronización, lote en ejecución u otro error, cada uno con su indicación) o ■ detenida. Recarga el catálogo y lo anota en la consola.
* El texto del aviso dice ahora que el botón relee solo esas N cuentas.

### Archivos
* Nuevos: `src/ig_orchestrator/chrome_scan/stale_sync.py`, `tests/chrome_scan/test_stale_sync.py`, `tasks/done/v5/feat-gui-49.md`.
* Modificados: `src/ig_orchestrator/library/scanner.py` (ámbito `ACCOUNTS`, progreso por cuenta), `src/ig_orchestrator/db/gui_migrations.py` (comentario del ámbito), `src/ig_orchestrator/gui/chrome_scan/mixin.py` (se elimina `_chrome_scan_sync`), `src/ig_orchestrator/gui/shared/locales/{es,en}.json`, `src/ig_orchestrator/chrome_scan/{CLAUDE,MODULE}.md`, `src/ig_orchestrator/library/MODULE.md`, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v5,tutorial-v3,arquitectura-v3,plan-v3-features}.md`, versión.

### Pruebas
* pytest `tests/chrome_scan/test_stale_sync.py`: solo se sincronizan las desfasadas (la al día no se toca) y el aviso desaparece; relectura aunque la carpeta no cambie; carpeta que falta → parcial con la cuenta aún desfasada; detenida; favoritas recalculan el tope; clasificación de errores y textos con indicación; diálogo Tk real (no se cierra, deshabilita, estado ✔, aviso oculto, catálogo recargado). Suite completa `python -m pytest -q`.
* Capturas del diálogo revisadas (en curso, correcto, G: no disponible). **No probado contra `G:` real.**

## v5.1.0 - feat-gui-48: escaneo en Chrome de todas las favoritas sin el tope de 50

Fecha: 2026-12-10 · Rama: `master`

### Añadido / cambiado
* **Catálogo > Preparar escaneo en Chrome (favoritos)…** (ya existía; busca sola todas las favoritas, sin seleccionar nada, con el catálogo en lista o árbol) ya **no tiene el tope de 50 cuentas**: el máximo del job es el número de favoritas escaneables. El campo pasa a «Tope de cuentas (1–N)», empieza en N y se puede bajar. El diálogo muestra «Origen: todas las cuentas favoritas (N)…» y, si no hay ninguna escaneable, un aviso propio.
* Carpetas y cuentas seleccionadas siguen con el tope de 50.
* Userscript **v3.5.0**: `jobNormalizar` no recorta a 50 un job con `source.kind = 'favorites'` (los demás jobs, igual).
* Documentación: nuevo **`docs/tutorial-v5.md`** (tutorial de la serie v5: crear lotes desde Chrome paso a paso y cada feat v5); `tutorial-v3.md` remite a él. La skill `cerrar-cambio` y `CLAUDE.md` apuntan ahora a `tutorial-v5.md` y `tasks/done/v5/`.
* Manual: corregida la ruta del ajuste «pedir confirmación antes de guardar» (está en *Configuración > Chrome* desde v4.53.0).

### Archivos
* Nuevos: `docs/tutorial-v5.md`, `tasks/done/v5/feat-gui-48.md`.
* Modificados: `src/ig_orchestrator/chrome_scan/job.py`, `src/ig_orchestrator/gui/chrome_scan/mixin.py`, `src/ig_orchestrator/gui/shared/locales/{es,en}.json`, `userscript/{tampermonkey-save-url.js,CLAUDE.md,tests/test_pure_core.js}`, `tests/chrome_scan/test_chrome_scan.py`, `src/ig_orchestrator/chrome_scan/{CLAUDE,MODULE}.md`, `CLAUDE.md`, `.claude/skills/cerrar-cambio/SKILL.md`, `docs/{manual-usuario,tutorial-v3,arquitectura-v3,plan-v3-features,README}.md`, versión (`pyproject.toml`, `__init__.py`, `tests/test_package_smoke.py`).

### Pruebas
* pytest: job de favoritas con 73 candidatas (todas entran, `max_accounts` = 73, se puede bajar, no subir), favoritas sin ficheros/inactivas/no favoritas fuera; carpeta con 61 cuentas mantiene el tope de 50. Suite completa `python -m pytest -q`.
* Node (`test_pure_core.js`, 24 pruebas): job de favoritas de 120 cuentas sin recorte; con origen carpeta sigue en 50.
* **No probado en Chrome real** ni con más de 50 favoritas reales. Limitación conocida: el puente caduca a las 12 h; un job más largo termina en el modal Copiar (importación manual).

## v5.0.0 - release: v5, creación automática de batches desde Chrome (cierre de la serie v4)

Fecha: 2026-12-09 · Rama: `master` (merge de `v4/main`)

Sin cambios de código respecto a v4.53.0: es el cierre de la serie v4 y el cambio de versión mayor, decidido por el usuario tras probar el flujo completo.

### Qué es v5
Hasta v4, crear un batch era manual: abrir cada perfil en Instagram, buscar por dónde te quedaste, copiar las URLs nuevas y pegarlas. **Desde v5 la app automatiza esa parte**: el GUI calcula el corte de cada cuenta y genera un job; el script de Tampermonkey recorre las cuentas en Chrome (stories, posts, reels, likes opcionales) y devuelve el resultado; el GUI descarta lo ya descargado (incluidos carruseles) y crea y guarda el batch listo para RUN. Ver el apartado «Escaneo automático desde Chrome» de `docs/tutorial-v3.md`.

### Incluye (serie v4, resumen de lo último)
* v4.48–4.53 (feat-gui-42 a 47): preparar escaneo e importar resultado, userscript en el repo con runner de job, puente HTTP local (`127.0.0.1`, token por job), verificar recientes (`gaps`), interruptor «Automatic» del script y modos de velocidad Intenso/Medio/Moderado (*Configuración > Chrome*); fix de carruseles ya descargados (v4.51.1).
* v4.0–4.47: HTTP fallback, telemetría y ajustes `run.*`, informe de ejecución, estado de la barra de ejecución, modo fácil, Preview, cuarentena, inst_sync, etc. (detalle en las entradas de abajo).

### Archivos
* Versión (`pyproject.toml`, `__init__.py`, `tests/test_package_smoke.py`), `CLAUDE.md`, `docs/arquitectura-v3.md`, este CHANGELOG.

### Pruebas
* `python -m pytest -q` completo en `master` tras el merge.
* Sin push: `master`, `v4/main` y los tags quedan solo en local hasta que el usuario los suba.

## v4.53.0 - feat-gui-47: modos de velocidad del escaneo desde Chrome (pestaña «Chrome» en Configuración)

Fecha: 2026-12-09 · Rama: `v4/main`

### Añadido
* `chrome_scan/speed.py`: modos **Intenso** (10–25 s entre cuentas · 1,5–3,5 s entre pasos y likes), **Medio** (20–60 s · 2,5–6 s, los valores de siempre) y **Moderado** (45–120 s · 5–12 s). Cada espera es aleatoria dentro del rango del modo.
* **Configuración > Chrome** (pestaña nueva): edita mín y máx de cada modo (validados: entre cuentas 10–3600 s, entre pasos 1000–600000 ms, mín ≤ máx; nada se guarda si algo es inválido), elige el modo por defecto y «Restaurar valores por defecto». El ajuste «pedir confirmación antes de guardar el lote» se movió aquí desde General.
* **Preparar escaneo en Chrome…**: selector **Velocidad** (preseleccionado el modo por defecto) que muestra los tiempos; aviso si se combina Intenso con likes. El job lleva `options.speed_mode` y los dos rangos: **Chrome no se configura**.

### Cambiado (userscript v3.4.0)
* En un job ya no se aplica el enfriamiento entre cuentas de stories de «⚙ Story» (es del uso manual): entre cuentas manda solo la espera del modo. Los demás tiempos de stories se siguen heredando de «⚙ Story».

### Archivos
* Nuevos: `src/ig_orchestrator/chrome_scan/speed.py`, `src/ig_orchestrator/gui/settings/chrome_tab.py`, `tests/chrome_scan/test_speed.py`, `tasks/done/v4/feat-gui-47.md`.
* Modificados: `chrome_scan/job.py`, `gui/chrome_scan/mixin.py`, `gui/settings/dialog.py`, `gui/shared/locales/{es,en}.json`, `userscript/{tampermonkey-save-url.js,CLAUDE.md}`, `chrome_scan/{CLAUDE,MODULE}.md`, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v3,arquitectura-v3,plan-v3-features}.md`, versión.

### Pruebas
* pytest: valores por defecto, ida y vuelta, rangos inválidos rechazados sin escribir nada, valor guardado corrupto → por defecto, el job lleva modo y rangos; la pestaña se construye y guarda con Tk real. **No probado en Chrome real**: que los tiempos del modo se noten en un job (las esperas se ven en el texto de estado bajo los botones).
* Los valores de Intenso son una propuesta, **no un mínimo probado sin límite de Instagram**; el job se aborta ante el primer 429/403.

## v4.52.0 - feat-gui-46: userscript con interruptor «Automatic» y panel reorganizado

Fecha: 2026-12-09 · Rama: `v4/main`

### Añadido / cambiado (userscript v3.3.0)
* Interruptor **Automatic** arriba de la botonera A. **Activado**: solo los botones del escáner de jobs (**▶ Escanear**, **🔌 Conectar**, **↻ Reanudar**, **🛑 Parar**) y se oculta la botonera de iconos de abajo (B). **Desactivado**: los botones de descarga manual (Cerrar, Username, URL, Story, Download story, Forzar, ⚙ Story, Atrás) y la botonera B. El grupo visible se coloca siempre justo bajo el interruptor (se ocultan los del otro modo, no solo se atenúan). El modo se recuerda (localStorage) y un job en curso en la pestaña fuerza el modo automático al recargar.
* Etiquetas cortas: «Conectar con el GUI» → **🔌 Conectar**, «Escanear job» → **▶ Escanear**, «Reanudar job» → **↻ Reanudar**.
* Nuevo **🛑 Parar** en el grupo automático (la botonera B, donde estaba el único 🛑, queda oculta en ese modo). Escape 1,5 s sigue valiendo.
* Colores: fondos oscuros para el texto blanco (se sustituyeron azul claro `#3897f0`, amarillo `#f39c12`, naranja, rosa, verde y violeta claros). El botón de conectar no tenía regla de fondo y quedaba blanco sobre claro (ilegible).

### Archivos
* Modificados: `userscript/{tampermonkey-save-url.js,CLAUDE.md,tests/test_pure_core.js}`, `docs/{manual-usuario,tutorial-v3,plan-v3-features,arquitectura-v3}.md`, `tasks/done/v4/feat-gui-46.md` (nuevo), versión. Sin cambios en el GUI de la app.

### Pruebas
* Node: 23 pruebas (`uiModoAutomatico`); `node --check`; pytest completo. **No probado en Chrome real** (disposición visual y contraste a revisar a ojo).

## v4.51.1 - fix: el importador de Chrome reconoce los carruseles ya descargados (feat-gui-42)

Fecha: 2026-12-09 · Rama: `v4/main`

### Problema
En el batch 373 (`adriannaeves`) entraron 6 posts fijados que ya estaban en disco. Son carruseles: el id del post (shortcode) no coincide con los ids de sus diapositivas, que son los que llevan los ficheros y `media_index` (las diapositivas se crean 1,5–54 s antes que el post). Al no coincidir, el importador los daba por nuevos y el bot los volvió a bajar: duplicados al renombrar.

### Corregido
* `chrome_scan/result.py`: un post cuenta como **ya en disco** si su id coincide con un fichero de la cuenta (como antes) **o** si hay un post/reel de la cuenta (kind 0/1; no stories ni destacadas) con id hasta **180 s por debajo** (`CAROUSEL_WINDOW_SECONDS`; ids = milisegundos << 23). Un fichero posterior no oculta un post anterior. Cubre también el carrusel más nuevo en disco, cuyo id queda por encima del corte (máximo de ids de diapositivas) y reaparecería como nuevo en cada escaneo.
* Riesgo conocido: dos posts de la misma cuenta publicados con menos de 3 min de diferencia (el segundo se tomaría por descargado).

### Archivos
* Modificados: `src/ig_orchestrator/chrome_scan/{result.py,CLAUDE.md}`, `tests/chrome_scan/test_chrome_scan.py`, `docs/tutorial-v3.md`, `tasks/done/v4/feat-gui-42.md`, versión. Sin cambios en el userscript (los fijados se siguen devolviendo todos; el filtrado es del importador).

### Pruebas
* pytest: carruseles con diapositivas en disco no entran; story justo debajo no oculta un post; post lejano entra; la ventana solo mira hacia abajo. Comprobado contra la base real (solo lectura): las 6 URLs del batch 373 salen como ya en disco. Los duplicados ya creados en disco no se tocan.

## v4.51.0 - feat-gui-45: escaneo desde Chrome, fase 4 (verificar recientes)

Fecha: 2026-12-09 · Rama: `v4/main`

### Añadido
* Userscript v3.2.0: con `recent_check` 24/48 el escaneo no se detiene hasta haber visto N posts **no fijados** en cada grid (posts y Reels; con `max_pages` como tope) y devuelve en `gaps` los que no están en `known_recent_ids` y son `<=` corte (los `>` ya van en `urls`). Cubre posts archivados y desarchivados después. Si el tope de páginas impide ver N, nota en el resultado (y no se marca `CUTOFF_NOT_REACHED` si el corte sí se alcanzó). Núcleo puro: `jobCalcularGaps`, `jobRecientesNoFijados`, `jobListaConFijados`.
* Menú contextual de cuenta del catálogo: **Verificar últimos 48 en Chrome…** (abre «Preparar escaneo» con `recent_check` = 48 preseleccionado; usa el corte real de la cuenta).
* El GUI ya generaba `known_recent_ids` e importaba `gaps` como URLs «recuperadas (antes ocultas)» (fases 1–2); el importador sigue descartando lo que esté en `media_index`.

### Archivos
* Modificados: `userscript/{tampermonkey-save-url.js,CLAUDE.md,tests/test_pure_core.js}`, `gui/chrome_scan/mixin.py`, `gui/catalog/panel.py`, `gui/shared/locales/{es,en}.json`, `tests/chrome_scan/test_chrome_scan.py`, `chrome_scan/CLAUDE.md`, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v3,arquitectura-v3,plan-v3-features}.md`, `tasks/done/v4/feat-gui-45.md` (nuevo), versión.

### Pruebas
* Node: 22 pruebas (grid simulado: id intermedio ausente de disco aparece en `gaps`, presente no; fijados y `>` corte fuera; fijado antiguo sin icono). pytest: gap ya en disco descartado al importar. Sin probar en Chrome real.

## v4.50.0 - feat-gui-44: escaneo desde Chrome, fase 3 (puente HTTP local)

Fecha: 2026-12-09 · Rama: `v4/main`

### Añadido
* `chrome_scan/bridge.py`: `ScanBridge`, servidor HTTP **solo en 127.0.0.1**, puerto efímero, token aleatorio por job (`X-Token`, comparación en tiempo constante). Endpoints `GET /health`, `GET /job`, `POST /progress`, `POST /result`; token incorrecto = 401, cuerpo > 5 MB = 413 (sin leerlo), JSON inválido = 400, `job_id`/esquema desconocidos = 400. Solo datos: nada recibido se ejecuta. Se apaga con el resultado final, con Cancelar o a las 12 h. El hilo no toca Tk: encola `BridgeEvent` y la ventana los lee con `after()`.
* Diálogo «Preparar escaneo en Chrome»: botón **Iniciar y esperar a Chrome** (junto a «Generar y copiar job»). Abre la ventana «Esperando a Chrome» con el **código de enlace** `puerto:token`, progreso en vivo (cuenta N/M, URLs, stories, última URL) y **Detener el puente / Cancelar**.
* Al llegar el resultado final (también parcial/abortado) se ejecuta la importación de la fase 1 («crear y guardar»). Ajuste **Configuración > General > Chrome: pedir confirmación antes de guardar** (`chrome.confirm_before_save`, por defecto sí; muestra la vista previa y pregunta).
* Userscript v3.1.0: botón **🔌 Conectar con el GUI** (botonera A, tras «▶ Escanear job»): pide el código, hace `GET /job` y arranca el runner con el puente; `POST /progress` tras cada cuenta y `POST /result` al terminar/abortar. Si el puente no responde, el resultado queda en el modal Copiar (modo fase 2). `@grant GM_xmlhttpRequest`, `@connect 127.0.0.1`; peticiones con `timeout`, `anonymous: true` (sin cookies) y token en cabecera. 🛑 (`user_stop`) no envía resultado final: el puente sigue vivo para «Reanudar job».

### Archivos
* Nuevos: `src/ig_orchestrator/chrome_scan/bridge.py`, `tests/chrome_scan/test_bridge.py`, `tasks/done/v4/feat-gui-44.md`.
* Modificados: `gui/chrome_scan/mixin.py`, `gui/settings/dialog.py`, `gui/shared/locales/{es,en}.json`, `userscript/{tampermonkey-save-url.js,CLAUDE.md,tests/test_pure_core.js}`, `chrome_scan/{CLAUDE,MODULE}.md`, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v3,arquitectura-v3,plan-v3-features}.md`, versión.

### Pruebas
* pytest: 13 pruebas del puente con `http.client` en puerto libre (token, 413, 400, 404, progreso, resultado, TTL, parada). Node: 19 pruebas del núcleo puro (código de enlace y cuerpo de progreso nuevos).
* **No probado**: `GM_xmlhttpRequest` real a 127.0.0.1 desde Tampermonkey ni el ciclo completo con Chrome (requiere la prueba pendiente del POC `tasks/spikes/poc_bridge/`). Si el POC falla, la variante «archivo» (`GM_download` + vigilancia de carpeta) sigue pendiente.

## v4.49.1 - fix: fijados y documentación del escaneo desde Chrome (feat-gui-43)

Fecha: 2026-12-09 · Rama: `v4/main`

### Cambiado
* Userscript v3.0.1: **todos los fijados** (nuevos o antiguos) entran en las URLs del resultado; el GUI los filtra al importar contra `media_index` (SQLite). Un fijado sin icono detectado en las 3 primeras posiciones se infiere por estar fuera de orden y ya no corta el escaneo. El corte sigue siendo «primer no fijado con id <= corte» (no necesita que exista el post del corte).
* Documentación: `userscript/CLAUDE.md` reescrito (mapa del código, estado, fases, claves `GM_setValue`), `userscript/MODULE.md` eliminado (unificado), nuevo `src/ig_orchestrator/chrome_scan/CLAUDE.md` (reparto GUI/script y contrato), mapa del `CLAUDE.md` raíz.

### Archivos
* Nuevos: `src/ig_orchestrator/chrome_scan/CLAUDE.md`, `tests/userscript/{__init__,test_userscript_node}.py`.
* Modificados: `userscript/{tampermonkey-save-url.js,CLAUDE.md,tests/test_pure_core.js}`, `CLAUDE.md`, `docs/{tutorial-v3,arquitectura-v3}.md`, `tasks/done/v4/feat-gui-43.md`, versión. Eliminado: `userscript/MODULE.md`.

### Pruebas
* Node: 17 pruebas del núcleo puro (incluye cuenta de 800 posts con borrado y fijado sin detectar); pytest lanza `node --check` y el test Node. Sin probar en Chrome real.

## v4.49.0 - feat-gui-43: escaneo desde Chrome, fase 2 (userscript en el repo con runner de job)

Fecha: 2026-12-09 · Rama: `v4/main`

### Añadido
* El userscript `tampermonkey-save-url.js` (antes en `ManualRenameFiles/script`) y su `CLAUDE.md` pasan a `userscript/`, mantenidos desde este repo (v3.0 del script, desde 2.6).
* **▶ Escanear job** / **Reanudar job** (botonera A): runner de `ig-scan-job/1` → `ig-scan-result/1`, entrada y salida por pegado (modal Copiar con «Descargar .json»). Máquina de estados persistente en `GM_setValue` (sobrevive a navegación/F5), una sola pestaña, cero llamadas a la API salvo las de stories, aborta todo el job ante 429/401/403/checkpoint/login, 🛑/Escape largo = parada limpia con resultado parcial, wake lock de pantalla, like opcional.
* `descargarStories` devuelve un resumen (usado por el runner); los errores de sesión/límite llevan código de aborto.

### Archivos
* Nuevos: `userscript/{tampermonkey-save-url.js,CLAUDE.md}`, `userscript/tests/test_pure_core.js`, `tasks/done/v4/feat-gui-43.md`.
* Modificados: `CLAUDE.md`, `docs/{manual-usuario,tutorial-v3,arquitectura-v3,plan-v3-features}.md`, `tasks/spikes/prompts_chrome_batch_automation.md` (la fase 3 pasa a feat-gui-44), versión.

### Pruebas
* `node --check` del script y `node userscript/tests/test_pure_core.js` (15 pruebas del núcleo puro: shortcode→id, validación del job, corte/fijados/duplicados, clasificación de página, contrato del resultado). **No se pudo probar en Chrome/Tampermonkey real**: DOM de Instagram, navegación y stories quedan para la prueba manual guiada.

## v4.48.0 - feat-gui-42: escaneo de cuentas desde Chrome (fase 1: job por portapapeles, resultado pegado)

Fecha: 2026-12-09 · Rama: `v4/main`

### Añadido
* **Preparar escaneo en Chrome…** (clic derecho en cuenta/carpeta, menú Catálogo, y «(favoritos)» en el menú Catálogo): genera un job `ig-scan-job/1` para el script de Tampermonkey y lo copia al portapapeles (copia en `data/chrome_jobs/<job_id>.json`, ignorada por git). Solo cuentas ENABLED, fuera de `07.QUARANTINE` y de carpetas `-Deleted`/`-Inactive`. Corte por cuenta = máximo `max_media_id` de kind 0/1 (todos los ids como string). Las cuentas sin ficheros en disco no entran y se listan en un aviso. Diálogo: tope 1–50 (50), like (no), stories (sí), «verificar últimos N» 0/24/48 (solo se serializa; lo implementa la fase 4) y aviso de índice desfasado (>7 días) con «Sincronizar con disco».
* **Archivo > Importar resultado de Chrome…**: pega un `ig-scan-result/1`, valida esquema y `job_id` conocido, vista previa por cuenta y crea un lote **guardado** (`Chrome_<fecha>_<carpeta>`) con `download_stories=False`, sin URLs ya en disco (id desde shortcode), carruseles plegados, cuentas repetidas unidas y estados no OK listados aparte. Resultado parcial (`aborted`) se importa y avisa de las cuentas pendientes; owner ids nuevos se guardan en el catálogo con confirmación.

### Archivos
* Nuevos: `chrome_scan/{__init__,job,result}.py`, `chrome_scan/MODULE.md`, `gui/chrome_scan/{__init__,mixin}.py`, `tests/chrome_scan/test_chrome_scan.py`, `tasks/done/v4/feat-gui-42.md`.
* Modificados: `gui/shell/app.py`, `gui/catalog/panel.py`, `gui/library/fsops_actions.py`, `gui/chrome/menubar.py`, `gui/shared/locales/{es,en}.json`, `.gitignore`, versión y documentación.

### Pruebas
* Suite completa: 1031 pasan, 2 omitidas. `tests/chrome_scan` (11) cubre corte, exclusiones, tope, ids string, shortcode (`DJryedPJmGk`), descarte de disco, carruseles, parciales y creación del lote. Los diálogos se abrieron con Tk real y se creó un lote sobre base temporal. No se probó con Chrome/Tampermonkey real (fase 2) ni con `G:` real.

## v4.47.0 - feat-gui-41: cuentas repetidas en el lote y campos de username sin enlaces

Fecha: 2026-12-04 · Rama: `v4/main`

### Añadido
* Al **Agregar** una cuenta que ya está en *Cuentas del lote actual* (o al renombrar una fila a otra existente) se pregunta si unir sus URLs / stories. Ya no pueden quedar dos filas de la misma cuenta ni fallar por ello al guardar.

### Cambiado
* Los campos **Username** del Editor y de búsqueda del **Catálogo** no dejan escribir ni pegar enlaces ni caracteres que no sean de un username de Instagram.

### Archivos
* Nuevos: `gui/draft/merge.py`, `gui/shared/username_entry.py`, `tests/gui/test_feat_gui_41.py`, `tasks/done/v4/feat-gui-41.md`.
* Modificados: `gui/editor/panel.py`, `gui/catalog/panel.py`, `gui/shared/locales/{es,en}.json`, versión y documentación.

### Pruebas
* Suite completa: 1022 pasan; en la repetición final, 1021 y 1 omitida (`test_theme.py`, «Tk display is not available»). `test_feat_gui_41.py` (21, con widgets Tk reales) pasa. No se probó a mano en la ventana.

## v4.46.1 - fix: 07.QUARANTINE dentro de la raíz del catálogo y en mayúsculas

Fecha: 2026-11-30 · Rama: `v4/main`

### Corregido
* En el árbol del catálogo el nodo de cuarentena salía fuera de `4K Stogram`, al nivel de la raíz. Ahora está dentro, en su orden entre las demás carpetas (en disco ya se creaba dentro).
* La carpeta se llama **`07.QUARANTINE`**, como el resto de carpetas de la biblioteca. En un disco Windows una carpeta ya creada como `07.Quarantine` sigue funcionando; para verla en mayúsculas hay que renombrarla.

### Archivos
* `library/rules.py`, `gui/quarantine/{mixin,text}.py`, `tests/quarantine/test_quarantine.py` y documentación.

### Pruebas
* Suite completa: 1001 pasan (nuevo test de regresión: el nodo cuelga de la raíz del árbol). Prueba de la interfaz sobre una copia de la base: el nodo queda dentro de la biblioteca, entre 06.EXCLUDED_PRIVATE y 08.ABANDONED, también al buscar. No se probó a mano en la ventana.

## v4.46.0 - feat-uc2-33: cuarentena de cuentas que dejan de estar disponibles

Fecha: 2026-11-30 · Rama: `v4/main`

### Añadido
* **Cuarentena** (carpeta especial `07.Quarantine`). Una cuenta bloqueada o cancelada se aparta sin perder nada: se conservan sus URLs (completadas y pendientes), sus datos de renombrado, la fecha, la instancia, el motivo y la respuesta de cada comprobación.
* **Detección en la ejecución:** antes de empezar una cuenta con más de 30 URLs pendientes y tras 3 errores seguidos «Media not found or unavailable» se abre `instagram.com/<usuario>`. Solo se pone en cuarentena si la cuenta no existe y la cuenta de control sí responde; con red caída, límite de peticiones o duda, la descarga sigue. Se dejan de enviar sus URLs y las demás cuentas continúan. Aviso por Telegram si las notificaciones están activas. Ajustes en *Configuración > Ejecución > Cuarentena de cuentas*.
* **Catálogo:** nodo `07.Quarantine` en la vista árbol con menú propio (información, verificar, cambiar username, continuar descarga, renombrado selectivo, unificar, mover a la carpeta, sacar, eliminar, abrir carpeta y Chrome) y *Verificar todas* en la carpeta. Una cuenta existente sigue además en su carpeta, con etiqueta y color propios.
* **Manual:** *Poner en cuarentena…* en la tabla de cuentas del lote y en el catálogo; *Mover a cuarentena* en *Estado de las cuentas*.
* **Renombrar** un lote mueve las cuentas en cuarentena a `07.Quarantine` sin renombrarlas (tras confirmar; sin descargas se crea la carpeta vacía). En un lote de continuación devuelve antes sus ficheros a la carpeta de Telegram y, al renombrar, la cuenta sale de cuarentena.
* **Entre instancias:** el package lleva la cuarentena; MAIN la importa como tal y lo indica en el resultado del pull. Un package con cuarentena exige 4.46.0.

### Cambiado
* Un lote importado: una cuenta sin URLs pendientes y con algo descargado llega *completada* y muestra «N fallida(s)»; si todo falló y no se confirmó que no exista, sigue *fallida*.
* Una cuenta en cuarentena presente en otro lote pendiente se omite con aviso; el editor no la añade como cuenta normal y ofrece *Continuar descarga*.
* La sincronización con el disco no mira dentro de `07.Quarantine`.

### Archivos
* Nuevos: `quarantine/` (`schema`, `verify`, `service`, `disk`, `guard`, `exchange`, `actions`, `MODULE.md`, `CLAUDE.md`), `gui/quarantine/` (`mixin`, `dialogs`, `text`, `MODULE.md`), `tests/quarantine/test_quarantine.py`, `tasks/done/v4/feat-uc2-33.md`.
* Modificados: orquestadores y `cli/main.py`, ajustes de ejecución, `account_status/checker.py`, `db/gui_migrations.py`, `models/account.py`, `library/` (`rules`, `scanner`, `trash`, `account_rename`), `exchange/` (`manifest`, `publish`, `publish_update`, `result_import`), `gui/` (catálogo, tabla del lote, editor, renombrado, estado de cuentas, locales, shell).

### Pruebas
* Suite completa: 1000 pasan (26 de cuarentena). Instagram simulado en todos los casos.
* Prueba de la interfaz sobre una **copia** de la base con el lote 320 y carpetas temporales (comprobación simulada, diálogos de confirmación automáticos): cuarentena manual de `diafromnyc`, nodo y menús, información, paso previo a *Renombrar*, continuar descarga, sacar, alta desde el catálogo, renombrado selectivo, bloqueo del editor, cambio de username y eliminar.
* **No probado:** Instagram real dentro de este flujo, Telegram real, `G:` real, publicar e importar entre PC1 e INST1 reales y el manejo con ratón en la ventana. *Unificar* solo con tests del servicio.

## v4.45.1 - fix: Completar y Ejecutar en un lote POR RENOMBRAR

Fecha: 2026-11-30 · Rama: `v4/main`

### Corregido
* Un lote importado de otra instancia entra como *POR RENOMBRAR* aunque tenga cuentas incompletas o fallidas. *Completar* las rechazaba con «Manual completion is only available for an interrupted execution». Ahora completa la cuenta, conserva el error de cada URL fallida y el lote sigue *POR RENOMBRAR*. La confirmación dice cuántas URLs se cierran o que no queda ninguna sin terminar.
* *Ejecutar* sobre un lote *POR RENOMBRAR* abierto con *Cargar* intentaba registrarlo como nuevo («Batch name … already exists»). Ahora explica el estado y qué opciones hay. Si cambias el nombre en pantalla se sigue registrando como lote nuevo.

### Archivos
* `gui/batches/resume.py`, `gui/batch_resume_service.py`, `gui/run/controller.py`, `gui/batch_accounts/progress.py`, `gui/shared/locales/{es,en}.json`, `tests/gui/test_resume.py`.

### Pruebas
* Suite completa: 974 pasan. Comprobado sobre una copia de la base con el lote 320 (mensaje de Ejecutar y *Completar* de una cuenta). No se probó a mano en la ventana.

## v4.45.0 - feat-gui-40: tiempo estimado del lote en la tabla de cuentas

Fecha: 2026-11-29 · Rama: `v4/main`

### Añadido
* Cabecera de *Accounts in current batch*: **Time estimated / Tiempo estimado** a la izquierda de *URLs*, con tooltip. Se recalcula al agregar, cambiar o quitar cuentas, con el progreso de una ejecución y al guardar la Configuración.
* Cuenta las URLs del lote más la URL de stories automática; usa la media reciente por tipo de URL, la pausa entre URLs y la espera entre cuentas. En un lote cargado cuenta solo lo pendiente o en reintento y las URLs añadidas después.

### Archivos
* Nuevos: `gui/batch_accounts/estimate.py`, `tests/gui/test_batch_estimate.py`, `tasks/done/v4/feat-gui-40.md`.
* Modificados: `gui/run/run_monitor.py` (el cálculo se comparte con el «Tiempo estimado» del log), `gui/batch_accounts/panel.py`, `gui/shell/app.py`, `gui/settings/dialog.py`, `gui/shared/locales/{es,en}.json`, `tests/gui/test_feat_gui_34.py`.

### Pruebas
* Suite completa verde. Método del panel ejecutado sobre un lote real (53 cuentas, base en solo lectura): 22 s con 1 cuenta, 23m con 26, 50m con 53. No se probó a mano en la ventana.

## v4.44.2 - fix: fusión de cuentas repetidas en el mismo lote y eliminar del catálogo la ya fusionada

Fecha: 2026-11-29 · Rama: `v4/main`

### Corregido
* *Revisar ids repetidos…* / *Cambió de username…* fallaba con `UNIQUE constraint failed: batch_urls.batch_account_id, batch_urls.url` si las dos cuentas estaban en el mismo lote con URLs iguales. El disco ya se había fusionado, así que la cuenta vieja quedaba en el catálogo sin carpeta y sin forma de quitarla; el error no se mostraba. Ahora, por cada URL repetida, queda la copia más avanzada (gana la completada), su historial se reapunta y la cuenta del lote toma el mejor estado.
* Si la parte de base de datos de un renombrado o fusión falla, se deshace el cambio en disco, se repone la ruta y se muestra el error.
* Importar un paquete de otra instancia elegía, entre varias cuentas con el mismo id de Instagram, la de menor id (podía ser la antigua eliminada). Ahora prefiere la del mismo username y, si no hay, una no eliminada ni archivada.
* La fusión reapunta `staged_accounts` y `trash_items` de la cuenta eliminada (bloqueaban el borrado de su fila).

### Añadido
* *Eliminar del catálogo (ya fusionada)…* (menú Catálogo y clic derecho de la cuenta): solo si su carpeta ya no está en disco **y** el diario tiene una fusión suya confirmada. Pasa lotes, URLs y nombre anterior a la cuenta destino sin tocar archivos ni sumar contadores. Si no se puede, explica el motivo.

### Archivos
* `library/account_rename.py`, `exchange/result_import.py`, `gui/library/rename_actions.py`, `gui/catalog/panel.py`, `gui/chrome/menubar.py`, `gui/shared/locales/{es,en}.json`, `tests/library/test_account_merge_same_batch.py` (nuevo).

### Pruebas
* Fallo reproducido y opción nueva ejecutada sobre una copia de la base GUI real (cuentas 497 → 1273, lote 322; `foreign_key_check` e `integrity_check` correctos). `G:` real solo en lectura. No se probó a mano en la ventana.

## v4.44.1 - fix: el username del Editor solo admite usernames (no enlaces)

Fecha: 2026-11-24 · Rama: `v4/main`

### Corregido
* El desplegable *username* del Editor aceptaba enlaces (`https://www.instagram.com/natynaturista`) y creaba una cuenta de catálogo duplicada con el mismo owner id. Ahora `validate_username` (`gui/draft/service.py`) exige `^[A-Za-z0-9._]{1,30}$` (se quita `@` inicial y espacios laterales); rechaza `www`, `/`, `\`, espacios y cualquier otro carácter. Se aplica al agregar/actualizar en el Editor (antes de resolver alias), a `validate_batch_draft` y al guardado de metadatos de catálogo (New account / Update / Renew).

### Datos (batch 291, BD GUI local)
* El lote se importó desde INST1 con la cuenta nombrada como URL, y el import la duplicó junto a `natynaturista` (catálogo 1250 y 1251, mismo owner `22717534968`). Se fusionó: la cuenta completada (395 URLs COMPLETED) apunta a catálogo 1251, se borraron la cuenta pendiente duplicada, el catálogo 1250 y su historial de username. Copia previa: `data/orchestrator_gui.sqlite.bak_pre_dup291`. Quedan 0 usernames con `/` o `www` y un solo catálogo por ese owner.
* Pendiente en INST1: corregir allí el username con enlace (la misma validación evita que se repita).

### Pruebas
* Suite completa verde; tests nuevos en `tests/gui/test_username_validation.py`.

## v4.44.0 - feat-run-44: Stories mixtas ya no pierden las fotos

Fecha: 2026-11-23 · Rama: `v4/main`

### Corregido (tratado como feat a petición)
* En stories con videos y fotos mezclados, las fotos (1 o 2) no llegaban a disco: el bot envía el álbum con los videos como documento con nombre y las fotos como `PHOTO` sin nombre, y desde v4.11.0 `_finish_downloads_inner` las descartaba como «miniaturas» si había adjuntos con nombre y `len(previews) <= 2`. Casos: `joellperry`, `mellifelice`. Impacto histórico: 177 intentos, ≈241 fotos.
* Ahora una foto sin nombre se considera contenido real (se descarga) si comparte `grouped_id` con un documento con nombre; las miniaturas de stories de 1-2 items (sin ese grupo) se siguen omitiendo.

### Archivos
* `telegram/bot_conversation_service.py` (`_named_group_ids`), `telegram/CLAUDE.md`, `tests/telegram/test_bot_conversation_service.py`, `tasks/spikes/spike_stories_fotos_no_descargadas.md`, `tasks/done/v4/feat-run-44.md`.

### Pruebas
* Suite completa verde (946 passed). Tests nuevos: álbum 1 video + 2 fotos (falla sin el fix) y miniatura de story de 1 item. Replay de la regla sobre 776 intentos reales de stories (BD): 331 recuperan todas sus fotos, 0 anomalías. No probado con Telegram real. Las fotos ya perdidas hay que re-descargarlas reiniciando esas URLs.

## v4.43.0 - feat-gui-39: Modo fácil restringido y configurable

Fecha: 2026-11-21 · Rama: `v4/main`

### Cambiado
* El hover ya no actúa sobre toda la GUI: solo sobre elementos del editor marcados (`tag_easy`) y activados. Por defecto: botones *Pegar/Agregar* y *Agregar/Actualizar* y casilla *Stories*. El catálogo no cambia.
* Nueva pestaña *Configuración → Modo fácil* (ajuste `ui.easy_mode_items`, claves separadas por coma; `-` = ninguno) para activar/desactivar: botones *Pegar URLs*, *Normalizar URLs*, *Limpiar editor* y casillas *Cuenta nueva*, *Actualizar*, *Renew*, *Prioridad* además de los por defecto. Se aplica al guardar, sin reiniciar. Los demás botones (incluidos los pequeños de pegar/copiar/borrar junto a los campos) no son configurables ni reaccionan.

### Corregido
* Los textos de v4.42.0 estaban en `gui/locales` (no se leía); ahora en `gui/shared/locales` (es/en), y un test comprueba que existen.

### Archivos
* `gui/shared/easy_mode.py`, `gui/editor/panel.py`, `gui/settings/dialog.py`, `gui/shell/app.py`, `gui/shared/locales/{es,en}.json`, `tests/gui/test_feat_gui_39.py`.

### Pruebas
* Suite completa verde (943 passed, 1 skipped por Tk intermitente); arranque real de la app y guardado de la pestaña probados con SQLite temporal. No probado a mano con el ratón.

## v4.42.0 - feat-gui-39: Modo fácil (hover y un solo clic)

Fecha: 2026-11-21 · Rama: `v4/main`

### Añadido
* Casilla **Modo fácil** (barra superior, a la derecha), global y solo de sesión: siempre apagada al arrancar y se mantiene mientras la app esté abierta.
* Con ella activa: (1) clic simple en una carpeta del catálogo en árbol la pliega/despliega (volver a pulsarla la pliega); (2) clic simple en una cuenta (árbol o lista) la carga y abre su perfil; (4) clic derecho igual que siempre; (5) pasar el cursor sobre un botón (ttk/tk, también en modales) ejecuta su acción; (6) pasar el cursor sobre una casilla la marca/desmarca; (7) los campos de texto siguen sin foco hasta el clic.
* Salvaguardas: el hover solo cuenta si hubo movimiento de ratón reciente (un modal que se abre bajo un cursor quieto no dispara nada), enfriamiento de 0,6 s entre botones disparados, se ignoran botones deshabilitados y la propia casilla Modo fácil (se cambia con clic). Ctrl/Shift+clic y arrastrar en el catálogo conservan la multiselección y el drag-and-drop; el doble clic no repite la acción.

### Archivos
* Nuevo `gui/shared/easy_mode.py`; modificados `gui/shell/app.py`, `gui/catalog/panel.py`, `gui/locales/{es,en}.json`, `tests/gui/test_feat_gui_39.py` (nuevo).

### Pruebas
* `tests/gui/test_feat_gui_39.py` (hover, exentos, árbol); suite completa verde. No probado a mano en la ventana real; los diálogos nativos del sistema (messagebox) no reciben hover.

## v4.41.1 - fix: el lote pasa a «Por renombrar» al completar sus cuentas fallidas y nunca desaparece

Fecha: 2026-11-21 · Rama: `v4/main`

### Corregido
* Tras *Completar por http…* o *Completar por bot…* de la última cuenta fallida, el lote se quedaba `PARTIAL` aunque todas las cuentas estuvieran Completadas: Renombrar seguía deshabilitado. Ahora (`gui/batches/resume.py: promote_batch_if_ready`, llamada desde `bot_complete_actions.py` y `problem_urls.py`) un lote PARTIAL/FAILED con todas sus cuentas COMPLETED pasa a `AWAITING_RENAME` y se habilita Renombrar (igual que *Completar cuenta* manual).
* Un lote `PARTIAL`/`FAILED`/`IMPORTED` sin URLs pendientes no aparecía en *Lotes y ejecuciones* ni en el histórico (solo se listaban DRAFT, AWAITING_RENAME, pendientes y COMPLETED). `list_managed_batches` ahora incluye cualquier lote no COMPLETED, así que ningún lote desaparece.

### Pruebas
* `tests/gui/test_resume.py::test_partial_batch_with_all_accounts_completed_is_visible_and_promoted`; suite completa 936 passed. Sin probar con Telegram/HTTP reales.

## v4.41.0 - feat-gui-38: Agregar lo completado a un package ya publicado

Fecha: 2026-11-19 · Rama: `v4/main`

### Añadido
* En INST1 (WORKER), al terminar **Completar por bot…** o **Completar por http…** con descargas nuevas en un lote ya publicado, pregunta si agregarlas al package existente. **Sí**: copia solo los ficheros nuevos de la cuenta al mismo package, reescribe `manifest.json` al final con `revision` + 1 y muestra «La cuenta @X ha sido agregada al package Y». No se crea otro package.
* En MAIN, **Traer descargas…** muestra el package como **Actualizado (rev N)**, cuenta como «nuevo» (también con *Solo nuevos*), no lo borra *Limpiar importados…* e *Importar paquetes* trae solo la diferencia: actualiza las URLs de la cuenta, la deja en *Por renombrar* y muestra «Actualizado el package Y: cuenta(s) @X agregada(s)».

### Datos / formato
* `manifest.json`: `revision` (1 por defecto), `files[].rev`, `accounts[].updated_revision`. Sin `revision` = 1 (compatible hacia atrás).
* Columnas aditivas `exchange_publications.revision`, `exchange_imports.revision` y `exchange_imports.batch_ids`. `imported.json` guarda también `revision`.
* **MAIN e INST1 deben tener v4.41.0** (ver `inst_sync/CAMBIOS.md`).

### Archivos
* Creados: `exchange/publish_update.py`, `tests/exchange/test_publish_update.py`, `tests/gui/test_publish_update_offer.py`, `tasks/done/v4/feat-gui-38.md`.
* Modificados: `exchange/manifest.py`, `exchange/result_import.py`, `exchange/package_filters.py`, `db/gui_migrations.py`, `gui/exchange/publish_dialog.py`, `gui/exchange/pull_dialog.py`, `gui/batch_accounts/bot_complete_actions.py`, `gui/batch_accounts/problem_urls.py`, locales es/en, `tests/gui/test_bot_complete_actions.py`, `exchange/MODULE.md`, `gui/CLAUDE.md`, `docs/manual-usuario.md`, `docs/tutorial-v3.md`, `docs/arquitectura-v3.md`, `docs/plan-v3-features.md`, `inst_sync/CAMBIOS.md`, `CLAUDE.md`, versión.

### Pruebas
* `python -m pytest -q` (936 passed). Ida y vuelta publicar → importar → completar → actualizar → importar la diferencia con SQLite y carpetas temporales; corte durante la actualización (sin huérfanos ni manifiesto tocado); oferta de la GUI con cuadros simulados. **No probado** con la carpeta compartida real, dos instancias reales ni Telegram.

## v4.40.0 - feat-gui-37: Completar por bot, Parar ejecución cuenta y estado por URL en la barra

Fecha: 2026-11-19 · Rama: `v4/main`

### Añadido
* **Completar por bot…** (clic derecho en una cuenta con URLs fallidas, en MAIN y en WORKER): modal con *todas / primeras N* y **Parar tras N fallos seguidos** (3 por defecto, 0 = nunca). Reabre esas URLs (`FAILED_FINAL` → `PENDING`) y lanza el bot solo para esa cuenta (`run_continue --accounts`).
* **Barra de estado por URL:** `Bot @cuenta: URL 7/35 · ok 4 · media not found 3 · otros 0 · último: …` y una línea por URL en la consola (cuenta intentos, reintentos incluidos).
* **Parar ejecución cuenta** (antes *Parar*, ahora en cualquier instancia): detiene la ejecución de cuenta por bot **o** un *Completar por http…* en curso. Antes el HTTP manual no se podía parar (el evento de cancelación existía pero nada lo activaba).
* CLI: `run_continue --stop-after-failures N`; con `IG_ORCHESTRATOR_GUI_PROGRESS=1` imprime `[GUI_URL_RESULT]` por intento y `[GUI_RUN_STOP] N` al cortar.

### Cambiado
* Al terminar o parar, las URLs reabiertas que la ejecución no alcanzó vuelven a `FAILED_FINAL` (nada queda a medias) y se pueden completar por http.
* Una cuenta renombrada que descarga archivos nuevos (por bot o por http) vuelve a *Por renombrar* (la consola lo avisa).

### Archivos
* Creados: `gui/batches/bot_complete.py`, `gui/batch_accounts/bot_complete_actions.py`, `tests/orchestration/test_stop_after_failures.py`, `tests/gui/test_bot_complete.py`, `tests/gui/test_bot_complete_actions.py`, `tasks/done/v4/feat-gui-37.md`.
* Modificados: `orchestration/account_orchestrator.py`, `orchestration/batch_orchestrator.py`, `cli/main.py`, `gui/run/process_runner.py`, `gui/run/controller.py`, `gui/batch_accounts/account_actions.py`, `panel.py`, `progress.py`, `problem_urls.py`, `gui/shell/app.py`, `gui/shared/helpers.py`, locales es/en, `CLAUDE.md` de `orchestration`, `cli`, `http_fallback` y `gui`, `docs/manual-usuario.md`, `docs/tutorial-v3.md`, `docs/plan-v3-features.md`, `docs/arquitectura-v3.md`, `CLAUDE.md`, versión.

### Pruebas
* `python -m pytest -q` (926 passed). Menú contextual real construido en Tk de prueba (entrada presente, habilitada en WORKER con URLs fallidas). Sin probar contra Telegram ni Instagram reales ni con un lote real.

## v4.39.0 - feat-gui-36: Traer descargas con botón Renombrar, «Solo nuevos» y Limpiar importados

Fecha: 2026-11-19 · Rama: `v4/main`

### Añadido
* **Renombrar** en la modal *Traer descargas*: tras *Importar paquetes*, carga el lote importado en la ventana principal y lanza el renombrado de siempre. Solo se habilita mientras el lote importado en esa sesión siga *Por renombrar* y sin cuentas renombradas; un paquete ya importado o un lote ya procesado no lo habilita. Con varios lotes importados, pregunta cuál.
* Casilla **Solo nuevos** (activa por defecto): oculta los paquetes ya importados (`imported.json` o `exchange_imports`). Los incompletos o dañados siguen visibles.
* **Limpiar importados…**: borra de la carpeta compartida (con confirmación; planificación y borrado en hilos de trabajo) los paquetes ya importados y sin archivos. Los importados con «Conservar copia en origen» no se tocan. Nunca borra carpetas sin `manifest.json` ni `.partial`.

### Archivos
* Creados: `exchange/package_filters.py`, `gui/exchange/pull_rename.py`, `tests/exchange/test_package_filters.py`, `tests/gui/test_pull_rename.py`, `tasks/done/v4/feat-gui-36.md`. Modificados: `gui/exchange/pull_dialog.py`, `gui/shared/locales/es.json` y `en.json`, `exchange/MODULE.md`, `docs/manual-usuario.md`, `docs/tutorial-v3.md`, `docs/plan-v3-features.md`, `docs/arquitectura-v3.md`, `CLAUDE.md`, versión.

### Pruebas
* `python -m pytest -q` (910 passed). Probado en Tk de prueba que la modal se construye con los botones. Sin probar a mano contra una compartida real ni con un lote real.

## v4.38.1 - fix: Comprobar estado de las cuentas respeta «Folders: Only Deleted / Only Inactive»

Fecha: 2026-11-18 · Rama: `v4/main`

### Corregido
* Con el catálogo en *Folders: Only Deleted* (o *Only Inactive* / *Only both*), **Comprobar estado de las cuentas…** sobre una carpeta contenedora (p. ej. `00.FAVORITES`) analizaba todas sus cuentas. Ahora solo analiza las que están dentro de carpetas con ese sufijo (`-Deleted`, `-Inactive`). Los botones *Nuevo análisis* de la modal aplican el mismo filtro. En modo normal no cambia nada.

### Archivos
* Modificados: `account_status/service.py` (`create_run(path_filter=…)`), `gui/library/account_status_dialog.py`, `tests/account_status/test_reuse.py`, `docs/manual-usuario.md`, `tasks/done/v3/feat-uc2-31.md`, versión.

### Pruebas
* `python -m pytest -q tests/account_status tests/test_package_smoke.py` (21 passed). Sin probar a mano en la GUI real.

## v4.38.0 - feat-gui-35: ventana Run status más grande, total de URLs del lote y botón Normalizar

Fecha: 2026-11-18 · Rama: `v4/main`

### Cambiado
* **Run status**: tamaño inicial 900×560 (mín. 520×320) y barra de botones anclada abajo, así *Limpiar / Advertencia / Error / Cerrar* se ven desde la primera apertura.
* Cabecera de *Accounts in current batch*: nueva etiqueta **URLs: N** junto a **Cuentas: N** con el total de URLs (no vacías) de todas las cuentas; no depende del filtro.
* Botón **Normalizar** (varita) de nuevo visible en la columna de acciones del editor, encima de *Limpiar editor*.

### Archivos
* Creado: `tests/gui/test_feat_gui_34.py`, `tasks/done/v4/feat-gui-35.md`. Modificados: `gui/shared/log_window.py`, `gui/batch_accounts/panel.py`, `gui/editor/panel.py`, `gui/shell/app.py`, `gui/locales/*.json`, `gui/shared/locales/*.json`, `docs/manual-usuario.md`, `docs/plan-v3-features.md`, `inst_sync/CAMBIOS.md`, versión.

### Pruebas
* `python -m pytest -q` (903 passed). Sin probar a mano en la GUI real (sí en Tk de prueba: botones visibles).

## v4.37.0 - feat-gui-34: sin doble clic para ejecutar en la modal de lotes

Fecha: 2026-11-18 · Rama: `v4/main`

### Cambiado
* Modal **Lotes guardados y ejecuciones**, pestaña Activos: el doble clic sobre un lote ya no lanza el Run (se lanzaba sin querer cuando la modal tardaba en responder). Solo el botón **Ejecutar** ejecuta. El doble clic de Históricos (abrir solo lectura) no cambia.

### Datos
* Lote 276 (`descargas_2026_11_18_soffiibaby`) restaurado con `restart_batch`: PARTIAL → IMPORTED (1 cuenta, 534 URLs en PENDING, 0 registros de descarga). Copia previa: `data/orchestrator_gui.sqlite.bak_pre_restart276` (no versionada).

### Archivos
* Creado: `tests/gui/test_batches_no_double_click_run.py`. Modificados: `gui/batches/dialog.py`, `docs/manual-usuario.md`, `docs/plan-v3-features.md`, `inst_sync/CAMBIOS.md`, versión.

### Pruebas
* `python -m pytest -q` 900 passed. Sin probar a mano el clic en la GUI real.

## v4.36.0 - feat-gui-33: tabla de la modal de lotes ordenable, con tiempo estimado

Fecha: 2026-11-15 · Rama: `v4/main`

### Añadido
* Modal **Lotes guardados y ejecuciones** (pestañas Activos e Históricos): todas las columnas se ordenan al pulsar su título (A→Z; segundo clic Z→A; ▲/▼). El orden se conserva al recargar la lista.
* Columna nueva **Tiempo Estimado** (entre URLs y Fecha): URLs pendientes × (media de `t_total_ms` de los últimos 300 intentos COMPLETED de la telemetría + `run.bot.between_urls_seconds`). Muestra `—` si no hay URLs pendientes (p. ej. POR RENOMBRAR / históricos) o aún no hay telemetría. Ordena por su valor numérico.

### Cambiado
* Orden de columnas: Batch ID, Nombre, Estado, URLs, Tiempo Estimado, Fecha, Cuentas.
* Fecha con formato `YYYY-MM-DD HH:MM.SS`.
* Cada columna se ajusta a su contenido (la última, Cuentas, ocupa el resto).
* `bind_treeview_sort` acepta `key_for` y devuelve una función para reaplicar el orden.

### Archivos
* Creados: `gui/batches/eta.py`, `tests/gui/test_batches_eta.py`.
* Modificados: `gui/batches/dialog.py`, `gui/shared/treeview_sort.py`, `gui/batches/MODULE.md`, `docs/manual-usuario.md`, `docs/tutorial-v3.md`, `inst_sync/CAMBIOS.md`, versión.

### Pruebas
* Tests nuevos de formato de fecha/duración, estimación, media y pendientes. Modal abierta con una base temporal (orden de columnas, ajuste de ancho, orden por Nombre). Suite `python -m pytest -q`: 898 passed, 1 skipped.
## v4.35.0 - feat-uc2-32: alternar post/reel en Preview y modal «Move to…» más alta

Fecha: 2026-11-13 · Rama: `v4/main`

### Añadido
* Modal **Preview**: botón **Cambiar a último reel / Cambiar a último post** (junto a «Abrir carpeta contenedora»). Cambia de tipo dentro de la misma ventana, abre en el último archivo del otro tipo y actualiza el título. Una carga lenta del tipo anterior se descarta.

### Cambiado
* Modal **Move to…** (selector de carpetas): alto inicial 860 px (antes 640), limitado a la altura de la pantalla, para ver el árbol completo sin ampliar a mano.

### Archivos
* Modificados: `gui/library/media_preview.py`, `gui/library/folder_picker.py`, `gui/shared/locales/{en,es}.json` (`preview.switch_to_reel`, `preview.switch_to_post`), `docs/manual-usuario.md`, versión.

### Pruebas
* Suite `python -m pytest -q`: 895 passed. Interfaz Tk no probada manualmente en esta sesión.

## v4.34.0 - feat-uc2-31: modos de carpetas -Deleted / -Inactive en el catálogo

Fecha: 2026-11-12 · Rama: `v4/main`

### Añadido
* Botón de menú **Carpetas: …** en el catálogo (vista árbol) en lugar de las casillas Deleted / Inactive. Modos: Normal, + Deleted, + Inactive, + Ambas y, nuevos, **Solo Deleted**, **Solo Inactive**, **Solo Deleted + Inactive** para repasar esas carpetas. Fuera de Normal el botón se resalta (rojo, negrita).
* El mismo menú como submenú «Carpetas» en el clic derecho de una carpeta.
* `build_catalog_tree(only_suffix=...)` (str o tupla) y `path_has_suffix`.

### Cambiado
* Ajuste nuevo `ui.catalog_suffix_mode`; si no existe se deriva de los antiguos `ui.catalog_show_deleted` / `ui.catalog_show_inactive` (se conserva la elección previa). Locales: se eliminan `catalog.show_deleted`/`show_inactive`; nuevos `catalog.suffix_*` y `catalog.mode.*` (es/en).
* La búsqueda sigue ignorando el modo.

### Archivos
* Nuevos: `tests/test_catalog_tree_suffix.py`, `tasks/done/v3/feat-uc2-31.md`.
* Modificados: `gui/catalog/{panel,tree}.py`, `gui/library/fsops_actions.py`, `gui/shell/app.py`, locales es/en, versión, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v3,arquitectura-v3,plan-v3-features}.md`, `gui/catalog/MODULE.md`.

### Pruebas
* `python -m pytest -q`: suite completa en verde; 6 tests nuevos (solo deleted/inactive/ambas, carpetas vacías, compatibilidad con ocultar).
* GUI abierta y revisada por el usuario (menú, resaltado y modos). No probado: con `G:` real ni el clic derecho tras reiniciar con ajustes antiguos.

## v4.33.0 - feat-uc2-30: navegar entre archivos en el Preview y fecha sin hora

Fecha: 2026-11-12 · Rama: `v4/main`

### Añadido
* **Carrusel:** botones **<** / **>** a los lados de la imagen y teclas **←** / **→** para recorrer los archivos en orden de filename (solo los de nombre con fecha; si ninguno la tiene, todos por mtime). Abre en el último (**>** desactivado), con contador «n / total». Al cambiar de archivo se detiene la reproducción; una carga lenta de un archivo ya abandonado se descarta.
* `library/last_media.py`: `list_media` (orden antiguo→nuevo, desempate por media id); `find_last_media` pasa a ser su último elemento.

### Cambiado
* La caja **Fecha** muestra solo `YYYY-MM-DD` (sin hora).

### Archivos
* Modificados: `library/last_media.py`, `gui/library/media_preview.py`, `tests/test_last_media.py`, versión, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v3,arquitectura-v3}.md`, `library/MODULE.md`, `inst_sync/CAMBIOS.md` (nota de la entrada v4.32.0), `tasks/done/v3/feat-uc2-30.md`.

### Pruebas
* Tests nuevos de `list_media` (orden, desempate, sin fecha por mtime, carpeta inexistente).
* Modal probada con Tk real sobre 3 fotos: abre en 3/3, ← y `<` retroceden, → avanza, botones se activan/desactivan en los extremos, fecha sin hora.
* No probado: navegación con vídeos reales ni con `G:` real.


## v4.32.1 - fix feat-uc2-30: el menú Preview daba AttributeError

Fecha: 2026-11-12 · Rama: `v4/main`

### Qué pasó
Al pulsar *Preview last post/reel*: `AttributeError: 'InstagramOrchestratorApp' object has no attribute '_catalog_preview'`. En v4.32.0 `MediaPreviewMixin` no se había añadido a `gui/shell/app.py` (el reemplazo no coincidió por los saltos de línea CRLF y no falló).

### Corregido
* `gui/shell/app.py`: importa y hereda `MediaPreviewMixin`.
* Test de regresión `test_app_class_exposes_preview_action` (`tests/test_last_media.py`).

### Pruebas
* `python -m pytest -q tests/test_last_media.py tests/test_package_smoke.py` en verde; la clase de la app ya expone `_catalog_preview`.


## v4.32.0 - feat-uc2-30: Preview del último post / reel de una cuenta

Fecha: 2026-11-12 · Rama: `v4/main`

### Añadido
* Catálogo > clic derecho > **Preview** > *Preview last post* / *Preview last reel*: modal con la foto o el vídeo (primer fotograma + botón ▶ Play sin sonido), cajas copiables con **fecha**, archivo, tamaño y ruta, y **Abrir carpeta contenedora** (Explorador con el archivo seleccionado) y *Abrir con reproductor*.
* Criterio: archivo con la fecha/hora más reciente en el nombre; si ninguno tiene el formato, el de mtime más reciente (se avisa en la modal). Post = raíz de la cuenta, reel = `reels`.
* Dependencias nuevas: `pillow`, `opencv-python-headless` (`pyproject.toml`, `requirements.txt`).

### Archivos
* Creados: `library/last_media.py`, `gui/library/media_preview.py`, `tests/test_last_media.py`, `tasks/done/v3/feat-uc2-30.md`.
* Modificados: `gui/catalog/panel.py`, `gui/shell/app.py`, `gui/shared/locales/{es,en}.json`, versión, `requirements.txt`, `CLAUDE.md`, `docs/{manual-usuario,tutorial-v3,arquitectura-v3,plan-v3-features}.md`, `library/MODULE.md`, `inst_sync/CAMBIOS.md`.

### Pruebas
* `python -m pytest -q`: 885 en verde + 5 nuevos de `last_media`; `test_file_watcher` falló una vez en la suite completa y pasa solo (intermitente, ajeno al cambio). Carga de fotograma con OpenCV+Pillow probada con un MP4 sintético.
* Modal probada con Tk real sobre una foto temporal. No probado: vídeo en la modal, ni fotos/vídeos reales de `G:`.


## v4.31.0 - feat-uc4-8: la auto-publicación ya no publica lotes con muchas URLs pendientes

Fecha: 2026-11-11 · Rama: `v4/main`

### Qué pasó
El lote `descargas_2026_11_10_update212` (inst1) se cortó por el guard de bot caído tras 200 descargas HTTP, quedó `PARTIAL` con 652 URLs sin descargar y se publicó solo 8 s después (la auto-publicación solo miraba «proceso sin error + lote sin publicar»). Los lotes 183, 184 y 188 también eran `PARTIAL` al publicarse, pero sin pendientes (solo `FAILED_FINAL`), así que eran legítimos.

### Añadido
* **Regla de publicación** (`exchange/publish.py`: `read_max_pending`, `write_max_pending`, `pending_url_counts`, `split_by_pending`): la auto-publicación solo publica lotes con ≤ `exchange.auto_publish_max_pending` URLs pendientes (def. **10**; `0` = solo terminados). Pendiente = estado distinto de `COMPLETED` y `FAILED_FINAL`. Si no se puede contar, no se publica.
* **Avisos:** consola y barra de estado («Lote N NO publicado: quedan X URL(s)…»); diálogo *Publicar descargas…* con columna **Pendientes** y confirmación (por defecto «No») si hay pendientes; el pull del PC principal muestra «Listo · N URL(s) pendientes» (`PackageInfo.pending_urls`).
* **Ajuste** en *Configuración > Instancias* (se guarda al instante).
* `inst_sync/sql/001_reopen_publication_update212.sql` (reabre esa publicación, acotada por `package_id`) y entrada en `inst_sync/CAMBIOS.md` con los pasos manuales.

### Archivos
* Modificados: `exchange/{publish,manifest}.py`, `exchange/MODULE.md`, `gui/exchange/{publish_dialog,pull_dialog}.py`, `gui/settings/instances_tab.py`, `gui/shared/locales/{es,en}.json`, versión (`pyproject.toml`, `__init__.py`, smoke), `CLAUDE.md`, `docs/{manual-usuario,tutorial-v3,arquitectura-v3,plan-v3-features}.md`, `inst_sync/CAMBIOS.md`.
* Creados: `tests/exchange/test_publish_pending_gate.py`, `inst_sync/sql/001_reopen_publication_update212.sql`, `tasks/done/v3/feat-uc4-8.md`.

### Pruebas
* `python -m pytest -q`: suite completa en verde. Nuevos: recuento (ignora completadas y finales), límite por defecto/inválido, bloqueo selectivo, caso 652 pendientes, `pending_urls` del manifiesto, SQL de reapertura (efecto y no-op en otra instancia).
* No probado: la GUI con Tk real (diálogo, ajuste, aviso del pull) ni una publicación contra la compartida real de inst1.

### Limitaciones
* No se añadió «despublicar»: se reabre con SQL puntual. El código de salida del guard de bot caído no cambia (la regla se basa en el recuento).
* Una cuenta con URLs pendientes sigue apareciendo `FAILED` en vez de `PARTIAL` (presentación; fuera de alcance).

## v4.30.1 - fix feat-run-31: el bot caído no se detectaba en la BD de la GUI

Fecha: 2026-11-08 · Rama: `v4/main`

### Corregido
* **Causa raíz:** en la BD v2 `url_jobs.last_error_type` es FK a `bot_errors` y `NO_BOT_RESPONSE` (y `RETRY_PENDING`, `NO_FILES_DETECTED`, `MOVE_FILES_FAILED`, `SEND_MESSAGE_FAILED`, `MANUAL_ACCOUNT_REMOVAL`) no tenían fila: se guardaban como NULL y `is_silent` nunca era cierto. Batch 184 (inst1) envió 219 URLs a un bot mudo y luego las reenvió en la ronda de reintentos. Ahora los códigos se siembran (`is_active=0`) por migración automática, se recuperan los jobs antiguos (backfill por texto), `lookups.optional_id_for` avisa de códigos desconocidos y `is_silent` reconoce también el texto del error.
* **Estado del bot** (`BotHealth` UP/SUSPECT/DOWN) y compuerta en `UrlJobProcessor.process`: caído = no se envía nada salvo la comprobación del coordinador.
* **Detección** según la regla: 1.ª URL muda -> se prueba la siguiente (sin reenvío); 2.ª muda -> URL de test; sin respuesta -> DOWN. Cuentan también stories/highlights.
* **En DOWN:** HTTP hasta el máximo por ejecución; cada `botdown_wait_minutes` (60) 1 URL pendiente + la de test; si responde se reanuda; sin HTTP posible y caído -> FAILED y parada.
* La ronda de reintentos pasa por el coordinador y se corta con el bot caído.

### Archivos creados
* `http_fallback/bot_health.py`, `tests/db/test_internal_error_codes.py`.

### Archivos modificados
* `http_fallback/coordinator.py`, `orchestration/{url_job_processor,account_orchestrator,batch_orchestrator,retry_policy}.py`, `db/{lookups,gui_migrations}.py`, `db/schema_v2.sql`, `db/v2/schema.sql`, tests, docs, `inst_sync/CAMBIOS.md`.

### Pruebas
* `python -m pytest -q`: 874 en verde. Migración y backfill probados sobre una copia de la BD de inst1 (218 jobs sin tipo -> 0). **No probado:** bot real caído (solo simulados).


## v4.30.0 - feat-run-43: carpetas sin referencia piden fecha, nada con media id pasa a G: sin permiso

Fecha: 2026-11-06 · Rama: `v4/main`

### Añadido
* **Caso 1 / 3** (la carpeta destino —cuenta, reels, story, highlights— no tiene ningún fichero con fecha en el nombre, tenga o no ficheros solo-id, o no existe): modal **Carpetas sin fecha de referencia** con una fecha de inicio sugerida por carpeta (la del fichero más antiguo, deducida del media id; si no, la fecha del fichero), editable, con «usar en todas» y «omitir cuenta». Esas carpetas se renombran como nuevas desde esa fecha con el Owner Id del catálogo. Se abre sola desde la vista previa y desde el botón **Resolver carpetas…**.
* **Caso 2** (hay ficheros con fecha y también solo-id en el destino): los solo-id se renombran en sitio, intercalados por media id con los descargados; solo se avisa.
* **Regla**: ningún fichero con media id llega a `G:`/almacén sin permiso: si quedan sin renombrar, la cuenta no se mueve (`NEEDS_DECISION`) salvo que aceptes «solo mover».
* Mensajes con el nombre de la cuenta (`bob`, `bob
eels`) en vez de `'.'`, más el motivo (nº de ficheros y ejemplos de nombres que no encajan en el patrón).
* **Vista previa**: ⚠️ / ✅ junto a cada cuenta (las cuentas con aviso se abren solas), panel de detalle con el mensaje completo seleccionable, clic derecho/Ctrl+C para copiar el mensaje o todo; ventana más grande y botones siempre visibles.

### Archivos creados
* `renaming/suggest.py`, `gui/run/pending_folders_dialog.py`, `tests/renaming/test_feat_run_43.py`, `tasks/done/v3/feat-run-43.md`.

### Archivos modificados
* `renaming/planner.py`, `renaming/service.py`, `gui/run/rename_preview_dialog.py`, `gui/run/integrated_rename.py`, locales es/en, docs (CLAUDE.md, arquitectura §4, manual, tutorial, MODULE/CLAUDE de renaming) y versión.

### Pruebas
* `python -m pytest -q` en verde (un test de temporización ajeno, `test_file_watcher`, es intermitente). Probada la vista previa y la resolución en Tk real con carpetas temporales. **No probado:** `G:` real ni el modal con una cuenta real.

## v4.29.1 - fix feat-gui-32 / feat-run-41: un único color de resaltado (verde claro)

Fecha: 2026-11-06 · Rama: `v4/main`

### Corregido
* La cuenta en descarga ya no se pinta de rojo/amarillo: al fallar una cuenta, las siguientes heredaban el color (el fallo/pendiente aparece cuando la cuenta ya terminó). Ahora hay **un solo color de resaltado, verde claro** (`#9be3ae`), tanto para la fila de la cuenta en curso como para la línea de progreso.
* *Configuración > Ejecución > Barra de progreso* solo tiene ya el color verde; amarillo y rojo se quitan (sus valores guardados se borran al guardar). Los verdes personalizados se conservan.

### Archivos modificados
* `gui/run/run_monitor.py`, `gui/chrome/statusbar.py`, `gui/settings/run_tab.py`, locales es/en, tests `test_run_monitor.py` y `test_run_highlight.py`, docs y versión.

### Pruebas
* `python -m pytest -q` en verde. **No probado:** el aspecto real del verde claro en Tk ni una ejecución real.

## v4.29.0 - feat-run-42: Owner Id numérico, aviso de renombrado fallido, forzar nueva y renombrado selectivo

Fecha: 2026-11-06 · Rama: `v4/main`

### Añadido
* **Owner Id solo numérico (0-9)**: el campo del editor rechaza lo que no sean dígitos al escribir o pegar (Ctrl+V, menú contextual, botón Pegar) y **avisa con un mensaje**; el borrador (Nueva / Update) también lo valida al guardar. El renombrado revalida el Owner Id.
* **Renombrado que no puede renombrar → decide el usuario**: la vista previa marca con ⚠ las cuentas que no se renombrarían (Owner Id inválido/vacío, falta la fecha del primer post, ficheros que saldrían `_unknown_`, errores al planificar, nada renombrable). Al ejecutar se pide confirmación: si se acepta, esas carpetas **solo se mueven** sin renombrar (una cuenta nueva con Owner Id inválido tampoco se registra); si no, no se toca nada. Si falla un renombrado real, la carpeta ya no se mueve sola.
* **Forzar como nuevas** (casilla en el modal Renombrar): renombra como cuenta nueva aunque ya esté registrada (evita «Declarada como nueva pero ya está registrada»); usa la carpeta que la app ya conoce.
* **Lote → Renombrado selectivo…**: modal para renombrar lo que haya en la carpeta Telegram Desktop (todo o solo cuentas marcadas); por cuenta, *Existente* (con lo registrado) o *Nueva* (Owner Id, post initial date y carpeta, aunque ya exista). Luego pasa por la vista previa normal.

### Archivos creados
* `renaming/owner_id.py`, `gui/shared/owner_id_entry.py`, `gui/run/selective_rename_dialog.py`, `tests/renaming/test_feat_run_42.py`, `tests/gui/test_selective_rename.py`, `tasks/done/v3/feat-run-42.md`.

### Archivos modificados
* `renaming/service.py` (`force_new`, `move_only_usernames`, bloqueos), `gui/run/rename_preview_dialog.py`, `gui/run/integrated_rename.py`, `gui/editor/panel.py`, `gui/draft/service.py`, `gui/chrome/menubar.py`, locales es/en, docs y versión.

### Pruebas
* `python -m pytest -q`: todo en verde salvo dos tests de temporización ajenos (`test_file_watcher`, `test_completion`) que pasan al ejecutarlos solos. **No probado:** los modales en Tk real ni `G:` real.

## v4.28.0 - feat-uc2-29: mover varias carpetas del catálogo a la vez

Fecha: 2026-11-04 · Rama: `v4/main`

### Añadido
* En el catálogo (vista árbol) se pueden seleccionar varias carpetas (Ctrl/Mayús) y, con clic derecho, **Mover las N carpetas a…** las mueve todas a un destino en una sola operación (una vista previa, un *Deshacer*). El clic derecho conserva la selección múltiple; con varias carpetas solo queda activa la opción de mover.
* Las carpetas que no se pueden mover (ya están en el destino, destino dentro de sí mismas, nombre repetido en el destino o en el grupo) se omiten con aviso y no bloquean al resto; una carpeta seleccionada junto a una carpeta que la contiene viaja dentro de esta y no se mueve aparte.
* Arrastrar varias carpetas a otra también funciona (antes: «una única carpeta»).

### Archivos creados
* `tasks/done/v3/feat-uc2-29.md`.

### Archivos modificados
* `library/fsops.py` (`plan_move_folders`), `gui/library/fsops_actions.py`, `gui/library/catalog_advanced.py`, locales es/en, tests `tests/library/test_catalog_advanced.py`, docs y versión.

### Pruebas
* `python -m pytest -q`: 843 passed. **No probado:** el clic derecho real en Tk ni un movimiento sobre `G:` real.

## v4.27.0 - feat-gui-32: la cuenta en descarga se resalta en la tabla

Fecha: 2026-11-04 · Rama: `v4/main`

### Añadido
* En *Accounts in current batch*, la cuenta que se está procesando se pinta con el **color de la barra de progreso** (verde / amarillo / rojo) y cambia en vivo con la barra. Es una marca visual aparte: no toca tu selección (el clic derecho sigue usando lo que hayas seleccionado; si seleccionas esa misma fila se ve la selección normal).
* Al terminar la cuenta pasa a la siguiente; al acabar la ejecución se quita la marca. La tabla se desplaza sola para mantener visible la cuenta en curso.
* Vale para ejecuciones de lote y por cuenta (clic derecho).

### Archivos creados
* `tests/gui/test_run_highlight.py`, `tasks/done/v4/feat-gui-32.md`.

### Archivos modificados
* `gui/chrome/statusbar.py` (`_update_run_highlight`, `RUN_HIGHLIGHT_TAG`), `gui/batch_accounts/panel.py` (la etiqueta sobrevive a `_refresh_table`), docs y versión.

### Pruebas
* `python -m pytest -q` en verde. **No probado:** el aspecto real del color sobre el texto de estado en Tk (prioridad de etiquetas) ni una ejecución real.

## v4.26.1 - fix feat-run-41: configuración del log una variable por línea

Fecha: 2026-11-04 · Rama: `v4/main`

### Corregido
* En *Estado de ejecución* la configuración de la pasada salía en una sola línea larga. Ahora es la cabecera `Configuración:` (con fecha y hora) y debajo una línea por variable con el formato `- Pausa entre URLs (s) = 10`, **sin fecha ni hora** (`_write_console(..., stamp=False)`).
* `run_config_line` pasa a `run_config_lines` (lista de líneas).

### Archivos modificados
* `gui/run/run_monitor.py`, `gui/run/controller.py`, `gui/chrome/statusbar.py`, `tests/gui/test_run_monitor.py`, `tasks/done/v4/feat-run-41.md`, versión.

### Pruebas
* `python -m pytest -q` en verde. No probado a mano en Tk.

## v4.26.0 - feat-run-41: barra de estado con progreso y log de ejecución depurado

Fecha: 2026-11-04 · Rama: `v4/main`

### Añadido
* **Barra de estado en ejecución**: `cuenta - N restantes - Bot[x] Http[y] | Tiempo restante batch: 1h 26m - Porcentaje descargado: 20%`. Bot/Http son acumulados del batch (Http = URLs en `http_downloads`; el resto, Bot); la vía de la última URL descargada va primero. Restantes = URLs sin cerrar de la cuenta en curso. Tiempo y porcentaje refieren a lo que abarca la pasada: el batch entero, o solo las cuentas elegidas si es una ejecución por clic derecho. Los avisos del bot parado / HTTP se añaden al final.
* **Línea de progreso** de 5 px encima de la barra (la barra de texto mantiene sitio y tamaño): se pinta según el avance de la cuenta en curso (10 URLs, va por la 5 → mitad). Color: verde normal, amarillo si en esta pasada hay URLs con reintentos, rojo si en esta pasada alguna URL quedó FAILED_FINAL (los fallos anteriores no la ponen en rojo).
* **Configuración > Ejecución > Barra de progreso**: tres selectores de color (claves `gui.progress_color.ok|warn|error` en `app_settings`; solo se guardan si difieren del defecto); *Restablecer valores* los devuelve.
* **Log «Estado de ejecución»**: la primera línea indica `Ejecutando <cuentas> del batch N:` (ejecución por cuenta) o `Ejecutando batch N:`; sigue una línea de *Configuración* con lo que fija la duración (pausa entre URLs/cuentas, reintentos, esperas, primera respuesta, sondeo) y el *Tiempo estimado* (orientativo, asume que todo funciona). Se recalcula y se anota cada vez que el bot se para/reanuda o hay una pausa HTTP; con ≥3 URLs hechas usa el ritmo real observado. Sin ritmo, usa la media de la telemetría por tipo o, si no hay, los ajustes.
* Resumen final leído de SQLite: por cuenta (URLs completadas/fallidas, archivos, solo en ejecución por cuenta) y del batch (cuentas completas incluidas las forzadas y renombradas, con reintento, pendientes). Desaparecen la línea duplicada «Processing account», «Items … reintento», la ruta de SQLite y «Run continue processed…».

### Archivos creados
* `gui/run/run_monitor.py`, `tests/gui/test_run_monitor.py`, `tasks/done/v4/feat-run-41.md`.

### Archivos modificados
* `gui/run/controller.py`, `gui/chrome/statusbar.py`, `gui/batch_accounts/progress.py`, `gui/shell/app.py`, `gui/settings/run_tab.py`, `gui/shared/locales/{es,en}.json`, docs y versión.

### Pruebas
* `python -m pytest -q`: 838 pasan (8 tests nuevos de formato, colores, tono, ámbito por cuenta, Bot/Http, estimación y resumen). **No probado:** uso manual de Tk ni una ejecución real con Telegram.

## v4.25.0 - feat-run-40: Ejecutar, Parar y Renombrar cuentas desde el clic derecho

Fecha: 2026-11-04 · Rama: `v4/main`

### Añadido
* Clic derecho en una cuenta (o varias seleccionadas) de un lote guardado: bloque **Ejecutar / Parar / Renombrar**.
  * **Ejecutar**: descarga solo las cuentas seleccionadas que no estén completadas ni renombradas (`run_continue --accounts id1,id2`). Una sola ejecución a la vez.
  * **Parar**: detiene la ejecución iniciada por clic derecho (solo activo en ese caso; una ejecución de lote entero se para con el botón de la barra). Las cuentas paradas se completan reanudando por clic derecho o desde el lote.
  * **Renombrar**: solo cuentas COMPLETADAS y sin renombrar (con una selección mixta avisa y no hace nada). Usa el renombrado integrado (con su vista previa) limitado a esas cuentas y las marca **Renombrada** sin cerrar el lote.
* Solo en la instancia local con rol **MAIN** («Master») y solo desde este menú, no desde la modal de lotes. En WORKER las tres entradas salen desactivadas.
* Las cuentas renombradas siguen en el lote con estado *Renombrada x/y*; el renombrado del lote las salta y *Sacar completadas…* tampoco las cuenta.

### Archivos creados
* `gui/batch_accounts/account_actions.py`, `tests/gui/test_account_actions.py`, `tasks/done/v4/feat-run-40.md`.

### Archivos modificados
* `orchestration/batch_orchestrator.py` (`only_account_ids`), `cli/main.py` (`--accounts`), `renaming/service.py` (`only_usernames`/`skip_usernames`), `db/gui_migrations.py` + `db/v2/compat_views.sql` (columna `batch_accounts.renamed_at`, expuesta en la vista `accounts`), `gui/batches/resume.py`, `gui/batches/extract.py`, `gui/run/{controller,rename,integrated_rename,rename_preview_dialog,process_runner}.py`, `gui/batch_accounts/{panel,progress}.py`, `gui/shared/{helpers.py,locales}`, `gui/shell/app.py`.

### Pruebas
* `python -m pytest -q`: todo en verde (tests nuevos de orquestador filtrado, marca renombrada, gating Master, cierre del renombrado por cuenta). **No probado:** ejecución real con Telegram ni renombrado real sobre `G:`/Tk a mano. Cambio de esquema aditivo automático (sin paso manual en instancias).

## v4.24.0 - feat-gui-31: avisos por bot de Telegram (suenan en el móvil)

Fecha: 2026-11-02 · Rama: `v4/main`

### Añadido
* Ajustes > Notificaciones: campos **Token del bot** y **Chat ID**. Si ambos están rellenos, los avisos (fin de lote y errores del bot) se envían por la Bot API de Telegram; al ser el bot el remitente, el móvil suena. Si están vacíos, todo funciona como antes (Telethon a `me`/@usuario, que **no** notifica porque lo envías tú mismo).
* *Enviar prueba* usa el bot si está configurado. Con el bot configurado ya no hace falta cliente Telethon para avisar.
* El bot lo crea el usuario con @BotFather (`/newbot`), pulsa Start en él y obtiene su chat id en `https://api.telegram.org/bot<TOKEN>/getUpdates`.

### Archivos creados
* `tasks/done/v4/feat-gui-31.md`, `tasks/spikes/spike_4_6_push_notifications.md`.

### Archivos modificados
* `telegram/notify_service.py` (`bot_api_credentials`, `send_bot_api_message`, `deliver_notification`), `gui/settings/dialog.py`, `gui/shared/helpers.py`, `gui/shared/locales/{es,en}.json`, `tests/telegram/test_notify_service.py`, versión y documentación.

### Pruebas
* `python -m pytest -q`: 821 passed. Tests nuevos con la Bot API simulada (sin red). **No probado:** envío real con un bot ni la pestaña Tk a mano.

## v4.23.0 - feat-run-34: tiempo estimado en «Completar por http»

Fecha: 2026-11-02 · Rama: `v4/main`

### Añadido
* La modal **Completar por http…** muestra en tiempo real `N URLs × X s de espera = duración · terminaría hacia las HH:MM` (con «(mañana)» o fecha si cruza de día). Se recalcula al marcar *todas*, cambiar *N* o la espera, y cada 15 s para que la hora de fin siga al reloj. Es una estimación: solo cuenta la espera entre URLs, no lo que tarda cada petición, ni la variación/franja nocturna (que se ignoran con espera elegida).

### Archivos creados
* `tasks/done/v4/feat-run-34.md`.

### Archivos modificados
* `http_fallback/manual.py` (`estimate_http_duration`, `format_http_duration`), `gui/batch_accounts/problem_urls.py`, `gui/shared/locales/{es,en}.json`, `tests/http_fallback/test_manual.py`, documentación y versión.

### Pruebas
* `python -m pytest -q`: 818 passed. **No probado:** la modal Tk a mano.

## v4.22.0 - feat-gui-29/30 y feat-run-33: Cargar, botonera de lotes y «Sacar completadas»

Fecha: 2026-11-02 · Rama: `v4/main`

### Añadido
* **Cargar** (modal *Lotes guardados y ejecuciones*, a la izquierda de *Editar*): abre el lote en la ventana principal en cualquier estado (PARTIAL incluido) sin ejecutarlo (feat-gui-29).
* **Sacar completadas…**: de un lote PARTIAL, mueve las cuentas COMPLETADAS a un lote nuevo POR RENOMBRAR (nombre sugerido `<lote>_LISTAS`), con sus banderas (Nueva/Update/Renew), URLs e historial; las incompletas siguen en el original. El lote nuevo se renombra o se publica para otra instancia (feat-run-33).

### Cambiado
* **Importar, Exportar y Ejecutado en otra instancia** pasan a la fila superior junto a Nuevo lote / Cambiar nombre / Borrar lote (feat-gui-30).

### Archivos creados
* `gui/batches/extract.py`, `tests/gui/test_extract_completed.py`, `tasks/done/v4/feat-gui-29.md`, `feat-gui-30.md`, `feat-run-33.md`.

### Archivos modificados
* `gui/batches/dialog.py`, `gui/shared/locales/{es,en}.json`, documentación y versión.

### Pruebas
* `python -m pytest -q`: 818 passed. **No probado:** la GUI Tk a mano (botones y modales) ni publicar/traer el lote extraído desde otra instancia real.

## v4.21.0 - feat-run-32: «Completar por http» y «Ver URLs pendientes»

Fecha: 2026-11-02 · Rama: `v4/main`

### Añadido
* **Cuentas del lote actual → clic derecho → Completar por http…** (debajo de *Completar*): abre una modal con *Descargar todas las que faltan* (casilla) o *Solo las primeras N*, y *Espera entre URLs (segundos)* (por defecto el ajuste de Ejecución). Esos valores valen solo para esa ejecución: no se guardan. Descarga en un hilo los posts y reels no completados de la cuenta, **en cualquier estado** (incluidas `SENT_TO_BOT`/`WAITING_DOWNLOAD` que quedaron colgadas), y muestra el avance en la barra de estado inferior y en la consola. Con una ejecución en marcha no se permite.
* **Ver URLs pendientes…**: nueva modal con todas las URLs de la cuenta que no están completadas, sea cual sea su estado (450 URLs, 200 completadas → 250). Mismas opciones que las otras (copiar, abrir en Chrome, selección múltiple y **Descargar por HTTP**).
* En *Descargar por HTTP* de las modales, con el lote parado también se descargan las URLs colgadas en `SENT_TO_BOT`/`WAITING_DOWNLOAD` (antes se omitían).

### Cambiado
* Con una espera elegida por el usuario se ignoran la variación (±20 %) y la franja nocturna: se respeta exactamente ese intervalo.

### Archivos creados
* `tests/http_fallback/test_manual.py`; `tasks/done/v4/feat-run-32.md`.

### Archivos modificados
* `http_fallback/manual.py` (`interval_seconds`, `allow_busy`, `list_http_candidate_ids`), `gui/batches/resume.py` (tipo `pending`), `gui/batch_accounts/{panel,progress,problem_urls}.py`, `gui/shared/locales/{es,en}.json`, tests de `gui/test_resume.py`, documentación y versión.

### Pruebas
* `python -m pytest -q`: 815 passed. **No probado:** la modal y la descarga con Instagram real ni con un lote grande (solo con simulados); no se impide lanzar una ejecución mientras corre un *Completar por http* (no lo hagas a la vez).

## v4.20.0 - feat-run-31: descarga de respaldo por HTTP y detección de bot caído

Fecha: 2026-11-02 · Rama: `v4/main`

### Añadido
* **Descarga por HTTP de posts y reels** que el bot no responde (módulo nuevo `http_fallback/`): `GET https://i.instagram.com/api/v1/media/<id>/info/` con la cookie `sessionid` (el `media_id` sale del shortcode, sin cargar la página). Cada elemento del carrusel se guarda con su `pk` (= `carousel_media_ids`) y la mejor resolución; los archivos entran por el flujo de siempre (`UrlJobProcessor.process_http`: clasificación, mover, `downloaded_files`, `COMPLETED`). Stories y highlights no.
* **Algoritmo por cuenta:** 2 intentos al bot por URL (el 2.º tras la espera de 10 s ya existente) → HTTP, una petición cada 30 s (±20 %). Tras **3 descargas HTTP consecutivas** la cuenta se *aparca* (no se pregunta más al bot) y el lote sigue con otras cuentas; una respuesta del bot reinicia el contador.
* **Modo final** (`BatchOrchestrator._process_http_phase`): las cuentas aparcadas se terminan por HTTP, probando al bot cada 10 descargas; si responde, el resto sigue el flujo normal.
* **Franja nocturna** (00:00–06:00 local, admite cruzar medianoche): la pausa HTTP pasa a 300 s y manda sobre cualquier otra.
* **Bot caído:** 2 URLs mudas seguidas lanzan una **URL de prueba** (lista configurable; basta que responda una, también si es un error del bot). Sin respuesta → bloques de 60 min de HTTP (1 URL/2 min), nueva prueba tras cada bloque; si vuelve, flujo normal; tras 6 bloques las cuentas con URLs pendientes pasan a `FAILED` y la ejecución termina. Sin HTTP disponible: espera de 60 min y, si hay más de 100 URLs pendientes y sigue caído, `FAILED`.
* **401/403** desactivan HTTP en esa ejecución con un mensaje claro («cookie caducada, vuelve a entrar en Instagram y copia la nueva en Configuración > Ejecución > Sesión HTTP…»); **429**: pausa de 15 min que se duplica, y a los 3 seguidos se desactiva HTTP. Tope de seguridad de 200 descargas HTTP por ejecución.
* **Configuración > Ejecución:** 4 secciones nuevas (*Descarga de respaldo por HTTP*, *Franja nocturna*, *Bot caído*, *Sesión HTTP*, 34 ajustes), campos de texto/secreto (enmascarado)/lista/hora y botón **Probar sesión**.
* **Cuentas del lote actual → Ver URLs en reintento… / completadas…:** selección múltiple y botón **Descargar por HTTP** (una URL cada 30 s, con las mismas reglas; se puede detener; la tabla se refresca y las completadas desaparecen). En *completadas* pide confirmación (se vuelve a descargar).
* Tabla `http_downloads` (se crea sola en la base de la GUI) con las URLs bajadas por HTTP.
* La barra de estado muestra el estado HTTP/bot caído (marcador `[GUI_HTTP_STATUS]`).

### Cambiado
* Con HTTP o la detección de bot caído activos, la espera sin límite del *modo espera* (v4.16.0) se sustituye por esta lógica; con ambos apagados queda como antes.

### Archivos creados
* `src/ig_orchestrator/http_fallback/{__init__,config,schedule,client,probe,store,coordinator,manual}.py`, `CLAUDE.md`, `MODULE.md`; `tests/http_fallback/`; `tasks/done/v4/feat-run-31.md`; `tasks/spikes/poc_ig_media_info/`.

### Archivos modificados
* `orchestration/{run_settings,url_job_processor,account_orchestrator,batch_orchestrator}.py`, `cli/main.py`, `gui/settings/run_tab.py`, `gui/batch_accounts/problem_urls.py`, `gui/run/controller.py`, `gui/shared/{helpers.py,locales/es.json,locales/en.json}`, tests de ajustes/orquestadores/procesador, documentación y versión.

### Pruebas
* `python -m pytest -q`: todo en verde. Probado contra Instagram real solo en la POC (un carrusel de 5 fotos). **No probado:** bot caído real, franja nocturna real, 429/403 reales, reels/vídeos por HTTP, la GUI de la modal con una descarga larga.

## v4.19.0 - feat-gui-28: pegado con salto de línea y «Abrir en Chrome» en el lote

Fecha: 2026-11-02 · Rama: `v4/main`

### Añadido
* **Editor:** al pegar URLs (Ctrl+V, *Pegar* del clic derecho o botón Pegar) se añade un salto de línea tras lo pegado.
* **Cuentas del lote actual:** clic derecho → **Abrir en Chrome** y **doble clic** abren `instagram.com/<usuario>/`. El doble clic ya no abre *Ver URLs…* (sigue en el clic derecho).

### Modificados
* `gui/editor/text_edit.py`, `gui/editor/panel.py`, `gui/batch_accounts/{panel,problem_urls}.py`, `tests/gui/test_text_edit.py`, `docs/manual-usuario.md`, versión 4.19.0.

### Pruebas
* `python -m pytest -q` : 774 passed. No probado con Chrome real.

## v4.18.1 - fix inst_sync: dos partes (empujar desde el PC, sincronizar en la instancia)

Fecha: 2026-10-31 · Rama: `v4/main`

### Cambiado
* **Parte 1 `inst_sync\empujar.bat`** (`sync.py --empujar`, ruta de la instancia en `destino.txt`): se ejecuta en el PC principal y copia/borra por red hacia la instancia (con copia de `src`), imprime las entradas nuevas de `CAMBIOS.md`, guarda la versión en el `estado.json` de la instancia y avisa si hace falta la parte 2. Sin cambios: «Instancia sincronizada con el PC». Rechaza destino = origen.
* **Parte 2 `sincronizar.bat`** (en la instancia): solo `pip` (si cambió `requirements.txt` o falta `cryptg`), SQL pendientes y migración de la base; ya no usa `origen.txt`.
* Los SQL no se aplican por red (la base usa WAL). `sincronizar.bat` pasa a copiarse con el espejo; `empujar.bat`, `destino.txt` y `origen.txt` quedan protegidos.
* `plan_mirror` limpia la caché de `filecmp` (test intermitente por reescrituras del mismo tamaño).
* Motivo: la carpeta del PC no está compartida y `origen.txt` apuntaba a la propia instancia (0 ficheros a copiar).

### Archivos creados
* `inst_sync/empujar.bat`, `inst_sync/destino.txt`.

### Modificados
* `inst_sync/{sync.py,sincronizar.bat,origen.txt,README.md,CAMBIOS.md}`, `tests/inst_sync/test_inst_sync_script.py`, versión 4.18.1 (`pyproject.toml`, `__init__.py`, smoke), `CLAUDE.md`, `README.md`, `docs/{manual-usuario,arquitectura-v3,tutorial-v3,plan-v3-features}.md`, `tasks/done/v3/feat-uc4-7.md`. `AGENTS.md` revisado: sin cambios.

### Pruebas
* `python -m pytest`: **772 passed** (suite completa; 12 en `tests/inst_sync`, 5 nuevos de empuje). Simulación real `--empujar --simular` contra la ruta de red de INST1 (v4.16.0 → 26 ficheros). **No probada** la copia real ni la parte 2 en INST1.

## v4.18.0 - feat-uc4-7: inst_sync, replicar el código en otra instancia con doble clic

Fecha: 2026-10-30 · Rama: `v4/main`

### Añadido
* **Carpeta `inst_sync/`** con `sincronizar.bat` (doble clic en la instancia) y `sync.py` (solo biblioteca estándar). Lee la ruta del PC principal de `inst_sync\origen.txt` (o `--origen`) y:
  1. Copia lo nuevo/cambiado y **borra lo que ya no existe** en `src`, `tools`, `inst_sync`, `pyproject.toml` y `requirements.txt`.
  2. Guarda antes una copia de `src` en `inst_sync\bkp` (las 3 últimas).
  3. Instala `requirements.txt` si cambió o si falta `cryptg` (motivo: una instancia sin `cryptg` descargaba mucho más lento).
  4. Aplica una sola vez cada `inst_sync\sql\*.sql` pendiente (con copia previa de la base) y abre la base para que corran las migraciones aditivas.
  5. Muestra las entradas de `inst_sync\CAMBIOS.md` posteriores a la versión que tenía la instancia (pasos manuales por versión).
* `--simular` (solo informa), `--si` (sin confirmación). Pide confirmar que el batch está detenido.
* **Nunca toca** `.env`, `data`, `logs`, `reports`, `config`, `.venv`, `*.session*`, `origen.txt`, `estado.json`, `bkp` ni `sincronizar.bat` (si cambia el lanzador, se copia a mano).
* Estado local en `inst_sync\estado.json` (hash de requirements, SQL aplicados, versión).

### Archivos creados
* `inst_sync/{sync.py,sincronizar.bat,origen.txt,CAMBIOS.md,README.md,sql/README.txt}`, `tests/inst_sync/test_inst_sync_script.py`, `tasks/done/v3/feat-uc4-7.md`.

### Modificado
* Versión 4.18.0 (`pyproject.toml`, `__init__.py`, smoke tests); documentación.

### Pruebas
* `python -m pytest`: **768 passed** (suite completa). Nuevos (8) en `tests/inst_sync`: plan de copia/borrado, datos de la instancia intactos, `__pycache__` y carpetas vacías, copias de seguridad, entradas de `CAMBIOS.md`, SQL una vez, origen, simulación. Simulación real contra el propio proyecto.
* **No probado** en `inst1` real ni la instalación con `pip` por red; pruébalo primero con `--simular`.

## v4.17.0 - feat-uc1-10: Renew, volver a empezar el renombrado de una cuenta existente

Fecha: 2026-10-30 · Rama: `v4/main`

### Añadido
* **Casilla «Renew»** en el editor del lote, entre *Update* y *Priority*. Es excluyente con *New account* y *Update*. Al marcarla solo pide la **Fecha del primer post** (*First Post Date*); el Owner Id y la ruta se mantienen como están en el catálogo.
* **Renombrado «Renew»** (`renaming/planner.py: process_renew_tree`): por cada carpeta (raíz, `reels`, `story`, `highlights`…) se juntan los ficheros de la carpeta de la cuenta en `G:` **cuyo nombre es solo el media id** (`<id>.jpg|jpeg|mp4`) con los recién descargados, y se renombran **como si la cuenta fuera nueva**: bloques repartidos entre la fecha del primer post y la fecha del lote. Los de `G:` se renombran **en su sitio**; los descargados se renombran en la carpeta de descargas y la carpeta se **mueve** a `G:` como siempre.
* Cualquier otro nombre (`foto.jpg`, ficheros que ya tienen el formato final…) **se ignora**: no se renombra ni se usa como referencia de fechas (aviso en la vista previa si la carpeta ya tiene ficheros renombrados). Un descargado cuyo id ya está en `G:` (con formato o solo id) pasa a `<id>_duplicated.ext` como siempre.
* Al terminar, la cuenta recibe la fecha del primer post en el catálogo (`catalog_accounts.start_init_date`, se sobrescribe) y se refrescan contadores/índice con el escáner. Ruta y Owner Id **no cambian**.
* Estado **Renew** en la vista previa y en el resultado del renombrado; estado **Renew** en la tabla del lote.
* *Omitida* con motivo si la cuenta no está registrada con carpeta en la biblioteca, si la carpeta de `G:` no está accesible o si el catálogo no tiene su Owner Id (Renew **necesita `G:` conectado**, no usa el índice).

### Modificado
* `gui/draft/models.py` (`AccountDraft.is_renew`), `gui/draft/service.py` (`validate_renew_details`, exclusividad New/Update/Renew), `db/account_history_repository.py` y `db/v2/catalog/repository.py` (`update_start_init_date`), `gui/batches/resume.py` y `gui/batches/transfer.py` (recarga e import/export; clave `is_renew`), `gui/queue/service.py`, `gui/shared/helpers.py`, `gui/run/process_runner.py` (`NewAccountRenameParameters.renew`; el renombrador externo `sc2` no recibe cuentas Renew), `gui/run/integrated_rename.py`, `gui/run/rename_preview_dialog.py`, `gui/editor/panel.py`, `gui/batch_accounts/panel.py`, `gui/shell/app.py`, `renaming/service.py` (`NewAccountSpec.renew`, estado `RENEW`), locales `es.json`/`en.json`. Versión 4.17.0.
* **Sin cambios de esquema:** Renew se guarda como `is_new_account = 0` + `rename_start_init_date` con Owner Id y ruta vacíos, y se infiere al recargar (igual que *Update*).

### Archivos creados
* `tests/renaming/test_renew_rename.py`, `tests/gui/test_renew_batch.py`, `tasks/done/v3/feat-uc1-10.md`.

### Pruebas
* `python -m pytest`: **759 passed, 1 skipped** (suite completa). Nuevos (17): unión de `G:` + descargas con nombres ajenos ignorados, subcarpeta `reels`, fechas desde el primer post y orden por id, registro de la fecha sin tocar ruta ni owner, owner del catálogo en los nombres, omisiones (sin carpeta / sin owner), ficheros ya renombrados intactos, validación y exclusión, persistencia v1 y GUI, export/import, paso al renombrador y al comando externo, editor.
* **No se probó** en la GUI abierta ni sobre `G:` real (solo bibliotecas temporales). Renombrar en sitio ficheros de `G:` es irreversible: **pruébalo antes con una copia de una cuenta**.

## v4.16.0 - feat-run-39: pausa entre URLs y modo espera cuando el bot deja de responder

Fecha: 2026-10-29 · Rama: `v4/main`

### Añadido
* **Pausa entre URLs** (`run.bot.between_urls_seconds`, **2 s** por defecto, 0-600; *Configuración > Ejecución > Bot y descargas > Pausa entre URLs (s)*): entre el final de una URL y el envío de la siguiente al bot. Antes se enviaba la siguiente al instante. No se aplica antes de la primera URL del proceso y vale para el pase principal, los reintentos y todas las cuentas.
* **Detección de bot sin respuesta** (`run.bot.stall_enabled`, activa por defecto; `run.bot.stall_probe_delay_seconds`, **10 s**, 1-600):
  1. Una URL sin ninguna respuesta del bot (plazo de primera respuesta) sigue yendo a la cola de reintentos como `NO_BOT_RESPONSE`, pero el servicio recuerda que el bot está «en sospecha».
  2. La siguiente URL (la siguiente del lote o, si no queda ninguna, la misma en la ronda de reintentos) **espera 10 s** antes de enviarse. En la ronda de reintentos se omite el *backoff* mientras el bot está en sospecha (solo manda el sondeo de 10 s).
  3. Si esa URL sí recibe respuesta, el bot está vivo: la anterior sigue en la cola de reintentos.
  4. Si **tampoco** responde, el bot entra en **modo espera**: no se envía nada más, la barra de estado de la GUI muestra *«Bot sin respuesta: en espera…»* (tono ocupado) y la app espera, sin límite, al primer mensaje del bot a cualquiera de las dos URLs.
  5. Al despertar el bot se recoge el contenido de **las dos** URLs aunque lleguen desordenadas: cada mensaje se asigna por `reply_to` a la URL a la que contesta. La URL anterior se completa (archivos movidos, `COMPLETED`, estado de su cuenta recalculado) y se sigue con el flujo normal.
* **Marcador `[GUI_BOT_STATUS] STALLED|RESUMED`** impreso por el CLI y leído por la GUI para la barra de estado.
* Si la misma URL se envía dos veces sin respuesta, se acepta la respuesta a cualquiera de los dos envíos y se descarta el duplicado por `(nombre, tamaño)`.

### Modificado
* `telegram/bot_conversation_service.py`: `BotConversationConfig` (`between_urls_seconds`, `stall_guard_enabled`, `stall_probe_delay_seconds`), `BotConversationResult.late_results`, `has_unanswered`, parámetro `status_callback`; la parte posterior a la espera se extrajo a `_finish_after_wait`; el filtro de mensajes acepta varios ids propios.
* `orchestration/url_job_processor.py`: cierra los `late_results` (mueve archivos y marca `COMPLETED`), recalcula la cuenta (`PARTIAL`/`INCOMPLETE` → estado real si ya no queda nada abierto) y expone `stall_pending`.
* `orchestration/account_orchestrator.py` y `batch_orchestrator.py`: sin *backoff* de reintento mientras `stall_pending`.
* `orchestration/run_settings.py`, `cli/main.py`, `gui/run/controller.py`, `gui/shared/helpers.py`, locales `es.json`/`en.json`. Versión 4.16.0.

### Archivos creados
* `tests/telegram/test_stall_guard.py`, `tests/orchestration/test_stall_guard_flow.py`, `tasks/done/v3/feat-run-39.md`.

### Pruebas
* `python -m pytest`: **743 passed** (suite completa). Nuevos: pausa entre URLs (con y sin primera URL), URL muda + URL respondida (sin modo espera), dos URLs mudas con respuesta desordenada (se recogen las dos y solo hay dos envíos), misma URL dos veces, solo responde la segunda, guarda desactivada por defecto, ronda de reintentos sin *backoff* con bot en sospecha, cierre de la respuesta tardía en el procesador, marcador de la GUI y ajustes.
* **No se probó con el bot real ni con la GUI abierta.** La atribución de respuestas desordenadas depende de que el bot conteste con `reply_to` (respuesta) al mensaje enviado; si no lo hace, los mensajes sin `reply_to` se asignan a la URL más antigua y la otra queda para reintento.

## v4.15.0 - feat-uc2-28: biblioteca completa recordada y carpetas existentes en «Nueva carpeta»

Fecha: 2026-10-28 · Rama: `v4/main`

### Añadido
* **Ver > Mostrar biblioteca completa (archivadas)** ahora se **recuerda** (`ui.catalog_show_archived` en `app_settings`) y viene **marcada por defecto**: el catálogo ya arranca con todas las cuentas. Se puede desmarcar y se conserva.
* **Nueva carpeta con un nombre que ya existe en el disco** (p. ej. `G:\4K Stogram\01.ACTIVE` vacía, que no aparecía porque el catálogo solo registra carpetas con cuentas): en vez del error «Ya existe en disco», la app avisa de que la carpeta ya existe, de que no se crea ni se reemplaza nada y pregunta si se **agrega la carpeta existente al catálogo** (solo se añade la fila; no se toca el disco). Funciona en *Nueva carpeta aquí…* (clic derecho) y en *Nueva carpeta aquí* del selector de destino.
* `library/fsops.py`: `existing_unregistered_folder(parent_id, name)` y `adopt_folder(rel)`. Locales `fsops.folder_exists`/`fsops.folder_added`.
* Test `test_existing_unregistered_folder_can_be_adopted_without_touching_disk`.

### Decisión
* **No se ofrece «reemplazar»**: reemplazar una carpeta existente implicaría borrarla (y si no está vacía perdería datos); para una carpeta vacía el resultado sería idéntico a agregarla. Solo se ofrece agregar o cancelar.
* Las carpetas vacías de `G:` siguen sin aparecer solas tras sincronizar; se agregan con *Nueva carpeta…* usando su nombre.

### Modificado
* `gui/shell/app.py`, `gui/chrome/menubar.py`, `gui/catalog/panel.py`, `gui/library/fsops_actions.py`, `gui/library/folder_picker.py`, locales `es.json`/`en.json`. Documentación: manual, tutorial (Feat 40), `tasks/done/v3/feat-uc2-28.md`, `docs/plan-v3-features.md`, `CLAUDE.md`, `library/MODULE.md`. Versión 4.15.0.

### Pruebas
* `python -m pytest`: ver cifra final. **No se probó** en la GUI real ni sobre `G:` (solo el test unitario con biblioteca temporal): ni el arranque con la biblioteca completa, ni el aviso de carpeta existente.

## v4.14.1 - feat-uc2-26 (patch): doble clic abre la cuenta en el navegador

Fecha: 2026-10-28 · Rama: `v4/main`

### Añadido
* En la tabla del análisis de estado de cuentas, **doble clic sobre una fila** abre `https://www.instagram.com/<cuenta>/` en el navegador predeterminado (igual que *Abrir en el navegador* del clic derecho). Funciona también con filas movidas; el doble clic sobre las cabeceras (ordenar) no hace nada.

### Modificado
* `gui/library/account_status_dialog.py` (`on_double_click`). Documentación: manual (5.2b), tutorial (Feat 38), `tasks/done/v3/feat-uc2-26.md`. `README.md`, `AGENTS.md`, `CLAUDE.md` (estado v4.14.1) y `MODULE.md` revisados. Versión 4.14.1.

### Pruebas
* `python -m pytest`: 728 passed, 1 skipped. **No se probó** el doble clic en la GUI (ni con Tk simulado ni abriendo el navegador real): el handler reutiliza `open_browser` del clic derecho y solo añade el enlace `<Double-1>`.

## v4.14.0 - feat-uc2-27: no volver a analizar cuentas analizadas recientemente

Fecha: 2026-10-28 · Rama: `v4/main`

Al crear un análisis nuevo de estado de cuentas, las cuentas que otro análisis ya respondió (existe / no existe) dentro de una ventana de tiempo conservan ese resultado y no se vuelven a consultar a Instagram. Pensado para analizar `Deleted` sin repetir las cuentas que se acaban de mover allí tras analizarlas en otra carpeta.

### Añadido
* Ajuste **Configuración > Catálogo > «Estado de cuentas: reutilizar análisis de las últimas N horas»** (`accountcheck.reuse_hours` en `app_settings`; por defecto **48 h = 2 días**; 0 = no reutilizar).
* `account_status/service.py`: `create_run(folder_id, reuse_hours)` copia la respuesta más reciente (`AVAILABLE`/`UNAVAILABLE`, nunca `UNKNOWN`) de otros análisis dentro de la ventana y la marca con `source_run_id`; si no queda nada pendiente, el análisis nace *completado*. `force_reanalysis` olvida lo copiado. `reuse_hours(conn)` lee el ajuste. La fecha/hora conserva la del análisis original.
* `account_status/schema.py`: columna `account_check_results.source_run_id` (se añade sola a bases de v4.13.x) e índice `(username, checked_at)`.
* Modal: columna **Analizada** (fecha y hora de la respuesta, con `(#análisis)` de origen si fue reutilizada), «reutilizadas N» en el resumen, aviso al crear el análisis y casilla **Re-analizar las ya analizadas en otros análisis**: marcada antes de *Iniciar/Reanudar* vuelve a consultar solo las reutilizadas (también activa *Iniciar* en un análisis ya completado).
* `tests/account_status/test_reuse.py` (6 tests).

### Modificado
* `gui/settings/dialog.py` (campo en la pestaña Catálogo), `gui/library/account_status_dialog.py`, locales `es.json`/`en.json`.
* Documentación: manual (5.2b y pestaña Catálogo), tutorial (Feat 39), `docs/arquitectura-v3.md`, `account_status/MODULE.md`, `docs/plan-v3-features.md`, `tasks/done/v3/feat-uc2-27.md`, `CLAUDE.md`. `README.md` y `AGENTS.md` revisados sin cambios. Versión 4.14.0.

### Pruebas
* `python -m pytest`: 728 passed, 1 skipped. Probado con Tk real y una base temporal: con 2 de 3 cuentas analizadas hace 1 h, *Iniciar* consultó solo la tercera y, con la casilla marcada, volvió a consultar las 2 reutilizadas (fetcher simulado). **No se probó** sobre las 54 cuentas reales ni con la pestaña Catálogo de Configuración abierta en la GUI (solo se compila y el valor se lee/escribe vía `app_settings`).

## v4.13.2 - feat-uc2-26 (patch): mover no existentes, contador, cuentas movidas, revisar análisis y fin del cuelgue

Fecha: 2026-10-28 · Rama: `v4/main`

### Corregido
* **Cuelgue al mover muchas cuentas (54):** el plan de movimiento comprueba el disco de la biblioteca (`G:`) por cada cuenta y se ejecutaba en el hilo de la ventana, sin aviso; además la vista previa se abría como hija de la ventana principal (no de la modal) y podía quedar **detrás** con el foco capturado, dejando toda la app sin respuesta y sin error en consola. Ahora el plan, la ejecución, la sincronización de estado y el espejo `accounts_lite` corren en un hilo con su propia conexión, la modal muestra «Preparando el movimiento de N cuenta(s)…» (barra animada y cursor de espera), la vista previa es hija de la modal y no se puede cerrar la modal mientras se mueve.

### Añadido
* Botón **Mover no existentes** (*Move disabled*): selecciona todas las ✘ aún sin mover y abre el mismo flujo que *Mover seleccionadas…*.
* Contador **Seleccionadas: N** junto al filtro, y **movidas N** en el resumen.
* Columnas **Movida** (`MOVED`, en rojo) y **Ruta destino**; la columna de ruta pasa a ser **Ruta origen** (donde estaba al analizar). Una cuenta movida no se puede seleccionar (se deselecciona sola), *Seleccionar todas*, *Mover seleccionadas* y *Mover no existentes* la ignoran, y hay filtro **Movidas**. «Movida» se calcula comparando con la ruta actual del catálogo, así que también detecta movimientos hechos fuera del análisis; «Abrir en el explorador» abre la carpeta nueva.
* **Catálogo > Revisar análisis de estado…**: abre la modal con todos los análisis guardados (de cualquier carpeta); sin carpeta no se puede crear un análisis nuevo desde ahí.

### Modificado
* `account_status/service.py`: `CheckResult.current_path/moved/destination`; `results()` une con el catálogo; se elimina `refresh_paths` (la ruta del análisis ya no se reescribe).
* `gui/library/account_status_dialog.py` reescrita; `gui/chrome/menubar.py`; locales `es.json`/`en.json`.
* Documentación: manual (5.2b y menú Catálogo), tutorial (Feat 38), `account_status/MODULE.md`, `docs/arquitectura-v3.md`, `tasks/done/v3/feat-uc2-26.md`, `CLAUDE.md`. `README.md` y `AGENTS.md` revisados sin cambios. Versión 4.13.2.

### Pruebas
* `python -m pytest`: 723 passed. Probado con Tk real y una biblioteca temporal en disco: *Mover no existentes* movió 2 carpetas, la tabla mostró `MOVED` en rojo con la ruta destino y la selección de filas movidas se bloqueó. **No se probó** con 54 cuentas sobre `G:` real (la causa del cuelgue se deduce del código; si vuelve a ocurrir, ahora la ventana sigue viva y avisa de lo que hace) ni con la vista previa real (se simuló su confirmación).

## v4.13.1 - feat-uc2-26 (patch): abrir la cuenta en el navegador o en el explorador

Fecha: 2026-10-28 · Rama: `v4/main`

### Modificado
* `gui/library/account_status_dialog.py`: clic derecho sobre una fila de la tabla del análisis > **Abrir en el navegador** (`https://www.instagram.com/<cuenta>/` en el navegador predeterminado) y **Abrir en el explorador** (carpeta de la cuenta en el Explorador de Windows; avisa si la biblioteca no está disponible o la carpeta ya no existe).
* Locales `es.json`/`en.json`. Documentación: manual (5.2b), tutorial (Feat 38), `tasks/done/v3/feat-uc2-26.md`, `CLAUDE.md` (los feats pequeños se versionan también como patch). `README.md`, `AGENTS.md` y `docs/arquitectura-v3.md` revisados sin cambios. Versión 4.13.1.

### Pruebas
* `python -m pytest`: 722 passed. El menú se probó construyendo la modal con Tk real; **no se probó** abrir el navegador/Explorador reales desde el menú.

## v4.13.0 - feat-uc2-26: comprobar el estado de las cuentas de una carpeta y moverlas

Fecha: 2026-10-28 · Rama: `v4/main`

Clic derecho en una carpeta del catálogo > **Comprobar estado de las cuentas…**: consulta `https://www.instagram.com/<cuenta>/` (sin login) para cada cuenta de la carpeta (y subcarpetas) y busca `profile_id` en el HTML: si está, la cuenta existe (✔); si no, ya no existe (✘). Después se pueden mover las cuentas elegidas a otra carpeta (p. ej. `01.ACTIVE`).

### Creado
* `account_status/` (`schema.py`, `checker.py`, `service.py`, `MODULE.md`): tablas aditivas `account_check_runs` y `account_check_results` (el análisis se guarda aunque esté sin empezar, parcial, detenido por 429 o completo); `check_account` / `classify_profile`; `AccountStatusService` y `run_checks` (espera entre cuentas, parada manual, parada en el primer 429, reanudar sin repetir lo ya respondido).
* `gui/library/account_status_dialog.py`: modal con tabla ordenable (usuario, estado ✔/✘/?/…, ruta), filtro, historial de análisis de la carpeta, *Iniciar/Reanudar*, *Detener*, *Seleccionar todas*, *Mover seleccionadas…* (reutiliza el selector de carpetas con sugerencias, búsqueda y nueva carpeta, y la vista previa de la operación de disco) y *Eliminar análisis*.
* `tests/account_status/test_account_status.py` (8 tests).

### Modificado
* `orchestration/run_settings.py`: ajustes `run.accountcheck.interval_seconds` (30 s, 5-3600) y `run.accountcheck.timeout_seconds` (15 s) en *Configuración > Ejecución > Estado de cuentas de Instagram*.
* `db/gui_migrations.py` (crea las tablas), `library/fsops.py` (`accounts_under` público), `gui/library/fsops_actions.py` (entrada de menú), `gui/shell/app.py` (mixin), locales `es.json`/`en.json`.
* Documentación: manual, tutorial (Feat 38), `docs/arquitectura-v3.md`, `docs/plan-v3-features.md`, `tasks/done/v3/feat-uc2-26.md`, `CLAUDE.md`. `README.md` y `AGENTS.md` revisados sin cambios. Versión 4.13.0.

### Pruebas
* `python -m pytest`: 722 passed, 1 skipped. Comprobado a mano **una** petición real por cuenta existente (`instagram`: 200 con `profile_id`) y una inexistente (200 sin `profile_id`); el modal se probó con Tk real y respuestas simuladas. **No se probó** un 429 real ni un movimiento real de carpetas desde el modal.

## v4.12.1 - fix feat-run-38: reinicio de lote en la base de la GUI

Fecha: 2026-10-27 · Rama: `v4/main`

### Corregido
* `gui/batches/restart.py`: *Reiniciar* fallaba con `sqlite3.OperationalError: no such table: download_files`. La base de la GUI (v2) guarda las descargas en `downloaded_files` y no tiene estado `DELETED`; ahora se detecta el esquema y se eliminan los registros de descarga del lote (nunca los archivos del disco). El recuento de URLs se hace con `COUNT(*)` porque las vistas compatibles devuelven rowcount 0.
* `tests/gui/test_restart_batch.py`: nuevo test sobre `init_gui_database` (el anterior solo usaba la base v1, por eso no lo detectó).

### Pruebas
* `python -m pytest`: 714 passed. La modal con Tk real sigue sin probarse.

## v4.12.0 - feat-run-38: Reiniciar lote desde el modal de lotes

Fecha: 2026-10-27 · Rama: `v4/main`

### Modificado
* `gui/batches/dialog.py`: botón **Reiniciar…** (pestañas *Activos* e *Históricos*) y entrada en el clic derecho. Funciona con lotes en cualquier estado salvo GUARDADO (nunca ejecutado) y con la app recién abierta: advierte de que se pierde el estado actual, de que lo descargado no se borra pero se volverá a bajar (sufijo `_1`, `_2`…, o se perderá si se limpian esas carpetas) y, tras confirmar, reinicia (`restart_batch`) y ejecuta. Rechaza si ya hay un proceso en marcha.
* Locales `es.json`/`en.json`. Documentación: manual, tutorial (Feat 37), `gui/batches/MODULE.md`, `CLAUDE.md`, `tasks/done/v3/feat-run-37.md`, `plan-v3-features.md`. `AGENTS.md` revisado sin cambios. Versión 4.12.0.

### Pruebas
* `python -m pytest`: 713 passed. El modal con Tk real y el arranque tras reiniciar **no se probaron** (solo compilación y la lógica `restart_batch`, ya cubierta por tests).

## v4.11.0 - feat-run-37: stories de 1-2 items bien atribuidas y reinicio de lote

Fecha: 2026-10-27 · Rama: `v4/main`

Corrige una mala definición de los feats 30-36 sobre las stories y añade *Reiniciar lote*.

### Problema corregido
* El bot responde a una story con un mensaje de **miniaturas** y, si tiene **1 o 2 items**, con un segundo mensaje con los **adjuntos** (el vídeo/foto real). A partir de 3 items solo envía miniaturas. El fin de espera `GRACE` (2,5 s) cortaba la URL tras las miniaturas; el adjunto llegaba después, con un id mayor que el mensaje de la **URL siguiente**, y el filtro por id (`id < enviado`) no lo descartaba: se descargaba y se guardaba en la cuenta equivocada.

### Modificado
* `telegram/bot_conversation_service.py`: en stories (no highlights) solo las **miniaturas sin nombre** cuentan como items; si son 1-2 se **esperan los adjuntos** hasta `story_attachment_wait_seconds` (20 s de silencio) en lugar de los 2,5 s; con adjuntos descargados las miniaturas (≤ 2) se descartan (antes las miniaturas de un vídeo se guardaban como contenido). Con 3+ miniaturas el comportamiento no cambia. Si el adjunto no llega, se cae a las miniaturas.
* Defensa adicional: un mensaje del bot que responde (`reply_to`) a un mensaje nuestro distinto del enviado para esta URL se ignora.
* `orchestration/run_settings.py`, `cli/main.py`, locales: ajuste `run.bot.story_attachment_wait_seconds` (*Configuración > Ejecución > Bot y descargas*, 20 s).
* `gui/run/controller.py`, `gui/chrome/menubar.py`: **Lote > Reiniciar desde cero…**.

### Creado
* `gui/batches/restart.py` (`restart_batch`): deja todas las URLs en `PENDING` (reintentos, errores, mensaje enviado y fechas a cero), las cuentas en `PENDING` y el lote en `IMPORTED`. Los archivos del disco **no se tocan**; se eliminan los registros de descarga previos de la base (no los archivos). Tras confirmar, el lote se ejecuta de nuevo.
* `tests/gui/test_restart_batch.py` y 4 tests de stories en `tests/telegram/test_completion.py`.
* `tasks/done/v3/feat-run-37.md`.

### Documentación
`CLAUDE.md`, `README.md`, manual, tutorial (Feat 37), arquitectura, `plan-v3-features.md`, `gui/batches/MODULE.md`. `AGENTS.md` revisado sin cambios. Versión 4.11.0.

### Pruebas
* `python -m pytest`: 713 passed.
* **No probado** con el bot real ni con la GUI abierta (el diálogo de confirmación y el arranque tras reiniciar solo se compilaron; la lógica de datos y de espera tiene tests).

## v4.10.0 - feat-run-36: informe de ejecución, recomendaciones y purga de telemetría

Fecha: 2026-10-24 · Rama: `v4/main`

### Creado
* `telemetry/report.py`: `build_batch_report` (resumen y % por fase, 20 más lentos con «por qué», p50/p90/máx por tipo y tamaño, errores, éxito por nº de intento, recomendaciones deterministas), `report_to_markdown`, `attempts_to_csv`.
* `gui/batches/execution_report.py`: modal *Informe de ejecución* con pestañas y exportación a Markdown/CSV.
* `tests/telemetry/test_report.py`.

### Modificado
* `gui/batches/dialog.py`: clic derecho en un lote de *Lotes guardados y ejecuciones* → **Informe de ejecución…**; nuevo método `_open_current_execution_report`.
* `gui/chrome/menubar.py`: **Lote > Informe de ejecución…** (lote actual; si no tiene telemetría, el último medido).
* `gui/settings/run_tab.py`: botón **Purgar telemetría…** (borra intentos, mensajes y esperas; no toca lotes ni descargas).
* Locales `es.json`/`en.json`. Documentación: `CLAUDE.md`, `README.md`, manual, tutorial (Feat 36), arquitectura, `plan-v3-features.md`, `telemetry/MODULE.md`, `gui/batches/MODULE.md`, `tasks/feat-run-30.md`. `AGENTS.md` revisado sin cambios. Versión 4.10.0.

### Pruebas
* `python -m pytest`: 707 passed. Informe comprobado con la base real de la GUI (22 URLs: el 64 % del tiempo era fin de espera del modo antiguo) y el modal abierto con Tk real.
* No hecho: sección del informe en `run_*.md` (el informe se exporta desde el modal).

## v4.9.0 - feat-run-35: cola global de reintentos y tope propio para NO_BOT_RESPONSE

Fecha: 2026-10-24 · Rama: `v4/main`

### Creado
* `tests/orchestration/test_global_retry_queue.py`: tope de `NO_BOT_RESPONSE`, cuenta en modo diferido, reintentos al final del lote sin bloquear a las demás cuentas, orden por `next_retry_at` hasta fallo final y modo antiguo intacto.

### Modificado
* `orchestration/batch_orchestrator.py`: con `global_retry_queue`, cuando todas las cuentas terminan su pasada principal se ejecuta una **ronda de reintentos** de todo el lote, ordenada por `next_retry_at` (después id). Solo espera lo que falta hasta el primer reintento pendiente (nada si ya venció) y respeta el retroceso 90/180/360… Cada intento completa la URL, la da por fallida o la reprograma, así que el bucle termina.
* `orchestration/account_orchestrator.py`: `defer_retries` deja las URLs fallidas en `RETRY_PENDING` con `next_retry_at` en lugar de esperar y reintentar dentro de la cuenta; `process_account(..., only_job_id=)` reintenta una sola URL. Las URLs `SENT_TO_BOT`/`WAITING_DOWNLOAD` de una ejecución interrumpida vencen de inmediato.
* `orchestration/retry_policy.py`: `NO_BOT_RESPONSE` tiene tope propio (`no_response_max_retries`, 3 por defecto, nunca por encima de `MAX_RETRIES`).
* Ajustes `run.retry.global_queue` (activo por defecto) y `run.retry.no_response_max` en la pestaña *Ejecución > Reintentos*. Con la cola desactivada se conserva el comportamiento anterior (reintento dentro de la cuenta).
* Documentación: `CLAUDE.md`, `README.md`, `docs/manual-usuario.md`, `docs/tutorial-v3.md`, `docs/arquitectura-v3.md`, `docs/plan-v3-features.md`, `tasks/feat-run-30.md`. `AGENTS.md` revisado sin cambios. Versión 4.9.0.

### Pruebas
* `python -m pytest`: 703 passed (el test del vigilante, inestable en Windows por mtime, puede fallar de forma intermitente y pasa solo).
* **No probado** con Telegram real. Efecto visible: una cuenta con un fallo ya no retiene el lote; sus reintentos salen al final. Las cuentas con URLs pendientes de reintento quedan `PARTIAL` hasta la ronda.

## v4.8.0 - feat-run-34: fin de la espera por conteo/descripción y plazos de primera respuesta por tipo

Fecha: 2026-10-24 · Rama: `v4/main`

### Creado
* `tests/telegram/test_completion.py`: las secuencias reales de mensajes del bot medidas en el spike (reel con adjunto duplicado, foto suelta, carrusel de 12 con dos álbumes, carrusel de 20 con vídeos repetidos, highlights de 16, story de fotos sin nombre, descripción sin todos los adjuntos, plazos por tipo, renovación del plazo, mensajes rezagados).

### Modificado
* `telegram/bot_conversation_service.py`: nuevo modo de fin `EXPECTED_COUNT` (por defecto desde `cli/main.py`; `STABLE` conserva la regla antigua). Se da por terminada una URL cuando: (1) los **nombres únicos descargados ≥ items anunciados** (miembros de álbum + el primer mensaje suelto; con álbumes, 1,5 s de calma tras el último para los álbumes extra de > 10 items) → `COUNT_REACHED`; (2) llega la **descripción** tras ≥ 1 adjunto → `DESCRIPTION`; (3) no llega nada más durante `grace` (2,5 s) → `GRACE`. Ya no se esperan 10 s de silencio.
* **Plazos de primera respuesta por tipo** (`FirstResponseTimeouts`): reel/post suelto/error 30 s, story 30 s, carrusel y `/p/` 75 s, highlights 75 s. Cualquier mensaje del bot pasa el plazo al total (`run.bot.total_timeout_seconds`, ahora 120 s) y lo **renueva** con cada mensaje nuevo. Sin respuesta → `NO_BOT_RESPONSE` (`DEADLINE_FIRST`).
* **Mensajes rezagados:** al terminar antes, el adjunto repetido o la descripción de una URL pueden llegar durante la siguiente; se ignora todo mensaje del bot con id menor que el mensaje enviado (los ids de Telegram solo crecen).
* **Miniaturas:** en posts/reels solo se descargan si no hay ningún original con nombre (antes también si había algún vídeo, lo que duplicaba las fotos de carruseles con vídeos); en stories/highlights las fotos sin nombre del álbum siguen siendo contenido.
* Telemetría: `url_job_attempts.expected_items` se rellena y aparecen los motivos `COUNT_REACHED`, `DESCRIPTION` y `GRACE`.
* Ajustes `run.*` nuevos (pestaña *Ejecución*): `first_response_timeout_seconds` (+`_story`, `_carousel`, `_highlights`), `completion_mode`, `grace_ms`; el plazo total pasa a 120 s por defecto (ya no sale de `DOWNLOAD_WAIT_TIMEOUT_SECONDS`, que queda para la base v1 y el vigilante).
* Documentación: `CLAUDE.md`, `README.md`, `docs/manual-usuario.md`, `docs/tutorial-v3.md`, `docs/arquitectura-v3.md`, `docs/plan-v3-features.md`, `telemetry/MODULE.md`, `tasks/feat-run-30.md`. `AGENTS.md` revisado sin cambios. Versión 4.8.0.

### Pruebas
* `python -m pytest`: 698 passed. Durante las pruebas se detectaron y corrigieron dos fallos: el primer adjunto suelto de un carrusel se contaba como un item más (el conteo no se alcanzaba) y las miniaturas de un carrusel con vídeos se bajaban y duplicaban las fotos.
* **No probado** con el bot real. Riesgo a vigilar en el primer lote: un `GRACE` demasiado corto cortaría un álbum que el bot entregue con pausas > 2,5 s (se puede subir en *Ejecución > Silencio breve* o volver a `STABLE`); la telemetría (`exit_reason`, `expected_items`) permite comprobarlo.

## v4.7.0 - feat-run-33: ajustes de ejecución (`run.*`) y pestaña «Ejecución»

Fecha: 2026-10-24 · Rama: `v4/main`

### Creado
* `orchestration/run_settings.py`: `RUN_SETTING_SPECS` (23 claves con tipo, rango y valor por defecto), `RunSettings`, `load_run_settings`, `save_run_settings`, `reset_run_settings`, `validate_run_setting`.
* `gui/settings/run_tab.py` (`RunSettingsTab`): pestaña con las claves agrupadas, ayuda por tooltip, validación, *Restablecer valores*. Textos en `locales/es.json` y `en.json` (60 claves `run.*`).
* `tests/orchestration/test_run_settings.py`, `tests/gui/test_run_tab.py`.

### Modificado
* Precedencia **GUI (`app_settings`) > `.env` > defecto**; al guardar solo se persisten los valores distintos del defecto/`.env` (los demás siguen el `.env`). `cli/main.py` carga los ajustes tras abrir la base (`run_continue` y `--run`) y los aplica con `RunSettings.apply_to(settings)`; la base v1 sigue usando solo `.env`.
* Ahora configurables: reintentos (máximo, tope de stories, tope de «Media not found», espera base/máxima — `retry_policy` y `AccountOrchestratorConfig` aceptan los topes), plazo total y silencio, eventos sí/no y sondeo de respaldo, descargas simultáneas, carpeta de descarga propia, vigilante, descarga por enlace (activar, plazos, MB), comprobación de Instagram (activar, intervalo, plazo), `flood_sleep_threshold` de Telethon (nuevo campo `Settings.telegram_flood_sleep_threshold`, `TelegramClientConfig.flood_sleep_threshold`) y telemetría (nivel, retención). `InstagramPostAvailabilityChecker` acepta `timeout_seconds`.
* `processing.stories_first` se mueve de la pestaña *Procesamiento* a *Ejecución*.
* Documentación: `CLAUDE.md`, `README.md`, `docs/manual-usuario.md`, `docs/tutorial-v3.md`, `docs/arquitectura-v3.md`, `docs/plan-v3-features.md`, `gui/settings/MODULE.md`, `tasks/feat-run-30.md`. `AGENTS.md` revisado sin cambios. Versión 4.7.0.

### Pruebas
* `python -m pytest`: 688 passed (precedencia, validación, guardado solo de diferencias, restablecer, base v1, topes de reintento, plazo de Instagram, umbral de Telethon, eventos on/off, pestaña con Tk). Comprobado a mano abriendo *Configuración* con una base nueva: aparece la pestaña y guardar sin cambios no escribe claves.
* **Por decisión:** los plazos por tipo de URL, el fin por conteo (`grace`, `completion_mode`), la cola global de reintentos y `no_response_max` **no** se añaden aún (no hay código que los use); entran con los feats 5 y 6. Los defectos de plazo total (300 s) y silencio (10 s) se mantienen hasta el feat 5 para no cambiar el comportamiento antes de tiempo. **No probado** con una ejecución real.

## v4.6.0 - feat-run-32: telemetría de ejecución

Fecha: 2026-10-24 · Rama: `v4/main`

### Creado
* Paquete `telemetry/` (`trace.py`, `observer.py`, `schema.py`, `housekeeping.py`, `MODULE.md`) y `tests/telemetry/test_telemetry.py`.
* Tablas aditivas en la base de la GUI (`db/gui_migrations.py` → `ensure_telemetry_schema`): `url_job_attempts` (una fila por intento: fases en ms, motivo de salida, resultado, bytes, duplicados evitados, `FloodWait`, motor de cifrado `cryptg`/`pyaes`), `bot_message_events` (un registro por mensaje del bot: tipo, offset, tamaño, descarga) y `run_wait_events` (`FLOOD_WAIT`).

### Modificado
* `BotConversationService` mide el intento y devuelve `BotConversationResult.trace`; `UrlJobProcessor` añade movimiento y resultado y lo vuelca a través de `RunObserver`; `cli/main.py` lo conecta (base v1 → `NullObserver`).
* `.env`: `TELEMETRY_LEVEL` (`OFF`/`ATTEMPTS`/`FULL`, defecto `FULL`) y `TELEMETRY_RETENTION_DAYS` (90; se purga al arrancar la ejecución).
* Los `FloodWait` de Telethon se capturan desde su log (`telethon.client.users`, nivel INFO) y se suman al intento en curso.
* Corrección: `ProjectLogger` aceptaba `exc_info` solo de nombre; `logger.warning(..., exc_info=True)` lanzaba `TypeError` (afectaba a 4 sitios, entre ellos la comprobación de posts eliminados y las notificaciones). Ahora se admite.
* Privacidad: no se guarda el texto de las descripciones, solo clase y longitud.
* Documentación: `CLAUDE.md`, `README.md`, `.env.example`, `docs/arquitectura-v3.md`, `docs/tutorial-v3.md`, `docs/plan-v3-features.md`, `tasks/feat-run-30.md`. `AGENTS.md` y `docs/manual-usuario.md` revisados sin cambios (el informe en la GUI llega en el feat 7). Versión 4.6.0.

### Pruebas
* `python -m pytest`: 669 passed (traza con reloj falso, volcado FULL/ATTEMPTS, fallo del observador sin romper, purga, captura de `FloodWait`, servicio y procesador). **No probado** con Telegram real. El informe y las recomendaciones no existen aún: por ahora se consulta la base con SQL (ver tutorial). La prueba `tests/filesystem/test_file_watcher.py::test_watch_downloaded_files_returns_new_stable_files` es intermitente (resolución de `mtime` en Windows), anterior a este cambio.

## v4.5.0 - feat-run-31: reels grandes por enlace directo

Fecha: 2026-10-24 · Rama: `v4/main`

### Creado
* `telegram/large_file.py`: `shortcode_to_media_id` / `media_id_from_url` (shortcode → `media_id`, verificado con 3 ids reales), `extract_download_url` (URL completa, sin truncar), `download_large_file` (streaming a `.part`, comprobación de `Content-Length`, tope de tamaño, renombrado atómico, `User-Agent: curl/8.4.0`) y `LargeFileConfig`.
* `tests/telegram/test_large_file.py` (decodificación, URL de 1 000+ caracteres, servidor local con 200 / 403 / corte / tamaño excedido).

### Modificado
* `telegram/bot_response_parser.py`: nuevo estado `LARGE_FILE_LINK` (texto `error_file_too_large_link`) con `download_url`.
* `telegram/bot_conversation_service.py`: ante ese estado descarga el enlace como `<media_id>.mp4` en la carpeta de descarga y sigue el flujo normal (`REEL` → `reels\`). Si falla (403/410 por enlace caducado, corte, tamaño distinto, URL no de post/reel, función desactivada) → `RETRY_PENDING` con tipo `FILE_TOO_LARGE_DOWNLOAD_FAILED`; el reintento pide un enlace nuevo al bot. Ya no se esperan 300 s + 300 s.
* BD: filas `FILE_TOO_LARGE_LINK` y `FILE_TOO_LARGE_DOWNLOAD_FAILED` en `bot_errors` (esquemas y parche de `gui_migrations`).
* Documentación: `CLAUDE.md`, `README.md`, `docs/arquitectura-v3.md`, `docs/tutorial-v3.md`, `docs/plan-v3-features.md`, `tasks/feat-run-30.md`. `AGENTS.md` y `docs/manual-usuario.md` revisados sin cambios. Versión 4.5.0.

### Pruebas
* `python -m pytest`: todo en verde. **No probado** con el bot real en la app (la descarga por enlace sí se midió en el spike: 54,6 MB en 2,7 s). Límites fijos por ahora (timeouts 10/120 s, máx. 500 MB) hasta el feat de ajustes `run.*`.

## v4.4.1 - feat-run-30 (parte 2): descargas únicas, en paralelo y en carpeta propia

Fecha: 2026-10-24 · Rama: `v4/main`

### Modificado
* `telegram/bot_conversation_service.py`: (1) cada adjunto con nombre se descarga **una sola vez** por `(nombre, tamaño)` (el reel que llegaba duplicado, M1 = M2, ya no se baja dos veces); (2) las **miniaturas sin nombre no se descargan** si los originales con nombre son todas imágenes (se mantienen como respaldo cuando no hay originales o hay vídeos, igual que antes); (3) las descargas con nombre corren **en paralelo** (`parallel_downloads`, 4) en tareas aparte mientras se siguen recibiendo mensajes; (4) el **vigilante** de la carpeta de Telegram Desktop pasa a ser opcional (`watcher_fallback_enabled`, desactivado desde `.env`). Los nombres de fichero (`media_id`) no cambian.
* `settings.py` / `.env`: `TELEGRAM_DOWNLOAD_TEMP_FOLDER` (carpeta propia de descarga, opcional; vacío = la de Telegram Desktop como hasta ahora), `TELEGRAM_PARALLEL_DOWNLOADS` (4) y `TELEGRAM_WATCHER_FALLBACK` (false). `Settings.telegram_download_target_folder` es la carpeta efectiva (también la usa la limpieza `telegram_media*` de fin de lote). `cli/main.py` los conecta.
* `.gitignore`: se ignoran `docs/response-*.html` (respuestas de ejemplo locales).
* Documentación: `CLAUDE.md`, `README.md`, `.env.example`, `docs/arquitectura-v3.md`, `docs/tutorial-v3.md`, `docs/plan-v3-features.md`, `tasks/feat-run-30.md`. `AGENTS.md` y `docs/manual-usuario.md` revisados sin cambios (sin menús ni ajustes de GUI). Versión 4.4.1.

### Pruebas
* `python -m pytest`: todo en verde (nuevas: adjunto duplicado una vez, miniaturas sin descargar y nombres `media_id` intactos, paralelismo con tope, vigilante desactivado, ajustes nuevos). **No probado** con Telegram real.
* Si `TELEGRAM_WATCHER_FALLBACK=false` y una descarga directa falla, la URL pasa a `RETRY_PENDING` (`NO_FILES_DETECTED`) en lugar de buscar en la carpeta de Telegram Desktop.

## v4.4.0 - feat-run-30 (parte 1): `cryptg` y eventos en vez de sondeo

Fecha: 2026-10-24 · Rama: `v4/main`

### Modificado
* Dependencia `cryptg>=0.4.0` (`pyproject.toml`, `requirements.txt`): Telethon cifra/descifra con AES nativo en vez de `pyaes` (medido: 4,5× más rápido en serie, hasta 35× en paralelo). Al arrancar el cliente se registra en el log «Telegram download acceleration (cryptg): yes/no» (`cryptg_available()`).
* `telegram/telegram_client.py`: nuevo `subscribe_bot_messages()` (handler `events.NewMessage(incoming=True)` del bot → cola) y `BotMessageSubscription`.
* `telegram/bot_conversation_service.py`: la conversación se suscribe **antes de enviar** la URL y recibe las respuestas por eventos, sin `iter_messages` cada 0,5 s (que provocaba `FloodWait` ocultos de 11 s cada ~30 s). Respaldo: un sondeo de `get_bot_messages_after` cada `response_fallback_poll_seconds` (1,5 s) por si una reconexión pierde mensajes. Si el cliente no tiene suscripción (fakes, errores), se usa el sondeo de antes. Sin cambios en nombres de ficheros ni en `media_id`.
* Documentación: `CLAUDE.md`, `README.md`, `docs/arquitectura-v3.md`, `docs/tutorial-v3.md`, `docs/plan-v3-features.md`, `tasks/feat-run-30.md`. `AGENTS.md` y `docs/manual-usuario.md` revisados: sin cambios (no hay menús ni ajustes nuevos). Versión 4.4.0.

### Pruebas
* `python -m pytest`: 633 passed, 1 skipped (nuevas: conversación por eventos sin sondeo, suscripción antes del envío y cierre, sondeo de respaldo). **No probado** contra Telegram real: probar con un lote pequeño y mirar el log.
* Pendiente (v4.4.1): una sola descarga por nombre, sin miniaturas, descargas en paralelo, carpeta temporal propia y vigilante desactivado.

## v4.3.0 - feat-run-29: no reintentar posts eliminados

Fecha: 2026-10-24 · Rama: `v4/main`

### Creado
* `orchestration/post_availability.py` (`classify_post_html`, `InstagramPostAvailabilityChecker`, `MEDIA_REMOVED_ERROR_TYPE`); `tests/orchestration/test_post_availability.py`; `tasks/done/v4/feat-run-29.md`.

### Modificado
* `UrlJobProcessor`: tras `Media not found or unavailable` en posts/reels consulta la página pública de Instagram (sin login, User-Agent `curl/8.4.0`: con un User-Agent de navegador Instagram devuelve la página de error también para posts vivos). Página de error (`PolarisErrorRoot` + `httpErrorPage`) → `FAILED_FINAL`, `non_retryable`, tipo `MEDIA_REMOVED`; con `og:title` o resultado no concluyente se reintenta. Conectado en `cli/main.py`.
* `MEDIA_NOT_FOUND_MAX_RETRIES` 1 → 3 (`retry_policy.py`).
* BD: nuevo error `MEDIA_REMOVED` en `bot_errors` (esquemas y parche `gui_migrations`).
* Documentación: `CLAUDE.md`, `AGENTS.md`, `README.md`, `docs/arquitectura-v3.md`, `docs/tutorial-v3.md`, `docs/plan-v3-features.md`. Versión 4.3.0.

### Pruebas
* `python -m pytest`: todo en verde. Comprobado en vivo con los 4 posts de ejemplo: 2 vivos → existe; «no disponible» y +18 → eliminado. **Limitación:** un post +18 se detecta como eliminado (la página anónima es idéntica), así que si el bot responde «Media not found» para uno, no se reintenta. No probado con Telegram real ni con muchas peticiones seguidas (posible limitación de tasa de Instagram → se trata como no concluyente solo si la respuesta no es la página de error).

## v4.2.0 - feat-run-28: nuevo orden de ejecución del lote y 2 reintentos para stories

Fecha: 2026-10-24 · Rama: `v4/main`

### Creado
* `tasks/done/v4/feat-run-28.md`.

### Modificado
* `orchestration/processing_policy.py`: `stories_sweep_accounts` ordena por prioridad (rango 1, 2…) y después por orden del lote (se acaba la separación «solo-stories primero, mixtas después»); `non_story_sweep_accounts` ordena de menos a más URLs pendientes (posts+reels+highlights), luego más reels, menos posts, cuenta no nueva antes que nueva y orden del lote (se acaba «las que tuvieron stories primero»). Nuevos `AccountOrderInfo` y `load_account_order_info` (leen `priority` e `is_new_account` de `batch_accounts`; vacío en esquema v1).
* `orchestration/batch_orchestrator.py`: pasa esa información al plan de barridas.
* `orchestration/retry_policy.py` y `account_orchestrator.py`: las stories (`STORY`) tienen como máximo 2 reintentos (`STORY_MAX_RETRIES`); si el máximo configurado es menor, se respeta el menor. Antes usaban el máximo global (5 por defecto).
* Documentación: `CLAUDE.md`, `AGENTS.md`, `README.md`, `docs/arquitectura-v3.md`, `docs/manual-usuario.md`, `docs/tutorial-v3.md`, `docs/plan-v3-features.md`. Versión 4.2.0. No hay `MODULE.md` en `orchestration/`.

### Pruebas
* `python -m pytest`: 622 passed, 1 skipped (nuevas: prioridad y orden de barridas, desempates, 2 reintentos para stories). **No probado** con Telegram ni con un lote real.

## v4.1.0 - feat-gui-27: ajustes de tamaño y textos de la GUI

Fecha: 2026-10-22 · Rama: `v4/main`

### Creado
* `tasks/done/v4/feat-gui-27.md`.

### Modificado
* **Casillas del catálogo:** «Ver -Deleted» / «Ver -Inactive» pasan a **Deleted** / **Inactive** (`catalog.show_deleted`, `catalog.show_inactive`, es/en).
* **Editor:** se elimina la etiqueta «URLs» entre los botones verticales (Pegar/Agregar, Pegar, Limpiar editor) y el cuadro de URLs (`gui/editor/panel.py`); el cuadro de URLs se mantiene. Se retira la clave `label.urls` (sin uso).
* **Nombre del lote:** ancho 48 → 38 caracteres (`gui/shell/app.py`).
* **OwnerId (solo lectura, junto al username):** ancho 20 → 16 caracteres.
* Versión 4.1.0.

### Pruebas
* `python -m pytest`: 615 passed. Sin cambios de lógica.

## v4.0.0 - feat-gui-26: iconos nuevos, botón único Ejecutar/Pausar, botón Pull y botones Copiar

Fecha: 2026-10-22 · Rama: `v4/main` (primer feat de la serie v4)

### Creado
* `tools/gen_icons.py` (genera los iconos con Pillow, sin librerías nativas); iconos `pull.png`, `copy.png`, `copy_black.png`, `play_pause.png`; carpeta `gui/shared/static/icons/_old/` con los iconos sustituidos (play, pause, rename, stories) para poder restaurarlos.
* `tests/gui/test_feat_gui_26.py` (6 pruebas); `tasks/done/v4/feat-gui-26.md`.

### Modificado
* **Iconos nuevos:** `rename` (campo de texto con cursor), `stories` (anillo degradado con silueta, ahora con transparencia: el anterior era un PNG 24×24 con fondo negro), `play` y `pause` (esquinas suaves; pausa en ámbar).
* **Ejecutar/Pausar en el mismo sitio:** `gui/shell/app.py` coloca ambos botones en la misma celda y `RunControllerMixin._sync_run_pause_buttons` muestra solo uno: *Ejecutar* en reposo, *Pausar* mientras corre un lote y *Reanudar* (icono play) con el lote en pausa. Se llama desde `_set_pause_button_mode` y `_set_process_running`. Los dos botones siguen existiendo, así que la lógica de estados no cambia.
* **Renombrar manual** oculto de la botonera (`grid_remove`); sigue en el menú *Lote*.
* **Botón Pull** (`pull_button`) en la botonera: abre el diálogo de traer carpetas de otra instancia (ya existía en el menú).
* **Copiar** junto a *Pegar* en username, Owner Id, fecha del primer post y ruta (`EditorPanelMixin._copy_icon_button`); el borrar (❌) pasa a la columna siguiente.
* Locales es/en: `tooltip.pull`, `tooltip.copy_*`. Versión 4.0.0.
* `tests/gui/test_theme.py`: el borrar del username pasa a la columna 3.

### Pruebas
* `python -m pytest`: 615 passed. Captura de la GUI real (copia de la BD) revisada; **no probado** el cambio Ejecutar→Pausar con un lote real ni con Telegram.

## v3.26.0 - cierre de la serie v3

Fecha: 2026-10-22 · Rama: `v3/integration` → `master`

### Modificado
* Versión 3.26.0 (`pyproject.toml`, `__init__.py`, `tests/test_package_smoke.py`); `docs/arquitectura-v3.md` y `CLAUDE.md` marcan v3 como cerrada y apuntan a la rama `v4/main`.
* `CLAUDE.md`: se incluyen los cambios del usuario (sección «Estructura de Carpetas» y «Configuración de Entorno» retiradas; el detalle vive en `docs/arquitectura-v3.md`).
* Sin cambios de código funcional. Pendientes aceptados: lo relacionado con `G:` real solo se probó con copias (ver `docs/arquitectura-v3.md` §8); `compareProcess` aparcado.

### Pruebas
* `python -m pytest`: 609 passed. **No probado con Telegram real ni con `G:` real.**

## v3.25.0 - feat-uc2-25: cuentas privadas, OwnerId en el editor, aviso sin G:, ficha copiable, menú reorganizado y mejoras pequeñas de la GUI

Fecha: 2026-10-22 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `gui/editor/path_suggest.py` (`rank_destination_paths`, `PathSuggestEntry`); `tests/gui/test_feat_uc2_25.py` (12 pruebas); `tasks/done/v3/feat-uc2-25.md`.

### Modificado
* **1 · URLs de cuentas privadas:** `input/url_classifier.py` (`is_private_post_url`, `find_private_post_urls`: `/p/`, `/reel/`, `/tv/` con id de más de 14 caracteres). `gui/editor/panel.py`: al Agregar/Actualizar avisa y **no agrega** la cuenta (`_block_private_urls`); si la cuenta está en el catálogo ofrece marcarla como privada; el indicador de URLs muestra «privadas: N». Marca persistente: columna `catalog_accounts.is_private` (se crea sola, como `notes`) en `library/account_card.py` (`ensure_private_column`, `list_private_usernames`, `set_account_private`); `AccountCatalogEntry.is_private`, `AccountCatalogService.set_private`. Color diferencial: **texto morado** (`private_fg`) en lista y árbol, que se suma al fondo del estado. Clic derecho: **Marcar como privada / Quitar privada**; casilla en la ficha.
* **2 · OwnerId en el editor:** junto a la ❌ del username, etiqueta **OwnerId:** y campo de solo lectura (copiable) con el id (`_refresh_owner_display`).
* **3 · Renombrar sin G::** `gui/run/integrated_rename.py` (`_confirm_rename_without_library`): si la unidad de la biblioteca no está conectada, modal de confirmación («se renombrará pero no se moverá a G:»); al cancelar no se hace nada.
* **4 · Modal de lotes:** la tabla *Cuentas del lote* se ordena por cualquier columna (`bind_treeview_sort`).
* **5 · Clic derecho en cuentas reorganizado** (`gui/catalog/panel.py`) en seis grupos con separadores: ver (Abrir, Ficha) · marcas (Favorito, Quitar favorito, Privada, Quitar privada) · estado (Activar, Inactivo, Ocultar, Marcar como eliminada, Restaurar) · carpeta (Abrir carpeta, Copiar ruta, Mover) · mantenimiento (Verificar, Cambió de username) · papelera sola al final.
* **6 · Ficha de la cuenta** (`gui/library/catalog_advanced.py`): todos los campos son entradas seleccionables con botón **Copiar**; el **username es editable** (si cambia, al guardar se lanza el flujo de cambio de username con vista previa); nueva **Ruta completa en disco** y **Ruta relativa**; casilla **Cuenta privada**; **Copiar todo** (`card_summary_text`).
* **7 · Ruta del editor:** el desplegable es ahora un campo con sugerencias: al escribir (`models-d`) lista esa carpeta primero, luego su contenido y el resto por orden alfabético (ignora el prefijo `00.` y las mayúsculas); sin texto (o con ▾) muestra primero las carpetas contenedoras (`00.MODELS-A`, `00.MODELS-B`…) y luego las demás ordenadas. Flechas ↑↓ + Enter, clic o Esc. `AccountCatalogService.list_container_paths`.
* **8 ·** El cuadro del nombre del lote pasa de 28 a 48 caracteres.
* **9 ·** Barra de desplazamiento vertical permanente en el catálogo (lista y árbol).
* **10 ·** Clic derecho en una carpeta del árbol: **Copiar ruta** (`_catalog_copy_folder_path`).
* **11 ·** El botón **Normalizar** del editor está oculto; `_normalize_urls` y `self.normalize_button` se conservan (basta `pack()` para recuperarlo).
* `gui/catalog/colors.py`, `gui/shared/helpers.py` (`private_fg`); locales es/en (claves `private.*`, `card.*`, `fsops.copy_path`, `rename.offline_*`).
* Documentación: manual, tutorial (Feat 25), arquitectura (modelo de datos), plan, `MODULE.md` de editor, catálogo y library, `CLAUDE.md`; versión 3.25.0. README y AGENTS revisados (sin cambios).

### Pruebas ejecutadas
`python -m pytest`: 609 passed. Prueba de humo con la GUI real sobre una **copia** de la base: menú, barras, OwnerId, color privado, sugerencias de ruta y copiar ruta de carpeta correctos. **No probado visualmente con ojos en la ventana ni con G: realmente desconectada.**

## v3.24.0 - feat-uc2-24: el árbol del catálogo conserva lo expandido; -Deleted/-Inactive ocultas por defecto

Fecha: 2026-10-17 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `tasks/done/v3/feat-uc2-24.md`; 1 prueba en `tests/gui/test_catalog_tree.py`.

### Modificado
* `gui/catalog/panel.py`: `_refresh_catalog_tree` restaura carpetas expandidas y scroll (`_open_catalog_folders`).
* `gui/shell/app.py`: casillas Ver -Deleted / Ver -Inactive desmarcadas por defecto.
* Documentación: manual, tutorial (Feat 24), plan, `gui/catalog/MODULE.md`, `CLAUDE.md`; versión 3.24.0. README, AGENTS y arquitectura revisados (solo versión).

### Pruebas ejecutadas
`python -m pytest`: 597 passed. **No probado visualmente en la GUI real.**

## v3.23.0 - feat-uc2-23: ocultar carpetas -Deleted / -Inactive en el árbol del catálogo

Fecha: 2026-10-17 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `tasks/done/v3/feat-uc2-23.md`; 3 pruebas en `tests/gui/test_catalog_tree.py`.

### Modificado
* `gui/catalog/tree.py`: `build_catalog_tree(hide_deleted=, hide_inactive=)`, `folder_suffix_kind`, `path_is_hidden`.
* `gui/catalog/panel.py`: casillas **Ver -Deleted** / **Ver -Inactive** sobre el buscador (solo vista árbol), `_on_catalog_suffix_toggle`; la búsqueda ignora el filtro.
* `gui/library/fsops_actions.py`: las mismas opciones (casillas) en el clic derecho de una carpeta. `gui/shell/app.py`: variables y ajustes `ui.catalog_show_deleted`/`ui.catalog_show_inactive` (por defecto visibles). Locales es/en.
* Los selectores de carpeta (mover/copiar/crear) no se ven afectados: listan todas.
* Documentación: manual, tutorial (Feat 23), plan, `gui/catalog/MODULE.md`, `CLAUDE.md`; versión 3.23.0. README, AGENTS y arquitectura revisados (solo versión).

### Pruebas ejecutadas
`python -m pytest`: 596 passed (el test del watcher falló una vez por intermitencia y pasa aislado). **No probado visualmente en la GUI real.**

## v3.22.0 - feat-uc2-22: informe en la modal Stories Inbox (problemas, sobrantes, forzar mover)

Fecha: 2026-10-17 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `tests/filesystem/test_story_inbox_report.py` (3), `tests/gui/test_stories_report_dialog.py` (1); `tasks/done/v3/feat-uc2-22.md`.

### Modificado
* `filesystem/story_inbox.py`: `OVERWRITTEN`, `StoryInboxReport`, `build_report`, `force_move_conflicts`; los movidos (incl. sobrescritos) cuentan como éxito.
* `gui/stories/dialog.py`: sustituye el log por banner de resumen, tabla solo de problemas, lista de ficheros que siguen en la carpeta («carpeta vacía» si no queda ninguno) y botón **Forzar mover (sobrescribir)** con confirmación. Locales es/en.
* Documentación: manual, tutorial (Feat 22), arquitectura, plan, `gui/stories/MODULE.md`, `CLAUDE.md`; versión 3.22.0. README y AGENTS revisados sin cambios.

### Pruebas ejecutadas
`python -m pytest`: 593 passed. **No probado con la carpeta real de stories.**

## v3.21.0 - feat-uc2-21: gestión de lotes en la modal «Lotes guardados y ejecuciones»; fuera las colas de la GUI

Fecha: 2026-10-16 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `gui/batches/manage.py` (`create_empty_draft_batch`, `rename_batch`, `list_batch_accounts`, `list_draft_targets`, `is_batch_unstarted`, `restore_batch_to_draft`, `delete_unstarted_batch`); `tests/gui/test_batch_management.py` (6 pruebas, incluida la modal con Tk real); `tasks/done/v3/feat-uc2-21.md`.

### Modificado
* `gui/batches/dialog.py`: **eliminado** el panel «Cola de ejecución» y sus botones (Añadir/Quitar de cola, Subir, Bajar, Ejecutar secuencia, Renombrar cola). En su lugar, al seleccionar un lote activo se muestra la tabla **Cuentas del lote** (username, prio, URLs, stories, start date). Nuevos botones: **Nuevo lote** (borrador vacío), **Cambiar nombre**, **Borrar lote** (vacío o con cuentas), **Mover cuentas a…** (a un lote GUARDADO existente o nuevo) y, en Históricos, **Recuperar**. Se quita **Traer descargas** de la modal; «Recuperar / Modificar» → **Editar** y «Reanudar / Ejecutar» → **Ejecutar** (con traducciones es/en). Tras cada cambio se sincroniza la ventana principal si tenía abierto el lote afectado.
* `gui/batches/pause.py`: `move_accounts_to_batch` (origen → lote GUARDADO existente; un borrador origen puede quedar vacío; un lote ya registrado solo cede cuentas sin empezar). `_validate(allow_empty_source=)`.
* Colas fuera de la GUI: `gui/run/controller.py` (sin `_start_queue_sequence`/`_continue_queue_after_batch`/pausa de cola), `gui/run/rename.py` (renombrado siempre sobre el lote activo), `gui/shell/app.py` (sin `active_queue_id` ni `_restore_open_queue`), `gui/exchange/publish_dialog.py` (`_batches_to_publish` retirado). El servicio `gui/batch_queue_service.py`, sus tablas y `tests/gui/test_queue.py` **se conservan** (solo se retira la GUI).
* `gui/shared/locales/es.json` y `en.json`: claves `batches.*`.
* Documentación: manual, tutorial (Feat 21), arquitectura, plan, README, `gui/batches`, `gui/queue`, `gui/run`, `gui/MODULE.md`, `CLAUDE.md`; versión 3.21.0.

### Reglas
* Mover: el destino debe ser GUARDADO; un lote en ejecución solo cede cuentas sin empezar y no puede quedarse vacío; si la cuenta ya está en el destino se rechaza todo.
* Borrar: lotes GUARDADOS (vacíos o con cuentas) o lotes que nunca se iniciaron; con ejecuciones se rechaza.
* Recuperar del histórico: solo COMPLETED que nunca se iniciaron (sin ejecuciones, cuentas y URLs en PENDING).

### Pruebas ejecutadas
`python -m pytest`: 589 passed (algún test dependiente de display/watcher puede saltarse de forma intermitente). **No probado con Telegram real.**

## v3.20.0 - feat-uc2-20: buscar cuentas por Owner ID en el catálogo

Fecha: 2026-10-16 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `tasks/done/v3/feat-uc2-20.md`; `tests/gui/test_catalog_owner_search.py` (3 pruebas).

### Modificado
* `gui/catalog/service.py`: `parse_owner_id` (solo dígitos, ≥5, admite comillas) y `AccountCatalogService.find_entries_by_owner_id` (compara exacto contra todo el catálogo, **incluidas ARCHIVED y DELETED**, aunque la vista no las muestre). Reexportados en `gui/account_catalog_service.py`.
* `gui/catalog/panel.py`: el mismo cuadro de filtro del catálogo acepta un Owner ID (escrito o pegado). Si coincide, el árbol/lista muestra solo esa(s) cuenta(s), con su carpeta expandida y seleccionada, y la barra de estado indica `@usuario (ESTADO)`. Al pegar, si hay una única coincidencia el editor se vincula a ese username (los dígitos nunca pasan a ser username). Sin coincidencia exacta, el filtro por username funciona como siempre.
* Documentación: manual, tutorial (Feat 20), arquitectura (versión), plan, `gui/catalog/MODULE.md`, `CLAUDE.md`; versión 3.20.0.

### Pruebas ejecutadas
`python -m pytest`: 583 passed. **No probado con la GUI abierta.**

## v3.19.0 - feat-uc2-19: mover cuentas a un nuevo lote GUARDADO con nombre elegido

Fecha: 2026-10-16 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `tasks/done/v3/feat-uc2-19.md`; 1 prueba en `tests/gui/test_pause_accounts.py`.

### Modificado
* `gui/batches/pause.py`: `pause_accounts_to_new_batch(..., target_name=)` (crea el borrador, amplía uno existente o rechaza si el nombre es del propio lote / de un lote no borrador / vacío) y `suggest_split_name` (`<padre>_PARTE2`, `_PARTE3`…). `gui/batch_resume_service.py` lo reexporta.
* `gui/batch_accounts/progress.py` + `panel.py`: clic derecho → **Mover a nuevo lote guardado…** (pregunta el nombre con sugerencia basada en el lote padre); **Pausar** se mantiene tal cual (nombre automático `_PAUSA`). Ambas comparten `_split_selected_accounts` y funcionan con el lote en ejecución.
* Documentación: manual (§6), tutorial (Feat 19), arquitectura (versión), plan, `gui/batches/MODULE.md`, `CLAUDE.md`; versión 3.19.0.

### Pruebas ejecutadas
`python -m pytest`: 579 passed, 1 skipped. **No probado con Telegram real ni con la GUI abierta.**

## v3.18.0 - feat-uc2-18: pausar cuentas de un lote (mover a lote GUARDADO)

Fecha: 2026-10-16 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `gui/batches/pause.py` (`pause_accounts_to_new_batch`, `pausable_usernames`, `PauseAccountsError`); `tests/gui/test_pause_accounts.py` (5 pruebas); `tasks/done/v3/feat-uc2-18.md`.

### Modificado
* `gui/batch_accounts/panel.py` + `progress.py`: clic derecho → **Pausar (mover a lote guardado)…** (multiselección; solo habilitado si todas las cuentas están sin empezar). `gui/batch_resume_service.py`: reexporta el servicio.
* `orchestration/batch_orchestrator.py`: el bucle omite (y `_finalize_idle_accounts` ignora) las cuentas que ya no pertenecen al lote, de modo que pausar con el lote en ejecución funciona y el lote termina (`AWAITING_RENAME`) sin ellas.
* Documentación: manual (§6), tutorial (Feat 18), arquitectura, plan, `gui/batches/MODULE.md`, `CLAUDE.md`; versión 3.18.0.

### Comportamiento
* Solo cuentas `PENDING` con todas sus URLs `PENDING` (sin empezar), en un lote IMPORTED/PROCESSING/PARTIAL; todo o nada; no se puede vaciar el lote.
* Destino: lote `DRAFT` («GUARDADO») `<nombre>_PAUSA`; si ya existe como borrador se amplía, si el nombre está ocupado por un lote no borrador se usa `_PAUSA2`, `_PAUSA3`…
* Una sola transacción (`BEGIN IMMEDIATE`) con `UPDATE` condicionado al estado PENDING, para no competir con el proceso en ejecución.

### Pruebas ejecutadas
`python -m pytest`: 578 passed, 1 skipped (incluye las 5 nuevas). **No probado con Telegram real ni con la GUI abierta.**

## v3.17.1 - fix: icono/tooltip del botón Pausar

Fecha: 2026-10-15. `_set_pause_button_mode` usaba la opción inexistente `-tooltip` de ttk (TclError al pulsar Run tras Pausar; el mismo fallo latente en pausa/reanudar de colas y `_restore_open_queue`). `icon_button` guarda ahora su `Tooltip` en `button.tooltip` y el texto se cambia ahí. Prueba nueva en `tests/gui/test_run.py` con un botón que rechaza opciones inválidas; 574 passed.

## v3.17.0 - feat-uc2-17: pausa y reanudación de lotes

Fecha: 2026-10-15 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `tasks/done/v3/feat-uc2-17.md`; 3 pruebas en `tests/gui/test_run.py`.

### Modificado
* `gui/run/controller.py`: **Pausar** funciona también sin cola (detiene el proceso, lote PARTIAL, `paused_batch_id`, icono Reanudar); **Ejecutar** sobre un lote ya iniciado (PARTIAL/IMPORTED) lo reanuda en lugar de re-registrarlo (antes: «Batch name … already exists»). `gui/shell/app.py`: `paused_batch_id`.
* Documentación: manual, tutorial (Feat 17), arquitectura (versión), plan; versión 3.17.0.

### Pruebas ejecutadas
`python -m pytest`: 573 passed (un test de `file_watcher` es intermitente, pasa aislado). **No probado con Telegram real.**

## v3.16.0 - feat-uc2-16: cierre de pendientes de v3

Fecha: 2026-10-14 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `tasks/done/v3/feat-uc2-16.md`; `tests/library/test_delete_empty_folder.py`, `tests/library/test_trash_retention_audit_index.py`.

### Modificado
* **Eliminar carpeta vacía:** `FsOperationService.plan_delete_empty_folder` (+ `can_undo` de `RMDIR`), entrada en el menú de carpetas (`gui/library/fsops_actions.py`).
* **Papelera:** `library/trash.py` (`configured_retention_days`, `remove_from_catalog`, caducidad al entrar), `gui/library/catalog_advanced.py` (columna *Caduca*, *Vaciar caducadas…*, «quitar también del catálogo»), Ajustes → Catálogo (`trash.retention_days`), aviso al arrancar.
* **Auditoría:** `library/audit.py` (`INDEX_MISSING`, `INDEX_STALE`).
* **Almacén:** indicador en la barra de estado (`gui/chrome/statusbar.py`, `gui/library/staging_panel.py`) y aviso al arrancar con `G:` conectada.
* Estabilidad de `tests/gui/test_window_position.py`; locales; documentación (manual, tutorial Feat 16, arquitectura §8, plan, README, `MODULE.md`); versión 3.16.0.

### Pruebas ejecutadas
`python -m pytest`: 570 passed. Barra de estado comprobada con la app real. **No probado con `G:` real.**

## v3.15.0 - feat-uc2-15: el estado también sigue a las carpetas -Inactive

Fecha: 2026-10-14 · Rama: `v3/integration` (feat incremental de v3)

### Creado
* `tasks/done/v3/feat-uc2-15.md`; pruebas nuevas en `tests/library/test_status_follows_folder.py`.

### Modificado
* `library/account_lifecycle.py`: `location_kind` (deleted / inactive / normal), `_transition` (tabla de reglas), `sync_with_location` y `preview_status_changes` con **origen** y destino; nuevo tipo `INACTIVATE` en `account_lifecycle` (también deshecho por `restore_after_undo`).
* `gui/library/fsops_actions.py` (texto «Inactiva» en la vista previa), locales.
* Documentación: manual, tutorial (Feat 14/15), arquitectura, plan, README, `MODULE.md`; versión 3.15.0.

### Comportamiento
* Mover a `…-Inactive` → **Inactiva**; mover de `-Deleted`/`-Inactive` a una carpeta normal → estado anterior (o Activa). De `-Deleted` a `-Inactive` (y al revés) cambia directamente. Una cuenta Inactiva a mano que se mueve entre carpetas normales no cambia.

### Pruebas ejecutadas
`python -m pytest`: 559 passed (1 omitido).

## v3.14.0 - feat-uc2-14: estado según carpeta, color único de eliminadas y ventanas centradas

Fecha: 2026-10-14 · Rama: `v3/integration` (feat incremental de v3)

### Creado

* `gui/shared/window_position.py` (`install_auto_centering`, `center_on_monitor`, `centered_position`, `monitor_rect`).
* `tasks/done/v3/feat-uc2-14.md`; `tests/library/test_status_follows_folder.py`; `tests/gui/test_window_position.py`.

### Modificado

* `gui/catalog/colors.py`: *Eliminada* usa el color de *Disabled*.
* `library/account_lifecycle.py`: `sync_with_location`, `preview_status_changes`, `affected_accounts` (el estado sigue a la carpeta `-Deleted`); `library/fsops.py` (`_accounts_under` devuelve el estado).
* `gui/library/fsops_actions.py` (vista previa con los cambios de estado y sincronización tras mover), `gui/library/fsops_history_dialog.py` (tras deshacer), `gui/shared/helpers.py`, `gui/shell/app.py`, locales.
* Documentación: manual, tutorial (Feat 14), arquitectura, plan, README, `MODULE.md`; versión 3.14.0.

### Pruebas ejecutadas

`python -m pytest`: 556 passed. Prueba con la app real: todas las ventanas abiertas quedan centradas en el monitor (±1 px). **No probado con `G:` real.**

## v3.13.0 - feat-uc2-13: mover cuentas con sugerencias, búsqueda, nueva carpeta y selección múltiple

Fecha: 2026-10-14 · Rama: `v3/integration` (feat incremental de v3)

### Creado

* `library/folder_suggestions.py`: `suggest_destinations` (hasta 3 sugerencias inversas `X ↔ X-Deleted/X-Inactive`, carpeta de eliminadas, dónde estaba antes; crea la hermana si falta) y `find_folder_matches`.
* `tasks/done/v3/feat-uc2-13.md`; `tests/library/test_folder_suggestions.py`.

### Modificado

* `gui/library/folder_picker.py`: `pick_folder(..., account_ids=)` con **Sugerencias**, **Buscar carpeta** (salta en el árbol; Enter/flechas), **Nueva carpeta aquí…** (crea de inmediato, deshacible).
* `gui/catalog/panel.py`: el clic derecho conserva la selección múltiple; la entrada del menú pasa a «Mover las N cuentas a otra carpeta…».
* `gui/library/catalog_advanced.py` (pasa las cuentas al selector), locales, versión 3.13.0.
* Reglas permanentes en `CLAUDE.md`/`Agents.md`: cada petición cierra con documentación completa y versión incremental.
* Documentación: manual, tutorial (Feat 13), arquitectura, plan, README.

### Pruebas ejecutadas

`python -m pytest`: 541 passed. Prueba de GUI con copia de la base: selección múltiple conservada tras el clic derecho; selector con sugerencias y búsqueda. **No probado con `G:` real.**

## Docs (2026-10-14) - guía técnica para sesiones nuevas

* Nuevo `docs/arquitectura-v3.md` (estado, módulos, modelo de datos, ajustes, invariantes, recetas, pruebas, limitaciones) y `docs/README.md` (índice).
* `CLAUDE.md`: sección «Cómo trabajar en una sesión nueva» (consultar siempre la documentación antes de responder o cambiar), estado actualizado a v3.12.0 y estructura con `library/`, `renaming/`, `staging/`, `exchange/`. `Agents.md` con el mismo aviso. Sin cambios de código.

## Docs (2026-10-14) - manual de uso

* Nuevo `docs/manual-usuario.md`: cada menú, menú contextual y modal con lo que hace y a qué invoca; preguntas frecuentes (carpeta vacía, cambiar ownerId, eliminar cuenta/carpeta, añadir ficheros a mano). Sin cambios de código.

## v3.12.0 - feat-uc2-12: catálogo avanzado (ficha, multiselección, arrastrar, papelera)

Fecha: 2026-10-12 · Rama: `v3/integration`

### Creado

* `library/account_card.py` + `gui/library/catalog_advanced.py`: **Ficha de la cuenta** (id de Instagram, fecha del primer post, favorita, notas; solo lectura: carpeta, estado de disco, contadores, nombres anteriores, últimos lotes y operaciones) con validaciones (id numérico, avisa si otro registro tiene el mismo id o si difiere del id mayoritario de los ficheros; fecha válida y no futura). Columna `catalog_accounts.notes`.
* **Selección múltiple** en el árbol del catálogo y **Mover cuentas seleccionadas** como un único plan (`FsOperationService.plan_move_accounts`): las que no se pueden mover se omiten con una nota y todas forman un solo grupo deshacible.
* **Arrastrar y soltar** cuentas (o una carpeta) sobre una carpeta del árbol: abre la vista previa del plan, nunca ejecuta directamente.
* **Abrir carpeta** y **Copiar ruta** en el menú contextual.
* `library/trash.py` + tabla `trash_items`: **papelera** (`LIBRARY\.trash\<fecha>__<usuario>`, mismo volumen, instantánea), **restaurar** (si el sitio original está libre), **vaciar** con confirmación escribiendo `ELIMINAR`. Bloqueos: lote en ejecución, datos pendientes en el almacén, biblioteca no disponible. `.trash` se añade a las carpetas que el escáner no toma como cuentas.
* Tests: `tests/library/test_catalog_advanced.py`.

### Modificado

`library/fsops.py`, `library/rules.py`, `gui/catalog/panel.py` (selectmode extended, arrastre, menú), `gui/chrome/menubar.py` (Catálogo → Ficha / Papelera), `gui/shell/app.py`, locales, `README.md`, versión 3.12.0. `docs/feat-uc2-12.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

`python -m pytest`: 535 passed. Prueba de GUI con copia de la base: soltar 2 cuentas sobre una carpeta (plan de 2 pasos, movidas) y enviar otra a la papelera. **No probado con tu `G:` real.**

## v3.11.0 - feat-uc6-11: almacén de procesadas y volcado a G:

Fecha: 2026-10-12 · Rama: `v3/integration`

Renombrar y entregar a la biblioteca pasan a ser pasos separados: las carpetas renombradas pueden quedarse en un **almacén local** y se **vuelcan** a `G:` cuando quieras.

### Creado

* `src/ig_orchestrator/staging/` (`StagingService`: registro del almacén, plan de volcado, volcado verificado y reanudable, `MODULE.md`).
* Tablas `staged_accounts` y `dump_runs`.
* GUI: **Lote → Pendiente de volcar a G:…** (`gui/library/staging_panel.py`): cuentas, ficheros, tamaño, destino (Nueva / Fusionar / Conflicto), *Volcar seleccionadas*, *Volcar todo*.
* Ventana de Renombrar: selector **Destino de las procesadas** (Biblioteca / Almacén) y las opciones invalidan la vista previa si cambian.
* Ajustes → Catálogo: **carpeta del almacén** y **qué hacer tras renombrar** (preguntar / almacén / biblioteca).
* `mover.move_folder_to` / `preview_move_to` (destino explícito).
* Tests: `tests/staging/test_staging.py`.

### Comportamiento

* El almacén replica la estructura de la biblioteca (`categoría\grupo\carpeta`), así que el volcado es una fusión directa.
* Volcado: copia cada fichero, comprueba el tamaño y solo entonces lo borra del almacén; nunca sobrescribe (si un nombre ya existe, esa cuenta queda en *Conflicto*). Si se corta, se vuelve a lanzar y continúa sin duplicar.
* El destino se recalcula al volcar: si la cuenta se movió o renombró en el catálogo mientras esperaba, va a su sitio nuevo.
* Tras volcar: contadores e índice se refrescan, las cuentas nuevas reciben su ruta (y entran en `accounts_lite` si el espejo está activo).
* Se comprueba el espacio libre del almacén antes de mover.

### Modificado

`renaming/service.py`, `renaming/mover.py`, `renaming/settings.py`, `db/gui_migrations.py`, `gui/run/rename_preview_dialog.py`, `gui/settings/dialog.py`, `gui/chrome/menubar.py`, `gui/shell/app.py`, locales, `README.md`, `CLAUDE.md`, versión 3.11.0. `docs/feat-uc6-11.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

`python -m pytest`: 528 passed. Prueba de GUI con copia de la base: renombrar hacia el almacén y abrir el panel. **No probado con tu `G:` real.**

## v3.10.0 - feat-uc5-10: renombrar sin la unidad G: (índice en la app)

Fecha: 2026-10-12 · Rama: `v3/integration`

El renombrado puede usar el **índice de ficheros de la app** (`media_index`, por id de cuenta) en lugar de leer la biblioteca. Con `G:` desconectada, renombra en su sitio y deja la carpeta **pendiente de mover**.

### Creado

* `renaming/consult.py` - `IndexConsultProvider` (mismos datos que el proveedor de disco), `write_through` (los ficheros recién renombrados entran en el índice), `has_index`, `index_status`, `verify_index`.
* `gui/library/index_actions.py` - **Lote → Mover renombradas pendientes…** y **Catálogo → Verificar índice con el disco**.
* Columnas nuevas en `rename_run_accounts` (`manual_path`, `destination`, `account_id`, `spec`, `resolved`) para recordar lo pendiente.
* Tests: `tests/renaming/test_offline_index.py`.

### Comportamiento

* **Referencia automática:** si la carpeta de la cuenta es accesible se lee del disco (exacto); si no, del índice. Casilla **«Usar el índice de la app»** para forzar el índice.
* **Sin índice y sin disco:** la cuenta se omite con motivo `NO_INDEX`.
* **Biblioteca no disponible:** se renombra en la carpeta de descargas, estado `RENAMED_PENDING_MOVE`; las cuentas nuevas se registran al mover. «Mover renombradas pendientes» las mueve cuando vuelve `G:` y refresca contadores e índice.
* **Equivalencia comprobada:** con la misma semilla, índice y disco dan los mismos nombres.
* **Verificar índice:** lista altas/bajas respecto al disco y permite aceptar el disco (reindexa la cuenta).

### Modificado

`renaming/service.py`, `db/gui_migrations.py`, `gui/run/rename_preview_dialog.py`, `gui/chrome/menubar.py`, `gui/shell/app.py`, locales, `README.md`, versión 3.10.0. `docs/feat-uc5-10.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

`python -m pytest`: 520 passed. No probado con `G:` real desconectada físicamente.

## v3.9.0 - feat-uc1-9: renombrado integrado (port de `sc2 newRename`)

Fecha: 2026-10-12 · Rama: `v3/integration`

El renombrado se ejecuta **dentro de la app**, con el mismo resultado que `ManualRenameFiles --newRename`: sin subproceso, sin rutas fijas a `D:\Archivos\Scripts\...`, leyendo las cuentas de la base de datos de la app (no de `accounts_lite`) y con **vista previa** de lo que se va a hacer.

### Creado

* `src/ig_orchestrator/renaming/` - `files.py`, `timeline.py` (asignación de fechas, con el mismo orden de llamadas al azar que `sc2`), `planner.py` (recorrido de carpetas con `DryOps`/`RealOps`: la vista previa y la ejecución son el mismo código), `mover.py` (mover/fusionar a la biblioteca sin sobrescribir), `service.py` (`RenameService.preview/run`), `settings.py`, `MODULE.md`.
* Tablas `rename_runs` y `rename_run_accounts` (historial de cada renombrado).
* GUI: ventana **Renombrar descargas** (`gui/run/rename_preview_dialog.py`): «¿Dónde están los ficheros?» (tu carpeta de trabajo o las carpetas de las instancias registradas, o cualquier ruta), opciones, **Vista previa** (árbol cuenta → fichero → nombre nuevo y fecha) y **Otra semilla**; ejecución en segundo plano con resultado por cuenta (`gui/run/integrated_rename.py`).
* Ajustes: **motor de renombrado** (integrado / script externo `sc2`) y «mostrar siempre la vista previa» en `Ajustes → Procesamiento`; casilla **«Mantener actualizado accounts_lite»** (`compat.lite.enabled`) en `Ajustes → Catálogo`.
* `compat_lite.add_to_lite` (cuentas nuevas registradas también en lite mientras el espejo esté activo).
* Tests: `tests/renaming/` (paridad con `sc2`, servicio, ajustes).

### Comportamiento

* **Paridad con `sc2`:** con la misma semilla y el mismo reloj, ambos motores dejan exactamente los mismos nombres (9 casos: cuentas existentes y nuevas, bloques por debajo/entre/por encima de la biblioteca, duplicados, subcarpetas).
* **Cuentas** salen de la app: registrada = tiene ruta en la biblioteca. Una cuenta nueva (declarada en el lote) se **registra una sola vez en la app** (id de Instagram, fecha de inicio, ruta, carpeta) y, si está activo el espejo, también en `accounts_lite`.
* **Escritura inmediata:** tras mover una carpeta, se refrescan los contadores, la fecha del último contenido y el índice de ficheros de esa cuenta (sin esperar a «Sincronizar»).
* La vista previa usa una **semilla**; lo que ves es lo que se aplica. «Cancelar» durante la ejecución para antes de la siguiente cuenta.

### Modificado

* `gui/run/rename.py` (elige motor), `gui/run/controller.py`, `gui/settings/dialog.py`, `gui/shell/app.py`, `db/gui_migrations.py`, locales, `README.md`, versión 3.9.0.
* `docs/feat-uc1-9.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

* `python -m pytest`: 511 passed. Prueba de la GUI con una copia de tu base: vista previa → ejecutar → ficheros renombrados y movidos a la carpeta de la cuenta, descargas vacías, historial guardado. **No probado con tu `G:` real.**

## v3.8.0 - feat-uc3-8: sincronización incremental disco ↔ app (sustituye a `sc1`)

Fecha: 2026-10-12 · Rama: `v3/integration`

Mantiene `bdapp` al día con el disco **leyendo lo mínimo**: una consulta de fecha de modificación por carpeta de cuenta y subcarpeta decide qué relistar. Solo a petición, nunca al arrancar, y **no escribe en el disco**.

### Creado

* `library/scanner.py` (`LibraryScanner.scan(scope, deep=…)`, `accept_finding`, `ignore_finding`, `list_findings`), `library/rules.py` (reglas de `sc1` ahora configurables en `app_settings`), `library/scan_cli.py`, `filenames.parse_instagram_filename` (mismo parser que `sc1`).
* Tablas `scan_runs`, `scan_findings`; columnas `catalog_accounts.dir_mtime_{root,story,reels,highlights}` y `scan_state`.
* Comando `python -m ig_orchestrator scan [--scope all|category|account] [--path REL] [--account USER] [--deep]`.
* GUI: `Catálogo → Sincronizar con el disco` (**Rápida**, **Verificar categoría**, **Verificar cuenta**, **Verificación completa…**, **Hallazgos…**), clic derecho en cuenta/carpeta, ventana de **hallazgos** (Aceptar / Ignorar).
* Tests: `tests/library/test_scanner.py` (14) y `tests/gui/test_scan_actions.py`.

### Cómo funciona

* **Primera vez tras importar:** se toma la importación como base (solo se anota la fecha de cada carpeta) y se relistan únicamente las cuentas sin id de Instagram. Las siguientes sincronizaciones relistan solo las carpetas cuya fecha cambió.
* **Detecta (sin aplicar solo):** carpeta nueva, carpeta movida/renombrada (misma cuenta o mismo id), carpeta ausente (se marca `disk_state = MISSING`, **no se borra nada**), id de Instagram distinto, username repetido.
* **Mantiene:** contadores de posts/reels/story/highlights, fecha del último contenido, id de Instagram (solo rellena vacíos) y el índice de ficheros de las carpetas que cambiaron.
* Si hubo errores de lectura no se marca ninguna cuenta como ausente. Con `G:` desconectada no se puede sincronizar.
* **Paridad con `sc1`:** la verificación completa produce los mismos id, contadores, último contenido y filas de índice que `generatedirmap.py --complete` sobre un árbol de prueba.

### Modificado

* `db/gui_migrations.py`, `cli/main.py`, `gui/chrome/menubar.py`, `gui/catalog/panel.py`, `gui/library/fsops_actions.py`, `gui/shell/app.py`, locales, `README.md`, versión 3.8.0.
* `docs/feat-uc3-8.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

* `python -m pytest`: 484 passed (1 omitido: prueba de Tk). Sobre una **copia** de tu base y tu `G:` real (solo lectura): 1 169 cuentas revisadas en ~0,5 s, 4 676 consultas de carpeta, 0 hallazgos, dos veces seguidas.

## v3.7.0 - feat-problem1-7: cuenta renombrada en Instagram (renombrar o fusionar)

Fecha: 2026-10-12 · Rama: `v3/integration`

Cuando una cuenta cambia de username se resuelve **desde la app, en un gesto**: carpeta en disco, base de datos, `accounts_lite` y GUI, con historial de nombres. El renombrado simple conserva **la misma fila (mismo id)**.

### Creado

* `library/account_rename.py` (`AccountRenameService`: `plan_rename`, `execute`, `undo_blocker`, `restore_after_undo`, `resolve_alias`), `library/merge.py` (fusión de carpetas sin perder ficheros: idénticos, duplicados por `media_id`, conflictos de tamaño, deshacer), `library/owner_groups.py` (grupos de cuentas con el mismo id de Instagram y su clasificación).
* Tablas `account_usernames` (historial de nombres, relleno con el nombre vigente de las 1 169 cuentas), `owner_dup_ignored`; columnas `fs_operations.payload` y `account_lifecycle.payload`; operaciones `MERGE_DIR` / `UNMERGE_DIR` en el motor de disco (con recuperación y deshacer).
* GUI: **Cambió de username…** (clic derecho y menú Catálogo) con ventana de vista previa (renombrado o fusión, qué cuenta se conserva, resumen de ficheros), **Revisar ids repetidos…** (grupos con pista y «Resolver…» / «No es renombrado»), aviso en el editor «@old ahora es @new».
* Story inbox: `MOVED_VIA_ALIAS` cuando el fichero lleva un nombre antiguo (solo si es inequívoco).
* Tests: `test_account_rename.py` (15), `test_owner_groups.py`, `test_story_inbox_alias.py`, `test_catalog_refresh_after_rename.py`.

### Modificado

* Al terminar, la GUI se refresca sin reiniciar: lista, árbol, editor y tabla del lote abierto.
* `fsops.py`, `fsops_plan.py`, `db/gui_migrations.py`, `filesystem/story_inbox.py`, `gui/stories/dialog.py`, `gui/library/fsops_history_dialog.py`, `gui/editor/panel.py`, `gui/catalog/panel.py`, `gui/chrome/menubar.py`, `gui/shell/app.py`, locales, `README.md`, versión 3.7.0.
* `docs/feat-problem1-7.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

* `python -m pytest`: 469 passed. Prueba con una copia de tu base de datos: tus 2 grupos de id repetido restantes se clasifican (1 «renombrado probable», 1 «revisión manual») y se resolvió el probable (`dianaseyx` → `exkeysi`, conservando la carpeta activa). **No probado contra `G:` real.**

## v3.6.0 - feat-uc4-6: publicación automática desde la instancia 24/7 + importación fiel

Fecha: 2026-10-12 · Rama: `v3/integration`

La instancia `WORKER` entrega sola lo que descarga en un **paquete** atómico (carpetas + `manifest.json` con el resultado real de cada URL) y la principal lo **importa fielmente**: estados reales de las URLs y datos de renombrado, sin «Ejecutado en otra instancia».

### Creado

* `exchange/manifest.py` (formato `ig_orchestrator.batch_result` v1: `build_manifest`, `write_manifest`, `read_package`, `scan_packages`, validación de versión), `exchange/publish.py` (`publish_batches`, `unpublished_batches`, ajustes de publicación, limpieza de `.partial`), `exchange/result_import.py` (`import_package`).
* Tablas `exchange_publications` y `exchange_imports`.
* GUI: `Lote → Publicar descargas…` (`gui/exchange/publish_dialog.py`), publicación **automática** al terminar un lote o una cola (si la instancia local es `WORKER` y está activada), sección de publicación en `Ajustes → Instancias`, filas «Paquete» en **Traer descargas** con el botón **Importar paquetes**.
* Tests: `tests/exchange/test_publish_import.py` (15) y `test_publish_settings.py`.

### Modificado

* `exchange/inbox_scan.py` ya no ofrece paquetes ni `*.partial` como carpetas sueltas.
* El aviso de **Ejecutado en otra instancia** explica que descarta los resultados reales y remite a *Importar paquetes*.
* `gui/run/controller.py` (disparo de la publicación), `gui/chrome/menubar.py`, `gui/shell/app.py`, `gui/settings/instances_tab.py`, `gui/batches/dialog.py`, `db/gui_migrations.py`, locales, `README.md`, versión 3.6.0.
* `docs/feat-uc4-6.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

* `python -m pytest`: 442 passed. Prueba con una copia de tu base de datos: publicar el lote 121 (3 cuentas con carpeta) y, en una segunda copia, importarlo (7 URLs `COMPLETED`, ficheros traídos, segunda importación sin cambios). **No probado con dos máquinas reales.**

## v3.5.2 - Corrección: cuentas «Sin ruta» fantasma y ruta antigua en el editor

Fecha: 2026-10-12 · Rama: `v3/integration`

**Causa:** el catálogo mezclaba `config/batch.json` (y las copias de `config/bkp`) con la base de datos. Una cuenta oculta de la lista (eliminada/archivada) o que ya no estaba en la base reaparecía desde el JSON como una fila «Sin ruta» y sin id. Además el editor conservaba los valores (id y carpeta) de antes de mover la cuenta.

* La base de datos es la fuente de verdad: `batch.json` solo se usa para arrancar un catálogo vacío (ya no resucita cuentas, p. ej. `vinskawy`).
* Las cuentas **eliminadas** se muestran en la **vista de árbol** dentro de su carpeta (p. ej. `Adrianna-Eves-Deleted`), en lila; en la vista de lista siguen ocultas (se ven con `Mostrar biblioteca completa`).
* Tras cualquier operación de disco, el editor vuelve a leer el id y la carpeta de la cuenta que tiene cargada; el check *Update* y el seleccionar una cuenta usan `find_entry` (también para cuentas ocultas) en lugar de dejar el valor antiguo.
* Tests: `tests/gui/test_catalog_ghost_entries.py` (reproduce el caso de `adrieves19` y `vinskawy`).

## v3.5.1 - Marcar como eliminada: destino editable

Fecha: 2026-10-12 · Rama: `v3/integration`

* Al marcar una cuenta como eliminada se abre una ventana con **De → A** y el motivo. El destino se **sugiere**: la carpeta `<Modelo>-Deleted` (o `-Delete`) hermana de la carpeta de la modelo si existe; si no, la carpeta de eliminadas (`09.DELETED`).
* Se puede **cambiar el destino** (una o varias filas): elegir otra carpeta del catálogo o **crear una carpeta nueva** desde el selector (`Nueva carpeta aquí…`); se crea y se mueve la cuenta en el mismo gesto (vista previa, historial y deshacer como siempre). Botones: *Usar carpeta de eliminadas*, *Restablecer sugerido*, casilla *sufijo _2*.
* Una cuenta que ya está en una carpeta `-Deleted`/`-Inactive` o en la de eliminadas solo cambia de estado.
* `AccountLifecycleService.suggest_destination` y `plan_mark_deleted(..., dest_overrides=)`; `FsOperationService.ensure_folder_rows` registra en el catálogo carpetas que existen en disco pero no tenían fila (el destino puede ser una carpeta creada en el Explorador).
* Tests: `tests/library/test_lifecycle_destinations.py`, `tests/gui/test_delete_destination.py`.

## v3.5.0 - feat-problem1-5: cuenta eliminada en Instagram

Fecha: 2026-10-12 · Rama: `v3/integration`

Una sola acción para marcar una cuenta como eliminada: cambia su estado a `DELETED` y mueve su carpeta a `09.DELETED`, con vista previa, deshacer y restaurar.

### Creado

* `library/account_lifecycle.py` (`AccountLifecycleService`: `plan_mark_deleted`, `execute_mark_deleted`, `plan_restore`, `execute_restore`, `restore_after_undo`, `find_unlabeled_deleted`, `label_deleted`, `suggest_deleted`).
* Estado `DELETED` (id 6), columnas `catalog_accounts.deleted_at` y `previous_rel_path`, tabla `account_lifecycle` (estado y favorito anteriores, para deshacer/restaurar).
* GUI (`gui/library/lifecycle_actions.py`): **Marcar como eliminada…**, **Marcar varias como eliminadas…** (pegar usernames), **Restaurar cuenta eliminada…**, **Sugerir eliminadas…**, **Etiquetar 09.DELETED…**; confirmación al añadir al editor una cuenta eliminada.
* Ajustes → Catálogo: carpeta de eliminadas (`library.deleted_folder_rel`) y conservar grupo (`library.deleted_keep_group`).
* Tests: `tests/library/test_account_lifecycle.py` (11).

### Modificado

* El menú «Delete» pasa a llamarse **Ocultar** (sigue siendo `DISABLED`); `DELETED` se oculta del catálogo como `ARCHIVED` (visible con `Ver → Mostrar biblioteca completa`, color lila).
* El Deshacer de `Catálogo → Operaciones de disco…` también restaura estado y favorito.
* `models/account_history.py`, `db/gui_migrations.py`, `db/v2/catalog/repository.py`, `gui/catalog/{colors,service,panel}.py`, `gui/chrome/menubar.py`, `gui/editor/panel.py`, `gui/settings/dialog.py`, `gui/library/{plan_dialog,fsops_history_dialog}.py`, locales, `README.md`, versión 3.5.0.
* `docs/feat-problem1-5.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

* `python -m pytest`: 412 passed. Prueba de humo de la GUI con una copia de tu BD y biblioteca temporal: marcar, ocultar, restaurar, etiquetar. **No probado contra `G:` real.**

## v3.4.1 - Organizar stories sin accounts_lite

Fecha: 2026-10-12 · Rama: `v3/integration`

* `Organizar stories` ya **no depende de `accounts_lite`**: se quitó el campo de la base antigua del diálogo y la carpeta de cada cuenta se resuelve solo desde `bdapp` (`rel_path` + raíz `LIBRARY`; si una cuenta no tiene `rel_path`, su carpeta de catálogo + username).
* `save_story_inbox_settings` guarda solo la carpeta de stories (el ajuste `stories.accounts_db_path` se conserva porque lo usan la auditoría y la importación como valor por defecto).
* `filesystem/story_inbox.py` conserva el parámetro `accounts_db` solo por compatibilidad (respaldo opcional, no usado por la GUI).
* Tests: resolución desde `bdapp` con y sin `rel_path`.

## v3.4.0 - feat-uc2-4: operaciones de disco desde el catálogo

Fecha: 2026-10-12 · Rama: `v3/integration`

Primera vez que la app **modifica la biblioteca**: crear, renombrar y mover carpetas y cuentas desde el árbol del catálogo, con vista previa, diario y deshacer. Disco y `bdapp` cambian juntos.

### Creado

* `library/fsops.py` (`FsOperationService`: `plan_mkdir`, `plan_rename_folder`, `plan_move_folder`, `plan_move_account`, `execute`, `recover`, `undo`, `history`), `library/fsops_plan.py` (`Plan`, `Step`, `Conflict`, `validate_name`), `library/compat_lite.py` (espejo `bdapp → accounts_lite`).
* Tabla `fs_operations` (diario: `PLANNED → DISK_DONE → COMMITTED`, `undo_of`).
* GUI: menú contextual del árbol (carpetas: **Nueva carpeta…**, **Renombrar carpeta…**, **Mover a…**; cuentas: **Mover a otra carpeta…**), `gui/library/{plan_dialog,folder_picker,fsops_history_dialog,fsops_actions}.py`, `Catálogo → Operaciones de disco…` (historial + Deshacer).
* El árbol muestra las carpetas vacías (p. ej. recién creadas).
* Recuperación automática al abrir la app (completa o descarta operaciones interrumpidas) y reconciliación del espejo de lite.
* Tests: `tests/library/test_fsops.py` (18), `tests/gui/test_catalog_actions.py`.

### Reglas de seguridad

Nunca sobrescribe (conflicto `DEST_EXISTS`); nunca sale de la raíz `LIBRARY`; no mueve una carpeta dentro de sí misma; bloquea cuentas de un lote en ejecución (`PROCESSING`); desactivado si `G:` no está disponible; una sola operación a la vez; renombrado solo de mayúsculas en dos pasos (NTFS).

### Modificado

* `db/gui_migrations.py`, `gui/catalog/{panel,service,tree}.py`, `gui/chrome/menubar.py`, `gui/shell/app.py`, locales, `README.md`, versión 3.4.0.
* `docs/feat-uc2-4.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

* `python -m pytest`: 400 passed. Prueba de humo de la GUI con una copia de tu BD y una biblioteca temporal: nueva carpeta, mover cuenta, historial. **No se probó contra `G:` real.**

## v3.3.1 - Informe de simulación claro (feat 3)

* El informe empieza con un **veredicto** (Correcto / Se puede importar con avisos / No importar) y explica que la importación es segura.
* Secciones **SOBRAN** (carpetas de `accounts_complete` que ya no están en lite) y **FALTAN** (en lite pero no en complete), con listas; incidencias con ejemplos.
* Las carpetas que solo están en `accounts_complete` (y no en lite) **ya no se importan**: lite manda sobre qué carpetas existen. Evita crear cuentas fantasma.
* Botón **Guardar informe completo…** y opción CLI `--report`.
* Tutorial: `--update` no borra carpetas obsoletas; `--complete` limpia.

## v3.3.0 - feat-uc1-3: catálogo completo en bdapp + índice de ficheros

Fecha: 2026-10-11 · Rama: `v3/integration`

`bdapp` pasa a conocer toda la biblioteca (rutas, contadores, fecha del último contenido) y el índice de ficheros que usará el renombrado. **Estrategia A (aditiva):** no se reconstruye el catálogo; se amplía. No escribe en `accounts_*` ni en disco.

### Creado

* `library/import_bdsc1.py` (`import_from_bdsc1`, informe, simulación, idempotente), `library/paths.py`, `library/filenames.py`, `library/import_cli.py`.
* Comando `python -m ig_orchestrator import-bdsc1 [--lite] [--complete] [--root] [--dry-run] [--no-media]`.
* `gui/library/import_dialog.py` - `Catálogo → Importar desde bdsc1…` (Simular / Importar, copia de seguridad automática).
* Esquema (aditivo en `_patch_gui_schema`): `catalog_accounts` (`rel_path`, contadores, `last_media_at`, `last_scan_at`, `disk_state`, `legacy_lite_id`), `catalog_folders` (`rel_path`, `kind`), tablas `media_index` (solo `account_id`, `kind`, `media_id`, `taken_at`, `owner_id`, `ext`, `suffix`), `media_index_state`, `library_import_issues`, raíz `LIBRARY` en `path_roots`, estado `ARCHIVED`.
* Copia de seguridad automática antes de la migración (`data/bkp/orchestrator_gui_pre_v3_*.sqlite`) y antes de cada importación real (`..._pre_import_*`).
* Tests: `tests/library/test_import_bdsc1.py` y ampliaciones en `tests/db/test_gui_database.py` y `tests/filesystem/test_story_inbox.py`.

### Modificado

* Story inbox resuelve la carpeta desde `bdapp` (con respaldo a `accounts_dir`); la base antigua pasa a ser opcional.
* Las cuentas `ARCHIVED` no salen en el catálogo/editor por defecto (`Ver → Mostrar biblioteca completa`); al usarlas en el editor o en un lote pasan a `ENABLED`.
* `models/account_history.py`, `db/v2/catalog/repository.py`, `db/account_history_repository.py`, `gui/catalog/{service,colors,panel}.py`, `gui/chrome/menubar.py`, `gui/shell/app.py`, `input/gui_batch_creation.py`, `gui/stories/dialog.py`, locales, `README.md`, versión 3.3.0.
* `docs/feat-uc1-3.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

* `python -m pytest`: 374 passed. Importación real sobre una **copia** de tus datos (14 s): 924 cuentas `ARCHIVED` creadas, 331 actualizadas, 107 carpetas, 908 560 ficheros indexados; las 334 cuentas previas conservan estado; segunda ejecución: 0 cambios. La BD pasa de 8,8 a 64 MB.

## v3.2.2 - Traer descargas: «Comparar con lote» dentro de la tabla

Fecha: 2026-10-11 · Rama: `v3/integration`

* `gui/exchange/pull_dialog.py`: al elegir un lote la tabla añade la columna **En el lote** y muestra como filas en gris las cuentas del lote que aún no están en la carpeta compartida (antes solo había un texto con listas largas bajo la tabla, que ahora es un resumen con contadores).
* `docs/tutorial-v3.md`: explica qué ve y qué no ve la app (cada instancia tiene su BD; solo se mira la carpeta compartida) y el significado de cada estado.

## v3.2.1 - Tutorial v3 y etiquetas de Instancias

Fecha: 2026-10-11 · Rama: `v3/integration`

* Creado `docs/tutorial-v3.md`: guía feat a feat (feats 1 y 2) con campos, botones, ejemplos con rutas reales y pruebas. Regla nueva en el plan: cada feat añade su sección.
* Formulario de **Ajustes → Instancias**: etiquetas más claras (ruta «desde ESTE PC» vs «en ELLA misma») y texto de ayuda.
* `CLAUDE.md` referencia el tutorial.

## v3.2.0 - feat-uc4-2: Registro de instancias y «Traer descargas…»

Fecha: 2026-10-11 · Rama: `v3/integration`

Elimina el paso manual de copiar de la carpeta compartida de otra instancia a la carpeta de trabajo. No toca la biblioteca ni `accounts_lite`.

### Creado

* Tabla `instances` (se crea con `CREATE TABLE IF NOT EXISTS` en `_patch_gui_schema`) y `db/instances_repository.py` (`Instance`, `InstanceRepository`; solo una instancia local).
* `src/ig_orchestrator/exchange/` - `inbox_scan.py` (carpetas, tamaño, estabilidad por `mtime`, prefijo extendido de Windows), `pull.py` (plan + copia verificada con `.part`, política `merge_skip_identical`/`abort`, cancelación, espacio libre), `compare.py` (comparar con lote, sondeo de ruta con timeout), `MODULE.md`.
* `gui/settings/instances_tab.py` - pestaña **Ajustes → Instancias** (alta/edición/baja y «Probar»; guarda al instante).
* `gui/exchange/pull_dialog.py` - **Lote → Traer descargas…** (también botón en el diálogo de lotes): origen por instancia o ruta libre, estados Lista/En uso/Ya existe/Vacía, comparar con lote, progreso, cancelar, oferta de «Ejecutado en otra instancia».
* Aviso al pulsar **Renombrar** si la carpeta de trabajo está vacía y hay carpetas estables en el intercambio de una instancia.
* Tests: `tests/exchange/test_pull.py`, `tests/gui/test_pull_dialog.py`.

### Modificado

* `db/gui_migrations.py`, `db/__init__.py`, `gui/shell/app.py`, `gui/chrome/menubar.py`, `gui/batches/dialog.py`, `gui/run/rename.py`, `gui/settings/dialog.py`, `gui/shared/locales/{es,en}.json`, `README.md`, versión 3.2.0.
* `docs/feat-uc4-2.md` movido a `tasks/done/v3/`.

### Pruebas ejecutadas

* `python -m pytest`: 361 passed. Prueba de humo real de la GUI con una copia de la BD: escaneo automático, «Traer todas las listas» (movió el fichero y limpió la carpeta de origen), pestaña de ajustes.

## v3.1.0 - feat-uc3-1: Auditoría de biblioteca (solo lectura)

Fecha: 2026-10-11 · Rama: `v3/integration`

Informe de discrepancias entre `bdapp`, `accounts_lite`, `accounts_complete` y el disco. No escribe en ninguna BD ni en disco.

### Creado

* `src/ig_orchestrator/library/` - `audit.py` (`run_audit`), `audit_report.py` (`Finding`, `AuditReport`, Markdown/CSV), `audit_cli.py`, `MODULE.md`.
* `src/ig_orchestrator/gui/library/audit_dialog.py` - Diálogo `Catálogo > Auditar biblioteca…` (hilo aparte, filtro por código, exportar MD/CSV, abrir en Explorer).
* Comando CLI `python -m ig_orchestrator audit-library [--lite] [--complete] [--md] [--csv] [--no-disk]`.
* Tests: `tests/library/test_audit.py`, `tests/gui/test_audit_dialog.py`.

### Modificado

* `cli/main.py`, `gui/chrome/menubar.py`, `gui/shell/app.py`, `gui/locales/{es,en}.json`, `README.md`, versión a 3.1.0.
* `docs/feat-uc3-1.md` movido a `tasks/done/v3/` (con los resultados medidos).

### Correcciones (v3.1.1)

* Textos de la auditoría movidos a `gui/shared/locales/{es,en}.json` (los de `gui/locales` no se cargan): el menú y el diálogo mostraban las claves.
* Rutas del diálogo siempre con separadores de Windows (`native_path_text`), también las leídas del ajuste y las del selector de archivos.

### Pruebas ejecutadas

* `python -m pytest`: 344 passed (342 antes de la corrección). Auditoría real (0,4 s): PATH_MISSING 15, OWNER_DUP 69, OWNER_MISMATCH 4, FOLDER_MISMATCH 1, ONLY_IN_APP 5, ONLY_IN_LITE 902, COMPLETE_STALE 394, LAST_MODIFIED_MIXED 1; `mtime` de las BD sin cambios.

## v3 (planificación) - Análisis y plan de mejoras

Fecha: 2026-10-11 · Rama: `v3/integration`

Solo documentación: no cambia código ni la versión de la app (sigue en v2.2.0).

### Creado

* `docs/v3-status.md` - Estado actual de la app, `sc1` (GenerateDirMap), `sc2` (ManualRenameFiles), las bases de datos (`bdapp`, `accounts_lite`, `accounts_complete`) y los procesos manuales, con mediciones reales.
* `docs/feat-uc3-1.md`, `feat-uc4-2.md`, `feat-uc1-3.md`, `feat-uc2-4.md`, `feat-problem1-5.md`, `feat-uc4-6.md`, `feat-problem1-7.md`, `feat-uc3-8.md`, `feat-uc1-9.md`, `feat-uc5-10.md`, `feat-uc6-11.md`, `feat-uc2-12.md` - Una propuesta independiente por mejora (sufijo = dificultad 1–12).
* `docs/plan-v3-features.md` - Orden de ejecución, dependencias, puntos de decisión y retirada gradual de los scripts.

### Modificado

* `CLAUDE.md` - Referencias a los nuevos documentos.
* Revisión 2026-10-11 (decisiones del usuario): `accounts_complete` como fuente principal e índice de renombrado importado en el feat 3, BD única reestructurable, registro de instancias (feat 2), estado final explícito. Afecta a `v3-status.md`, `plan-v3-features.md` y `feat-uc1-3/uc4-2/uc4-6/uc3-8/uc1-9/uc5-10`.

### Pruebas ejecutadas

* No aplica (sin cambios de código). Los datos citados se midieron en solo lectura sobre `orchestrator_gui.sqlite`, `accounts_lite.sqlite` y `accounts_complete.sqlite`.

## v2.2.0 - GUI UX Improvements (En desarrollo)

Fecha: 2026-10-06

### Estado
✅ **100% COMPLETADO** - Listo para testing manual y merge.

### Cambios implementados:

### Creado

* `generate_stories_icon.py` - Script para generar icono stories.png (24x24, círculo con marca)
* `src/ig_orchestrator/gui/shared/static/icons/stories.png` - Icono para botón Stories en toolbar

### Modificado

* `src/ig_orchestrator/gui/chrome/menubar.py`:
  - Eliminada entrada duplicada "Organize stories…"

* `src/ig_orchestrator/gui/editor/panel.py`:
  - Agregados botones paste/clear para Owner Id, First Post Date, Path
  - Implementados handlers: _paste_owner_id, _clear_owner_id, _paste_start_init_date, _clear_start_init_date, _paste_destination_path, _clear_destination_path
  - Aplicado bind_edit_context_menu a los 3 campos nuevos
  - Ajustados anchos: Owner Id (18), First Post Date (14), Path (40)
  - Corregido layout: url_actions frame usa rowspan=2 para posición constante

* `src/ig_orchestrator/gui/batch_accounts/panel.py`:
  - Agregado botón paste en filtro de búsqueda de cuentas
  - Limitado ancho del filtro a 30 caracteres
  - Implementado handler _paste_batch_filter

* `src/ig_orchestrator/gui/shared/log_window.py`:
  - Agregados filtros por nivel (Warning, Error)
  - Implementada colorización de logs (warning:#b58900, error:red)
  - Agregados botones en barra inferior: Clear, Warning, Error, Close
  - Aplicado bind_escape_close para cerrar con Escape
  - Implementado renderizado dinámico del buffer según filtro

* `src/ig_orchestrator/gui/shared/helpers.py`:
  - Agregada función `bind_escape_close(window, on_close=None)` para cerrar modales con Esc
  - Agregada función `classify_log_level(line)` para detectar WARNING/ERROR en logs

* `src/ig_orchestrator/gui/shared/icons.py`:
  - Registrado icono "stories" en _ICON_FILES

* `src/ig_orchestrator/gui/shell/app.py`:
  - Agregado botón stories_button en toolbar (columna 8, después de rename_manual)
  - Ajustadas columnas de batch_name_entry y date (8→9→10→11)

* `src/ig_orchestrator/gui/editor/panel.py` (Bugs arreglados):
  - **Bug #1**: Botón "Save / update batch" no se habilitaba con 2+ cuentas. Agregada llamada a `_update_batch_context()` en `_upsert_account()` para recalcular estado de botones tras agregar cuentas.
  - **Bug #2**: Al marcar "Update", los campos "Paste first post date" y "Clear date" se ocultaban pero dejaban espacio vacío. Ahora el campo Path se reposiciona de row 2 a row 1 cuando está en modo Update, eliminando el espacio hueco y manteniendo el layout compacto.
  - Actualizada columnconfigure para weight=1 en columna 11

* `src/ig_orchestrator/gui/batches/dialog.py`:
  - Importado bind_escape_close
  - Aplicado bind_escape_close a diálogo de lotes

* `src/ig_orchestrator/gui/settings/dialog.py`:
  - Importado bind_escape_close
  - Aplicado bind_escape_close a diálogo de configuración con callback _on_cancel

* `src/ig_orchestrator/gui/shared/locales/es.json`:
  - Nuevas claves i18n: label.owner_id, label.first_post_date, label.path, label.catalog_frame
  - Nuevas claves tooltips: tooltip.paste_owner_id, tooltip.clear_owner_id, tooltip.paste_first_post_date, tooltip.clear_first_post_date, tooltip.paste_path, tooltip.clear_path, tooltip.paste_batch_filter
  - Nuevas claves log: log.warning, log.error, log.close

* `src/ig_orchestrator/gui/shared/locales/en.json`:
  - Nuevas claves i18n equivalentes en inglés

### Tests ejecutados

* `tests/gui/test_v2_2_helpers.py` - 11 tests para:
  - `classify_log_level()`: WARNING, ERROR, CRITICAL, NORMAL, INFO
  - `compute_toolbar_state()`: history mode, running batch, account count, rename ready, stories always enabled
  - Todos los tests pasando ✅

* Suite completa: `python -m pytest tests/gui/ -q`
  - 147 tests passing
  - Incluye test update para el nuevo layout (url_actions rowspan=2)

### Notas de implementación

* Función `compute_toolbar_state()` en `shared/helpers.py` es pura y fully testable
* Integración en `chrome/toolbar.py` y `chrome/statusbar.py` lista para implementar cuando se requiera
* Log filtering y colores completamente funcionales en `shared/log_window.py`
* Todos los modales cierran con Escape
* Editor con paste/clear en los 3 nuevos campos
* Toolbar con botón Stories siempre habilitado

### Próximos pasos

- Manual testing: `python -m ig_orchestrator gui`
- Merge PR a master
- Tag v2.2.0

- Rama: v2/gui-ux-v2.2
- Los cambios del editor y log_window mejoran la UX sin cambiar APIs
- El icono stories.png fue generado con Python + zlib (PNG manual)

## v2.1.6 - Stories Inbox Modal Restaurado

Fecha: 2026-10-04

### Creado

* `src/ig_orchestrator/filesystem/story_inbox.py` - Lógica de movimiento de archivos de stories:
  - Función `username_from_story_filename()` - Extrae username del nombre de archivo
  - Función `list_inbox_media()` - Lista archivos de media en la carpeta inbox
  - Función `organize_story_inbox()` - Mueve archivos identificando por username
  - Función `summarize_results()` - Cuenta archivos movidos y errores
  - Clases: `StoryInboxStatus`, `StoryInboxResult`, `StoryInboxError`

* `src/ig_orchestrator/gui/stories/` - Módulo GUI para Stories Inbox:
  - `dialog.py` - `StoriesInboxMixin` con métodos para abrir modal y ejecutar
  - `settings.py` - Funciones para cargar/guardar rutas en `app_settings`
  - `__init__.py` - Exporta mixin
  - `MODULE.md` - Documentación del módulo

* Tests:
  - `tests/gui/test_stories_dialog.py` - Tests de configuración
  - `tests/filesystem/test_story_inbox.py` - Tests de movimiento de archivos

### Modificado

* `src/ig_orchestrator/gui/chrome/menubar.py`:
  - Agregado comando `menu.batch.pause` (pausar/reanudar en menú)
  - Agregado comando `menu.batch.stories` (organizar stories en menú)
  - Separator antes y después de "Organizar Stories"

* `src/ig_orchestrator/gui/shell/app.py`:
  - Agregada importación de `StoriesInboxMixin`
  - Agregado `StoriesInboxMixin` en herencia de clase `InstagramOrchestratorApp`

* `src/ig_orchestrator/gui/shared/locales/es.json`:
  - Nuevas claves: `menu.batch.pause`, `menu.batch.stories`
  - Nuevas claves stories.* (15 strings) para UI y mensajes

* `src/ig_orchestrator/gui/shared/locales/en.json`:
  - Nuevas claves: `menu.batch.pause`, `menu.batch.stories`
  - Nuevas claves stories.* (15 strings) para UI y mensajes

### Pruebas ejecutadas

* `python -m py_compile` en story_inbox.py, dialog.py, settings.py (todo OK)
* `pytest tests/filesystem/test_story_inbox.py` - Todos los tests pasan:
  - username_from_story_filename()
  - organize_story_inbox() moves files correctly
  - organize_story_inbox() reports missing username and path
  - organize_story_inbox() does not overwrite
  - organize_story_inbox() requires paths
  - organize_story_inbox() requires accounts_dir table
* `pytest tests/gui/test_stories_dialog.py` - Test de settings pass

### Comportamiento

1. Menú **Batch** ahora tiene:
   - Execute
   - Stop
   - Pause (toggle pause/resume)
   - ---
   - Organize Stories (nuevo)
   - ---
   - Rename
   - Manual Rename

2. Click en "Organize Stories" abre modal con:
   - Campo para ruta inbox (con Browse)
   - Campo para ruta BD de cuentas (con Browse)
   - Área de log para resultados
   - Botones: Save (guarda rutas), Run (ejecuta), Close

3. Flujo de uso:
   - Usuario configura rutas (se guardan en app_settings)
   - Click Run ejecuta `organize_story_inbox()`
   - Cada archivo se mueve de `inbox_path` a `{account_path}/story/`
   - Username se extrae del nombre de archivo (formato: `{username}-...`)
   - Log muestra resultado: MOVED, USERNAME_NOT_FOUND, DESTINATION_EXISTS, etc.

## v2.1.5 - Nombre de Batch por Defecto con Timestamp

Fecha: 2026-10-03

### Creado

* Nueva función `_generate_default_batch_name()` en helpers.py:
  - Genera nombre de batch con timestamp actual
  - Formato: `descargas_YYYY_MM_DD_HH_MM_SS`
  - Garantiza nombre único para cada invocación (precisión a segundo)

### Modificado

* `src/ig_orchestrator/gui/shared/helpers.py`:
  - Agregada función `_generate_default_batch_name()` 
  - Exportada en `__all__`

* `src/ig_orchestrator/gui/shell/app.py`:
  - Línea 243-245: Inicialización de `batch_name_var` cambió de usar último batch ejecutado a generar nombre por defecto con timestamp
  - Agregada importación de `_generate_default_batch_name`

* `src/ig_orchestrator/gui/run/controller.py`:
  - Método `_start_new_batch()` línea 138: cambió a usar `_generate_default_batch_name()` en lugar de `_suggest_batch_name()`
  - Agregada importación de `_generate_default_batch_name`

### Pruebas ejecutadas

* `python -m py_compile` en helpers.py, app.py, controller.py (todo OK)
* Test unitario de `_generate_default_batch_name()`:
  - Verifica formato correcto: descargas_YYYY_MM_DD_HH_MM_SS
  - Verifica nombres diferentes en invocaciones separadas (1 segundo)
  - Todos los tests pasaron

### Comportamiento

1. Al iniciar la app: nombre es `descargas_YYYY_MM_DD_HH_MM_SS` (timestamp actual)
2. Cada vez que se abre la app: se genera nuevo nombre con timestamp diferente
3. Click en "New Batch": genera nuevo nombre con timestamp actual
4. Usuario puede editar nombre manualmente si lo desea
5. Nombre se persiste en SQLite cuando se ejecuta batch

## v2.1.4 - Botón Pause/Resume en Ventana Principal

Fecha: 2026-10-03

### Creado

* Botón Pause/Resume en toolbar junto a botones Run/Stop
  - Ícono pause.png (dos barras verticales) para estado pausa
  - Usa play icon para estado resume
  - Botón deshabilitado cuando no hay batch en ejecución
  - Botón habilitado solo cuando hay un batch ejecutándose
  - Muestra "Pause" (ícono ⏸) cuando batch está ejecutándose
  - Muestra "Resume" (ícono ▶) cuando batch está pausado
  - Tooltip dinámico que cambia con el estado

* Funcionalidad de toggle pause/resume:
  - Click en botón pausa el batch actual sin cerrarlo
  - Click nuevamente reanuda desde donde se pausó
  - Estado sincronizado entre ventana principal y "Batches / runs"
  - Logs muestran "Cola pausada" / "Cola reanudada"

### Modificado

* `src/ig_orchestrator/gui/shared/icons.py`:
  - Agregado "pause": "pause.png" a `_ICON_FILES`

* `src/ig_orchestrator/gui/shell/app.py`:
  - `_build_widgets()`: agregado botón `pause_button` entre execute y cancel
  - Actualización de grid positions para reflejar nueva columna
  - `_restore_open_queue()`: sincroniza estado pause button si queue está pausada

* `src/ig_orchestrator/gui/run/controller.py`:
  - `_toggle_pause_resume()`: método que detecta estado actual y alterna entre pause/resume
  - `_pause_batch()`: pausa la cola actual y actualiza UI
  - `_resume_batch()`: reanuda la cola pausada y actualiza UI

* `src/ig_orchestrator/gui/chrome/statusbar.py`:
  - `_set_process_running()`: habilita/deshabilita pause button según estado de ejecución

* `src/ig_orchestrator/gui/static/icons/pause.png`: nuevo ícono pause (32x32)

* `src/ig_orchestrator/gui/shared/locales/es.json` y `en.json`:
  - Nuevas claves: `tooltip.pause`, `tooltip.resume`, `warning`, `error`

### Pruebas ejecutadas

* `python -m py_compile` en archivos modificados (todo OK)
* Verificación manual (GUI):
  - Crear batch con 10+ URLs
  - Click en "Run" → comienza ejecución
  - Esperar a que descargue 2-3 URLs
  - Click en botón Pause → verifica que tooltip cambió a "Resume"
  - Verifica que logs muestran "Cola pausada"
  - Click en botón Resume → verifica que tooltip cambió a "Pause"
  - Verifica que logs muestran "Cola reanudada"
  - Verificar que descargas continúan desde donde se pausaron

## v2.1.3 - Copiar URLs al Portapapeles en Panel de Errores

Fecha: 2026-10-03

### Creado

* Funcionalidad de copia de URLs en modal de "URLs completadas/reintentos/fallidas":
  - Botón "Copiar" en frame de acciones para copiar URL seleccionada
  - Botón "Copiar todas" para copiar todas las URLs (una por línea)
  - Context menu (click derecho) en URLs con opciones "Copiar", "Abrir en Chrome" y "Copiar todas"
  - Atajo Ctrl+C para copiar URL seleccionada
  - Notificación visual temporal "¡Copiado!" en verde al copiar

### Modificado

* `src/ig_orchestrator/gui/batch_accounts/problem_urls.py`:
  - `_open_account_problem_urls()`: agregadas funciones `copy_to_clipboard()`, `_show_copied_notification()`,
    `copy_selected_url()`, `copy_all_urls()`, `show_context_menu()`, `on_ctrl_c()`
  - Frame de acciones: nuevos botones "Copiar" y "Copiar todas"
  - Tree binding: `<Button-3>` para context menu, `<Control-c>` para Ctrl+C
* `src/ig_orchestrator/gui/shared/locales/es.json` y `en.json`: nuevas claves
  `problem_urls.copy`, `problem_urls.open_chrome`, `problem_urls.copy_all`,
  `problem_urls.copied`, `problem_urls.copy_failed`

### Pruebas ejecutadas

* `python -m pytest -q` (suite completa)
* Verificación manual en GUI: 
  - Crear batch con URLs que generen errores
  - Abrir modal de URLs fallidas/reintentos
  - Click en botón "Copiar" → verifica portapapeles
  - Click derecho en URL → verifica context menu
  - Ctrl+C en URL seleccionada → verifica copia
  - Botón "Copiar todas" → verifica copia de todas

## v2.1.2 - Settings Modal con Pestañas

Fecha: 2026-10-03

### Creado

* `SettingsDialogWithTabs` clase para refactorizar modal de settings con interfaz por tabs.
* 5 pestañas: General (idioma), Interfaz (posición ventana), Procesamiento (stories first, limpiar ficheros), 
  Catálogo (colores) y Notificaciones (avisos Telegram, test, errores).
* Botones "Guardar" y "Cancelar" en lugar de guardado automático.
* Nuevas claves de i18n: `settings.save`, `settings.cancel`, `settings.tabs.*`.

### Modificado

* `src/ig_orchestrator/gui/settings/dialog.py`: refactorización completa de `_open_settings()` en
  `SettingsDialogWithTabs`, mixin `SettingsDialogMixin` ahora usa la nueva clase.
* `src/ig_orchestrator/gui/shared/locales/es.json` y `en.json`: nuevas claves de traducción para
  botones y nombres de tabs.
* Comportamiento: cambios se aplican solo al presionar "Guardar"; "Cancelar" descarta cambios.
* Idioma: al cambiar, la app se reinicia automáticamente (comportamiento previo conservado).

### Pruebas ejecutadas

* `python -m pytest -q tests/gui/` (suite de GUI)
* `python -m pytest -q` (suite completa)
* Verificación manual en GUI con `python -m ig_orchestrator gui`

## v2.1.1 - Posicionamiento Configurable de Ventanas

Fecha: 2026-10-03

### Creado

* Función `center_modal_on_parent()` en `gui/shared/helpers.py` para centrar modales en pantalla o ventana padre
* Configuración de posición de ventana principal: izquierda, centro, derecha

### Modificado

* `src/ig_orchestrator/gui/shared/helpers.py`:
  - Modificada `_half_screen_geometry()` para aceptar parámetro `position`
  - Agregada función `center_modal_on_parent()` para centrar diálogos modales
  - Cálculo de geometría por posición: left (x=0), center (x=screen_width//2), right (x=screen_width-width)

* `src/ig_orchestrator/gui/shell/app.py`:
  - Lee posición de ventana desde `app_settings` (SQLite) al iniciar
  - Pasa posición a `_half_screen_geometry()`

* `src/ig_orchestrator/gui/batch_accounts/problem_urls.py`:
  - Agregada llamada a `center_modal_on_parent()` antes de mostrar modal de URLs problemáticas

* `src/ig_orchestrator/gui/batches/dialog.py`:
  - Agregada llamada a `center_modal_on_parent()` antes de mostrar modal de lotes

* `src/ig_orchestrator/gui/shared/locales/{en,es}.json`:
  - Nuevas claves i18n:
    - `settings.window_position` — Título de configuración
    - `settings.window_position_left` — Opción izquierda
    - `settings.window_position_center` — Opción centro
    - `settings.window_position_right` — Opción derecha
    - `settings.save_window_position` — Botón guardar

* `src/ig_orchestrator/gui/settings/dialog.py`:
  - Agregado control de selección de posición de ventana en pestaña "Interface"

### Pruebas ejecutadas

* `python -m pytest -q` (suite completa)
* `python -m compileall -q src tests`

## v2.1.0 - GUI v2.1 Editor Flags, Priority, Catalog Paste, Rename Tones y Stories Inbox

Fecha: 2026-09-13

Rama: `v2/gui-ux-stories`. Plan: `tasks/done/Tarea_v2_1_GUI_ux.md`.

### Creado

* `tasks/done/Tarea_v2_1_GUI_ux.md`
* `src/ig_orchestrator/gui/draft/priority.py`
* `src/ig_orchestrator/filesystem/story_inbox.py`
* `src/ig_orchestrator/gui/stories/` (`dialog.py`, `settings.py`, `MODULE.md`)
* `tests/gui/test_priority.py`, `tests/gui/test_stories_dialog.py`,
  `tests/filesystem/test_story_inbox.py`

### Modificado

* Editor: Stories / New account / Update se resetean cuando cambia la
  identidad del username (normalizado: strip, quitar `@`, casefold).
  Catálogo, pegar Username, combobox y limpiar Username disparan el
  reset. Cargar una fila del lote hidrata los checks de esa cuenta.
* `normalize_username` público en `gui/draft/service.py`.
* Editor: check **Priority** al lado de Update. Rank 1 exclusivo: la
  cuenta queda primera en el lote y cualquier otra con el mismo rank
  pierde la prioridad. `AccountDraft.priority` y columna
  `batch_accounts.priority` (default 0) dejan sitio a ranks 2, 3…
  Columna **Prio** en la tabla. El sort legado (solo-stories, menos
  URLs) se aplica solo a las cuentas sin rank.
* Catálogo: botón pegar (icono portapapeles) a la izquierda del ❌.
  Pegar (botón, menú, Ctrl+V) selecciona el username si existe y lo
  escribe en el editor.
* Barra de estado: `tk.Button` con colores de rename — azul mientras
  corre, verde éxito, amarillo incompleto (leftovers), rojo error.
* Botón **Stories** (toolbar, a la derecha de Renombrar manual) y menú
  `Lote → Organizar stories…`: modal con Ruta Stories y Ruta BD
  (recordadas en `app_settings`). Mueve media `{username}-…` a
  `{accounts_dir.path}\story`. Errores por fichero: username ausente,
  no está en la BD, path vacío, carpeta inexistente, destino ocupado.

### Pruebas ejecutadas

* `python -m pytest -q tests/gui/test_editor.py tests/gui/test_catalog.py`
* `python -m pytest -q tests/gui/test_priority.py tests/gui/test_batch_accounts.py`
* `python -m pytest -q tests/gui/test_catalog.py tests/gui/test_rename.py`
* `python -m pytest -q tests/filesystem/test_story_inbox.py tests/gui/test_stories_dialog.py`
* `python -m pytest -q` → 321 passed

## v2.0.0 - GUI, sqlite v2 y aviso Telegram

Fecha: 2026-09-11

### Creado

* `docs/modularizacion_v2.md` y `tasks/Tarea_v2_modularize.md`.
* Paquetes GUI: `gui/shell`, `chrome`, `catalog`, `editor`,
  `batch_accounts`, `run`, `batches`, `queue`, `settings`, `draft`,
  `shared` (cada uno con `MODULE.md`).
* Persistencia v2 partida: `db/v2/adapters/`, `db/v2/catalog/`,
  `db/v1/schema.sql`, `db/v2/schema.sql`.
* Tests agrupados en `tests/gui`, `db`, `orchestration`, `telegram`,
  `input`, `filesystem`, `reports`.
* `src/ig_orchestrator/cli/main.py` (entry CLI; `main.py` es shim).
* `src/ig_orchestrator/orchestration/processing_policy.py` (alcance
  stories/resto, orden de barridas, setting `processing.stories_first`).
* `tasks/Tarea_v2_stories_first.md`.
* `tests/test_processing_policy.py`.
* `src/ig_orchestrator/db/schema_v2.sql` con diccionarios de estados/tipos,
  `bot_errors`, `path_roots`, catálogo, lotes, URLs y ficheros relativos.
* `src/ig_orchestrator/db/gui_migrations.py` (`user_version = 100`).
* `src/ig_orchestrator/db/catalog_importer.py` (solo catálogo, ids conservados).
* `src/ig_orchestrator/db/gui_catalog_repository.py`, `gui_adapters.py`,
  `lookups.py`, `schema_mode.py`, `compat_views_v2.sql`.
* `src/ig_orchestrator/input/gui_batch_creation.py` (inserts en una transacción).
* `tests/test_gui_database.py`, `tests/test_catalog_importer.py`,
  `tests/test_gui_repositories.py`, `tests/test_gui_theme.py`,
  `tests/test_log_window.py`.
* `tasks/Tarea_v2_D1.md` … `Tarea_v2_D6.md`.
* `tasks/Tarea_v2_0_0_release.md` (PR a `master` + tag `v2.0.0`, pendiente
  de validación).
* `tasks/Tarea_v2_GUI_batch_ux.md`.
* `tasks/Tarea_v2_GUI_editor_clipboard.md`.
* `src/ig_orchestrator/gui/text_edit.py`.
* `src/ig_orchestrator/gui/static/icons/clipboard_black.png`.
* `tests/test_text_edit.py`.
* Copia local `data/old/orchestrator.v1.31.0.sqlite` (no se commitea).

### Modificado

* Modularización sin cambio de comportamiento: `gui/app.py` (~3900 líneas)
  pasa a mixins por panel; servicios GUI y `gui_adapters.py` se trocean;
  rutas viejas quedan como shims de reexport.
* Pegar/Agregar no fallaba por `NameError` en el mixin del editor
  (`batch_username_matches_filter` no se importaba). El mixin de
  renombrado importa `MANUAL_RENAME_SCRIPT` y `NewAccountRenameParameters`.
* Procesamiento de lote en dos barridas cuando `processing.stories_first`
  está activo (default): primero todos los jobs `STORY` del lote (cuentas
  solo-stories y después mixtas), cuentas mixtas → `INCOMPLETE`, segunda
  barrida para reels/posts/highlights. Un check en Configuración restaura
  el modo legado (cuenta entera y siguiente).
* Estado de cuenta `INCOMPLETE` (lookup GUI id 6) y reanudable.
* `AccountOrchestrator.process_account(..., scope=)` limita jobs y reintentos.
* Dentro de una cuenta, cualquier URL `STORY` (generada o de entrada) va
  antes que el resto.
* Ventana de log: cerrar la oculta (`withdraw`) en vez de destruir el
  `Text`; `append` ignora widgets ya destruidos. Evita
  `TclError: invalid command name ".!toplevel...!text"` al pulsar
  Renombrar después de cerrar el log.
* Tema GUI: `option_add("*Font")` usa `{Segoe UI} 10`. Sin llaves Tk
  interpretaba `UI` como tamaño y `tk.Menu` fallaba al abrir `ejecutar_gui.bat`.
* `connect()` usa WAL + `synchronous=NORMAL`.
* Setting opcional `SQLITE_GUI_DB_PATH` (default `data\orchestrator_gui.sqlite`).
* Repositorios v1 despachan a adaptadores v2 si `user_version >= 100`.
* `create_batch` / `save_batch_draft` en esquema GUI usan `executemany`.
* La GUI arranca contra `orchestrator_gui.sqlite`, importa el catálogo v1
  en solo lectura y lanza `run_continue` con `SQLITE_DB_PATH` apuntando al
  fichero GUI. El diálogo Lotes no se rediseña (vistas de compatibilidad).
* GUI: menú, i18n es/en, tema claro, toolbar de iconos, Start date de solo
  lectura, sin Dry-run, editor compacto, barra de estado + log en ventana,
  Renombrar/Detener en la toolbar. Configuración: idioma (reinicia) y vaciar
  ficheros descargados. `finish_batch` limpia `downloaded_files` si retention
  es `on_complete`.
* Catálogo lista/árbol (`G:\4K Stogram\…` + username hoja). Colores
  configurables con paleta. Orden A↔Z visual en cuentas del lote y URLs.
* Aviso Telegram a `me` u otro chat al terminar un lote y si un error del
  bot está marcado; plantilla y destino en Configuración.
* `.env.example` y `Agents.md` documentan el fichero GUI y el rollback a
  `v1.31.0`.
* Catálogo en árbol: al buscar un username, esa cuenta queda seleccionada
  (y visible) entre los peers de carpeta. Tras Agregar/Actualizar, el
  Username del editor se limpia también en vista árbol; la selección
  programática del árbol no recarga el editor.
* Cuentas del lote: buscador por username, contador `Cuentas: N` (y
  `visible / total` si hay filtro), columna Stories con ✅/❌, y al agregar
  se hace `focus`+`see` de la fila nueva sin seleccionarla (el editor no
  se rellena).
* Editor: `Agregar/Actualizar` a la altura de Username; `Pegar/Agregar`,
  `Pegar`, `Normalizar` y `Limpiar editor` apilados a la altura de URLs.
  Junto al combobox Username: icono compacto `clipboard_black.png` (pega
  el portapapeles) y ❌ (limpia solo Username), mismo tamaño que el
  buscador del catálogo y el de cuentas del lote.
* Click derecho en Lote, buscador del catálogo, Username, URLs y buscador
  del lote: menú Cortar / Copiar / Pegar / Eliminar / Seleccionar todo
  (i18n). No se usa el menú nativo de Windows para que sv-ttk y `tk.Text`
  se comporten igual y el idioma coincida con la GUI.
* Cola zombi: una secuencia `AWAITING_RENAME` sin lotes activos (todos
  `REMOVED`/`SKIPPED`) se cancela al abrirla y ya no secuestra el botón
  **Renombrar** de un lote suelto. Causa del error
  «No hay lotes para armar el comando de renombrado» con
  `descargas_2026_08_31_amber` (el lote en sí estaba correcto).
* Renombrar un lote desde Lotes usa ese lote, no la cola abierta.
* Un lote independiente solo avanza la cola si es el ítem `RUNNING`.
* **Quitar de cola** funciona con ítems `PENDING` y `COMPLETED` (no con
  `RUNNING`). Si la secuencia queda vacía, pasa a `CANCELLED`.
* `Finalizar sin renombrar`, `Ejecutado en otra instancia` y `Borrar lote`
  desenganchan el lote de la secuencia abierta. El ítem desaparece; si no
  queda nadie, la cola se cierra.
* Guardar lote muestra el error de nombre duplicado / `IntegrityError`
  en vez de un traceback.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_text_edit.py tests/test_gui_theme.py tests/test_i18n.py tests/test_gui_services.py`
* `python -m pytest -q tests/test_log_window.py tests/test_gui_theme.py`
* `python -m pytest -q tests/test_catalog_tree.py tests/test_notify_service.py tests/test_i18n.py tests/test_gui_services.py`
* `python -m pytest -q tests/test_gui_services.py -k "catalog_focus or filter_batch or stories_cell"`
* `python -m pytest -q tests/test_i18n.py`
* `python -m pytest -q tests/test_gui_services.py -k "queue or rename or elsewhere or detach or zombie or reactivat"`
* `python -m pytest -q`
* Modularización v2: `python -m pytest -q` → 294 passed
* `python -m pytest -q tests/gui/test_editor.py tests/gui/test_rename.py`
* Release v2.0.0: `python -m pytest -q` → 296 passed

## v1.31.0 - GUI: cola de lotes y rename combinado

Fecha: 2026-08-15

### Creado

* `tasks/Tarea_GUI_03.md`.
* `src/ig_orchestrator/gui/batch_queue_service.py`.
* Tablas `batch_run_queues` y `batch_run_queue_items`.

### Modificado

* Modal **Lotes / ejecuciones** deja de ser modal; pestaña Activos con
  selección múltiple y panel **Cola de ejecución**.
* Se pueden encadenar 2+ lotes, reordenar, quitar pendientes en caliente y
  renombrar juntos (parámetros unidos, `--move-renamed`).
* La cola persiste en SQLite para ejecutar en una instancia y renombrar en otra.
* Versión `1.31.0`.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_gui_services.py -k "queue or rename or catalog"`
* `python -m pytest -q tests/test_gui_services.py`
* `python -m pytest -q`

## v1.30.0 - GUI: catálogo, historial de un día

Fecha: 2026-08-15

### Creado

* `list_usernames_active_on_date` en `account_catalog_service.py`.

### Modificado

* Cuentas agregadas a un lote o descargadas hoy se pintan en amarillo claro
  (`#fff59d`) al iniciar la app y en cada refresh del catálogo.
* Prioridad de color: disabled > lote actual > hoy > inactivo > favorito.
* Dry-run no cuenta como descarga.
* Versión `1.30.0`.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_gui_services.py -k "catalog or today or active_on_date"`

## v1.29.0 - GUI: Renombrar activo si quedan carpetas

Fecha: 2026-08-15

### Creado

* `src/ig_orchestrator/gui/rename_folder_status.py`.

### Modificado

* Tras Renombrar se inspecciona `WORKING_FOLDER`. Si quedan subcarpetas, el
  lote no pasa a `COMPLETED` y el botón sigue activo. La llamada conserva
  `--move-renamed`.
* `__version__` alineado con `pyproject.toml`.
* Versión `1.29.0`.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_gui_services.py -k "unmoved or decide_rename or move-renamed or move_renamed"`

## v1.28.2 - Patch - GUI: pestaña Históricos y solo lectura

Fecha: 2026-08-11

### Creado

* `tasks/Patch_v1.28.2.md`.
* `list_historical_batches` para lotes `COMPLETED`.
* Modo `history_readonly` en la GUI principal.

### Modificado

* Modal **Lotes / ejecuciones** con pestañas **Activos** e **Históricos**
  (carga lazy del histórico).
* Abrir histórico: inspección de cuentas/URLs/carpetas sin editar ni ejecutar.
* Docs alineados; versión `1.28.2`.

### Resumen

Los lotes cerrados ya no desaparecen del alcance operativo: se consultan en
Históricos y se abren en solo lectura.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_gui_services.py -k historical`
* `python -m pytest -q tests/test_gui_services.py`
* `python -m pytest -q`

## v1.28.1 - Patch - GUI: checkbox Update y catálogo ownerId/path

Fecha: 2026-08-11

### Creado

* `tasks/Patch_v1.28.1.md`.
* `AccountDraft.is_catalog_update` y validación `validate_catalog_update_details`.
* `AccountHistoryRepository.update_identity_and_path` (id+path sin tocar field2).
* `save_catalog_metadata_to_history` unifica New account y Update.

### Modificado

* Editor: checkbox **Update** junto a New account (mutuamente excluyentes).
* Registrar/export/import persisten `ownerId`+`path` sin `is_new_account`.
* Estado de preparación en tabla: `Catálogo` para cuentas Update.
* Docs alineados; versión `1.28.1`.

### Resumen

Cuentas ya presentes en la BBDD maestra se pueden registrar en el orquestador
con id y ruta sin pasar por el renombrador como cuenta nueva, y la metadata
sobrevive export/import y el ciclo multi-instancia.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_gui_services.py -k "catalog_update or rename_parameters or export_import"`
* `python -m pytest -q tests/test_gui_services.py`
* `python -m pytest -q`

## v1.28.0 - Patch - GUI: Abrir carpeta y Ver URLs completadas

Fecha: 2026-08-11

### Creado

* `tasks/Patch_v1.28.0.md` documenta el menú contextual ampliado.
* `resolve_account_download_folder` en `batch_resume_service.py`.
* `list_account_problem_urls(..., kind="completed")` para jobs `COMPLETED`.

### Modificado

* Menú contextual de `Cuentas del lote actual`:
  * **Ver URLs completadas…** (habilitado si hay jobs completados).
  * **Abrir carpeta** (habilitado si la cuenta está `COMPLETED`).
* Doble click en una cuenta Completada abre el listado de URLs completadas.
* Docs alineados (`README.md`, `PLAN.md`, `tasks/task-gui.md`).
* Versión `1.28.0`.

### Resumen

Durante un lote en ejecución, una cuenta ya terminada permite inspeccionar sus
URLs completadas y abrir su carpeta de descarga en el explorador.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_gui_services.py -k "problem_urls or download_folder"`
* `python -m pytest -q tests/test_gui_services.py`
* `python -m pytest -q`

## v1.27.2 - Patch - Catálogo: cuenta exacta primero en el grupo de carpeta

Fecha: 2026-08-08

### Creado

* `tasks/Patch_v1.27.2.md` documenta el ajuste de orden del buscador.

### Modificado

* `filter_catalog_entries`: en match exacto con carpeta, la cuenta buscada
  aparece **primera** y el resto de peers de `field1` después (orden original).
* Docs alineados (`README.md`, `PLAN.md`, `tasks/task-gui.md`).
* Versión `1.27.2`.

### Resumen

Al buscar un username exacto en el catálogo, ya no hay que localizarlo a ojo
entre las hermanas de carpeta: queda siempre al inicio del listado filtrado.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_gui_services.py -k catalog_filter`
* `python -m pytest -q tests/test_package_smoke.py`

## v1.27.1 - Patch - GUI: carpeta en catálogo, URLs de lote, fallos y renombrado manual

Fecha: 2026-08-08

### Creado

* `tasks/Patch_v1.27.1.md` documenta los cuatro cambios de GUI.
* `filter_catalog_entries` en `account_catalog_service.py` (match exacto + peers de carpeta).
* `list_account_problem_urls` / `AccountProblemUrl` en `batch_resume_service.py`.
* `format_manual_rename_command_preview` y `format_command_for_shell` en `process_runner.py`.

### Modificado

* Buscador del catálogo: si el texto coincide exactamente con un username y
  tiene `field1`/`destination_path`, muestra todas las cuentas de esa carpeta.
* Diálogo `Lotes guardados y ejecuciones pendientes`: columna **URLs** con el
  total de `url_jobs` de origen `INPUT_URL` del lote.
* `PendingBatchSummary.url_count` en listados de lotes gestionados y pendientes.
* Durante/tras la ejecución, doble click o menú contextual en cuentas
  `Reintento` / `Fallida` abre una modal no bloqueante con las URLs afectadas;
  doble click en una fila abre Chrome.
* Botón **Renombrar Manual** (siempre habilitado) muestra el comando completo
  del script de renombrado con parámetros y permite copiarlo sin ejecutarlo.
* Tests de GUI actualizados.
* Versión `1.27.1`.

### Resumen

La GUI facilita localizar grupos de carpeta en el catálogo, ver el tamaño del
lote en URLs, inspeccionar fallos/reintentos en vivo y copiar el comando de
renombrado para ejecución manual.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_gui_services.py`
* `python -m pytest -q`
* `python -m compileall -q src tests`

## v1.27.0 - Lotes: export/import y ciclo POR RENOMBRAR

Fecha: 2026-08-05

### Creado

* `src/ig_orchestrator/gui/batch_transfer_service.py` exporta e importa lotes
  en JSON portable (`ig_orchestrator.batch_export`).
* `tasks/Patch_v1.27.0.md` documenta el estado `AWAITING_RENAME`, el dialogo
  ampliado y el flujo multi-instancia.

### Modificado

* `InputBatchStatus` incorpora `AWAITING_RENAME` (descargas cerradas; falta
  renombrar o finalizar).
* El batch orchestrator, al completar todas las cuentas, deja el lote en
  `AWAITING_RENAME` en vez de `COMPLETED`.
* `batch_resume_service`: listados incluyen POR RENOMBRAR; `mark_batch_executed_elsewhere`,
  `is_batch_ready_for_rename` y finalizacion manual alineados al nuevo ciclo.
* Dialogo `Lotes / ejecuciones`: Exportar, Importar, Ejecutado en otra
  instancia, Renombrar, Finalizar sin renombrar.
* Tras renombrar con exito el lote pasa a `COMPLETED`.
* Tests de GUI, transfer y orchestrator actualizados.
* Version `1.27.0`.

### Resumen

Se puede llevar un lote a otra maquina (export/import), marcarlo como
ejecutado en otra instancia y, en cualquier caso, renombrar o cerrar el lote
sin perderlo en un limbo `COMPLETED` prematuro.

### Pruebas ejecutadas

* `python -m pytest -q tests\test_gui_services.py tests\test_batch_orchestrator.py tests\test_package_smoke.py`.
* `python -m pytest -q`.
* `python -m compileall -q src tests`.

## v1.26.16 - Patch - Media not found 1 reintento y Detener proceso

Fecha: 2026-08-05

### Creado

* `tasks/Patch_v1.26.16.md` documenta el tope de reintentos de
  `Media not found or unavailable` y el renombrado del boton de detencion.

### Modificado

* `src/ig_orchestrator/orchestration/retry_policy.py` limita ese error a
  **1 reintento** via `resolve_max_retries_for_error` /
  `last_error_type` en `calculate_retry_decision`.
* `src/ig_orchestrator/orchestration/account_orchestrator.py` pasa
  `job.last_error_type` a la decision de reintento.
* `src/ig_orchestrator/gui/app.py` cambia el label a `Detener proceso` y alinea
  mensajes de detencion/interrupcion.
* `tests/test_retry_policy.py` cubre el tope de un reintento y que otros
  errores no se capan.
* `Agents.md`, `README.md` y `tasks/task-gui.md` documentan el comportamiento.
* Version actualizada a `1.26.16`.

### Resumen

`Media not found or unavailable` deja de consumir todo el presupuesto de
`MAX_RETRIES`, y la GUI habla de detener el proceso para reanudar despues.

### Pruebas ejecutadas

* `python -m pytest -q tests\test_retry_policy.py tests\test_package_smoke.py`.
* `python -m pytest -q`.
* `python -m compileall -q src tests`.

## v1.26.15 - Patch - Lote actual: orden Username y Guardar seleccion

Fecha: 2026-08-05

### Creado

* `tasks/Patch_v1.26.15.md` documenta el orden por username, la seleccion
  multiple y el boton `Guardar selección`.

### Modificado

* `src/ig_orchestrator/gui/app.py` permite ordenar la tabla por `Username`
  (A-Z / Z-A), usa `selectmode=extended` y anade `Guardar selección` para
  persistir solo las filas elegidas como DRAFT, dejando el resto en mesa de
  trabajo sin ID de lote.
* `tests/test_gui_services.py` cubre helpers de orden y el guardado de
  seleccion con resto en memoria.
* `README.md` y `tasks/task-gui.md` describen el comportamiento.
* `pyproject.toml`, `src/ig_orchestrator/__init__.py` y las pruebas de smoke
  actualizan la version a `1.26.15`.

### Resumen

Desde la mesa de trabajo se puede reordenar el lote por nombre y partir
varias cuentas en lotes distintos sin vaciar a mano las que se quieren dejar
para despues.

### Pruebas ejecutadas

* `python -m pytest -q tests\test_gui_services.py tests\test_package_smoke.py`.
* `python -m pytest -q`.
* `python -m compileall -q src tests`.

## v1.26.14 - Patch - Editor: checkboxes juntos y foco al final de URLs

Fecha: 2026-08-05

### Creado

* `tasks/Patch_v1.26.14.md` documenta el layout de flags del editor y el caret
  al final tras pegar o normalizar URLs.

### Modificado

* `src/ig_orchestrator/gui/app.py` agrupa `Stories` y `New account` en un frame
  horizontal con checkboxes Tk (label clicable) y mueve el foco al final del
  textarea tras `Pegar` y `Normalizar`.
* `tests/test_gui_services.py` cubre el foco al final al pegar y normalizar.
* `README.md` y `tasks/task-gui.md` describen el comportamiento.
* `pyproject.toml`, `src/ig_orchestrator/__init__.py` y las pruebas de smoke
  actualizan la version a `1.26.14`.

### Resumen

Los flags del editor dejan de separarse en extremos y el listado de URLs
mantiene el caret al final al pegar o normalizar, sin tener que scrollear a
mano.

### Pruebas ejecutadas

* `python -m pytest -q tests\test_gui_services.py tests\test_package_smoke.py`.
* `python -m pytest -q`.
* `python -m compileall -q src tests`.

## v1.26.13 - Patch - Catalogo: highlight en lote, Activar, foco y filtro

Fecha: 2026-08-05

### Creado

* `tasks/Patch_v1.26.13.md` documenta el highlight temporal, `Activar`, la
  preservacion de foco y el boton de limpiar busqueda.

### Modificado

* `src/ig_orchestrator/gui/app.py` resalta en amarillo las cuentas del lote
  actual, anade `Activar` y el boton `❌` del filtro, y conserva seleccion y
  scroll al repintar el catalogo.
* `src/ig_orchestrator/gui/account_catalog_service.py` expone `enable` para
  reactivar cuentas `DISABLED` o `INACTIVE`.
* `tests/test_gui_services.py` cubre colores con `in_batch` y la reactivacion.
* `README.md` y `tasks/task-gui.md` describen el comportamiento.
* `pyproject.toml`, `src/ig_orchestrator/__init__.py` y las pruebas de smoke
  actualizan la version a `1.26.13`.

### Resumen

Al armar un lote se ve de un vistazo que cuentas ya estan en la tabla, se puede
reactivar un Delete, el catalogo no salta al usar el menu contextual y el
filtro se limpia con un boton compacto.

### Pruebas ejecutadas

* `python -m pytest -q tests\test_gui_services.py tests\test_package_smoke.py`.
* `python -m pytest -q`.
* `python -m compileall -q src tests`.

## v1.26.12 - Patch - Estados, favoritos y agrupacion del catalogo

Fecha: 2026-08-01

### Creado

* `tasks/Patch_v1.26.12.md` documenta los nuevos estados visuales, el orden por
  ruta y la reactivacion automatica.

### Modificado

* `account_history` incorpora `is_favorite` y el estado `INACTIVE` mediante una
  migracion compatible con bases existentes.
* El repositorio y el servicio de catalogo persisten favoritos e inactividad,
  muestran tambien las bajas logicas y ordenan las cuentas por categoria,
  `field1` y username.
* El menu contextual del GUI permite marcar una cuenta inactiva, agregar o
  quitar el tag favorito y mantiene `Delete` como baja logica.
* El orquestador reactiva cuentas inactivas cuando realmente empiezan a
  procesarse, sin hacerlo en dry-run.
* `README.md`, `PLAN.md` y `tasks/task-gui.md` describen el comportamiento.
* `pyproject.toml`, `src/ig_orchestrator/__init__.py` y las pruebas de smoke
  actualizan la version a `1.26.12`.

### Resumen

El catalogo diferencia visualmente las cuentas prioritarias, pausadas y dadas
de baja, conserva la clasificacion en SQLite y agrupa las cuentas activas por
su ruta historica.

### Pruebas ejecutadas

* `python -m pytest -q tests\test_gui_services.py tests\test_batch_orchestrator.py tests\test_db_repositories.py tests\test_package_smoke.py`.
* `python -m pytest -q`.
* `python -m compileall -q src tests`.
* `git diff --check`.

## v1.26.11 - Patch - Distribucion vertical del GUI

Fecha: 2026-07-26

### Creado

* `tasks/Patch_v1.26.11.md` documenta la nueva distribucion, el orden de las
  acciones, los scrollbars y la seleccion simple del catalogo.

### Modificado

* `src/ig_orchestrator/gui/app.py` mantiene el catalogo a la izquierda, apila
  el editor y el lote en la zona derecha, mueve todas las acciones del editor a
  una columna izquierda, agrega scroll visible a URLs y cambia el texto del
  checkbox a `Stories`.
* La seleccion simple del catalogo carga el username en el editor; el doble
  click conserva la apertura de Instagram.
* `README.md`, `PLAN.md` y `tasks/task-gui.md` describen la nueva interfaz.
* `pyproject.toml`, `src/ig_orchestrator/__init__.py` y
  `tests/test_package_smoke.py` actualizan la version a `1.26.11`.

### Resumen

La zona de trabajo aprovecha todo el ancho derecho para editar arriba y revisar
el lote abajo, con acciones alineadas y scrollbars visibles en las tres areas
solicitadas.

### Pruebas ejecutadas

* `python -m pytest -q tests\test_gui_services.py tests\test_package_smoke.py`
  (`56 passed`).
* `python -m pytest -q` (`196 passed`).
* `python -m compileall -q src tests`.
* Construccion temporal de la ventana Tkinter: orden de acciones correcto,
  etiqueta `Stories`, tres scrollbars visibles y paneles horizontal/vertical.
* `git diff --check`.

## v1.26.10 - Patch - Flujo de alta y dimensiones del GUI

Fecha: 2026-07-24

### Creado

* `tasks/Patch_v1.26.10.md` documenta la deseleccion del editor, el pegado
  rapido, los anchos adaptativos y el sonido de finalizacion.

### Modificado

* `src/ig_orchestrator/gui/app.py` agrega `Pegar/Agregar`, deselecciona la
  cuenta al limpiar, reordena y dimensiona las columnas, adapta el catalogo al
  username mas largo y reproduce el aviso sonoro al terminar un lote.
* `tests/test_gui_services.py` cubre el nuevo comportamiento y los calculos de
  presentacion.
* `README.md`, `PLAN.md` y `tasks/task-gui.md` describen el flujo actualizado.
* `pyproject.toml`, `src/ig_orchestrator/__init__.py` y
  `tests/test_package_smoke.py` actualizan la version a `1.26.10`.

### Resumen

El editor permite volver de forma explicita al modo de alta, incorpora una
accion de pegar y guardar, aprovecha mejor el ancho de la ventana y avisa
audiblemente cuando termina el procesamiento.

### Pruebas ejecutadas

* `python -m pytest -q tests/test_gui_services.py tests/test_package_smoke.py`
  (`55 passed`).
* `python -m pytest -q` (`195 passed`).
* `python -m compileall -q src tests`.
* `git diff --check`.

## v1.26.9 - Patch - Contexto de lote nuevo y lote registrado

Fecha: 2026-07-23

### Creado

* `tasks/Patch_v1.26.9.md` documenta los contextos del editor y la transición
  segura a un lote nuevo.

### Modificado

* `src/ig_orchestrator/gui/app.py` muestra el contexto actual, diferencia
  `Registrar lote nuevo` de `Actualizar lote`, agrega `Nuevo lote`, reemplaza
  `Limpiar lote` por `Eliminar todo` y bloquea la edición de lotes ya iniciados.
* `src/ig_orchestrator/gui/batch_draft_service.py` y
  `src/ig_orchestrator/gui/batch_resume_service.py` permiten persistir y
  recuperar un `DRAFT` registrado sin cuentas, manteniendo bloqueada su
  ejecución hasta que vuelva a contener al menos una.
* `tests/test_gui_services.py` cubre las etiquetas de contexto, el reinicio de
  IDs y estado al crear un lote nuevo y el aviso con nombre e ID antes de
  eliminar todas las cuentas de un lote registrado.
* `README.md`, `PLAN.md` y `tasks/task-gui.md` describen el flujo actualizado.
* `pyproject.toml`, `src/ig_orchestrator/__init__.py` y
  `tests/test_package_smoke.py` actualizan la versión a `1.26.9`.

### Resumen

Preparar un segundo lote ya no puede reutilizar silenciosamente el ID de un
borrador recuperado: `Nuevo lote` crea un contexto limpio y el estado visible
indica en todo momento si el siguiente guardado crea o actualiza.

### Pruebas ejecutadas

* `python -m pytest -q tests\test_gui_services.py` (`46 passed`).
* `python -m compileall -q src tests`.
* `python -m pytest -q` (`191 passed`).
* `git diff --check`.

## v1.26.8 - Patch - Doble click del catálogo

Fecha: 2026-07-22

### Creado

* `tasks/Patch_v1.26.8.md` documenta el ajuste del evento.

### Modificado

* `src/ig_orchestrator/gui/app.py` carga el username seleccionado y sus datos
  de catálogo en el editor antes de abrir Instagram con doble click.
* `tests/test_gui_services.py` agrega la prueba de regresión de las dos acciones.
* `README.md` y `tasks/task-gui.md` aclaran el comportamiento.
* Version actualizada a `1.26.8`.

### Pruebas ejecutadas

* `pytest -q tests/test_gui_services.py tests/test_package_smoke.py`
  (`46 passed`).
* `pytest -q` (`186 passed`).
* `python -m compileall -q src tests`.
* `git diff --check`.

## v1.26.7 - Patch - Maestro de lotes y cierre manual

Fecha: 2026-07-22

### Creado

* `tasks/Patch_v1.26.7.md` documenta el alcance, los estados y la compatibilidad
  de persistencia del patch.

### Modificado

* `src/ig_orchestrator/models/input_batch.py` incorpora el estado `DRAFT` para
  distinguir lotes guardados de ejecuciones.
* `src/ig_orchestrator/input/batch_creation_service.py`,
  `src/ig_orchestrator/input/__init__.py` y
  `src/ig_orchestrator/gui/batch_draft_service.py` permiten crear y actualizar
  borradores conservando el batch id y bloquean cualquier edición tras la
  primera ejecución.
* `src/ig_orchestrator/gui/batch_resume_service.py` agrega el maestro conjunto,
  activación y borrado seguro de drafts, finalización manual de cuentas y la
  política que habilita el renombrador al cerrar todas las cuentas.
* `src/ig_orchestrator/gui/app.py` abre el catálogo con doble click, reemplaza
  el selector de pendientes por `Lotes / ejecuciones`, expone las acciones de
  borrador y agrega `Completar` al menú contextual de cuentas.
* `src/ig_orchestrator/telegram/bot_conversation_service.py` diferencia la
  ausencia total de respuesta como `NO_BOT_RESPONSE`, evita una segunda espera
  redundante y deja que la política existente finalice la URL al agotar
  reintentos sin bloquear el lote.
* `tests/test_gui_services.py` y `tests/test_bot_conversation_service.py`
  cubren los nuevos estados, acciones y el silencio del bot.
* `README.md`, `PLAN.md` y `tasks/task-gui.md` describen el nuevo flujo.
* `pyproject.toml`, `src/ig_orchestrator/__init__.py` y
  `tests/test_package_smoke.py` actualizan la versión a `1.26.7`.

### Pruebas ejecutadas

* `pytest -q tests/test_gui_services.py tests/test_bot_conversation_service.py tests/test_account_orchestrator.py`
  (`59 passed`).
* `pytest -q` (`185 passed`).
* `python -m compileall -q src tests`.
* `git diff --check`.

## v1.26.6 - Patch - Estado de Treeview durante la ejecucion

Fecha: 2026-07-22

### Creado

* `tasks/Patch_v1.26.6.md` documenta el error y la correccion.

### Modificado

* `src/ig_orchestrator/gui/app.py` deja de pasar la opcion Tcl inexistente
  `-state` a `ttk.Treeview` y usa la API `Widget.state()` para mantener
  seleccionable `Lote actual` durante la ejecucion.
* `tests/test_gui_services.py` agrega una prueba de regresion para el manejo de
  estados ttk.
* Version del paquete actualizada a `1.26.6`.

### Pruebas ejecutadas

* `python -m pytest tests/test_gui_services.py tests/test_package_smoke.py -q`
  (`42 passed`).
* `python -m pytest -q` (`182 passed`).
* `python -m compileall -q src tests`.
* `git diff --check`.

## v1.26.5 - Patch - Control de cuentas y ajustes de GUI

Fecha: 2026-07-22

### Creado

* `tasks/Patch_v1.26.5.md` documenta el alcance del patch.

### Modificado

* `src/ig_orchestrator/gui/app.py` ajusta la ventana a media pantalla, compacta
  `Lote actual`, agrega scrollbars, conserva la seleccion durante el refresco,
  muestra el orden persistido al ejecutar y oculta los botones de reordenado.
* El catalogo incorpora click derecho `Abrir` / `Delete`; la baja usa
  `account_history.status = DISABLED` y no elimina datos.
* El campo `path` de `New account` es ahora un combobox editable con valores
  distintos de `account_history.field1`.
* La recuperacion y `Renombrar` releen desde SQLite la fecha global, el flag de
  cuenta nueva, `ownerId`, `startInitDate` y `path`, evitando depender del
  borrador en memoria despues de cancelar y reanudar.
* `Eliminar` permanece activo durante un lote para marcar una cuenta pendiente
  o en proceso como `FAILED` y sus jobs no terminales como `FAILED_FINAL`, con
  `MANUAL_ACCOUNT_REMOVAL`; los orquestadores respetan esa baja cooperativa.
* `README.md`, `PLAN.md` y `tasks/task-gui.md` describen el comportamiento.
  Version del paquete actualizada a `1.26.5`.

### Pruebas ejecutadas

* `python -m pytest tests/test_gui_services.py tests/test_account_orchestrator.py
  tests/test_batch_orchestrator.py -q` (`52 passed`).
* `python -m pytest -q` (`181 passed`).
* `python -m compileall -q src tests`.
* `git diff --check` (solo avisos de normalizacion LF/CRLF).

## v1.26.4 - Patch - Recuperacion y seguimiento de batches desde GUI

Fecha: 2026-07-19

### Creado

* `src/ig_orchestrator/gui/batch_resume_service.py` consulta batches con trabajo
  reanudable, reconstruye el borrador completo, resume estados por cuenta y
  permite finalizar o marcar como interrumpido un lote.
* `tasks/Patch_v1.26.4.md` documenta el alcance del patch.

### Modificado

* `src/ig_orchestrator/gui/app.py` agrega el selector `Ejecuciones pendientes`,
  las acciones `Reanudar seleccionado` y `Dar por finalizado`, la recuperacion
  de `Lote actual` y estados por cuenta actualizados en color desde SQLite.
* `src/ig_orchestrator/gui/batch_draft_service.py`, `db/schema.sql` y
  `db/migrations.py` persisten de forma compatible la fecha global del lote y
  la asociacion de cuentas nuevas con sus parametros de renombrado.
* Al cancelar un proceso de batch desde la GUI, su estado queda `PARTIAL` sin
  alterar cuentas, URL jobs, errores ni archivos ya registrados.
* `tests/test_gui_services.py` cubre persistencia de metadatos, listado y
  reconstruccion de pendientes, progreso, cancelacion y finalizacion manual.
* `README.md`, `PLAN.md` y `tasks/task-gui.md` documentan el flujo y las
  respuestas de persistencia. Version actualizada a `1.26.4`.

### Pruebas ejecutadas

* `python -m pytest tests/test_gui_services.py tests/test_db_repositories.py
  tests/test_main_batch_modes.py tests/test_batch_orchestrator.py -q`
  (`42 passed`).
* `python -m pytest -q` (`174 passed`).

## v1.26.3 - Patch - Carpetas bajo demanda y limpieza de lote

Fecha: 2026-07-18

### Creado

* `src/ig_orchestrator/filesystem/batch_cleanup.py` implementa la limpieza
  conservadora posterior a cada lote real: temporales `telegram_media*` en la
  raiz de descargas y duplicados `*_1.mp4` verificados dentro de `reels/`.
* `tests/test_batch_cleanup.py` cubre temporales, alcance no recursivo y
  eliminacion de duplicados solo cuando existe el original.
* `tasks/Patch_v1.26.3.md` documenta el alcance y los criterios del patch.

### Modificado

* `src/ig_orchestrator/filesystem/folder_service.py` crea solo la carpeta raiz
  de la cuenta y deja de generar subcarpetas especulativas.
* `src/ig_orchestrator/filesystem/file_mover.py` crea `story/`, `reels/` o
  `highlights/` justo antes de mover el primer archivo destinado a ellas.
* `src/ig_orchestrator/orchestration/batch_orchestrator.py` ejecuta la limpieza
  al finalizar lotes reales, incluidos lotes parciales o con fallo de
  infraestructura, y la omite en dry-run.
* `src/ig_orchestrator/main.py` entrega al orquestador las rutas de descargas y
  trabajo necesarias para limitar la limpieza a las cuentas del lote.
* `src/ig_orchestrator/gui/app.py` agrega el boton `Clean` a la caja de estados
  para vaciar la consola sin alterar el proceso.
* `PLAN.md`, `README.md`, `tasks/Tarea8.md`, `tasks/Tarea17.md` y
  `tasks/task-gui.md` documentan las nuevas reglas.
* Tests de carpetas, movimiento, orquestadores y smoke adaptados al nuevo
  comportamiento. Version del paquete actualizada a `1.26.3`.

### Pruebas ejecutadas

* `python -m pytest tests/test_folder_service.py tests/test_file_mover.py
  tests/test_batch_cleanup.py tests/test_batch_orchestrator.py
  tests/test_package_smoke.py tests/test_gui_services.py -q` (`51 passed`).
* `python -m pytest -q` (`171 passed`).
* `python -m compileall -q src tests`.
* `git diff --check` (solo avisos de normalizacion LF/CRLF).

## v1.26.2 - Patch - Nuevas cuentas desde GUI y renombrador

Fecha: 2026-07-17

### Modificado

* `src/ig_orchestrator/gui/app.py` elimina el boton ambiguo `Agregar cuenta
  nueva` del catalogo y agrega el checkbox condicional `New account` al editor,
  con `ownerId`, `startInitDate` y `path` obligatorios. Las filas nuevas se
  incorporan al lote y al catalogo al pulsar `Agregar / Actualizar`.
* `src/ig_orchestrator/gui/batch_draft.py` y
  `src/ig_orchestrator/gui/batch_draft_service.py` modelan y validan los datos
  adicionales sin mezclarlos con la fecha de descarga de la cuenta.
* `src/ig_orchestrator/db/account_history_repository.py` y
  `src/ig_orchestrator/gui/account_catalog_service.py` conservan y exponen
  `ownerId`, `path` y `startInitDate` en el catalogo global.
* `src/ig_orchestrator/gui/process_runner.py` agrega un bloque repetible
  `--new-account USERNAME OWNER_ID START_INIT_DATE PATH` por cada cuenta nueva
  antes de `--no-duplicated --move-renamed`.
* `tests/test_gui_services.py` cubre campos obligatorios, persistencia del
  catalogo, filtrado de cuentas nuevas y comandos con multiples cuentas.
* `README.md` y `tasks/task-gui.md` documentan el nuevo flujo y el contrato del
  comando externo.
* Version actualizada a `1.26.2`.

### Pruebas ejecutadas

* `python -m pytest tests/test_gui_services.py tests/test_package_smoke.py -q`
  (`32 passed`).
* `python -m pytest -q` (`167 passed`).
* `python -m compileall -q src tests`.
* `git diff --check` (solo avisos de normalizacion LF/CRLF).

## v1.26.1 - Patch - Timestamp y renombrado manual desde GUI

Fecha: 2026-07-16

### Modificado

* `src/ig_orchestrator/gui/app.py` agrega fecha y hora local con milisegundos a
  cada linea de la consola de estado y situa el boton contextual `Renombrar`
  junto a las acciones de ejecucion. El boton solo se habilita al completar
  correctamente un lote real y transmite la salida del renombrador sin
  bloquear Tkinter.
* `src/ig_orchestrator/gui/process_runner.py` construye el comando para
  `ManualRenameFiles/main.py` con `--newRename`, la fecha global de la GUI,
  `--no-duplicated` y `--move-renamed`.
* `tests/test_gui_services.py` cubre el comando externo y el timestamp aplicado
  a todas las lineas.
* `tests/test_package_smoke.py` verifica la nueva version del paquete y del
  entrypoint.
* `README.md` y `tasks/task-gui.md` documentan el flujo, la ubicacion y las
  reglas de habilitacion del nuevo boton.
* Version actualizada a `1.26.1`.

### Pruebas ejecutadas

* `python -m pytest tests/test_gui_services.py -q` (`21 passed`).
* `python -m pytest -q` (`161 passed`).
* `python -m compileall -q src tests`.
* `git diff --check` (solo avisos de normalizacion LF/CRLF).

## v1.26.0 - Tarea GUI 2 - Ejecucion y progreso desde GUI

Fecha: 2026-07-15

### Modificado

* `src/ig_orchestrator/gui/account_catalog_service.py` ordena el catalogo
  alfabeticamente sin distinguir mayusculas y minusculas.
* `src/ig_orchestrator/gui/app.py` diferencia `Registrar lote` de `Ejecutar`,
  lanza el lote registrado sin bloquear Tkinter, transmite la salida al cuadro
  inferior y muestra progreso de cuentas e items.
* `src/ig_orchestrator/gui/process_runner.py` ejecuta `run_continue --batch-id`
  en un subproceso cancelable con salida sin buffer.
* `src/ig_orchestrator/orchestration/account_orchestrator.py` ofrece progreso
  por item, incluyendo stories y reintentos sin incrementar el total.
* `src/ig_orchestrator/orchestration/batch_orchestrator.py` informa tambien el
  progreso de cuentas durante dry-run.
* `src/ig_orchestrator/main.py` activa el detalle por item solo para procesos
  nacidos desde GUI y permite dry-run de `run_continue` sin abrir Telegram.
* `tests/test_gui_services.py` y `tests/test_account_orchestrator.py` cubren el
  orden alfabetico, el comando del subproceso y el progreso por item.
* `README.md` documenta el registro, la ejecucion y los indicadores de progreso.
* Version actualizada a `1.26.0`.

### Pruebas ejecutadas

* `python -m pytest -q` (`159 passed`).
* `python -m compileall -q src tests`.
* `git diff --check`.

## v1.25.5 - Patch - URLs equivalentes de publicaciones Instagram

Fecha: 2026-07-11

### Modificado

* `src/ig_orchestrator/gui/batch_draft_service.py` identifica publicaciones
  por su shortcode y considera duplicadas las variantes `/p/{shortcode}/` y
  `/reel/{shortcode}/`, conservando la primera URL pegada.
* `tests/test_gui_services.py` cubre la normalizacion y el contador de
  duplicados para ambas variantes de una misma publicacion.
* Version actualizada a `1.25.5`.

### Pruebas ejecutadas

* `python -m pytest -q` (`155 passed`).
* `python -m compileall -q src tests`.
* `git diff --check` (solo avisos de normalizacion LF/CRLF).

## v1.25.4 - Patch - Deduplicacion efectiva de URLs en GUI

Fecha: 2026-07-11

### Modificado

* `src/ig_orchestrator/gui/batch_draft_service.py` separa el parseo de URLs de
  su deduplicacion para que `Normalizar` y `Agregar / Actualizar` conserven
  solo la primera aparicion y el indicador pueda contar las repetidas.
* `tests/test_gui_services.py` corrige el caso de prueba con comillas y comas
  y verifica tanto el resultado normalizado como el contador de duplicados.
* Version actualizada a `1.25.4`.

### Pruebas ejecutadas

* `python -m pytest -q` (`153 passed`).
* `python -m compileall -q src tests`.
* `git diff --check` (solo avisos de normalizacion LF/CRLF).

## v1.25.3 - Patch - Lanzadores de Windows

Fecha: 2026-07-11

### Creado

* `ejecutar_gui.bat` abre la interfaz grafica desde la raiz del proyecto.
* `ejecutar_run_continue.bat` solicita un `batch_id`, valida que sea numerico
  y solo ejecuta `run_continue` cuando se ha introducido un valor.

### Resumen

Los dos lanzadores configuran `PYTHONPATH`, usan el entorno virtual local si
existe y funcionan aunque se invoquen desde otro directorio.

### Pruebas ejecutadas

* Inspeccion de comandos y validacion de los lanzadores sin ejecutar Telegram.

## v1.25.2 - Patch - Deduplicacion de URLs en GUI

Fecha: 2026-07-08

### Modificado

* `src/ig_orchestrator/gui/batch_draft_service.py` elimina URLs repetidas tras
  limpiar comillas y comas, conservando la primera aparicion.
* `tests/test_gui_services.py` cubre normalizacion y guardado con URLs
  duplicadas en formato limpio, con comillas y con coma final.
* Version actualizada a `1.25.2`.

### Resumen

Los botones `Normalizar` y `Agregar / Actualizar` usan la misma normalizacion,
por lo que las URLs duplicadas se eliminan antes de actualizar la caja o guardar
la cuenta en el lote.

### Pruebas ejecutadas

* `python -m pytest tests/test_gui_services.py tests/test_package_smoke.py -q` (`18 passed`)
* `python -m compileall -q src tests`

## v1.25.1 - Patch - Ajustes GUI de lote

Fecha: 2026-07-07

### Modificado

* `src/ig_orchestrator/gui/app.py` inicializa `Batch name` desde el ultimo
  lote ejecutado en SQLite, rellena fechas de lote y cuenta con hoy, y mantiene
  la fecha de cuenta tras `Agregar / Actualizar`.
* `src/ig_orchestrator/gui/batch_draft_service.py` normaliza URLs pegadas con
  comillas, comas y coma final, compartiendo la misma logica entre el boton
  `Normalizar` y el guardado del lote.
* `tasks/task-gui.md` y `README.md` documentan el nuevo comportamiento.
* Version actualizada a `1.25.1`.

### Resumen

La GUI arranca con datos mas utiles para el flujo diario y acepta listados de
URLs copiados tanto como lista limpia por lineas como en formato con comillas y
comas.

### Pruebas ejecutadas

* `python -m pytest tests/test_gui_services.py tests/test_package_smoke.py -q` (`16 passed`)
* `python -m compileall -q src tests`
* `python -m pytest -q` (`150 passed`)

## v1.25.0 - Tarea GUI 1 - Editor de lote y persistencia SQLite

Fecha: 2026-07-06

### Creado

* `src/ig_orchestrator/input/batch_creation_service.py` como servicio comun
  para crear lotes SQLite desde JSON o GUI.
* Paquete `src/ig_orchestrator/gui/` con borradores de lote, validacion,
  catalogo de cuentas, ventana Tkinter y placeholder de runner.
* `tests/test_gui_services.py` con cobertura de persistencia del borrador,
  catalogo desde `account_history`, catalogo desde `config/batch.json`,
  cuenta vacia invalida y batch duplicado.

### Modificado

* `src/ig_orchestrator/input/batch_importer.py` delega la persistencia en el
  servicio comun sin cambiar el contrato CLI existente.
* `src/ig_orchestrator/main.py` agrega `python -m ig_orchestrator gui`.
* `src/ig_orchestrator/input/__init__.py` expone los DTOs de creacion comun.
* Version actualizada a `1.25.0`.

### Resumen

La aplicacion puede abrir una GUI de escritorio con Tkinter para crear un lote,
seleccionar cuentas frecuentes desde SQLite o `config/batch.json`, editar filas
del borrador, validar URLs de Instagram y guardar el batch en SQLite sin tocar
`config/batch.json`. La ejecucion desde la ventana queda reservada para la
Tarea GUI 2.

### Pruebas ejecutadas

* `python -m pytest tests/test_gui_services.py tests/test_batch_importer.py tests/test_package_smoke.py tests/test_main_batch_modes.py -q` (`17 passed`)
* `python -m compileall -q src tests`
* `python -m pytest -q` (`144 passed`)
* `git diff --check` (solo avisos de normalizacion LF/CRLF)

## v1.24.5 - Patch - Post-proceso Manual Rename Files

Fecha: 2026-07-05

### Creado

* `src/ig_orchestrator/orchestration/post_processing.py` para ejecutar un
  comando externo opcional tras batch y reporte correctos.
* `D:\Archivos\Scripts\IG\ManualRenameFiles\MRF_auto.bat` como wrapper externo
  de automatizacion equivalente a `MRF.bat`, pero sin `pause`.
* `tests/test_post_processing.py` con pruebas de comando deshabilitado,
  configuracion incompleta, exito y fallo de `.cmd`.

### Modificado

* `src/ig_orchestrator/main.py` ejecuta el post-proceso solo despues de generar
  los reportes y solo si no hubo fallo de infraestructura en el batch.
* `src/ig_orchestrator/settings.py`, `.env.example` y `config/app.example.json`
  agregan `POST_PROCESS_ENABLED` y `POST_PROCESS_COMMAND`.
* `README.md` documenta que el wrapper recomendado es
  `D:\Archivos\Scripts\IG\ManualRenameFiles\MRF_auto.bat` y que `batch.json`
  no recibe parametros especificos del renombrador.
* Version actualizada a `1.24.5`.

### Pruebas ejecutadas

* `python -m pytest tests/test_settings.py tests/test_post_processing.py tests/test_package_smoke.py tests/test_main_batch_modes.py -q` (`14 passed`)
* `python -m pytest -q` (`139 passed`)
* `python -m compileall -q src tests`

## v1.24.4 - Patch - Prioridad de cuentas por stories y volumen

Fecha: 2026-06-24

### Modificado

* La importacion ordena las cuentas en memoria antes de persistirlas.
* Las cuentas con `download_stories = true` y sin URLs se insertan y procesan
  primero para anticiparse a la desaparicion de stories.
* Las cuentas restantes se ordenan de menor a mayor numero de URLs procesables;
  los empates conservan el orden original del JSON.
* No se agregaron campos, consultas de orden especiales ni migraciones SQLite.
* `README.md`, `PLAN.md`, `Agents.md` y `tasks/Tarea6.md` documentan el orden.
* Se agrego una prueba de importacion que verifica prioridad, orden estable y
  conteo de URLs deduplicadas.
* Version actualizada a `1.24.4`.

### Pruebas ejecutadas

* `python -m pytest tests/test_batch_importer.py tests/test_batch_json_parser.py tests/test_batch_orchestrator.py tests/test_main_batch_modes.py -q` (`19 passed`)
* `python -m pytest -q` (`134 passed`)
* `python -m compileall -q src tests`
* `git diff --check`

## v1.24.3 - Patch - Previews duplicados en posts de fotos

Fecha: 2026-06-24

### Modificado

* Las respuestas que contienen exclusivamente documentos de imagen con nombre
  original descartan los previews comprimidos sin nombre antes de persistirlos.
* Los previews siguen conservandose cuando son la unica media disponible.
* Las respuestas mixtas con video y fotos sin nombre mantienen todas las fotos,
  preservando el comportamiento requerido para stories.
* Se agrego una prueba de regresion basada en el caso real que generaba archivos
  `telegram_media_*` junto a los JPG numericos.
* Version actualizada a `1.24.3`.

### Pruebas ejecutadas

* `python -m pytest` (`133 passed`)
* `python -m compileall -q src tests`
* `git diff --check`

## v1.24.2 - Patch - Stories sin reintento y media mixta completa

Fecha: 2026-06-21

### Modificado

* El parser reconoce mediante expresion regular
  `Stories for {username} not found` como error definitivo
  `STORIES_NOT_FOUND`.
* Las respuestas mixtas de stories conservan simultaneamente documentos con
  nombre, videos y fotos sin nombre original.
* Las fotos de stories se renombran como
  `username-YYYYMMDD_HHMMSS.jpg`, usando sufijo numerico si coinciden.
* Se agregaron pruebas para el caso real de username dinamico y una respuesta
  de cinco stories formada por un video y cuatro fotos.
* Version actualizada a `1.24.2`.

### Pruebas ejecutadas

* `python -m pytest` (`132 passed`)
* `python -m compileall -q src tests`
* `git diff --check`

## v1.24.1 - Patch - Carpeta de logs unica por ejecucion

Fecha: 2026-06-21

### Modificado

* `main.py` fija un unico timestamp al inicio de `--run`, `run_continue` y
  `--dry-run`.
* `AccountOrchestratorConfig` transporta el inicio y la carpeta de logs de la
  ejecucion completa.
* Los logs de todas las cuentas, batches unidos y reintentos se escriben bajo
  una sola carpeta `logs/YYYYMMDD_HHMMSS`.
* Si un username se procesa mas de una vez en la misma ejecucion, se agrega
  contenido al mismo archivo en lugar de crear otra carpeta.
* `README.md` y `Agents.md` documentan la regla.

### Pruebas ejecutadas

* `python -m pytest`

## v1.24.0 - Tarea 24 - Lotes unicos, join e historico de cuentas

Fecha: 2026-06-21

### Creado

* `tasks/Tarea24.md`.
* `src/ig_orchestrator/models/account_history.py`.
* `src/ig_orchestrator/db/account_history_repository.py`.
* `src/ig_orchestrator/input/batch_file_service.py`.
* Tests de backup/limpieza, modos join, historico global, unicidad y progreso.

### Modificado

* Parser e importador para ignorar entradas vacias, rechazar `batch_name`
  repetidos y poblar `account_history`.
* Schema/migracion SQLite con `account_history` e indice unico para
  `input_batches.batch_name`.
* CLI para `--join-after-pending-batch-id` y
  `--join-before-pending-batch-id`.
* Orquestador de batch para mostrar avance por cuenta.
* `README.md`, `PLAN.md` y `Agents.md` con el nuevo contrato operativo.
* Version de paquete actualizada a `1.24.0`.

### Resumen

Cada lote tiene ahora una identidad unica. Un lote interrumpido se continua
desde SQLite y un lote nuevo puede encadenarse antes o despues de pendientes de
otro batch. La importacion real crea un backup, limpia el JSON reutilizable,
mantiene un historico global de usernames y muestra progreso compacto.

### Pruebas ejecutadas

* `python -m pytest` (`125 passed`)

## v1.21.5 - Patch - Resumen de reporte y duplicados persistidos

Fecha: 2026-06-17

### Creado

* Tabla `duplicate_url_jobs` para persistir URLs duplicadas detectadas durante la importacion.
* Tests para migracion/creacion de la tabla de duplicados en SQLite.
* Tests para importar duplicados de forma idempotente y reconstruirlos en reportes.

### Modificado

* `src/ig_orchestrator/db/schema.sql` para crear `duplicate_url_jobs` e indices relacionados con `batch_id`, `account_id`, `run_id` y `duplicate_of_url_job_id`.
* `src/ig_orchestrator/input/batch_json_parser.py` para conservar ocurrencias duplicadas ademas de las URLs unicas procesables.
* `src/ig_orchestrator/input/batch_importer.py` para guardar duplicados y enlazarlos al `url_job` original.
* `src/ig_orchestrator/db/url_job_repository.py` para asociar duplicados sin `run_id` a la ejecucion actual.
* `src/ig_orchestrator/reports/markdown_report_builder.py` para agregar resumen por username y tabla final de URLs duplicadas.
* `src/ig_orchestrator/reports/__init__.py` y `src/ig_orchestrator/input/__init__.py` para exponer los nuevos DTOs.
* `src/ig_orchestrator/__init__.py`, `pyproject.toml` y `tests/test_package_smoke.py` para actualizar la version a `1.21.5`.

### Resumen

El reporte de ejecucion incluye ahora un resumen superior por username con URLs
analizadas, URLs no procesadas, URLs duplicadas y archivos descargados. Las
URLs duplicadas quedan persistidas en SQLite y se muestran al final del reporte
en una tabla separada, de forma reconstruible aunque una ejecucion se corte y se
reanude.

### Pruebas ejecutadas

* `python -m pytest tests\test_markdown_report_builder.py tests\test_batch_importer.py tests\test_batch_json_parser.py tests\test_db_repositories.py tests\test_account_orchestrator.py tests\test_batch_orchestrator.py`

## v1.21.4 - Patch - Trazabilidad de run_id y reporte con id de job

Fecha: 2026-06-17

### Creado

* Tests para verificar que los `url_jobs` quedan asociados al run de cuenta y al run de batch.

### Modificado

* `src/ig_orchestrator/reports/markdown_report_builder.py` para agregar las columnas `N` e `Id Job` al reporte Markdown.
* `src/ig_orchestrator/db/url_job_repository.py` para asociar jobs sin `run_id` a una ejecucion.
* `src/ig_orchestrator/orchestration/account_orchestrator.py` y `src/ig_orchestrator/orchestration/batch_orchestrator.py` para registrar `run_id` al iniciar una ejecucion sin sobrescribir jobs ya asociados.
* `src/ig_orchestrator/__init__.py`, `pyproject.toml` y `tests/test_package_smoke.py` para actualizar la version a `1.21.4`.

### Resumen

Los reportes de ejecucion incluyen ahora una correlacion secuencial `N` y el
identificador real de `url_jobs.id`. Al iniciar un run, los `url_jobs` que aun
no tienen `run_id` quedan vinculados a la ejecucion actual, preservando
asociaciones previas.

### Pruebas ejecutadas

* `python -m pytest tests\test_markdown_report_builder.py tests\test_account_orchestrator.py tests\test_batch_orchestrator.py tests\test_batch_importer.py tests\test_batch_json_parser.py`

## v1.21.3 - Patch - Modo run_continue y deduplicacion de descargas

Fecha: 2026-06-16

### Creado

* Test para localizar batches con trabajo reanudable desde SQLite.
* Test de `run_continue` sin importar JSON.
* Test para descartar descargas duplicadas exactas tipo `archivo.mp4` y `archivo_1.mp4`.

### Modificado

* `src/ig_orchestrator/main.py` para agregar el subcomando `run_continue`, que procesa batches existentes desde SQLite sin leer `batch.json`.
* `src/ig_orchestrator/db/batch_repository.py` para listar batches con cuentas y URLs en estados reanudables.
* `src/ig_orchestrator/telegram/bot_conversation_service.py` para eliminar duplicados exactos antes de crear registros `download_files`.
* `.vscode/launch.json` para agregar `Ejecutar: run_continue` y `Depurar: run_continue`.
* `src/ig_orchestrator/__init__.py`, `pyproject.toml` y `tests/test_package_smoke.py` para actualizar la version a `1.21.3`.

### Resumen

El proceso puede reanudarse con `python -m ig_orchestrator run_continue`, leyendo
solo SQLite y procesando batches que tengan cuentas `PENDING`, `PROCESSING` o
`PARTIAL` con URLs en `PENDING`, `SENT_TO_BOT`, `WAITING_DOWNLOAD`,
`RETRY_PENDING` o `FAILED_TEMPORARY`. Las descargas duplicadas exactas con
sufijo numerico se filtran antes de persistir y mover archivos.

### Pruebas ejecutadas

* `python -m pytest tests\test_db_repositories.py tests\test_bot_conversation_service.py tests\test_package_smoke.py -q`
* `python -m json.tool .vscode\launch.json`
* `python -m pytest -q`

## v1.21.2 - Patch - Descarga directa de media de Telegram

Fecha: 2026-06-16

### Creado

* Tests para descarga directa desde mensajes del bot con documento y para previews sin nombre original.
* Tests para reanudar cuentas `PROCESSING` y URLs interrumpidas en `WAITING_DOWNLOAD`.

### Modificado

* `src/ig_orchestrator/telegram/telegram_client.py` para exponer `download_message_media` usando Telethon.
* `src/ig_orchestrator/telegram/bot_conversation_service.py` para descargar media del bot directamente con Telethon, conservar documentos con nombre original y promover previews solo cuando no hay documentos finales.
* `src/ig_orchestrator/orchestration/account_orchestrator.py` para reintentar URLs interrumpidas en `SENT_TO_BOT` o `WAITING_DOWNLOAD`.
* `src/ig_orchestrator/orchestration/batch_orchestrator.py` para reanudar cuentas `PROCESSING` o `PARTIAL`.
* `src/ig_orchestrator/reports/markdown_report_builder.py` para agregar la columna `Cantidad`.
* `pyproject.toml`, `src/ig_orchestrator/__init__.py` y `tests/test_package_smoke.py` para actualizar la version a `1.21.2`.

### Resumen

La descarga ya no depende de tener Telegram Desktop abierto: Telethon descarga
directamente los media recibidos desde el bot. Los posts/reels con documentos
usan el nombre original enviado por el bot, mientras que las stories que solo
llegan como previews se guardan con nombre fallback por id de mensaje. Las
ejecuciones cortadas pueden retomarse procesando cuentas y URLs que quedaron a
medio camino.

### Pruebas ejecutadas

* `pytest tests\test_account_orchestrator.py tests\test_batch_orchestrator.py tests\test_bot_conversation_service.py tests\test_markdown_report_builder.py`
* `pytest`

## v1.21.1 - Ejecucion real con Telegram

Fecha: 2026-06-16

### Creado

* Test de smoke para el modo real usando servicio de Telegram simulado, archivo descargado falso, movimiento a carpeta de cuenta y reporte Markdown.

### Modificado

* `src/ig_orchestrator/main.py` para conectar el flujo real de `--input`: inicializa SQLite, importa JSON, arranca Telethon, procesa el batch con `BotConversationService`, mueve archivos con `UrlJobProcessor` y genera reporte Markdown.
* `.vscode/launch.json` para que `Ejecutar: ig_orchestrator` y `Depurar: ig_orchestrator` usen `config/batch.json --run` en lugar de `--dry-run`.
* `README.md` para documentar la ejecucion real, el modo `--run`, el uso de Telegram/Telethon y las salidas esperadas.
* `src/ig_orchestrator/__init__.py`, `pyproject.toml` y `tests/test_package_smoke.py` para actualizar la version a `1.21.1`.

### Resumen

La aplicacion ya puede lanzarse con datos reales desde CLI o VS Code usando `config/batch.json`: crea o reutiliza SQLite, importa el lote, conecta con Telegram mediante Telethon, envia cada URL al bot, detecta descargas, mueve archivos a las carpetas correspondientes de la cuenta, aplica reintentos y escribe reporte Markdown. El modo `--dry-run` queda como validacion sin efectos externos.

### Pruebas ejecutadas

* `python -m pytest -q`
* `python -m ig_orchestrator --input config\batch.json --dry-run`

## Documentacion README operativa

Fecha: 2026-06-16

### Modificado

* `README.md` para documentar configuracion, entorno, ejecucion por CLI y VS Code, flujo dry-run, flujo real previsto, SQLite, logs, descargas, reportes, errores, reintentos y responsabilidades por modulo.

### Resumen

El README ahora explica como preparar `.venv`, `.env`, `pyproject.toml`, batches JSON y sesiones Telethon, ademas de aclarar que el entrypoint actual soporta `--dry-run` y que la ejecucion real completa aun no esta cableada desde `main.py`.

### Pruebas ejecutadas

* `python -m ig_orchestrator --input config\batch.json --dry-run`
* `python -m pytest -q`

## v1.21.0 - Tarea 21 - Tests minimos obligatorios

Fecha: 2026-06-15

### Creado

* No se crearon modulos productivos nuevos; la suite obligatoria ya estaba cubierta por tests existentes.

### Modificado

* `src/ig_orchestrator/__init__.py`, `pyproject.toml` y `tests/test_package_smoke.py` para actualizar la version a `1.21.0`.
* `CHANGELOG.md` para documentar el cierre de la cobertura minima obligatoria.

### Resumen

Se verifico que la suite minima obligatoria cubre `settings`, `batch_json_parser`,
`batch_importer`, `url_classifier`, `retry_policy`, `bot_response_parser`,
`file_watcher`, `file_classifier`, `folder_service`, `file_mover`, repositorios
SQLite, `markdown_report_builder`, y los orquestadores de cuenta y lote en
modo dry-run. La suite usa mocks, SQLite temporal y filesystem temporal, sin
depender de Telegram real ni de rutas de produccion.

### Pruebas ejecutadas

* `pytest`

## v1.20.0 - Tarea 20 - Modo dry-run

Fecha: 2026-06-15

### Creado

* Tests de dry-run en `tests/test_account_orchestrator.py`, `tests/test_batch_orchestrator.py` y `tests/test_package_smoke.py`.

### Modificado

* `src/ig_orchestrator/orchestration/account_orchestrator.py` para simular el procesamiento de una cuenta sin invocar Telegram, sin mover archivos y sin crear carpetas por defecto.
* `src/ig_orchestrator/orchestration/batch_orchestrator.py` para simular el procesamiento de un lote y crear un run/resumen claro de dry-run.
* `src/ig_orchestrator/main.py` para aceptar `--input ... --dry-run`, inicializar SQLite, importar el JSON y procesar el lote en modo simulacion.
* `src/ig_orchestrator/orchestration/__init__.py`, `src/ig_orchestrator/__init__.py`, `pyproject.toml` y `tests/test_package_smoke.py` para exponer la configuracion de dry-run y actualizar la version a `1.20.0`.

### Resumen

El flujo principal puede ejecutarse como `python -m ig_orchestrator --input config\batch.example.json --dry-run`.
El modo dry-run valida settings, rutas, JSON e importacion a SQLite, crea runs
simulados con resumen explicito y lista lo que habria procesado sin enviar
mensajes a Telegram, sin mover archivos y sin crear la estructura de carpetas
real por defecto.

### Pruebas ejecutadas

* `python -m pytest tests\test_account_orchestrator.py tests\test_batch_orchestrator.py tests\test_package_smoke.py -q`
* `python -m compileall -q src`
* `python -m pytest`

## v1.19.0 - Tarea 19 - Logs

Fecha: 2026-06-15

### Creado

* `src/ig_orchestrator/logging_config.py` con configuracion de `logs/app.log`, logs por ejecucion/cuenta en `logs/YYYYMMDD_HHMMSS/username.log`, contexto de ejecucion y redaccion basica de secretos.
* `tests/test_logging_config.py` con pruebas de escritura de logs globales, logs por cuenta/run y redaccion de valores sensibles.

### Modificado

* `src/ig_orchestrator/orchestration/account_orchestrator.py` para registrar inicio/cierre de cuenta, carpetas, URLs procesadas, decisiones de reintento y fallos de infraestructura.
* `src/ig_orchestrator/orchestration/batch_orchestrator.py` para registrar inicio/cierre de lote y cuentas procesadas.
* `src/ig_orchestrator/orchestration/url_job_processor.py` para registrar procesamiento de URL, correcciones de tipo, movimiento de archivos y errores de movimiento.
* `src/ig_orchestrator/telegram/bot_conversation_service.py` para registrar mensaje enviado al bot, respuesta del bot, errores clasificados y archivos detectados.
* `src/ig_orchestrator/reports/markdown_report_builder.py` para registrar el reporte Markdown generado.
* `src/ig_orchestrator/__init__.py`, `pyproject.toml` y `tests/test_package_smoke.py` para actualizar la version a `1.19.0`.

### Resumen

La aplicacion genera un log global en `logs/app.log` para trazas generales,
warnings y errores, y un log por username dentro de la carpeta de ejecucion
`logs/YYYYMMDD_HHMMSS/username.log`. Los eventos principales de lote, cuenta,
URL, Telegram, archivos, errores, reintentos y reportes quedan trazados con
`run_id` y `account_username`, sin registrar claves sensibles ni valores
evidentes de secretos.

### Pruebas ejecutadas

* `python -m pytest tests\test_logging_config.py -q`
* `python -m compileall -q src`
* `python -m pytest`

## Planificacion - CLI opcional y renumeracion de tareas

Fecha: 2026-06-15

### Creado

* `tasks/Tarea_Post01.md` para conservar la CLI completa con Typer como tarea opcional posterior.

### Modificado

* `tasks/Tarea19.md` a `tasks/Tarea23.md` para compactar la secuencia principal tras sacar la CLI.
* `PLAN.md` para reemplazar la CLI obligatoria por ejecucion desde `.bat` llamando al punto de entrada principal con JSON.
* `Agents.md` para ajustar la convencion principal hasta `Tarea 23 => v1.23.0`.
* `requirements.txt` para retirar `typer` y `rich` del camino principal.

### Resumen

La CLI completa deja de bloquear `v1.0.1`. El flujo principal queda orientado a
ejecutar `python -m ig_orchestrator --input config\batch.example.json` desde un
`.bat`, inicializando SQLite, importando el JSON, procesando desde SQLite y
generando reportes.

### Pruebas ejecutadas

* `python -m pytest tests\test_package_smoke.py`

## v1.18.0 - Tarea 18 - Reporte Markdown

Fecha: 2026-06-15

### Creado

* `src/ig_orchestrator/reports/__init__.py` para exponer el builder de reportes.
* `src/ig_orchestrator/reports/markdown_report_builder.py` con construccion del reporte desde SQLite, render Markdown y escritura en disco.
* `tests/test_markdown_report_builder.py` con pruebas del render y de reconstruccion desde SQLite con URLs sin archivos y con multiples archivos.

### Modificado

* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.18.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.18.0`.
* `tests/test_package_smoke.py` para esperar la version `1.18.0`.
* `CHANGELOG.md` para documentar la tarea.

### Resumen

La aplicacion puede reconstruir un reporte Markdown desde SQLite para un run de
cuenta o batch, incluyendo fecha de ejecucion, tabla con username, tipo, URL,
ficheros, estado y directorio. Las URLs sin descargas muestran `0 files`, las
URLs con varios ficheros los agrupan en la misma celda y la ruta generada queda
persistida en `runs.report_path`.

### Pruebas ejecutadas

* `python -m pytest tests\test_markdown_report_builder.py`
* `python -m pytest`

## v1.17.0 - Tarea 17 - Orquestador de cuenta y lote

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/orchestration/account_orchestrator.py` con el flujo de cuenta: creacion de carpetas, procesamiento de stories generadas antes de URLs manuales, cola FIFO de reintentos y cierre de estado de cuenta/run.
* `src/ig_orchestrator/orchestration/batch_orchestrator.py` con el flujo de batch: carga del lote, procesamiento de cuentas pendientes y resumen final.
* `tests/test_account_orchestrator.py` con pruebas de orden de URLs, reintentos FIFO, cuenta parcial e infraestructura fallida.
* `tests/test_batch_orchestrator.py` con pruebas de procesamiento de cuentas pendientes y estado parcial de lote.

### Modificado

* `src/ig_orchestrator/orchestration/__init__.py` para exponer los orquestadores.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.17.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.17.0`.
* `tests/test_package_smoke.py` para esperar la version `1.17.0`.
* `CHANGELOG.md` para documentar la tarea.

### Resumen

La aplicacion puede coordinar una cuenta completa desde SQLite usando el
procesador de URL existente, crear las carpetas de trabajo, ejecutar primero
stories generadas, luego URLs manuales, enviar fallos temporales a una cola FIFO
de reintentos y marcar la cuenta como `COMPLETED`, `PARTIAL` o `FAILED`. El
orquestador de batch procesa solo cuentas pendientes y consolida el estado final
del lote sin ejecutar renombrador, limpiar duplicados ni mover a destino final.

### Pruebas ejecutadas

* `python -m pytest tests\test_account_orchestrator.py tests\test_batch_orchestrator.py`
* `python -m pytest`
* `python -m ig_orchestrator`

## v1.16.0 - Tarea 16 - Procesador de URL job

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/orchestration/url_job_processor.py` con la capa de aplicacion para procesar un `url_job_id`, delegar en Telegram, mover archivos descargados y persistir el resultado.
* `tests/test_url_job_processor.py` con pruebas usando conversacion falsa, SQLite temporal y movimiento real en carpetas temporales.

### Modificado

* `src/ig_orchestrator/db/download_repository.py` para actualizar metadatos completos de archivos movidos.
* `src/ig_orchestrator/db/url_job_repository.py` para corregir `publication_type` tras inspeccionar archivos descargados.
* `src/ig_orchestrator/orchestration/__init__.py` para exponer el procesador.
* `.vscode/launch.json` para agregar una tercera configuracion `Tests: pytest`.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.16.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.16.0`.
* `tests/test_package_smoke.py` para esperar la version `1.16.0`.

### Resumen

La aplicacion puede procesar una URL por id desde SQLite: obtiene el job y la
cuenta, usa el servicio de conversacion con el bot, conserva errores
definitivos o temporales ya clasificados, mueve archivos descargados a la
estructura de cuenta, actualiza los `DownloadFile` con `working_path` y estado,
corrige reels con solo imagenes a `POST` y marca el job como `COMPLETED`.

### Pruebas ejecutadas

* `python -m pytest tests\test_url_job_processor.py tests\test_db_repositories.py`
* `python -m json.tool .vscode\launch.json`
* `python -m pytest`
* `python -m ig_orchestrator`

## v1.15.0 - Tarea 15 - Servicio de conversacion con bot

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/telegram/bot_conversation_service.py` con el flujo de conversacion para procesar una URL contra el bot de Telegram.
* `tests/test_bot_conversation_service.py` con pruebas usando mocks de Telegram y watcher, mas SQLite temporal para persistencia.

### Modificado

* `src/ig_orchestrator/db/url_job_repository.py` para guardar `sent_message_id`.
* `src/ig_orchestrator/telegram/__init__.py` para exponer el servicio de conversacion.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.15.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.15.0`.
* `tests/test_package_smoke.py` para esperar la version `1.15.0`.

### Resumen

La aplicacion puede procesar un `UrlJob` completo contra el bot: marcarlo como
enviado, enviar la URL, guardar el mensaje enviado, leer respuestas del bot,
clasificar errores reintentables y definitivos, activar el watcher si no hay
error, asociar archivos detectados en SQLite y terminar como `DOWNLOADED` o
`RETRY_PENDING` cuando no aparecen archivos. El servicio usa un lock asincrono
por instancia para evitar procesar dos URLs simultaneamente en `v1.0.1`.

### Pruebas ejecutadas

* `python -m pytest tests\test_bot_conversation_service.py`
* `python -m pytest tests\test_db_repositories.py`
* `python -m pytest`
* `python -m ig_orchestrator`

## v1.14.0 - Tarea 14 - Movimiento de archivos por tipo

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/filesystem/file_mover.py` con movimiento de archivos descargados a carpetas de cuenta segun tipo de publicacion y medio.
* `tests/test_file_mover.py` con pruebas usando carpeta temporal para reels, posts, stories, highlights, sufijos seguros y reclasificacion de reels con solo imagenes.

### Modificado

* `src/ig_orchestrator/filesystem/__init__.py` para exponer el movimiento de archivos y la resolucion de tipo final.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.14.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.14.0`.
* `tests/test_package_smoke.py` para esperar la version `1.14.0`.

### Resumen

La aplicacion puede mover archivos descargados a la estructura temporal de la
cuenta: reels a `reels`, stories a `story`, highlights a `highlights` y posts a
la raiz del usuario. El movimiento devuelve modelos `DownloadFile` actualizados
con `working_path`, estado clasificable para SQLite y tamano final. Si el
destino ya existe, se conserva el archivo previo y se usa un sufijo numerico
seguro. Los reels que descargan solo imagenes se resuelven como posts.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.13.0 - Tarea 13 - Clasificador de archivos

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/filesystem/file_classifier.py` con clasificacion de archivos descargados por extension.
* `tests/test_file_classifier.py` con pruebas unitarias para imagenes, videos, extensiones en mayusculas y tipos desconocidos.

### Modificado

* `src/ig_orchestrator/filesystem/__init__.py` para exponer el clasificador y los conjuntos de extensiones.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.13.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.13.0`.
* `tests/test_package_smoke.py` para esperar la version `1.13.0`.

### Resumen

La aplicacion puede clasificar archivos descargados como `IMAGE`, `VIDEO` o
`UNKNOWN` a partir de su extension, sin distinguir mayusculas/minusculas y sin
tocar el sistema de archivos real.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.12.0 - Tarea 12 - Watcher de descargas

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/filesystem/file_watcher.py` con un watcher pasivo para detectar archivos nuevos o modificados tras un instante de inicio, ignorar temporales y directorios, y esperar estabilidad de tamano.
* `tests/test_file_watcher.py` con pruebas usando carpeta temporal para archivos nuevos, temporales, directorios, timeout y estabilizacion de tamano.

### Modificado

* `src/ig_orchestrator/filesystem/__init__.py` para exponer `watch_downloaded_files`.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.12.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.12.0`.
* `tests/test_package_smoke.py` para esperar la version `1.12.0`.

### Resumen

La aplicacion puede observar una carpeta de descargas y devolver solo archivos
creados o modificados despues de `start_time`, sin moverlos ni depender de
Telegram real. El watcher espera a que no haya cambios durante
`stable_seconds`, filtra extensiones temporales comunes y devuelve una lista de
`Path` ordenada.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.11.0 - Tarea 11 - Politica de reintentos por ronda

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/orchestration/__init__.py` para exponer la politica de reintentos.
* `src/ig_orchestrator/orchestration/retry_policy.py` con decisiones explicitas de retry, fallo final y no reintento, calculo de backoff y cola FIFO.
* `tests/test_retry_policy.py` con pruebas unitarias de backoff, errores no reintentables, max retries, cola FIFO y validaciones.

### Modificado

* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.11.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.11.0`.
* `tests/test_package_smoke.py` para esperar la version `1.11.0`.

### Resumen

La aplicacion puede calcular la siguiente accion para una URL fallida sin dormir
ni tocar Telegram: reintentar con backoff exponencial limitado, marcar fallo
final al agotar reintentos o por error no reintentable, y mantener una cola FIFO
para reintentos al final de la pasada principal.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.10.0 - Tarea 10 - Parser de respuestas del bot

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/telegram/bot_response_parser.py` con clasificacion de respuestas del bot, errores reintentables y no reintentables.
* `tests/test_bot_response_parser.py` con pruebas unitarias para cada error conocido, respuestas OK y respuestas vacias.

### Modificado

* `src/ig_orchestrator/telegram/__init__.py` para exponer el parser y sus enums.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.10.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.10.0`.
* `tests/test_package_smoke.py` para esperar la version `1.10.0`.

### Resumen

La aplicacion puede clasificar textos de respuesta del bot sin depender de
Telegram real. Los errores conocidos se detectan sin distinguir
mayusculas/minusculas, el mensaje original se conserva como `last_error` y el
tipo de error queda disponible en `last_error_type` para la futura politica de
reintentos y persistencia.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.9.0 - Tarea 9 - Cliente Telegram con Telethon

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/telegram/__init__.py` para exponer el wrapper de Telegram.
* `src/ig_orchestrator/telegram/telegram_client.py` con configuracion segura, arranque de Telethon, envio al bot y lectura de mensajes.
* `tests/test_telegram_client.py` con pruebas unitarias basadas en mocks sin conexion real a Telegram.

### Modificado

* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.9.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.9.0` y declarar Telethon como dependencia runtime.
* `tests/test_package_smoke.py` para esperar la version `1.9.0`.

### Resumen

La aplicacion cuenta con un wrapper asincrono para Telethon que crea el cliente
con la sesion configurada, reutiliza la instancia durante la ejecucion, permite
enviar mensajes al bot configurado, leer mensajes recientes y filtrar mensajes
nuevos posteriores a un timestamp. La configuracion oculta `api_hash` en su
representacion y los tests no dependen de Telegram real.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.8.0 - Tarea 8 - Servicio de carpetas

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/filesystem/__init__.py` para exponer el servicio de carpetas.
* `src/ig_orchestrator/filesystem/folder_service.py` con `ensure_account_folders` y la estructura `AccountFolderPaths`.
* `tests/test_folder_service.py` con pruebas unitarias usando carpeta temporal.

### Modificado

* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.8.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.8.0`.
* `tests/test_package_smoke.py` para esperar la version `1.8.0`.

### Resumen

La aplicacion puede crear de forma idempotente la estructura temporal de una
cuenta dentro de la carpeta de trabajo: raiz del usuario, `story`, `reels` y
`highlights`. Si las carpetas ya existen, se conservan sus contenidos y solo se
crean las subcarpetas faltantes.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.7.0 - Tarea 7 - Clasificador de URLs

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/input/url_classifier.py` con clasificacion inicial de URLs de Instagram y error explicito para entradas invalidas.
* `tests/test_url_classifier.py` con pruebas unitarias para posts, reels, stories, highlights, URLs desconocidas de Instagram y URLs no Instagram.

### Modificado

* `src/ig_orchestrator/input/batch_importer.py` para usar el clasificador dedicado.
* `src/ig_orchestrator/input/__init__.py` para exponer `UrlClassifierError` y `classify_instagram_url`.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.7.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.7.0`.
* `tests/test_package_smoke.py` para esperar la version `1.7.0`.

### Resumen

La clasificacion inicial de URLs queda aislada en un modulo testeable. Las URLs
de highlights, stories, reels y posts se clasifican segun las reglas de la
tarea, los posts sin `img_index` siguen entrando inicialmente como `REEL`, las
rutas desconocidas de Instagram se mantienen como `UNKNOWN` y las URLs fuera
del dominio de Instagram fallan con `UrlClassifierError`.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.6.0 - Tarea 6 - Importador JSON a SQLite

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/input/batch_importer.py` con importacion de JSON validado a `input_batches`, `accounts` y `url_jobs`.
* `tests/test_batch_importer.py` con pruebas de importacion, stories generadas, clasificacion inicial e idempotencia.

### Modificado

* `src/ig_orchestrator/input/__init__.py` para exponer el importador.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.6.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.6.0`.
* `tests/test_package_smoke.py` para esperar la version `1.6.0`.

### Resumen

La aplicacion puede importar un lote parseado o un JSON directamente a SQLite,
reutilizando el batch y las cuentas existentes al reimportar el mismo lote para
evitar duplicados razonables. Si `download_stories` es verdadero, se genera la
URL de stories y se guarda como `url_job` con `source = GENERATED_STORY`. Las
URLs manuales se guardan con `source = INPUT_URL` y clasificacion inicial de
stories, highlights, reels y posts. Cuando el importador recibe `Settings`,
persiste configuracion operativa no sensible en `app_config`.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.5.0 - Tarea 5 - Parser de JSON por lotes

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/input/__init__.py` para exponer el parser de lotes.
* `src/ig_orchestrator/input/batch_json_parser.py` con `parse_batch_json`, DTOs de lote parseado y errores de validacion claros.
* `tests/test_batch_json_parser.py` con pruebas unitarias del contrato de entrada JSON.

### Modificado

* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.5.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.5.0`.
* `tests/test_package_smoke.py` para esperar la version `1.5.0`.

### Resumen

La aplicacion puede leer un JSON de lotes, validar campos obligatorios,
heredar defaults por cuenta, limpiar espacios, deduplicar URLs dentro de la
misma cuenta, validar fechas `YYYY-MM-DD` y restringir URLs al dominio de
Instagram. Los errores incluyen contexto de cuenta y campo problematico.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`
* `parse_batch_json("config/batch.example.json")`

## v1.4.0 - Tarea 4 - SQLite schema, migraciones y repositorios

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/db/schema.sql` con las tablas `app_config`, `input_batches`, `accounts`, `runs`, `url_jobs` y `download_files`.
* `src/ig_orchestrator/db/connection.py` para abrir conexiones SQLite con `row_factory` y claves foraneas activas.
* `src/ig_orchestrator/db/migrations.py` con inicializacion idempotente de la base de datos.
* `src/ig_orchestrator/db/config_repository.py` para persistir configuracion operativa.
* `src/ig_orchestrator/db/batch_repository.py` para crear, consultar y actualizar lotes.
* `src/ig_orchestrator/db/account_repository.py` para crear, consultar y actualizar cuentas.
* `src/ig_orchestrator/db/url_job_repository.py` para crear, consultar y actualizar trabajos de URL.
* `src/ig_orchestrator/db/download_repository.py` para crear, consultar y actualizar archivos descargados.
* `src/ig_orchestrator/db/run_repository.py` para crear y actualizar ejecuciones.
* `tests/test_db_repositories.py` con pruebas de integracion usando SQLite temporal.

### Modificado

* `src/ig_orchestrator/db/__init__.py` para exponer conexion, migraciones y repositorios.
* `src/ig_orchestrator/main.py` con un comando minimo `init-db`.
* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.4.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.4.0`.
* `tests/test_package_smoke.py` para esperar la version `1.4.0`.

### Resumen

La aplicacion puede inicializar SQLite sin borrar datos existentes, crear las
tablas de persistencia definidas en el plan y operar sobre batches, cuentas,
URL jobs, archivos descargados, runs y configuracion mediante repositorios
testeables.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`
* `python -m ig_orchestrator init-db --db-path <sqlite-temporal>`

## v1.3.0 - Tarea 3 - Modelos de dominio

Fecha: 2026-06-14

### Creado

* `src/ig_orchestrator/models/account.py` con `Account` y `AccountStatus`.
* `src/ig_orchestrator/models/app_config.py` con `AppConfig` y `ConfigValueType`.
* `src/ig_orchestrator/models/input_batch.py` con `InputBatch` y `InputBatchStatus`.
* `src/ig_orchestrator/models/url_job.py` con `UrlJob`, `PublicationType`, `UrlSource` y `UrlJobStatus`.
* `src/ig_orchestrator/models/download_file.py` con `DownloadFile`, `MediaType` y `DownloadFileStatus`.
* `src/ig_orchestrator/models/run_summary.py` con `RunSummary` y `RunStatus`.
* `src/ig_orchestrator/models/__init__.py` para exponer los modelos de dominio.
* `tests/test_models.py` con pruebas unitarias de creacion y validaciones minimas.

### Modificado

* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.3.0`.
* `pyproject.toml` para actualizar la version del paquete a `1.3.0`.
* `tests/test_package_smoke.py` para esperar la version `1.3.0`.

### Resumen

La aplicacion cuenta con modelos de dominio ligeros basados en `dataclasses`,
enums para estados y tipos definidos en el plan, y validaciones minimas para
identificadores, textos obligatorios, fechas, rutas, contadores y metadatos de
archivos.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.2.0 - Tarea 2 - Settings y configuracion

Fecha: 2026-06-13

### Creado

* `src/ig_orchestrator/settings.py` con `Settings`, `SettingsError` y `load_settings`.
* `tests/test_settings.py` con pruebas unitarias de carga, variables faltantes y variables reservadas opcionales.

### Modificado

* `src/ig_orchestrator/__init__.py` para actualizar la version del paquete a `1.2.0`.
* `pyproject.toml` para actualizar la version y declarar dependencias runtime de configuracion.
* `tests/test_package_smoke.py` para esperar la version `1.2.0`.

### Resumen

La aplicacion puede cargar configuracion desde `.env` y variables de entorno,
validando campos obligatorios con mensajes claros, convirtiendo rutas a
`pathlib.Path` y manteniendo la configuracion futura de renombrado/movimiento
final como opcional.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`

## v1.1.0 - Tarea 1 - Estructura base del proyecto

Fecha: 2026-06-13

### Creado

* `pyproject.toml` para empaquetar el proyecto con layout `src`.
* `.env.example` con las variables previstas para la serie `v1.x`.
* `src/ig_orchestrator/__init__.py`.
* `src/ig_orchestrator/__main__.py`.
* `src/ig_orchestrator/main.py`.
* `tests/test_package_smoke.py`.
* `data/.gitkeep`, `logs/.gitkeep` y `reports/.gitkeep`.
* `.vscode/launch.json` con configuraciones para depurar `ig_orchestrator` y ejecutar `pytest`.

### Modificado

* `README.md` con uso inicial.
* `requirements.txt` con dependencias base documentadas en el plan.
* `.gitignore` para proteger `.env`, sesiones de Telethon, SQLite y logs sin bloquear carpetas base.
* `tasks/Tarea1.md` para incluir `launch.json` en el alcance de la tarea.

### Resumen

El paquete se puede importar y ejecutar con `python -m ig_orchestrator`, mostrando
una salida minima sin implementar todavia logica de Telegram ni negocio. Tambien
queda disponible una configuracion compartida de VS Code para ejecutar y depurar
la aplicacion o los tests.

### Pruebas ejecutadas

* `python -m pytest`
* `python -m ig_orchestrator`
* `python -m json.tool .vscode\launch.json`

## Planificacion - Versionado por tarea

Fecha: 2026-06-13

### Modificado

* `tasks/Tarea1.md` a `tasks/Tarea24.md`: cada tarea ahora apunta a su minor propio, de `v1.1.0` a `v1.24.0`.
* `PLAN.md`: agregada convencion de versionado minor por tarea y patch por correccion.
* `Agents.md`: agregada instruccion para responder con comandos sugeridos de commit y tag.
* `.github/copilot-instructions.md`: agregada convencion de versionado por tarea.

## v1.0.1 - Planificacion inicial

Fecha: 2026-06-13

### Creado

* `Agents.md` con instrucciones base para IA.
* `.github/copilot-instructions.md` con instrucciones resumidas para Copilot.
* `tasks/Tarea1.md` a `tasks/Tarea24.md`.
* `config/batch.example.json` como ejemplo de entrada por lotes.
* `config/app.example.json` como ejemplo de configuracion operativa persistible en SQLite.

### Modificado

* `PLAN.md` reestructurado para `v1.0.1`.

### Notas

`v1.0.1` queda centrada en descarga, SQLite, reintentos y reportes. Renombrado, duplicados del renombrador y movimiento final quedan documentados como backlog posterior.
