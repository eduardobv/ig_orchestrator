# ig_orchestrator

Orquestador para preparar, trazar y procesar descargas manuales de Instagram mediante un bot de Telegram.

El objetivo del proyecto es que el usuario escriba un lote de cuentas y URLs en JSON, la aplicacion lo importe a SQLite, procese las URLs en orden, use Telegram/Telethon para hablar con el bot de descarga, detecte los archivos que aparecen en la carpeta de Telegram Desktop, los mueva a una estructura por cuenta y deje trazabilidad en base de datos, logs y reportes.

Estado actual importante:

- El flujo real se ejecuta con `python -m ig_orchestrator --input config\batch.json` o con `--run`.
- El flujo real inicializa SQLite, importa el JSON, arranca Telethon, envia URLs al bot, espera descargas, mueve archivos y genera reporte Markdown.
- Cada `batch_name` se puede importar una sola vez. Una ejecucion interrumpida se retoma desde SQLite, nunca reimportando el mismo JSON.
- Un `--run` puede encadenar un lote nuevo con un lote pendiente, antes o despues.
- Tras importar un lote real se crea un backup en `config\bkp` y `batch.json` queda limpio para reutilizar sus cuentas.
- `--dry-run` sigue disponible para validar `.env`, JSON, SQLite y orquestacion sin Telegram y sin mover archivos.
- El orquestador puede ejecutar un post-proceso opcional despues del reporte.
  La configuracion interna de renombrado, duplicados y movimiento final sigue
  perteneciendo al script externo de Manual Rename Files.

## Que problema resuelve

El proceso manual original tiene muchas piezas dificiles de auditar: listas de URLs, mensajes al bot, descargas que aparecen en Telegram Desktop, carpetas por cuenta, errores temporales, errores definitivos y reintentos. Esta aplicacion intenta convertir ese proceso en una cola trazable:

1. Tomas un JSON con cuentas y URLs.
2. La aplicacion lo valida.
3. Lo importa a SQLite.
4. SQLite pasa a ser la fuente de verdad.
5. Cada URL se guarda como un trabajo individual.
6. Si una cuenta tiene `download_stories = true`, se genera automaticamente la URL de stories.
7. Las stories (generadas o de entrada) se procesan antes que reels/posts/highlights.
   Con `processing.stories_first` (default, Configuración) el lote hace dos
   barridas: todas las stories de todas las cuentas (primero las de prioridad,
   luego por orden de alta en el lote) y después el resto, de la cuenta con menos
   URLs a la que más (empate: más reels, menos posts, cuenta no nueva, orden del lote).
8. Los errores temporales se reintentan por rondas, al final de cada barrida.
9. Los errores definitivos quedan guardados sin reintento.
10. Los archivos descargados se asocian a la URL que los produjo.
11. Los archivos se mueven a carpetas por tipo.
12. La ejecucion queda reconstruible desde SQLite, logs y reportes.

## Estructura principal

```text
config/
  app.example.json       Plantilla de configuracion futura persistible.
  batch.example.json     Plantilla de lote de entrada.
  batch.json             Lote real local para ejecutar o depurar.

data/
  orchestrator.db        SQLite local, ignorado por git.

logs/
  app.log                Log global.
  YYYYMMDD_HHMMSS/
    username.log         Log por cuenta/run.

reports/
  run_YYYYMMDD_HHMMSS.md Reporte Markdown cuando se invoque el builder.

src/ig_orchestrator/
  main.py                Punto de entrada actual.
  settings.py            Lectura de .env.
  input/                 Parser/importador/clasificador de URLs.
  db/                    SQLite, schema y repositorios.
  orchestration/         Orquestadores y politica de reintentos.
  telegram/              Telethon (eventos + cryptg) y parser de respuestas del bot.
  filesystem/            Carpetas, watcher, clasificacion y movimiento.
  media_viewer/          Visor multimedia (PySide6, proceso propio).
  reports/               Reporte Markdown desde SQLite.
```

## Entorno del proyecto

### `.venv`

`.venv` es un entorno virtual de Python. Sirve para instalar las dependencias de este proyecto sin ensuciar el Python global de Windows.

Se crea una vez:

```bash
python -m venv .venv
```

Se activa en PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Despues instalas dependencias:

```bash
python -m pip install -r requirements.txt
```

VS Code puede usar ese Python para ejecutar tests y depurar. La configuracion actual de tests apunta a:

```text
${workspaceFolder}/.venv/Scripts/python.exe
```

### `.env`

`.env` es el archivo local con configuracion de ejecucion. No se debe commitear porque contiene credenciales o datos de entorno.

La aplicacion lo lee desde el root del proyecto con `load_settings()` en `src/ig_orchestrator/settings.py`.

Variables obligatorias actuales:

```env
TELEGRAM_API_ID=
TELEGRAM_API_HASH=
TELETHON_SESSION_NAME=telegram_user_session
TELEGRAM_DOWNLOAD_BOT_USERNAME=@example_bot

TELEGRAM_DESKTOP_DOWNLOAD_FOLDER=C:\Users\eduba\Downloads\DW\Telegram_Desktop
WORKING_FOLDER=C:\Users\eduba\Downloads\DW\Telegram_Desktop
REPORTS_FOLDER=reports
SQLITE_DB_PATH=data\orchestrator.db

MAX_RETRIES=5
RETRY_BASE_SECONDS=90
RETRY_MAX_SECONDS=900
DOWNLOAD_WAIT_TIMEOUT_SECONDS=300
DOWNLOAD_STABLE_SECONDS=10
```

Variables opcionales de descarga de Telegram (v4.4.1): `TELEGRAM_DOWNLOAD_TEMP_FOLDER` (carpeta propia de descarga; vacío = la de Telegram Desktop), `TELEGRAM_PARALLEL_DOWNLOADS` (4) y `TELEGRAM_WATCHER_FALLBACK` (`false`: no busca ficheros en la carpeta de Telegram Desktop si la descarga directa falla).

Reiniciar lote (v4.11.0): *Lote > Reiniciar desde cero…* vuelve a ejecutar el lote entero desde pendiente. Stories de 1-2 items: se esperan sus adjuntos tras las miniaturas.

Informe de ejecución (v4.10.0): *Lote > Informe de ejecución…* muestra dónde se fue el tiempo de un lote y qué ajustes conviene cambiar.

Cola global de reintentos (v4.9.0): las URLs con error temporal se reintentan todas juntas al final del lote, sin bloquear a las demás cuentas.

Fin de la espera por conteo de items (v4.8.0): cada URL se da por terminada al llegar todos sus ficheros, en vez de esperar 10 s de silencio.

Ajustes de ejecución (v4.7.0): *Configuración > Ejecución* reúne reintentos, descargas, enlace grande, Instagram, Telethon y telemetría; prioridad GUI > `.env` > defecto.

Telemetría (v4.6.0): cada intento queda medido en la base de la GUI (`TELEMETRY_LEVEL`, `TELEMETRY_RETENTION_DAYS`).

Los reels de más de ~50 MB (para los que el bot solo da un enlace) se descargan directamente desde ese enlace (v4.5.0).

Variables opcionales de post-proceso:

```env
POST_PROCESS_ENABLED=false
POST_PROCESS_COMMAND=D:\Archivos\Scripts\IG\ManualRenameFiles\MRF_auto.bat
```

`POST_PROCESS_COMMAND` debe apuntar a un comando generico, normalmente un
`.bat` o `.cmd`. Para Manual Rename Files se recomienda usar `MRF_auto.bat`,
sin `pause`, y dejar `MRF.bat` para lanzamientos manuales. El orquestador no
anade parametros de renombrado al `batch.json`: esos valores siguen viviendo
dentro del script externo o su wrapper.

Variables opcionales reservadas:

```env
FINAL_BASE_FOLDER=G:\4K Stogram\00.FAVORITES
MANUAL_RENAME_BAT_PATH=C:\path\to\ManualRenameFiles.bat
MANUAL_RENAME_CONFIG_PATH=C:\path\to\config.json
```

Notas:

- `TELEGRAM_API_ID` y `TELEGRAM_API_HASH` vienen de la aplicacion creada en Telegram.
- `TELETHON_SESSION_NAME` define el nombre base del archivo de sesion de Telethon.
- `TELEGRAM_DOWNLOAD_BOT_USERNAME` es el bot al que se enviaran las URLs.
- `TELEGRAM_DESKTOP_DOWNLOAD_FOLDER` es donde Telegram Desktop deja los archivos descargados.
- `WORKING_FOLDER` es la carpeta base donde el orquestador crea `username/`.
  Las subcarpetas `story/`, `reels/` y `highlights/` aparecen solo cuando se
  mueve el primer archivo real de ese tipo.
- `SQLITE_DB_PATH` define la base SQLite local.

### `pyproject.toml`

`pyproject.toml` describe el paquete Python:

- nombre del paquete;
- version;
- version minima de Python;
- dependencias runtime;
- layout `src`;
- configuracion de pytest.

Normalmente no tienes que tocarlo para ejecutar. Se modifica cuando cambia la version del proyecto, se anaden dependencias reales o cambia la configuracion de empaquetado/tests.

### `telegram_user_session.session`

`telegram_user_session.session` es el archivo de sesion de Telethon. Guarda la sesion local de tu usuario de Telegram para no pedir login en cada ejecucion.

El nombre sale de:

```env
TELETHON_SESSION_NAME=telegram_user_session
```

Si ese valor es `telegram_user_session`, Telethon crea o reutiliza:

```text
telegram_user_session.session
```

Si borras ese archivo, o cambias `TELETHON_SESSION_NAME`, Telethon tendra que iniciar sesion de nuevo la proxima vez que se use el cliente real. En ese primer login puede pedir telefono, codigo de Telegram y, si aplica, password 2FA. No subas nunca este archivo a git.

## Configuracion del batch

`config/batch.example.json` es una plantilla. El sufijo `example` significa que sirve como ejemplo seguro.

Para ejecutar o depurar usa un archivo real como:

```text
config/batch.json
```

Ejemplo:

```json
{
  "schema_version": "1.0",
  "batch_name": "descargas_16_junio_2026",
  "defaults": {
    "download_stories": false,
    "start_now_date": "2026-06-16"
  },
  "accounts": [
    {
      "username": "missess91",
      "start_now_date": "2026-06-16",
      "download_stories": true,
      "urls": [
        "https://www.instagram.com/p/DZnUzdJAtiV/?img_index=1"
      ]
    }
  ]
}
```

Campos:

- `schema_version`: version del contrato JSON.
- `batch_name`: nombre humano del lote. SQLite tambien crea un `id` automatico, pero `batch_name` ayuda a reconocer el lote en logs, DB y resumen.
- `defaults`: valores heredados por las cuentas.
- `accounts`: lista de cuentas a procesar.
- `username`: cuenta de Instagram.
- `start_now_date`: fecha `YYYY-MM-DD`, obligatoria por cuenta o heredada de `defaults`.
- `download_stories`: si es `true`, se genera `https://www.instagram.com/stories/{username}/`.
- `urls`: posts, reels, stories o highlights manuales.

Reglas de validacion:

- El JSON raiz debe ser un objeto.
- `batch_name` no puede estar vacio.
- Debe existir al menos una cuenta.
- Un `username` vacio se ignora.
- `start_now_date` debe ser `YYYY-MM-DD`.
- `download_stories` debe ser booleano.
- Las URLs deben usar dominio de Instagram.
- Las URLs vacias se ignoran y los duplicados se registran sin procesarse dos veces.
- Una cuenta con `download_stories = true` puede tener `urls: []`.
- Una cuenta con `download_stories = false` y sin URLs se ignora y se informa en consola/log.
- `batch_name` debe ser nuevo. Si ya existe en SQLite, `--run` termina con error y sugiere `run_continue`.
- Antes de insertar el lote, las cuentas se ordenan en memoria: primero las que
  solo descargan stories (`download_stories = true` y `urls: []`) y despues
  por numero ascendente de URLs procesables. Los empates mantienen el orden
  original del JSON.
- Ese orden se conserva. Encima, el modo stories-first (activo por defecto)
  descarga primero todos los enlaces `STORY` del lote y deja las cuentas mixtas
  en `INCOMPLETE` hasta la segunda barrida (reels, posts, highlights). Se
  desactiva con un check en Configuración.

## GUI de escritorio

La GUI local se abre con:

```bash
python -m ig_orchestrator gui
```

*Ver > Visor multimedia...* abre un visor de la carpeta de descargas, con borrado a una papelera propia,
y de la biblioteca (Favs, Inactivas, Deleted, «Mostrar solo», búsqueda y limpieza de duplicados (también por contenido) borrado a una papelera en el mismo disco, creación y traslado de carpetas y cuentas, renombrado, conversión y traslado de ficheros)
(dependencias opcionales: `pip install -r requirements-viewer.txt`). Lo que borras en él no se vuelve a descargar.

El catalogo ordena primero las favoritas; despues las activas que tienen
`account_history.field1`, agrupadas por esa ruta; a continuacion las activas
sin ruta; luego las inactivas; y finalmente las desactivadas. Cada grupo ordena
los usernames alfabeticamente sin distinguir mayusculas y minusculas. La
cabecera indica siempre uno de estos contextos:
`NUEVO LOTE`, `EDITANDO LOTE REGISTRADO` o `LOTE YA INICIADO`. En el primero,
`Registrar lote nuevo` crea un borrador; al abrir o guardar uno existente, el
boton cambia a `Actualizar lote` y la cabecera muestra su nombre e ID.
`Ejecutar lote nuevo` registra el lote y lanza en segundo plano:

```bash
python -m ig_orchestrator run_continue --batch-id BATCH_ID
```

Un click izquierdo sobre una cuenta del catalogo carga el username seleccionado
en el editor. El doble click, ademas, abre su perfil. El click derecho
ofrece la misma accion `Abrir`, que intenta abrirlo en una pestaña de Chrome
activo (y usa el navegador predeterminado como fallback), ademas de `Inactivo`,
`Favorito`, `Quitar favorito`, `Delete` y `Activar`. Las favoritas aparecen en
verde y al inicio, las inactivas en amarillo suave y al final de las activas, y
las desactivadas en rojo al final del catalogo. Las cuentas agregadas a un
lote o descargadas hoy (cualquier lote, fecha local) se pintan en amarillo
claro; se recalcula al iniciar la app y al refrescar el catalogo. Las cuentas
ya agregadas al lote actual de esta ventana se resaltan en amarillo mas
intenso (prioridad sobre el color del dia).
`Delete` no borra datos: cambia `account_history.status` a `DISABLED`.
`Activar` las devuelve a `ENABLED`. El buscador del catalogo tiene un boton
`❌` para limpiar el filtro; al usar el menu contextual se conserva la
seleccion y el scroll. Si el texto del buscador coincide **exactamente** con un
username del catalogo y esa cuenta tiene `account_history.field1` (ruta de
carpeta), el resultado incluye **todas** las cuentas que comparten esa misma
ruta, no solo la coincidencia: la cuenta buscada aparece **primera** y el
resto de la carpeta después (en su orden original). Sin match exacto se
mantiene el filtro por substring. Una cuenta inactiva vuelve automaticamente a `ENABLED`
cuando participa en un lote real; un dry-run no modifica este estado.

`Lotes / ejecuciones (N)` abre un maestro con dos pestañas:

* **Activos** — GUARDADO, ejecuciones pendientes y POR RENOMBRAR. Columnas
  Fecha, Nombre, Batch ID, Estado, **URLs** (total de URLs de entrada del lote;
  no incluye stories generadas) y Cuentas. Un lote registrado queda `DRAFT`
  (`GUARDADO`): se puede recuperar, exportar, borrar o ejecutar. Al ejecutarlo
  cambia a `IMPORTED` y queda bloqueado para edición. Las ejecuciones con
  trabajo pendiente se reanudan; cuando las descargas terminan (o se marca
  **Ejecutado en otra instancia**) el lote pasa a `AWAITING_RENAME`
  (`POR RENOMBRAR`): se puede **Renombrar** o **Finalizar sin renombrar**.
  Solo entonces pasa a `COMPLETED` y sale de Activos. En Activos se pueden
  seleccionar un lote para ver sus **cuentas** (username, prio, URLs,
  stories, start date), **mover cuentas** a otro lote GUARDADO (o a uno
  nuevo), crear lotes vacíos, cambiar su nombre o borrarlos (las colas de
  ejecución se retiraron de la GUI en v3.21). En **Históricos** se puede
  **Recuperar** un lote que nunca se inició. Los lotes POR RENOMBRAR se
  renombran uno a uno; se puede ejecutar en una
  instancia y renombrar en otra. **Exportar** genera un JSON portable;
  **Importar** crea un DRAFT nuevo (nombre único si hay colisión).
* **Históricos** — lotes `COMPLETED` (carga al abrir la pestaña). Solo se
  pueden **Abrir (solo lectura)** o **Exportar**. Al abrir, la ventana
  principal muestra `HISTÓRICO · solo lectura` con las cuentas y progreso;
  se pueden inspeccionar URLs y abrir carpetas, pero no editar ni ejecutar.
  **Nuevo lote** sale del modo histórico.

`Nuevo lote` cierra el contexto editable actual sin tocarlo en SQLite, vacia
las cuentas y el editor, desvincula su ID y propone un nombre nuevo. Es la
accion que debe usarse antes de preparar otro lote. `Eliminar todo` sustituye
a `Limpiar lote`: en un lote nuevo vacia directamente sus cuentas; si se esta
editando un lote registrado, primero avisa con su nombre e ID. En este ultimo
caso la eliminacion queda en el borrador de pantalla y se persiste al pulsar
`Actualizar lote`. Un borrador registrado puede quedar temporalmente sin
cuentas y recuperarse despues, pero `Ejecutar` rechaza siempre un lote vacio.

El editor incluye `New account` y `Update`, desmarcados por defecto y
mutuamente excluyentes.

* **New account**: campos obligatorios `ownerId`, `startInitDate` (`YYYY-MM-DD`)
  y `path`. Se registra en el catálogo global y, al renombrar, genera bloques
  `--new-account`. En `account_history`: `user_ig_id = ownerId`,
  `field1 = path`, `field2 = startInitDate`.
* **Update**: solo `ownerId` y `path`. Sirve para cuentas que ya existen en la
  BBDD maestra pero faltan (o están incompletas) en el orquestador. Se registra
  de inmediato en `account_history` (id + path) **sin** pisar `field2` y **sin**
  generar `--new-account`. Los datos se guardan en el lote
  (`rename_owner_id` / `rename_destination_path` con `is_new_account=0`) y
  viajan en export/import, de modo que sobreviven al flujo multi-instancia
  (Registrar → Exportar → Ejecutado en otra instancia → Renombrar).

`path` es un combobox editable que propone, sin duplicados, los paths ya
guardados en `account_history.field1`. Al recuperar un lote, el botón
`Renombrar` conserva exactamente los bloques `--new-account` de las cuentas
marcadas como nuevas.

La salida se transmite al cuadro inferior sin congelar la ventana. Cada linea
se presenta con fecha y hora local hasta milisegundos, por ejemplo
`2026-06-21 17:48:57.983 Evento`. Durante el proceso se muestra el avance total
de cuentas y el avance de items de la cuenta actual, por ejemplo `10% (1/10)`.
La story generada tambien cuenta como item y los reintentos conservan el mismo
numero de item.

La tabla `Lote actual` se actualiza periódicamente desde SQLite durante el
proceso. Las cuentas completadas aparecen en verde, los reintentos en ámbar,
la cuenta en curso en azul, las pendientes en gris y los fallos en rojo. El
resumen indica cuántas están completas, en reintento y por terminar.
Si una cuenta está en **Reintento** o **Fallida**, el doble click (o el menú
contextual `Ver URLs en reintento…` / `Ver URLs fallidas…`) abre una ventana no
bloqueante con la lista de URLs afectadas (estado, error y reintentos). El
doble click sobre una fila de esa lista abre la URL en Chrome. Mientras el
lote sigue en ejecución, la lista se actualiza ~cada segundo.
Si la cuenta ya está **Completada** (aunque el lote siga con otras cuentas), el
menú contextual habilita `Ver URLs completadas…` y `Abrir carpeta` (abre en el
explorador la carpeta de descarga de esa cuenta, sin crearla si no existe). El
doble click en una fila Completada abre el listado de URLs completadas.
Al iniciar el lote, sus filas adoptan el orden persistido de procesamiento:
primero cuentas que solo descargan stories y despues menor numero de URLs. Los
refrescos conservan la seleccion. Durante una ejecucion, `Eliminar` permanece
disponible para cuentas pendientes o en proceso; tras confirmar, marca la
cuenta `FAILED` y sus URLs no terminales `FAILED_FINAL` con error
`MANUAL_ACCOUNT_REMOVAL`, sin borrar trazabilidad ni detener las demas cuentas.
Los botones `Subir`, `Bajar` y `Duplicar` estan ocultos en esta version.

`Detener proceso` termina el subproceso y, cuando éste se cierra, marca el
batch como `PARTIAL`. No reinicia ni elimina estados: las cuentas y URL jobs
ya completados permanecen completados y el lote vuelve a aparecer en
el maestro para continuar el trabajo restante. Tras detener, el click derecho
sobre una cuenta ofrece `Completar`: cierra como `FAILED_FINAL` sus URLs aún no
terminales, conserva el error previo cuando existe y marca la cuenta como
`COMPLETED`. Cuando todas las cuentas quedan completadas manualmente, el batch
pasa a `COMPLETED`.

El boton `Renombrar`, situado junto a las acciones del proceso, se habilita
cuando finaliza correctamente una ejecución real o cuando, tras detenerla,
todas las cuentas pendientes se han completado manualmente. No se habilita tras
un dry-run ni mientras queden cuentas abiertas. Al pulsarlo ejecuta en segundo
plano `ManualRenameFiles\main.py` con `--newRename`, toma `--startNowDate` del
`Start date` global,
agrega un bloque `--new-account USERNAME OWNER_ID START_INIT_DATE PATH` por
cada fila marcada como nueva y finalmente aplica `--no-duplicated
--move-renamed`. Tras el proceso se inspecciona `WORKING_FOLDER`: si quedan
carpetas de cuenta (no se llegaron a mover), el lote no se cierra y el botón
sigue activo para reintentar. Las rutas con espacios se transmiten como un
unico argumento y toda la salida se muestra en la misma consola con timestamp.
Justo antes de construir el comando, la GUI vuelve a leer el lote
desde SQLite; por ello una cancelacion, cierre y recuperacion conserva
`ownerId`, `path`, `startInitDate` y el flag de cuenta nueva.

Junto a `Renombrar` está **Renombrar Manual**, siempre habilitado. No lanza el
script: muestra un diálogo con el comando completo (línea lista para
PowerShell/cmd, resumen de parámetros y lista de argumentos), preferentemente
releído desde el lote activo o guardado en SQLite. Incluye **Copiar comando**
para ejecutarlo a mano fuera de la GUI.

La ventana inicial ocupa la mitad izquierda de la pantalla (960x1000 en un
monitor 1920x1080). El catalogo permanece a la izquierda; a su derecha, el
`Editor` ocupa la zona superior y `Cuentas del lote actual` la inferior, justo
antes de la caja de estado. `URLs`, `Cuentas del lote actual` y la caja de
estado muestran scroll vertical permanente y visible. El ancho inicial del
catalogo se ajusta al username mas largo. En vista árbol, el buscador del
catalogo selecciona la cuenta buscada (sin cargar el editor) para no tener que
localizarla a ojo entre las hermanas de carpeta. La tabla presenta `Username`,
`URLs`, `Estado`, `Stories` y `Start date`: username usa el mismo maximo del
catalogo, `Stories` muestra ✅/❌, y el resto reserva solo su contenido maximo
esperado. Encima de la tabla hay un buscador y un contador de cuentas. Al
agregar una cuenta, la tabla hace scroll y foco a esa fila sin seleccionarla,
para que el editor siga vacío. El encabezado `Username` ordena A-Z / Z-A. Se
pueden seleccionar varias cuentas (Ctrl/Shift) y usar `Guardar selección` para
registrar solo esas en un lote DRAFT; las demas permanecen en la mesa de
trabajo. `Registrar lote` sigue guardando todas.

Cuando el subproceso de un lote termina, la GUI reproduce el sonido de
finalizacion de Windows. Si no esta disponible, utiliza la campana de Tk.

Ejemplo con dos cuentas nuevas:

```text
python D:\Archivos\Scripts\IG\ManualRenameFiles\main.py --newRename --startNowDate "2026-07-16" --new-account "ddmarii" "436651863" "2025-12-14" "G:\4K Stogram\00.MODELS-D" --new-account "second_account" "987654321" "2026-01-10" "G:\4K Stogram\00.MODELS-C" --no-duplicated --move-renamed
```

Al iniciar, el campo `Batch name` se rellena con el ultimo lote ejecutado en
SQLite. Si no hay ejecuciones, usa el ultimo lote guardado; si la base esta
vacia, sugiere un nombre nuevo con timestamp.

Los campos `Start date` del lote y del editor de cuenta arrancan con la fecha
de hoy. Los checkboxes `Stories` y `New account` van juntos (el click en el
texto del label tambien conmuta). Al pulsar `Agregar/Actualizar`, el editor
limpia `username`, `Stories`, `New account`, sus campos condicionales y
`URLs`, pero mantiene el `Start date` de hoy. `Limpiar editor` tambien
deselecciona cualquier fila de `Lote actual`, de modo que el siguiente
guardado agrega una cuenta nueva en vez de actualizar la anterior.

El campo `URLs` acepta una URL por linea y tambien listas pegadas con comillas
y comas. Tras `Pegar` o `Normalizar`, el foco queda al final del listado.
`Pegar/Agregar` pega el portapapeles y ejecuta inmediatamente
`Agregar/Actualizar`; `Pegar` conserva el flujo de revision manual. Tras
`Agregar/Actualizar`, el Username se limpia también con el catálogo en árbol.
`Agregar/Actualizar` queda a la altura de Username. El resto de acciones
(`Pegar/Agregar`, `Pegar`, `Normalizar` y `Limpiar editor`) se apilan a
la altura del campo URLs. Junto al combobox Username hay un icono compacto
de portapapeles (pega la primera linea del clipboard) y un ❌ del mismo
tamaño que el del catálogo, que solo vacía Username. Click derecho en
Lote, Username, URLs y los buscadores del catálogo y del lote abre un menú
Cortar / Copiar / Pegar / Eliminar / Seleccionar todo. El boton
`Normalizar` convierte entradas como:

```text
"https://www.instagram.com/p/DaGP2rHuY0P/",
"https://www.instagram.com/p/DaLSvqrFK3P/?img_index=1",
```

en:

```text
https://www.instagram.com/p/DaGP2rHuY0P/
https://www.instagram.com/p/DaLSvqrFK3P/?img_index=1
```

## Como ejecutarlo

### Preparacion inicial

```powershell
cd d:\Archivos\Scripts\IG\Automatitation\ig_orchestrator
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
```

Despues edita `.env` con tus valores reales.

### Inicializar SQLite

```bash
python -m ig_orchestrator init-db
```

Tambien puedes pasar una ruta concreta:

```bash
python -m ig_orchestrator init-db --db-path data\orchestrator.db
```

### Publicación automática (instancia 24/7)

En la instancia WORKER (laptop): `Ajustes > Instancias`, registra la instancia local como `WORKER` con su «Carpeta compartida: ruta en ELLA misma», activa
**Publicar automáticamente** y elige MOVER/COPIAR. Al terminar un lote deja un paquete en la compartida; tambien `Lote > Intercambio y almacén > Publicar descargas...`.
En la principal: `Lote > Intercambio y almacén > Traer descargas...` muestra los paquetes; **Importar paquetes** copia los ficheros y crea el lote con los estados reales (listo para Renombrar).
Formato: `<instancia>_<lote>_<fecha>/{manifest.json, data/<cuenta>/...}`; el manifiesto se escribe el ultimo (`*.partial` = incompleto).

### Flujo de dos instancias (traer descargas)

1. `Ajustes > Instancias`: registra la otra instancia (p. ej. `inst1`) con su carpeta compartida (`exchange_path`, UNC o unidad) y pulsa **Probar**.
2. `Lote > Intercambio y almacén > Traer descargas…` (o el boton del dialogo de lotes): elige la instancia, escanea y pulsa **Traer todas las listas**.
   Copia verificada (`.part` + comprobacion de tamano), no sobrescribe (sufijo `_1` si el tamano difiere), no trae carpetas en uso y se puede cancelar.
3. Opcional: «Comparar con lote» y marcar el lote como **Ejecutado en otra instancia**; despues **Renombrar**.

### Renombrado integrado

`Renombrar` abre **Renombrar descargas**: elige dónde están los ficheros (tu carpeta de trabajo, la de otra instancia registrada o cualquier ruta), pulsa **Vista previa**,
revisa los nombres nuevos y **Ejecutar**. Mismo algoritmo que `ManualRenameFiles` (paridad probada), sin scripts externos. Ajustes: `Ajustes > Procesamiento` (motor integrado o `sc2`, vista previa)
y `Ajustes > Catalogo` (mantener `accounts_lite` actualizado o no).

### Renombrar sin la unidad G:

Si la biblioteca no está disponible, **Renombrar** usa el índice de la app y deja las carpetas renombradas en la carpeta de descargas como *pendientes de mover*.
Cuando vuelvas a conectar `G:`: **Lote → Renombrar → Mover renombradas pendientes…**. **Biblioteca → Verificar índice con el disco** compara el índice de una cuenta con sus carpetas.

### Almacén y volcado

`Ajustes > Catalogo` define una carpeta local de **almacén**. En *Renombrar* eliges el destino de las procesadas (Biblioteca o Almacén). Con el almacén, `G:` puede estar apagada:
cuando la conectes, **Lote > Intercambio y almacén > Pendiente de volcar a G:...** fusiona lo almacenado en su sitio (sin sobrescribir, con comprobación de tamaño).

### Catálogo avanzado

Clic derecho en una cuenta: **Ficha de la cuenta…**, **Mover cuentas seleccionadas** (Ctrl/Mayús para varias), **Abrir carpeta**, **Copiar ruta**, **Eliminar (a la papelera)…**.
También se puede arrastrar cuentas sobre una carpeta. **Biblioteca → Papelera…** restaura o vacía (pide escribir `ELIMINAR`).

### Eliminar carpeta vacía, papelera y almacén

Clic derecho en una carpeta → *Eliminar carpeta vacía…* (solo sin ficheros ni cuentas; con *Deshacer*). La papelera tiene caducidad configurable y permite quitar también las cuentas del catálogo. La barra de estado muestra lo que espera en el almacén.

### Estado según carpeta y ventanas

Mover una cuenta a una carpeta `…-Deleted` la marca como eliminada y a `…-Inactive` como inactiva (y sacarla de ellas la reactiva); la vista previa del plan lo muestra y *Deshacer* lo revierte. Las ventanas se abren centradas en el monitor.

### Mover cuentas

*Mover a otra carpeta…* abre un selector con **sugerencias** (`X ↔ X-Deleted/-Inactive`), **búsqueda** por nombre y **Nueva carpeta aquí…**. Con varias cuentas seleccionadas el clic derecho dice «Mover las N cuentas…».

### Sincronizar con el disco

`Catalogo > Sincronizar con el disco`: **Rapida** (solo relee lo que cambio, segundos), **Verificar categoria / cuenta** y **Verificacion completa** (relee todo, como `sc1 --complete`).
Solo a peticion. No toca el disco; lo distinto (carpetas nuevas, movidas, ausentes, ids distintos) aparece en **Hallazgos** para aceptarlo o ignorarlo.
Consola: `python -m ig_orchestrator scan [--scope all|category|account] [--path REL] [--account USER] [--deep]`.

### Cuenta que cambió de username

Clic derecho en la cuenta (o `Catalogo`) > **Cambio de username...**: renombra la carpeta, la cuenta (mismo id interno) y guarda el nombre antiguo como alias.
Si ya existe una cuenta/carpeta con el nombre nuevo se **fusionan** sin perder ficheros (identicos se retiran, duplicados por id de publicacion van a `_duplicates`).
`Catalogo > Revisar ids repetidos...` lista las cuentas que comparten id de Instagram (con pista) para resolverlas. Todo se puede **Deshacer** desde `Operaciones de disco`.

### Cuentas eliminadas en Instagram

`Catalogo > Marcar como eliminada...` (o clic derecho sobre la cuenta): pone la cuenta en `DELETED` y mueve su carpeta a `09.DELETED\<cuenta>`, con vista previa.
`Marcar varias...` acepta usernames pegados; `Restaurar cuenta eliminada...` la devuelve a su carpeta y estado anteriores; `Sugerir eliminadas...` propone candidatas
(cuentas con "no encontrada" en 2 o mas lotes; solo una pista); `Corregir estados segun carpeta...` marca, sin mover nada y con vista previa, las cuentas que ya estan en carpetas de eliminadas o inactivas (sincronizar con el disco tambien lo hace).
**Ocultar** (antes "Delete") solo oculta la cuenta del catalogo (`DISABLED`) y no mueve nada.

### Operaciones de disco desde el catálogo

En el árbol del catálogo (`Ver` → vista de árbol): clic derecho en una **carpeta** → *Nueva carpeta…*, *Renombrar carpeta…*, *Mover a…*;
clic derecho en una **cuenta** → *Mover a otra carpeta…*. Siempre hay una vista previa; nada se sobrescribe. `Catalogo > Operaciones de disco...`
muestra el historial y permite **Deshacer**. Con `G:` desconectada las acciones se desactivan. Mientras exista, `accounts_lite` se mantiene al dia.

### Importar la biblioteca a la app (bdsc1 → bdapp)

Una sola vez (y cuando quieras refrescar): `Catalogo > Importar desde bdsc1...` o

```bash
python -m ig_orchestrator import-bdsc1 [--lite RUTA] [--complete RUTA] [--dry-run] [--no-media]
```

Antes: con G: conectada, ejecuta `sc1 --lite` y `--update` para refrescar `accounts_complete`.
Usa `--dry-run` / **Simular** para ver el resultado sin escribir. Hace copia de seguridad en `data/bkp/`.
Las cuentas que solo existen en G: entran como `ARCHIVED` (ocultas; `Ver > Mostrar biblioteca completa`).

### Auditar la biblioteca (solo lectura)

Compara `bdapp`, `accounts_lite`, `accounts_complete` y el disco, sin modificar nada:

```bash
python -m ig_orchestrator audit-library [--lite RUTA] [--complete RUTA] [--md salida.md] [--csv salida.csv] [--no-disk]
```

Sin `--lite` usa el ajuste `stories.accounts_db_path`; `--complete` por defecto es
`accounts_complete.sqlite` junto a lite. En la GUI: `Catalogo > Auditar biblioteca...`.
Codigos: `PATH_MISSING`, `OWNER_DUP`, `OWNER_MISMATCH`, `FOLDER_MISMATCH`, `ONLY_IN_APP`,
`ONLY_IN_LITE`, `COMPLETE_STALE`, `LAST_MODIFIED_MIXED`, `NAME_CASE`, `USERNAME_DUP`, `DISK_OFFLINE`.

### Ejecutar dry-run por linea de comando

```bash
python -m ig_orchestrator --input config\batch.json --dry-run
```

Salida esperada:

```text
Dry-run batch: descargas_16_junio_2026
Dry-run batch descargas_16_junio_2026: would process 1 pending account(s) and 6 URL(s); no Telegram messages sent and no files moved.
SQLite database: data\orchestrator.db
No Telegram messages were sent and no files were moved.
```

En dry-run:

- Se lee `.env`.
- Se inicializa SQLite si hace falta.
- Se importa `config/batch.json`.
- Se generan URL jobs, incluida la story generada si aplica.
- Se crean runs simulados en SQLite.
- Se escriben logs.
- No se envia nada a Telegram.
- No se mueven archivos.
- No se crean carpetas de cuenta por defecto.

### Ejecutar descarga real

```bash
python -m ig_orchestrator --input config\batch.json
```

Tambien puedes usar el modo explicito:

```bash
python -m ig_orchestrator --input config\batch.json --run
```

Este modo:

- Inicializa SQLite si hace falta.
- Rechaza el JSON si su `batch_name` ya existe.
- Importa un batch nuevo y registra sus usernames en `account_history`.
- Inserta y procesa primero las cuentas de solo stories; las demas se ordenan
  de menos a mas URLs para dejar al final las cuentas con mas descargas.
- Crea `config\bkp\{batch_name}_batch.json`.
- Limpia cada cuenta del JSON original dejando `username`, `start_now_date`, `download_stories: false` y `urls: []`.
- Arranca Telethon con la sesion indicada por `TELETHON_SESSION_NAME`.
- Procesa cuentas pendientes.
- Procesa primero stories generadas.
- Envia despues las URLs manuales al bot.
- Detecta archivos nuevos en `TELEGRAM_DESKTOP_DOWNLOAD_FOLDER`.
- Mueve archivos a `WORKING_FOLDER\username\...`.
- Aplica reintentos FIFO para errores temporales.
- Guarda estados, errores y archivos en SQLite.
- Genera un reporte Markdown en `REPORTS_FOLDER`.
- Si `POST_PROCESS_ENABLED=true`, y el batch no tuvo fallo de infraestructura,
  ejecuta `POST_PROCESS_COMMAND` despues de generar correctamente el reporte.
  Si ese comando falla, el batch y el reporte quedan informados como correctos,
  pero el proceso termina con fallo de post-proceso.

Salida orientativa:

```text
Batch processed: descargas_16_junio_2026
Completed 6/6 URLs; failed final 0; files 12.
SQLite database: data\orchestrator.db
Markdown report: reports\run_20260616_101530.md
```

### Continuar un lote interrumpido

```bash
python -m ig_orchestrator run_continue --batch-id 10
python -m ig_orchestrator run_continue --batch-name descargas_21_junio_2026
```

Sin selector, `run_continue` procesa todos los lotes con trabajo reanudable.

### Combinar pendientes con un lote nuevo

Primero termina el lote pendiente 10 y despues procesa el lote nuevo:

```bash
python -m ig_orchestrator --input config\batch.json --run --join-after-pending-batch-id 10
```

Primero procesa el lote nuevo y despues termina el lote pendiente 10:

```bash
python -m ig_orchestrator --input config\batch.json --run --join-before-pending-batch-id 10
```

Los lotes permanecen separados en SQLite y generan runs/reportes separados. El
id indicado debe existir y contener cuentas/URLs en estado reanudable.

### Ejecutar desde VS Code

Abre `.vscode/launch.json`.

Configuraciones disponibles:

- `Ejecutar: ig_orchestrator`: ejecuta el modo real sin depurador.
- `Depurar: ig_orchestrator`: ejecuta el modo real con breakpoints.
- `Tests: pytest`: ejecuta tests.
- `Depurar: dry-run batch`: dry-run con depurador.

Las configuraciones principales usan:

```json
"args": [
  "--input",
  "config/batch.json",
  "--run"
]
```

Para depurar:

1. Pon breakpoints en `src/ig_orchestrator/main.py`, `input/batch_importer.py` u `orchestration/batch_orchestrator.py`.
2. Selecciona `Depurar: ig_orchestrator`.
3. Pulsa `F5`.
4. Mira la terminal integrada, SQLite y logs.

## Flujo de ejecucion actual

```mermaid
flowchart TD
    A[Usuario ejecuta python -m ig_orchestrator] --> B{Argumentos}
    B -->|init-db| C[Inicializar SQLite]
    B -->|--input| D[Cargar .env]
    D --> E[Inicializar SQLite]
    E --> F[Parsear y validar batch JSON]
    F --> G[Importar batch a SQLite]
    G --> H[Crear repositorios SQLite]
    H --> I{Modo}
    I -->|--dry-run| J[Crear orquestadores en modo simulacion]
    J --> K[Registrar que cuentas y URLs se procesarian]
    K --> L[Actualizar runs simulados]
    L --> M[Mostrar resumen dry-run en consola]
    I -->|--run o sin --dry-run| N[Crear cliente Telethon y servicios reales]
    N --> O[Arrancar sesion Telegram]
    O --> P[Procesar batch real]
    P --> Q[Enviar URLs al bot]
    Q --> R[Esperar respuestas y descargas]
    R --> S[Mover archivos y guardar estados]
    S --> T[Aplicar reintentos si corresponde]
    T --> U[Generar reporte Markdown]
    U --> V{Post-proceso habilitado}
    V -->|no| W[Mostrar resumen real en consola]
    V -->|si| X[Ejecutar comando configurado]
    X --> W
```

Los dos modos comparten carga de `.env`, inicializacion de SQLite, validacion del JSON, importacion a SQLite y repositorios. La diferencia es que `--dry-run` se detiene en una simulacion trazable; `--run` arranca Telethon, habla con el bot, observa descargas, mueve archivos y escribe reporte.

## Flujo real entre modulos

Este diagrama describe como interactuan los modulos en una ejecucion real.

```mermaid
sequenceDiagram
    actor User as Usuario
    participant CLI as main.py
    participant Settings as settings.py
    participant Import as input.batch_importer
    participant DB as SQLite/repositorios
    participant Batch as BatchOrchestrator
    participant Account as AccountOrchestrator
    participant Job as UrlJobProcessor
    participant Bot as BotConversationService
    participant TG as TelethonTelegramClient
    participant Watcher as file_watcher
    participant Move as file_mover
    participant Report as MarkdownReportBuilder

    User->>CLI: python -m ig_orchestrator --input config/batch.json
    CLI->>Settings: load_settings()
    Settings-->>CLI: Settings
    CLI->>DB: init_database()
    CLI->>Import: import_batch_json()
    Import->>DB: input_batches, accounts, url_jobs
    CLI->>Batch: process_batch(batch_id)
    Batch->>Account: process_account(account_id)
    Account->>DB: cargar URL jobs pendientes
    Account->>Job: process(url_job_id)
    Job->>Bot: process_url_job(job)
    Bot->>TG: send_message_to_bot(url)
    TG-->>Bot: sent_message_id
    Bot->>TG: get_bot_messages_after()
    Bot->>Watcher: watch_downloaded_files()
    Watcher-->>Bot: archivos detectados
    Bot->>DB: download_files DETECTED
    Bot-->>Job: BotConversationResult
    Job->>Move: move_downloaded_files()
    Move-->>Job: archivos movidos/clasificados
    Job->>DB: url_job COMPLETED / RETRY_PENDING / FAILED_FINAL
    Account->>DB: resumen cuenta y reintentos FIFO
    Batch->>DB: resumen batch
    CLI->>Report: escribir reporte Markdown
```

## Que hace cada modulo

- `main.py`: punto de entrada. Soporta `init-db`, `audit-library`, `--input ... --run` y `--input ... --dry-run`.
- `settings.py`: lee `.env`, valida variables obligatorias y convierte rutas/numeros.
- `input/batch_json_parser.py`: valida el JSON de entrada.
- `input/batch_importer.py`: guarda batch, cuentas, settings no sensibles y URLs en SQLite.
- `input/url_classifier.py`: clasifica URLs como `POST`, `REEL`, `STORY`, `HIGHLIGHTS` o `UNKNOWN`.
- `db/*_repository.py`: encapsula lecturas/escrituras SQLite.
- `orchestration/batch_orchestrator.py`: procesa cuentas pendientes de un lote.
- `orchestration/post_processing.py`: ejecuta el comando opcional posterior al reporte.
- `orchestration/account_orchestrator.py`: ordena URLs, crea carpetas en modo real y aplica reintentos FIFO.
- `orchestration/retry_policy.py`: calcula si reintentar, cuanto esperar o marcar fallo final.
- `orchestration/url_job_processor.py`: procesa una URL, invoca Telegram, mueve archivos y actualiza estados.
- `telegram/telegram_client.py`: wrapper asincrono de Telethon.
- `telegram/bot_conversation_service.py`: envia URL al bot, lee respuestas, detecta errores y observa descargas.
- `telegram/bot_response_parser.py`: clasifica respuestas del bot.
- `filesystem/file_watcher.py`: detecta archivos nuevos/estables en la carpeta de Telegram.
- `filesystem/file_classifier.py`: clasifica extensiones como imagen, video o unknown.
- `filesystem/file_mover.py`: mueve descargas a la carpeta correcta.
- `reports/markdown_report_builder.py`: reconstruye un reporte Markdown desde SQLite.
- `logging_config.py`: configura `logs/app.log` y logs por cuenta.

## SQLite

La base configurada por defecto es:

```text
data\orchestrator.db
```

Tablas principales:

- `app_config`: configuracion operativa no sensible importada desde settings.
- `input_batches`: lotes importados.
- `accounts`: cuentas dentro de cada lote.
- `account_history`: usernames conocidos globalmente, sin repetir entre lotes.
- `url_jobs`: una fila por URL, incluida la story generada.
- `download_files`: archivos detectados/movidos.
- `runs`: ejecuciones y resumen.

La migracion se aplica automaticamente con `init-db` y tambien al iniciar una
ejecucion. La sentencia de creacion es:

```sql
CREATE TABLE IF NOT EXISTS account_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_ig_id TEXT,
    user_name TEXT NOT NULL COLLATE NOCASE,
    status TEXT NOT NULL DEFAULT 'ENABLED',
    field1 TEXT,
    field2 TEXT,
    is_favorite INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_account_history_user_name
ON account_history(user_name COLLATE NOCASE);
```

`status` admite `ENABLED`, `INACTIVE`, `DISABLED` y `CHANGED`.
`is_favorite` conserva el tag favorito de forma independiente. `user_ig_id`,
`status`, `field1` y `field2` quedan disponibles para actualizacion manual o
para otro proceso futuro. Un mismo `user_ig_id` puede aparecer con usernames
distintos.

Puedes inspeccionarla con cualquier visor SQLite o con la CLI de SQLite si la tienes instalada.

Estados relevantes:

- Batch: `DRAFT`, `IMPORTED`, `PROCESSING`, `COMPLETED`, `PARTIAL`, `FAILED`.
- Cuenta: `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`, `PARTIAL`, `INCOMPLETE`.
- URL: `PENDING`, `SENT_TO_BOT`, `WAITING_DOWNLOAD`, `DOWNLOADED`, `RETRY_PENDING`, `FAILED_TEMPORARY`, `FAILED_FINAL`, `CLASSIFIED`, `COMPLETED`.
- Archivo: `DETECTED`, `MOVED_TO_WORKING_FOLDER`, `CLASSIFIED_AS_REEL`, `CLASSIFIED_AS_POST`, `CLASSIFIED_AS_STORY`, `CLASSIFIED_AS_HIGHLIGHTS`, `FINALIZED`.

## Reglas de clasificacion

URLs:

- `/stories/highlights/...` -> `HIGHLIGHTS`
- `/stories/{username}/` -> `STORY`
- `/reel/...` -> `REEL`
- `/p/...?...img_index=...` -> `POST`
- `/p/...` sin `img_index` -> inicialmente `REEL`
- rutas Instagram desconocidas -> `UNKNOWN`

Archivos:

- Imagen: `.jpg`, `.jpeg`, `.png`, `.webp`
- Video: `.mp4`, `.mov`, `.mkv`, `.webm`
- Otro: `UNKNOWN`

Correccion posterior:

- Si una URL clasificada inicialmente como `REEL` descarga solo imagenes, se corrige a `POST`.

## Rutas de salida

### Logs

Log global:

```text
logs\app.log
```

Log por cuenta/run:

```text
logs\YYYYMMDD_HHMMSS\username.log
```

`YYYYMMDD_HHMMSS` se fija una sola vez al arrancar el comando. Una ejecucion
con varias cuentas, varios batches unidos o reintentos conserva siempre esa
misma carpeta. Si el mismo username vuelve a procesarse dentro de la ejecucion,
su contenido se agrega al mismo `username.log`.

Los logs incluyen `run_id` y `account_username`. El logger intenta redactar claves sensibles como `api_hash`, `token`, `session`, `phone`, `code`, etc.

### Descargas y carpetas de trabajo

Telegram Desktop descarga inicialmente en:

```text
TELEGRAM_DESKTOP_DOWNLOAD_FOLDER
```

El orquestador mueve a:

```text
WORKING_FOLDER\username\
WORKING_FOLDER\username\story\
WORKING_FOLDER\username\reels\
WORKING_FOLDER\username\highlights\
```

Reglas:

- `STORY` -> `username\story\`
- `HIGHLIGHTS` -> `username\highlights\`
- `REEL` con video -> `username\reels\`
- `POST` con imagen -> `username\`
- Si el destino existe, se agrega sufijo numerico: `archivo_1.jpg`, `archivo_2.jpg`, etc.

En dry-run no se mueven archivos ni se crean carpetas de cuenta por defecto.

Al finalizar cada lote real, el orquestador limpia los ficheros
`telegram_media*` que hayan quedado en la raiz de descargas de Telegram. En las
carpetas `reels\` de las cuentas del lote elimina un `*_1.mp4` solamente cuando
existe el archivo homologo sin `_1`. Esta limpieza no se ejecuta en dry-run.

La consola de estado de la GUI incluye el boton `Clean` para vaciar su texto
sin afectar el lote ni el proceso en ejecucion.

### Reportes

El builder de reportes escribe en:

```text
REPORTS_FOLDER\run_YYYYMMDD_HHMMSS.md
```

El reporte contiene una tabla:

```text
Username | Tipo | Urls | Fichero | Estado | Directory
```

En ejecucion real el entrypoint genera el reporte al terminar el batch. En dry-run no se genera automaticamente.

## Reintentos y errores esperados

Errores reintentables del bot:

```text
The service is overloaded, please try again later.
geoblock_required
Media not found or unavailable   # máx. 3 reintentos (tope propio)
```

Errores definitivos, sin reintento:

```text
We're sorry, we couldn't find that.
Stories for {username} not found
We can't get stories from a private account (instagram limit)
```

Otros errores comunes:

- Variables faltantes en `.env`: el comando falla con `Missing required environment variables`.
- JSON invalido: se indica linea/columna o campo problematico.
- Fecha invalida: `start_now_date must use YYYY-MM-DD format`.
- URL no Instagram: `must use an Instagram domain`.
- Sin archivos detectados tras enviar URL: se marca como reintentable.
- Fallo al mover archivo: se marca como reintentable con `MOVE_FILES_FAILED`.
- Telethon no instalado: instalar dependencias.
- Sesion Telethon invalida o ausente: Telethon pedira login cuando se use el cliente real.

Politica:

- Los reintentos no son inmediatos mientras queden URLs nuevas.
- Primero se procesan stories generadas.
- Despues se procesan URLs manuales.
- Al final se procesa la cola FIFO de reintentos.
- Tras `MAX_RETRIES`, se marca `FAILED_FINAL`.
- `Media not found or unavailable` se reintenta como máximo **3 veces**, aunque
  `MAX_RETRIES` sea mayor; luego `FAILED_FINAL`. Antes de reintentar se consulta la página pública del post en Instagram (sin login): si es la página de error (`PolarisErrorRoot` + `httpErrorPage`) el post ya no existe → `FAILED_FINAL` con tipo `MEDIA_REMOVED`, sin reintentos; si la página es normal (`og:title`) o no se puede saber (muro de login, 429, red caída), se reintenta.
- Si el bot no devuelve ningún mensaje ni archivo antes del timeout, se registra
  `NO_BOT_RESPONSE`. Se reintenta con la misma política y, al agotar
  `MAX_RETRIES`, termina en `FAILED_FINAL` sin bloquear las URLs siguientes.
- inst_sync (v4.18.0): `inst_sync\empujar.bat` (PC principal) copia por red el código a otra instancia y avisa si hay que ejecutar allí `inst_sync\sincronizar.bat` (dependencias, SQL, migraciones); ver `inst_sync/README.md`.
- Renew (v4.17.0): casilla del editor para volver a empezar el renombrado de una cuenta existente (ficheros solo-id de `G:` + descargados, desde la fecha del primer post); ver `docs/manual-usuario.md`.
- Pausa entre URLs (v4.16.0): `run.bot.between_urls_seconds` (2 s por defecto)
  espacia los envíos al bot. Tras una URL sin respuesta, la siguiente espera
  `run.bot.stall_probe_delay_seconds` (10 s); si tampoco responde, la app entra en
  **modo espera** (aviso en la barra de estado de la GUI) sin enviar más URLs hasta
  que el bot conteste, y recoge las respuestas de las dos aunque lleguen desordenadas
  (`run.bot.stall_enabled` lo desactiva). Ajustes en *Configuración > Ejecución*.
- Backoff por defecto: 90, 180, 360, 720, 900 segundos.
- Las stories tienen como máximo **2 reintentos** (v4.2.0), porque caducan.

`Stories for {username} not found` se reconoce como patron dinamico. Por
ejemplo, `Stories for superlisha not found` termina directamente como
`FAILED_FINAL`, con `last_error_type = STORIES_NOT_FOUND`.

En stories mixtas se descargan tanto videos como fotos. Los videos conservan el
nombre entregado por Telegram cuando existe. Las fotos sin nombre original se
guardan con:

```text
username-YYYYMMDD_HHMMSS.jpg
username-YYYYMMDD_HHMMSS_1.jpg
```

## Como saber que termino

En dry-run:

- El proceso termina cuando la consola muestra `No Telegram messages were sent and no files were moved.`
- El exit code debe ser `0`.
- SQLite contiene el batch, cuentas, URLs y runs simulados.
- Los logs quedan en `logs`.

En ejecucion real prevista:

- El batch termina con estado `COMPLETED`, `PARTIAL` o `FAILED`.
- El run tiene `finished_at`.
- La consola/log muestra resumen final.
- Cada URL queda en estado terminal, normalmente `COMPLETED` o `FAILED_FINAL`.
- El reporte Markdown queda escrito en `reports`.
- Si el post-proceso esta habilitado, la consola indica `Manual rename post-processing: success`
  o muestra el codigo de salida/error del comando externo.

## Tests

Ejecutar todos:

```bash
python -m pytest
```

Desde VS Code usa la configuracion:

```text
Tests: pytest
```

## Seguridad

No commitear:

- `.env`
- `*.session`
- `*.session-journal`
- bases SQLite reales: `data/*.db`, `*.sqlite`, `*.sqlite3`
- logs reales si contienen trazas personales

El `.gitignore` ya cubre estos archivos.

## Limitaciones actuales

- El reporte Markdown no se genera automaticamente en el dry-run actual.
- El orquestador solo invoca un comando externo de post-proceso. La logica de
  renombrado, limpieza de duplicados y movimiento final a `G:\4K Stogram` sigue
  fuera de este proyecto y pertenece a Manual Rename Files.

## Cuentas repetidas y username (v4.47.0)

Al agregar una cuenta que ya está en el lote, la GUI ofrece unir sus URLs y stories. Los campos de username no admiten enlaces. Ver `docs/manual-usuario.md` §4.

## Cuarentena de cuentas (v4.46.0)

Las cuentas bloqueadas o canceladas se apartan en `07.QUARANTINE` sin perder URLs ni descargas y se pueden verificar y continuar más tarde. Ver `docs/manual-usuario.md` §5.7.
