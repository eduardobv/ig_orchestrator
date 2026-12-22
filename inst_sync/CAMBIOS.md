# Cambios entre versiones (qué hacer al replicar)

Una entrada por versión que pida algo más que copiar código. `sincronizar.bat` muestra las
entradas posteriores a la versión que tenías. Formato del título: `## vX.Y.Z · resumen`.

## v5.54.0 · No repetir stories
Sin SQL. Desde el PC: `empujar.bat`. **Actualiza el script de Tampermonkey a 3.13.0** en el Chrome de cada equipo que escanee.

## v5.53.1 · La instancia solo escanea las activas del PC
Sin SQL. Desde el PC: `empujar.bat`.

## v5.53.0 · La instancia avisa de lo que bajó
Sin SQL (la tabla se crea sola). Desde el PC: `empujar.bat`. **Actualiza las dos**: la instancia envía y el PC principal lo lee. En la carpeta compartida aparecerá `downloaded_INST1.json`.

## v5.51.0 · Chrome conecta solo
Sin SQL. Desde el PC: `empujar.bat`. En el Chrome de cada equipo que escanee, **actualiza el script de Tampermonkey a 3.12.0** (pega de nuevo `userscript/tampermonkey-save-url.js`).

## v5.50.0 · Stories sin lote
Sin SQL. Desde el PC: `empujar.bat`. **Actualiza también el PC principal** (él importa los paquetes). En la instancia, las stories que se hayan acumulado en la carpeta de trabajo saldrán en la primera publicación.

## v5.49.0 · La instancia escanea con lo que envía el PC
Sin SQL. Desde el PC: `empujar.bat`. La instancia debe tener rol WORKER en *Configuración > Instancias*. Solo se escanean las cuentas que ya están en su catálogo.

## v5.48.0 · Estado de escaneo entre instancias
Sin SQL (la tabla se crea sola al abrir la app). Desde el PC: `empujar.bat`. En la instancia, abre la app: aplica sola lo que envíe el PC. Para ver qué llegó: *Lote ▸ Intercambio y almacén ▸ Estado de escaneo entre instancias…*. El escaneo aún no usa esos datos.

## v5.47.0 · Descartes automáticos
Sin pasos nuevos: tras `empujar.bat`, la instancia aplica sola lo que envíe el PC (al abrir la app, al ejecutar un lote y antes de escanear). Vale lo indicado en v5.46.0 sobre *Configuración > Instancias*.

## v5.46.0 · Descartes entre instancias
Sin SQL. Desde el PC: `empujar.bat`. En la instancia, comprueba en *Configuración > Instancias* que la local es ella (rol WORKER) y tiene su carpeta compartida. Cuando quieras aplicar lo que envió el PC: *Lote ▸ Intercambio y almacén ▸ Descartes entre instancias… ▸ Aplicar ahora*.

## v5.23.0 · El estado de la cuenta sigue a su carpeta
Incluye `sql/003_status_follows_folder.sql`: `sincronizar.bat` lo aplica una vez (con copia de la base) y marca Eliminadas / Inactivas las cuentas que están en esas carpetas. Desde el PC: `empujar.bat`; en la instancia, `sincronizar.bat`.

## v5.4.0 · Posts y reels de cuentas privadas desde Chrome
Sin SQL (la tabla `chrome_downloads` se crea sola). En el Chrome de cada equipo que escanee, **actualiza el script de Tampermonkey a 3.7.0**. La carpeta de descarga de Chrome debe ser la carpeta de trabajo de esa instancia y la *Sesión HTTP* (Configuración > Ejecución) de una cuenta que siga a las privadas.

## v5.3.0 · Tabla de cuentas del escaneo de Chrome y escaneos guardados
Sin SQL ni pasos de datos (las tablas `chrome_scan_*` y los ajustes se crean solos al abrir la app). En el Chrome de cada equipo que escanee, **actualiza el script de Tampermonkey a 3.6.0** (pega de nuevo `userscript/tampermonkey-save-url.js`): sin él, 🛑 Parar no envía lo escaneado al GUI y la app no guarda cada cuenta al llegar.

## v4.46.0 · Cuarentena de cuentas
Sin SQL ni pasos de datos (tablas y estados se crean solos al abrir la app). **Actualiza INST1 y MAIN a la vez:** un package con cuentas en cuarentena exige 4.46.0 para importarse. La comprobación de existencia necesita salida a Instagram desde la instancia; revisa *Configuración > Ejecución > Cuarentena de cuentas*.

## v4.41.0 · Agregar lo completado a un package ya publicado
Sin pasos manuales de datos (las columnas `revision`/`batch_ids` de `exchange_publications` y `exchange_imports` se crean solas al abrir la app). **Actualiza INST1 y MAIN a la vez:** un MAIN anterior ignora las actualizaciones de un package ya importado.

## v4.38.0 · Run status más grande, URLs totales y botón Normalizar
Sin pasos manuales (solo código).

## v4.37.0 · Sin doble clic para ejecutar en la modal de lotes
Sin pasos manuales (solo código).

## v4.36.0 · Tabla de lotes ordenable con tiempo estimado
Sin pasos manuales (solo código; sin cambios de esquema ni ajustes). El estimado aparece cuando la instancia tiene telemetría de intentos completados.

## v4.31.0 · No publicar lotes con muchas URLs pendientes
Nuevo ajuste en *Configuración > Instancias*: «Máx. URLs pendientes para publicar solo» (def. 10). Se crea solo. Incluye `sql/001_reopen_publication_update212.sql`: `sincronizar.bat` lo aplica una vez y reabre la publicación del lote `descargas_2026_11_10_update212` en inst1 (en otras instancias no hace nada). Después, a mano en inst1: **copia** (no muevas) las carpetas `data\<cuenta>` del paquete publicado a la carpeta de trabajo sin sobrescribir, retira ese paquete de la carpeta compartida y no lo importes en el PC principal.

Tambien incluye `sql/002_resume_visible_update212.sql`: las cuentas de ese lote que el guard de bot caido dejo en FAILED con URLs pendientes pasan a PARTIAL, para que el lote vuelva a salir en la modal de lotes (pestaña de activos) y se pueda cargar y completar desde la GUI.

## v4.30.1 · Bot caído ahora se detecta
Sin pasos manuales: al abrir la app se añaden solos los códigos internos a `bot_errors` y se recuperan los jobs «sin respuesta» antiguos. Si un lote estaba parado por esto, reanúdalo tras actualizar.

## v4.20.0 · Descarga HTTP y bot caído
En cada instancia: *Configuración > Ejecución > Sesión HTTP* → pega la cookie `sessionid` de Instagram (puede ser otra cuenta) y pulsa **Probar sesión**. Sin ella la descarga HTTP no se usa (la detección de bot caído sí). La tabla `http_downloads` se crea sola; no hay SQL. Revisa que la URL de prueba (*Bot caído*) siga existiendo.

## v4.18.1 · inst_sync en dos partes
Desde el PC principal ejecuta `inst_sync\empujar.bat` (la ruta de la instancia está en `inst_sync\destino.txt`): copia el código y avisa si hace falta ejecutar `inst_sync\sincronizar.bat` en la instancia (ahora solo dependencias, SQL y base; ya no necesita `origen.txt`).

## v4.18.0 · inst_sync
Nuevo `sincronizar.bat`. Escribe en `inst_sync\origen.txt` la ruta del PC principal (una vez).
A partir de aquí basta con detener el batch y hacer doble clic.

## v4.17.0 · Renew
Sin pasos manuales. Renew no cambia el esquema de la base.

## v4.16.0 · Pausa entre URLs / bot sin respuesta
Sin pasos manuales. Nuevos ajustes en *Configuración > Ejecución* (se crean con su valor por defecto).

## v4.4.0 · cryptg
`cryptg` es obligatorio para descargas rápidas; el sync lo comprueba y lo instala.

## v4.32.0 · Preview del último post/reel
Nuevas dependencias: `pillow` y `opencv-python-headless` (menú *Preview* del catálogo).
Tras `empujar.bat`, ejecuta `sincronizar.bat` en la instancia (parte 2): usa el Python de `.venv` e instala `requirements.txt` solo, porque cambió.
Sin ese paso, *Preview* muestra «Pillow is not installed». Instalación manual, si hiciera falta, con el Python del entorno: `.venv\Scripts\python.exe -m pip install -r requirements.txt` (un `pip` global no sirve si la GUI arranca con `.venv`).
Sin cambios de datos.
