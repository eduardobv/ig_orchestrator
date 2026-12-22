# Manual de uso — ig_orchestrator (v3.12)

Referencia por pantalla y por opción de menú: **dónde está, qué hace y qué abre**. Para la explicación de cada novedad por separado y cómo probarla, ver `docs/tutorial-v3.md`.

> Convenciones: **Menú → Opción** = barra superior. «Clic derecho» = menú contextual. «Modal» = ventana que bloquea la principal hasta cerrarla.
> **G:** es la biblioteca (`G:\4K Stogram`). Muchas acciones de disco se desactivan si no está conectada.

---

## 1. Conceptos básicos

| Concepto | Qué es |
|---|---|
| **Catálogo** | Todas las cuentas de la biblioteca (una fila por cuenta en la base de datos de la app) y las carpetas donde viven. Se ve a la izquierda, en lista o en árbol. |
| **Lote** | Un conjunto de cuentas y URLs a descargar. Se edita a la derecha y se ejecuta con *Lote → Ejecutar*. |
| **Biblioteca (G:)** | El disco con las carpetas `categoría\grupo\cuenta`. La app la lee y la modifica, y guarda un índice de sus ficheros para poder trabajar sin ella. |
| **Almacén** | Carpeta local opcional donde esperan las cuentas ya renombradas hasta volcarlas a G:. |
| **Instancia** | Otro equipo (por ejemplo la laptop 24/7) que descarga y publica lotes. |
| **Papelera** | `G:\4K Stogram\.trash`: cuentas eliminadas recuperables. |

Estados de una cuenta: **Activa**, **Inactiva**, **Oculta (Disabled)**, **Cambiada**, **Archivada** (visible solo con *Ver → Mostrar biblioteca completa*), **Eliminada**.

---

## 2. Ventana principal

| Zona | Contenido |
|---|---|
| Barra de botones (iconos) | Nuevo lote, Registrar/actualizar, Lotes/ejecuciones, Ejecutar/Pausar/Reanudar (**un solo botón**: ▶ en reposo, ⏸ mientras corre el lote, ▶ al reanudar), Detener, Renombrar, Organizar stories y Traer carpetas de otra instancia (*pull*) y Visor multimedia (v5.24.0). *Renombrar manual* ya no está en la botonera: solo en *Lote → Renombrar manual*. Mismos atajos que los menús; cada icono tiene tooltip. |
| **Catálogo** (izquierda) | En vista árbol, botón de menú **Carpetas: …** (desde v4.34.0; sustituye a las casillas Deleted / Inactive). Modos: *Normal* (oculta `-Deleted` y `-Inactive`, por defecto), *+ Deleted*, *+ Inactive*, *+ Ambas*, y para repasar: *Solo Deleted*, *Solo Inactive*, *Solo Deleted + Inactive*. Si el modo no es Normal, el botón se resalta en rojo y negrita. Solo afecta al árbol: la búsqueda lo ignora y los selectores de carpeta siguen mostrándolo todo. También está como submenú «Carpetas» en el clic derecho de una carpeta. Se recuerda entre sesiones. Filtro de búsqueda, botón pegar, cambio lista/árbol. Al refrescarse, el árbol conserva las carpetas expandidas y el scroll. Clic derecho: ver §5. El campo del filtro solo admite caracteres de username (v4.47.0: no se pueden escribir ni pegar enlaces). El filtro busca por **username** (parte del nombre) o por **Owner ID**: pega el número (≥5 dígitos) de la página de Instagram y se muestra la cuenta cuyo Owner ID coincide exactamente, **entre todas las cuentas, también archivadas y eliminadas** aunque la vista no las muestre; el árbol abre su carpeta y la selecciona, y la barra de estado indica usuario y estado. Si no hay coincidencia, no pasa nada (los números no se toman como username). |
| **Modo scan** (v5.5.0) | Casilla justo debajo de *Modo fácil*, apagada al arrancar. Activa: cada cuenta que selecciones en el catálogo (lista o árbol, con clic, Mayús/Ctrl+clic o teclado) se **añade a las cuentas preparadas** (fondo azul; el texto de la casilla muestra cuántas) y las selecciones se acumulan. Después *Escaneo > Preparar escaneo en Chrome…* abre la ventana con esas cuentas (en vez de la selección actual). Ctrl+clic sobre una preparada la quita; el clic derecho del catálogo tiene **Añadir al scan** y **Quitar del scan** para las cuentas seleccionadas (v5.8.0). Se desactiva: al desmarcarla (avisa si hay cuentas preparadas, que se pierden), al cargar un lote (avisa; excepto el creado desde esa ventana) y al terminar de ejecutarse el lote creado con las cuentas preparadas. |
| **Modo fácil** (v4.42.0) | Casilla a la derecha de la barra superior, apagada al arrancar (no se recuerda entre sesiones). Activa: pasar el cursor sobre ciertos botones y casillas **del editor** los activa; el resto de la aplicación (incluidos modales) no reacciona. Por defecto: botones *Pegar/Agregar* y *Agregar/Actualizar* y casilla *Stories*; se cambia en *Configuración → Modo fácil* (v4.43.0). En el catálogo, un clic abre la cuenta en el navegador o pliega/despliega la carpeta; el clic derecho no cambia; Ctrl/Shift+clic y arrastrar siguen igual. Los campos de texto solo reciben foco con clic. |
| **Editor** (derecha) | Datos de la cuenta que vas a añadir al lote (§4). |
| **Cuentas del lote actual** | Tabla de cuentas del lote con estado por colores; clic derecho (§6). |
| Cabecera *Accounts in current batch* (v4.38.0) | A la derecha: **Tiempo estimado: …** (*Time estimated*, v4.45.0; a la izquierda de URLs): lo que tardaría en ejecutarse lo que falta de las cuentas del lote, stories incluidas; cambia al agregar o quitar cuentas. Es orientativo (no prevé reintentos); `--` con el lote vacío y `0s` si no queda nada. Después, **URLs: N** (total de URLs de todas las cuentas del lote, aunque el filtro oculte filas) y **Cuentas: N**. |
| Tabla *Accounts in current batch* (v4.27.0) | Durante una ejecución, la cuenta en descarga se resalta con un único color verde claro (el de la barra de progreso) y la tabla la mantiene a la vista; no altera tu selección. |
| Consola / *Estado de ejecución* | Log en vivo (*Ver → Estado de ejecución…*): Copiar, Copiar todo, Limpiar. Desde v4.38.0 la ventana abre en 900×560 y los botones Limpiar / Advertencia / Error / Cerrar siempre se ven. Desde v4.26.0 empieza con `Ejecutando batch N` (o `Ejecutando <cuentas> del batch N`), la configuración que marca la duración y el tiempo estimado (se actualiza en cada espera), y termina con un resumen de la cuenta y del batch. |
| Barra de estado | **Durante una ejecución (v4.26.0)**: `cuenta - N restantes - Bot[x] Http[y] \| Tiempo restante batch: … - Porcentaje descargado: …%`, con una línea de progreso fina encima (siempre verde claro, sin amarillo ni rojo; el color se cambia en *Configuración > Ejecución > Barra de progreso*). Fuera de una ejecución: mensaje actual, nº de cuentas e items del lote, el modo (*Nuevo lote*, *Editando lote*, *En ejecución*, *Histórico*) y, si hay cuentas esperando en el almacén, `Almacén: N cuenta(s) · tamaño pendientes` (y `· G: desconectada`). |

Colores del catálogo (configurables en Configuración → Interfaz): favorito, en lote, hoy, inactivo, disabled. Las cuentas **Eliminadas** usan el mismo color que *Disabled* (rojo suave).

**Ventanas:** todas las modales se abren centradas en el monitor de la ventana principal (cualquier resolución).

---

## 3. Menús de la barra superior

La barra es: **Archivo · Edición · Ver · Lote · Catálogo · Escaneo · Biblioteca · Configuración · Ayuda**. Las opciones relacionadas van juntas y separadas por líneas; los grupos de varias opciones (renombrar, intercambio, cuentas eliminadas, escaneo en disco) están en submenús **▸**. Dónde está cada cosa:

| Quiero… | Menú |
|---|---|
| Ejecutar, parar, pausar o reiniciar el lote; ejecutarlo por HTTP sin bot; ver stories e informe | **Lote** |
| Renombrar descargas (manual, selectivo, pendientes) | **Lote ▸ Renombrar ▸** |
| Traer/publicar descargas entre instancias, enviar descartes, almacén de volcado | **Lote ▸ Intercambio y almacén ▸** |
| Ver las descargas (fotos y vídeos) | **Ver ▸ Visor multimedia…** |
| Ver en el visor una cuenta o carpeta concreta | Clic derecho ▸ **Carpeta** (cuentas) o **Ver / copiar** (carpetas) |
| Abrir, marcar o cambiar de estado la cuenta seleccionada | **Catálogo** |
| Marcar cuentas eliminadas de Instagram | **Catálogo ▸ Cuentas eliminadas de Instagram ▸** |
| Sincronizar con el disco; escanear en Chrome; feed «Para ti» | **Escaneo** |
| Auditar, revisar estado, verificar índice, ids repetidos, importar, historial de disco, papelera | **Biblioteca** |

### Archivo

| Opción | Qué hace / qué abre |
|---|---|
| **Nuevo lote** | Limpia el editor y la tabla para empezar un lote nuevo (nombre y fecha por defecto). |
| **Registrar / actualizar lote** | Guarda el lote actual en la base de datos como borrador (DRAFT) o actualiza el existente. |
| **Lotes / ejecuciones…** | Modal con los lotes guardados y su estado (pendiente, en ejecución, completado, ejecutado en otra instancia…). Abrir, continuar o consultar un lote. |
| **Importar resultado de Chrome…** | Modal para pegar el resultado del escaneo de Chrome (`ig-scan-result/1`): vista previa por cuenta (URLs nuevas; ya en disco, que incluye las publicaciones completadas en lotes anteriores de esa cuenta —si borraste sus archivos, añade la URL a mano—, stories, bajadas en Chrome de cuentas privadas —entran completadas—, avisos), nombre del lote y **Crear lote**; el lote queda guardado y se ofrece abrirlo, listo para RUN. Las cuentas con error (`OWNER_MISMATCH`, `NOT_FOUND`…) no entran y se listan. |
| **Salir** | Cierra la app. |

### Edición

| Opción | Qué hace |
|---|---|
| **Pegar/Agregar** | Pega del portapapeles un username (y URLs) y lo añade/actualiza en el lote de una vez. |
| **Agregar/Actualizar** | Añade el contenido del editor al lote, o actualiza la cuenta si ya está. |
| **Pegar** | Pega URLs del portapapeles en el cuadro de URLs. Igual que **Ctrl+V** y *Pegar* del clic derecho: tras lo pegado añade un salto de línea, así la siguiente tanda empieza en línea nueva sin pulsar Enter. |
| **Copiar** (icono junto a *Pegar*) | En username, Owner Id, fecha del primer post y ruta: copia el valor del campo al portapapeles (vacío = no hace nada). |
| **Normalizar** (varita, encima de *Limpiar editor*) | Limpia y ordena las URLs del cuadro (quita vacías y duplicadas). Estuvo oculto de v3.25 a v4.37; vuelve en v4.38.0. |
| **Limpiar editor** | Vacía los campos del editor. |
| **Eliminar selección / Eliminar todo** | Quita cuentas del lote actual (no toca el catálogo ni el disco). |

### Ver

| Opción | Qué hace |
|---|---|
| **Estado de ejecución…** | Abre/oculta la ventana de log. |
| **Visor multimedia…** (v5.24.0) | Abre el visor de la carpeta de descargas (§7b). También con su botón de la barra. |
| **Catálogo en lista / en árbol** | Cambia la vista del catálogo. El **árbol** es necesario para las acciones sobre carpetas, selección múltiple y arrastrar. |
| **Mostrar biblioteca completa (archivadas)** | Incluye las cuentas archivadas (p. ej. importadas sin lote). Viene marcada por defecto y la app **recuerda** tu elección entre sesiones. |

### Lote

| Opción | Qué hace / qué abre |
|---|---|
| **Ejecutar** | Lanza el lote actual: envía URLs al bot de Telegram, espera descargas y las mueve a la carpeta de trabajo. Progreso en consola y tabla. |
| **Detener** | Detiene el proceso en curso (descarga o renombrado integrado; este último para antes de la siguiente cuenta). |
| **Pausar / Reanudar** (mismo botón que Ejecutar) | **Pausar** detiene el proceso y deja el lote en PARTIAL (el trabajo hecho se conserva); el icono pasa a *Reanudar* y continúa el mismo lote desde SQLite. |
| **Lotes / ejecuciones… > Reiniciar…** (botón y clic derecho, en Activos e Históricos) | Igual que *Reiniciar desde cero* pero sobre el lote seleccionado, en cualquier estado salvo GUARDADO y aunque la app se acabe de abrir. Avisa de que se pierde el estado actual y de que lo descargado se volverá a bajar (sufijo `_1`, `_2`… o pérdida si se limpian las carpetas); al confirmar reinicia y ejecuta. |
| **Lote > Reiniciar desde cero…** | Con el lote parado o pausado: tras confirmar, todas sus URLs y cuentas vuelven a pendiente (reintentos y errores a cero) y se ejecuta de nuevo desde el principio. Los archivos ya descargados no se borran (los nuevos llevan sufijo `_1`, `_2`…). Distinto de Reanudar, que continúa donde se quedó. |
| **Ejecutar tras Detener/Pausar** | Con un lote ya iniciado, Ejecutar lo **reanuda** (no intenta registrarlo de nuevo, así que no aparece «Batch name … already exists»). |
| **Lotes guardados y ejecuciones…** | Modal para organizar los lotes (ver «Modal» más abajo). |
| **Informe de ejecución…** | Abre el informe de tiempos del lote actual (o del último medido): resumen por fases, más lentos, tipos, errores, reintentos y recomendaciones; exporta a Markdown/CSV. |
| **Organizar stories…** | Modal *Stories Inbox*: elige la carpeta de entrada, *Guardar rutas* y *Ejecutar* para mover stories sueltas a la carpeta `story` de cada cuenta; al terminar muestra un **informe**: total movido, solo los ficheros con problema (duplicado, carpeta inexistente, cuenta no encontrada…), los ficheros que siguen en la carpeta (con nombre) o «carpeta vacía». **Forzar mover (sobrescribir)** reintenta los duplicados reemplazando el existente (pide confirmación). |
| **Intercambio y almacén ▸ Traer descargas…** | Modal para traer carpetas descargadas por otra instancia (origen, destino, comparar con lote, *Escanear*, *Traer seleccionadas/todas*, *Importar paquetes*). Desde v4.39.0: **Renombrar** (tras importar un paquete carga el lote importado y lanza el renombrado; solo habilitado mientras ese lote siga *Por renombrar* y sin cuentas renombradas), casilla **Solo nuevos** (activa por defecto: oculta los paquetes ya importados) y **Limpiar importados…** (borra de la carpeta compartida, con confirmación, los paquetes ya importados y sin archivos). Desde v4.41.0 un paquete que la instancia de origen **actualizó** (se agregó una cuenta después de publicarlo) sale como **Actualizado (rev N)**, cuenta como «nuevo» aunque ya lo hubieras importado, no se limpia y *Importar paquetes* trae solo la diferencia; al terminar muestra «Actualizado el package X: cuenta(s) @Y agregada(s)…». Desde v5.45.0, lo que ya habías **descartado** en el visor no vuelve con *Traer* ni con *Importar paquetes*: va a la papelera del visor (el resumen dice cuántos y se puede restaurar). |
| **Intercambio y almacén ▸ Publicar descargas…** | (En una instancia worker) crea un paquete en la carpeta compartida con carpetas y resultados del lote; modo *Mover* o *Copiar*. Desde v4.31.0 la lista tiene la columna **Pendientes** (URLs aún por descargar) y, si eliges lotes con pendientes, pide confirmación antes de publicar. Desde v5.50.0 cada paquete lleva además las **stories sin lote** (las de cuentas sin publicaciones nuevas): la ventana dice cuántas hay y se puede publicar aunque no haya ningún lote. Con la publicación automática salen solas al terminar un escaneo de Chrome o un lote. En el PC principal, *Traer descargas…* las muestra como «stories sin lote» y no crean lote: se renombran con el resto de la carpeta de descargas. |
| **Intercambio y almacén ▸ Descartes entre instancias…** | (v5.46.0) Lleva a otra instancia lo que descartaste en el visor, para que no lo vuelva a descargar. En `MAIN` muestra cuántas marcas se enviarían, a qué carpetas y el último envío: **Enviar ahora**. En `WORKER` muestra lo recibido, cuántas marcas añade o quita: **Aplicar ahora**. Desde v5.47.0 además se hace **solo**: `MAIN` envía al abrir la app, al abrir *Traer descargas…* y al cerrar el visor; `WORKER` aplica al abrir la app, al ejecutar un lote y antes de preparar un escaneo. La consola lo indica. |
| **Intercambio y almacén ▸ Estado de escaneo entre instancias…** | (v5.48.0) Lleva a otra instancia lo que esta sabe de cada cuenta activa: desde dónde escanear y qué publicaciones ya tiene. En `MAIN` muestra cuántas cuentas se enviarían, a qué carpetas y el último envío: **Enviar ahora**. En `WORKER` muestra lo recibido (cuentas, cuántas están en su catálogo y cuántas tienen índice propio): **Aplicar ahora**. Se hace también **solo**, como los descartes y además tras renombrar y volcar el almacén. Desde v5.49.0 el escaneo de Chrome de una instancia que no es `MAIN` usa estos datos: escanea cuentas sin índice propio, desde el corte recibido (o el de sus propias descargas si es posterior) y sin volver a meter en el lote lo que el PC principal ya tiene. La ventana del escaneo dice cuántas cuentas los usan y avisa si tienen más de 7 días. |

#### Modal «Lotes guardados y ejecuciones»

**Tabla de lotes (Activos e Históricos, v4.36.0):** columnas Batch ID, Nombre, Estado, URLs, **Tiempo Estimado**, Fecha (`YYYY-MM-DD HH:MM.SS`) y Cuentas, cada una ajustada a su contenido. Pulsa el título de una columna para ordenar A→Z (otro clic, Z→A). *Tiempo Estimado* = URLs pendientes × (tiempo medio por URL de los últimos intentos completados + pausa entre URLs de la configuración actual); `—` si no hay pendientes o aún no hay datos de telemetría.

Pestañas **Activos** (GUARDADO, en ejecución, POR RENOMBRAR) e **Históricos** (COMPLETED). Ya no existe la cola de ejecución. Al seleccionar un lote activo, abajo aparece **Cuentas del lote**: username, prio, URLs, stories y start date; haz clic en el título de cualquier columna para ordenar (otra vez para invertir).

| Elemento | Qué hace |
|---|---|
| **Nuevo lote** | Pide un nombre y crea un lote GUARDADO vacío. |
| **Cambiar nombre** | Cambia el nombre del lote seleccionado (único; no el lote que se está ejecutando). |
| **Borrar lote** | Borra un lote GUARDADO, vacío o con cuentas, o uno que nunca se inició (pide confirmación). Un lote con ejecuciones no se borra: usa *Finalizar sin renombrar*. |
| **Mover cuentas a…** | Con cuentas seleccionadas en la tabla de abajo: pide destino (un lote GUARDADO existente o **Nuevo lote…** con nombre sugerido). El destino debe ser GUARDADO. De un lote en ejecución solo se pueden mover cuentas sin empezar. Si la cuenta ya está en el destino, no se mueve nada. |
| **Importar / Exportar / Ejecutado en otra instancia** | Desde v4.22.0 están en la fila superior, junto a *Nuevo lote*, *Cambiar nombre* y *Borrar lote* (antes estaban abajo). Mismo comportamiento. |
| **Cargar** | (v4.22.0) Abre en la ventana principal el lote seleccionado, **sea cual sea su estado** (también PARTIAL, que no se puede Editar), sin ejecutarlo ni modificarlo: sirve para ver las URLs descargadas o completar cuentas. Va a la izquierda de *Editar*. Un lote POR RENOMBRAR queda listo para el botón Renombrar de la ventana principal. Con una ejecución en marcha no se permite. |
| **Sacar completadas…** | (v4.22.0) Con un lote **parado (PARTIAL)**: pide un nombre (sugerido `<lote>_LISTAS`) y mueve todas las cuentas COMPLETADAS a un lote nuevo **POR RENOMBRAR**, conservando Nueva / Update / Renew, URLs y su historial. Las incompletas se quedan en el lote original para reanudarlo. El lote nuevo se puede renombrar aquí o *Publicar descargas…* para que otra instancia lo traiga y renombre. No sirve si no hay completadas o si lo están todas (usa Renombrar). |
| **Editar** | Abre el lote GUARDADO en la ventana principal para modificarlo. |
| **Ejecutar** | Ejecuta (o reanuda) el lote seleccionado. El doble clic en la fila ya no lo lanza (desde v4.37.0, para no ejecutar un lote sin querer); solo funciona el botón. |
| **Renombrar** | Renombrado de ficheros de un lote POR RENOMBRAR. |
| **Renombrado selectivo…** | (v4.29.0) Modal para renombrar carpetas sueltas de la carpeta Telegram Desktop: *todo lo que haya* o *solo las marcadas* (clic en ☑); por cuenta, **Existente** (se usa lo registrado) o **Nueva** (Owner Id numérico, Post initial date AAAA-MM-DD y carpeta, aunque ya exista). *Continuar* abre la vista previa de §7.1 con «Forzar como nuevas» activa. |
| **Finalizar sin renombrar** | Pasa el lote a COMPLETED sin renombrar. |
| **Clic derecho > Informe de ejecución…** | En cualquier lote de la lista: abre su informe de telemetría (ver *Lote > Informe de ejecución…*). |
| **Recuperar** (Históricos) | Devuelve a GUARDADO un lote del histórico **que nunca se inició**. Los que ya se ejecutaron solo se abren en lectura. |
| **Renombrar ▸ Renombrar** | Modal **Renombrar descargas** (§7.1). Con el motor externo, lanza `ManualRenameFiles`. |
| **Renombrar ▸ Mover renombradas pendientes…** | Mueve a G: las carpetas renombradas mientras G: no estaba disponible (§7.2). |
| **Intercambio y almacén ▸ Pendiente de volcar a G:…** | Panel del almacén (§7.3). |
| **Renombrar ▸ Renombrar manual** | Muestra el comando de renombrado externo para copiarlo (solo motor `sc2`). |

### Catálogo

Acciones sobre la cuenta seleccionada (las mismas que en su clic derecho, §5.1).

| Opción | Qué hace / qué abre |
|---|---|
| **Abrir** | Carga la cuenta seleccionada en el editor. |
| **Ficha de la cuenta…** | Modal para editar id de Instagram, fecha del primer post, favorita, notas (§5.3). |
| **Favorito / Quitar favorito** | Marca o desmarca como favorita. |
| **Activar** · **Inactivo** · **Delete** | Estado Activa / Inactiva / Disabled (*Delete* deja de mostrarla como activa; no toca disco). |
| **Cuentas eliminadas de Instagram ▸** | Ciclo «eliminada en Instagram»: **Marcar como eliminada…** / **varias…** / **Restaurar cuenta eliminada…** (mueven la carpeta a su carpeta *-Deleted* o a la de eliminadas, con modal de destino editable, y cambian el estado), y **Sugerir eliminadas…** (cuentas que fallaron con «no encontrada» en ≥2 lotes) y **Corregir estados según carpeta…** (v5.23.0: vista previa de las cuentas cuyo estado no coincide con su carpeta; `09.DELETED` o *-Deleted* → Eliminada, `05.INACTIVE` o *-Inactive* → Inactiva; **Aplicar** no mueve nada y guarda el estado anterior). |
| **Cambió de username…** | Renombra la cuenta (misma cuenta, nuevo username) o la fusiona con otra existente; renombra la carpeta. |

### Escaneo

| Opción | Qué hace / qué abre |
|---|---|
| **Sincronizar con el disco ▸** | **Rápida** (solo lo que cambió), **Verificar categoría seleccionada**, **Verificar cuenta seleccionada**, **Verificación completa…** (lee todas las carpetas; lento), **Hallazgos de sincronización…** (ver §8). Desde v5.23.0 sincronizar también **corrige el estado** de las cuentas revisadas según su carpeta (eliminadas / inactivas); la consola lista los cambios. |
| **Preparar escaneo en Chrome…** / **(favoritos)…** | Abre la ventana de escaneo con la selección (carpetas o cuentas sueltas, en lista o árbol, varias con Ctrl/Mayús) o, con *(favoritos)*, con **todas las cuentas favoritas** sin seleccionar nada: ver «Escaneo de todas las favoritas». Ventana con **tabla de cuentas** (casillas para elegir cuáles entran, máximo 50; con favoritos, todas), opciones (like, stories, verificar últimos 0/24/48, velocidad), aviso de índice desfasado con *Sincronizar con disco* y el puente con Chrome en la misma ventana: ver «Ventana Preparar escaneo en Chrome: tabla de cuentas». Las cuentas sin ficheros en disco se omiten y se listan arriba. |
| **Escaneos de Chrome guardados…** | Lista los escaneos guardados (origen, estado, cuentas, escaneadas, pendientes, en lote). **Abrir** (o doble clic) reabre la ventana de escaneo con lo ya escaneado y lo pendiente para **continuar con las marcadas**; **Borrar** elimina solo su tabla. |
| **Escanear Para ti…** (v5.15.0) | Ventana para escanear el feed «Para ti» de instagram.com: ver «Ventana Escanear Para ti». |
| **Informes del feed…** | Informes de los escaneos del feed (todo lo visto, con veredicto y motivo). |
| **Posibles cuentas a seguir…** (v5.16.0) | Ventana para revisar las cuentas que el escaneo del feed «Para ti» encontró y no están en la app: ver «Ventana Posibles cuentas a seguir». |

### Biblioteca

| Opción | Qué hace / qué abre |
|---|---|
| **Auditar biblioteca…** | Modal de auditoría: compara `accounts_lite`/`accounts_complete` con el disco y la app, y revisa el índice de ficheros (`INDEX_MISSING`: hay ficheros según los contadores pero ninguno indexado; `INDEX_STALE`: un contador difiere del índice); exporta Markdown/CSV. |
| **Revisar análisis de estado…** | Revisión del análisis de estado de cuentas. |
| **Verificar índice con el disco** | Compara el índice de ficheros de la cuenta seleccionada con su carpeta (§8). |
| **Revisar ids repetidos…** | Modal con cuentas distintas que comparten id de Instagram (probable cambio de username); *Resolver…* fusiona o *No es renombrado* las ignora. |
| **Eliminar del catálogo (ya fusionada)…** | Quita del catálogo una cuenta que ya se fusionó en disco pero sigue listada (también en el clic derecho de la cuenta, §5.1). |
| **Importar desde bdsc1…** | Modal de importación única desde `accounts_lite/complete` (*Simular* primero, luego *Importar*; hace copia de seguridad). |
| **Operaciones de disco…** | Historial de movimientos/renombrados/fusiones con **Deshacer** (§8). |
| **Papelera…** | Modal de la papelera (§5.5). |

### Configuración

**Configuración…** abre la modal con pestañas (§9).

### Ayuda

**Acerca de**: versión de la app.

---

## 4. El editor del lote

| Campo | Para qué |
|---|---|
| **Lote / Fecha** | Nombre del lote (único; cuadro de 48 caracteres) y fecha de inicio (`startNowDate`, usada al renombrar). |
| **Username** | Cuenta a añadir. Solo letras, números, punto (.) y guion bajo (_), máx. 30 (desde v4.44.1): enlaces, `www`, `/`, `\` u otros caracteres se rechazan al agregar. Desde v4.47.0 tampoco se pueden escribir ni pegar: no entran en el campo (una tecla no válida suena; al pegar un enlace sale *Username no válido*). Se admite una `@` inicial y se limpian espacios o saltos de línea sobrantes. Botones: pegar y limpiar. A la derecha, **OwnerId:** muestra el id de Instagram de la cuenta (solo lectura, se puede seleccionar y copiar). |
| **URLs** | Una por línea. Si alguna es de una publicación de una **cuenta privada** (id muy largo, p. ej. `/p/Deh0qN5tt…/`), al Agregar sale un aviso, **no se agrega** la cuenta y se ofrece marcarla como privada; el contador muestra «privadas: N». |
| **Stories** (casilla) / **Priority** | Genera la story de la cuenta y/o la prioriza. |
| **New account** | Marca una cuenta nueva. Muestra *Datos de cuenta nueva*: **Owner Id**, **Fecha del primer post**, **Ruta** (carpeta de la biblioteca donde irá). La Ruta es un campo con sugerencias: escribe `models-d` y lista esa carpeta primero, luego su contenido y el resto por orden alfabético; vacío (o con ▾) muestra primero las contenedoras (`00.MODELS-A`, `00.MODELS-B`…) y luego las demás. Flechas ↑↓ + Enter, clic para elegir, Esc para cerrar. |
| **Update** | Cuenta existente: muestra *Datos de catálogo (Actualizar)* con sus datos actuales. |
| **Renew** (v4.17.0) | Cuenta ya registrada cuyos ficheros en `G:` no tienen el formato final. Pide solo la **Fecha del primer post**; Owner Id y ruta se mantienen. Al renombrar, los ficheros de `G:` cuyo nombre es solo el media id se juntan con los descargados y se renombran todos como si la cuenta fuera nueva (los de `G:` en su sitio; los descargados se mueven después). Cualquier otro nombre se ignora. Excluyente con *New account* y *Update*; necesita `G:` conectado. |

Si pegas un username que está *Eliminada*, la app avisa y pregunta si añadirla igualmente.

**Cuenta repetida (v4.47.0).** Si al Agregar la cuenta ya está en *Cuentas del lote actual* (sin distinguir mayúsculas ni `@`), la modal *La cuenta ya existe en el lote* dice cuántas URLs nuevas se añadirían, cuántas repetidas se descartan y si se activan las stories, y pregunta si **unirlas**. **Sí**: queda una sola fila con las URLs de ambas, stories y prioridad si cualquiera las tenía; conserva la fecha y los datos *New account / Update / Renew* de la fila existente (si no tenía, toma los nuevos). **No**: no se agrega nada y el editor se conserva. Lo mismo si, editando una fila, cambias su username al de otra: al unir, la fila editada desaparece.

---

## 5. Menús contextuales del catálogo

### 5.1 Sobre una **cuenta** (fila de usuario)

| Opción | Qué hace |
|---|---|
El menú tiene **Abrir** y **Ficha** arriba, cuatro submenús por tema (**Marcas ▸**, **Estado ▸**, **Carpeta ▸**, **Escaneo ▸**), **Cambió de username…** y, al final y aparte, las acciones destructivas. La columna *Grupo* indica el submenú:

| Grupo | Opción | Qué hace |
|---|---|---|
| Ver | **Abrir** | Abre el perfil en Instagram y carga la cuenta en el editor. |
| Ver | **Ficha de la cuenta…** | Editar y copiar los datos de la cuenta (§5.3). **Es la forma de corregir un ownerId.** |
| Marcas | **Favorito / Quitar favorito** | Marca o desmarca favorita. |
| Marcas | **Marcar como privada / Quitar privada** | Cuenta privada de Instagram (el bot no descarga sus publicaciones). Se ve con **texto morado** en el catálogo. |
| Estado | **Activar** · **Inactivo** · **Delete** | Estado Activa / Inactive / Disabled. |
| Estado | **Marcar como eliminada… / Restaurar cuenta eliminada…** · **Poner en cuarentena…** | Ciclo de «eliminada en Instagram». |
| Carpeta | **Abrir carpeta** | Abre la carpeta de la cuenta en el Explorador. |
| Carpeta | **Ver en el visor: biblioteca** / **descargas** | Abre el visor multimedia en la carpeta de la cuenta (v5.30.0). Con varias seleccionadas, la primera. |
| Carpeta | **Copiar ruta** | Copia la ruta completa (una por línea si hay varias). |
| Carpeta | **Preview ▸ Preview last post / Preview last reel** | Abre una modal con la foto o el vídeo más reciente de la cuenta (v4.32.0): ver «Modal Preview» abajo. |
| Carpeta | **Mover a otra carpeta…** / **Mover las N cuentas a otra carpeta…** | Abre el **selector de carpeta destino** (§5.1.1). Con varias cuentas seleccionadas (Ctrl/Mayús; el clic derecho conserva la selección) el menú dice «Mover las N cuentas…». |
| Escaneo | **Verificar cuenta seleccionada** · **Preparar escaneo en Chrome…** · **Verificar últimos 48 h** · **Añadir/Quitar del scan** | Sincroniza esa cuenta con el disco. |
| (arriba) | **Cambió de username…** | Ver menú Catálogo. |
| Papelera | **Eliminar (a la papelera)…** | Envía la carpeta a la papelera (§5.5). |

**El estado sigue a la carpeta.** Al mover cuentas (o una carpeta con cuentas): si el destino es una carpeta `…-Deleted` (o la carpeta de eliminadas), las cuentas pasan a **Eliminada**; si es una carpeta `…-Inactive`, pasan a **Inactiva**; si salen de una de ellas hacia una carpeta normal, vuelven a su estado anterior (o Activa). La vista previa del plan lo avisa («Estado: @cuenta → Eliminada / Inactiva / Reactivada») y *Deshacer* lo revierte. Renombrar una carpeta no cambia estados.

#### 5.1.1 Selector de carpeta destino

| Zona | Qué hace |
|---|---|
| **Sugerencias** (hasta 3) | Carpetas «inversas» a donde está la cuenta: desde `X-Model` → `X-Model-Deleted`, `X-Model-Inactive` y la carpeta de eliminadas; desde `X-Model-Deleted` → `X-Model` y `X-Model-Inactive`; desde `X-Model-Inactive` → `X-Model` y `X-Model-Deleted`. También «donde estaba antes». Un clic elige la carpeta. Si la hermana no existe, aparece como **Crear «…»** (pide confirmación, la crea y la elige). |
| **Buscar carpeta** | Escribe parte del nombre: el árbol expande y selecciona la coincidencia. **Enter** o las flechas ↑↓ pasan a la siguiente; se indica «Coincidencia n de m». |
| **Árbol** | Todas las carpetas, también las archivadas. Doble clic o **Elegir** confirma la carpeta seleccionada. |
| **Nueva carpeta aquí…** | Crea una carpeta dentro de la seleccionada (en disco y catálogo, registrada en *Operaciones de disco*, se puede deshacer) y la selecciona. Si ya existe en el disco pero no está en el catálogo (p. ej. una carpeta vacía como `01.ACTIVE`), avisa y pregunta si **agregar la carpeta existente** al catálogo; nunca la reemplaza ni la borra. |

### 5.2 Sobre una **carpeta** (vista árbol)

| Opción | Qué hace |
|---|---|
| **Nueva carpeta…** | Crea una subcarpeta en disco **y** en el catálogo. |
| **Renombrar carpeta…** | Renombra en disco y actualiza las rutas de todas sus cuentas. |
| **Mover a…** / **Mover las N carpetas a…** | Mueve la carpeta (con sus cuentas) a otra. Con varias carpetas seleccionadas (Ctrl/Mayús; el clic derecho conserva la selección) las mueve todas en una sola operación con una vista previa y un *Deshacer*; las que no se puedan mover (ya están allí, nombre repetido…) se omiten con aviso, y una carpeta seleccionada dentro de otra seleccionada viaja con ella. Con varias seleccionadas, las demás opciones del menú se desactivan. También se pueden arrastrar varias carpetas. |
| **Eliminar carpeta vacía…** | Borra la carpeta (y sus subcarpetas) en disco y en el catálogo. **Solo** si no hay ficheros ni cuentas dentro; si no, el plan se bloquea y dice por qué. Con vista previa y *Deshacer*. |
| **Ver / copiar ▸ Ver en el visor: biblioteca** | Abre el visor multimedia en esa carpeta (v5.30.0). |
| **Ver / copiar ▸ Copiar ruta** | Copia al portapapeles la ruta completa de la carpeta en el disco. |
| **Preparar escaneo en Chrome…** | Igual que en el menú Catálogo, con todas las cuentas activas de la carpeta (recursivo): la tabla las lista todas y marca hasta 50. |
| **Verificar categoría seleccionada** | Sincroniza con el disco todas las cuentas de esa carpeta. |
| **Comprobar estado de las cuentas…** | Abre la modal *Estado de las cuentas* (ver 5.2b). Si el catálogo está en *Folders: Only Deleted / Only Inactive / Only both*, solo analiza las cuentas de las carpetas con ese sufijo (`-Deleted`, `-Inactive`), no todas las de la carpeta elegida. |

Las acciones sobre carpetas son estas siete.
Todas las operaciones de disco muestran primero una **vista previa** (*Operación de disco*: acciones, de/a, cuentas y carpetas afectadas) y solo se ejecutan con **Ejecutar**.

### 5.2b Estado de las cuentas (modal)

Se abre con **Comprobar estado de las cuentas…** en una carpeta (por ejemplo `09.DELETED`). Consulta en Instagram, de una en una y con una espera entre cada una, si las cuentas de esa carpeta (y de sus subcarpetas) siguen existiendo.

* **Tabla:** *Usuario*, *Estado* (✔ existe, ✘ no existe, ? sin respuesta, … pendiente), *Analizada* (fecha y hora de la respuesta), *Movida* (`MOVED`, en rojo, si la cuenta ya no está en la carpeta donde se analizó), *Ruta destino* (dónde está ahora, solo si fue movida) y *Ruta origen*. Pulsa la cabecera de cada columna para ordenar (otra vez para invertir). El selector **Mostrar** filtra por estado.
* **Análisis:** el desplegable lista los análisis guardados de esa carpeta (número, fecha, estado, total). **Nuevo análisis** toma una foto de las cuentas actuales; **Eliminar análisis** borra solo el análisis, nunca carpetas.
* **Iniciar / Reanudar:** comprueba las cuentas pendientes (las ya respondidas no se repiten; las «?» se reintentan). **Detener** para en cuanto termina la consulta en curso. Si Instagram responde **429**, la comprobación se detiene sola y avisa; el progreso queda guardado y se reanuda más tarde (sube la espera en *Configuración > Ejecución > Estado de cuentas de Instagram*).
* **Cuentas ya analizadas (reutilización):** al pulsar *Nuevo análisis*, las cuentas que otro análisis ya respondió en las últimas N horas (*Configuración > Catálogo*, 48 h por defecto) salen ya con su resultado y su fecha en *Analizada* (`(#12)` = análisis de origen) y **no se vuelven a consultar**; solo se consultan las que faltan o son más antiguas. Para volver a consultar también las ya analizadas, marca **Re-analizar las ya analizadas en otros análisis** y pulsa *Iniciar/Reanudar*.
* **Seleccionadas: N:** contador de filas seleccionadas (al lado de *Mostrar*). Las cuentas ya movidas no se pueden seleccionar y todos los botones de mover las ignoran; el filtro *Movidas* las muestra.
* **Mover no existentes:** selecciona de una vez todas las ✘ que no se hayan movido y abre el mismo flujo que *Mover seleccionadas…*.
* **Mover seleccionadas…:** elige una o varias filas (o **Seleccionar todas**, con el filtro puesto si solo quieres las ✘ o las ✔) y abre el selector de destino con sugerencias, búsqueda y *Nueva carpeta aquí*; después muestra la vista previa de la operación de disco. Se puede mover con el análisis parcial. Con muchas cuentas la preparación tarda (se mira el disco de cada una): la modal muestra «Preparando el movimiento…» con barra animada y no se puede cerrar hasta terminar.
* **Mover a cuarentena** (v4.46.0): las filas seleccionadas se verifican de nuevo y, tras confirmar, entran en cuarentena (§5.7). No funciona con el análisis en marcha.
* **Doble clic sobre una cuenta:** abre su perfil de Instagram en el navegador (atajo de *Abrir en el navegador*).
* **Clic derecho sobre una cuenta:** *Abrir en el navegador* (su perfil de Instagram) y *Abrir en el explorador* (su carpeta en la biblioteca).
* Cerrar la modal con una comprobación en marcha pregunta si detenerla; el análisis no se pierde.

Menú **Biblioteca > Revisar análisis de estado…** abre esta misma modal con **todos** los análisis guardados de cualquier carpeta (para revisarlos o mover cuentas más tarde); desde ahí no se puede crear un análisis nuevo (eso se hace con clic derecho en la carpeta).

### 5.3 Ficha de la cuenta (modal)

Todos los campos se pueden seleccionar y tienen un botón **Copiar**; **Copiar todo** deja un resumen de la cuenta en el portapapeles.

| Campo | Efecto |
|---|---|
| **Username** | Editable. Si lo cambias, al guardar se abre el flujo de **cambio de username** (vista previa; necesita G: conectada). |
| **Id de Instagram** | Solo dígitos. Avisa si otro registro tiene el mismo id, o si los ficheros de la cuenta son mayoritariamente de otro id. **No renombra ficheros.** |
| **Fecha del primer post** | `AAAA-MM-DD`, no futura. La usa el renombrado de cuentas nuevas. |
| **Favorita / Cuenta privada / Notas** | Libres. |
| **Ruta completa en disco** | Ruta absoluta de la carpeta de la cuenta (solo lectura, copiable). |
| Solo lectura | Estado, ruta relativa, estado de disco, contadores (posts/reels/stories/highlights), último contenido, nombres anteriores, últimos lotes y operaciones. |

*Guardar* valida; los errores bloquean, los avisos permiten «guardar de todos modos». Actualiza también `accounts_lite` si el espejo está activo.

### 5.4 Arrastrar y soltar

En el árbol, arrastra una o varias cuentas seleccionadas (o una carpeta) sobre otra carpeta: se abre la vista previa del plan; hasta pulsar **Ejecutar** no se mueve nada. No se mezclan cuentas y carpetas en un mismo arrastre.

### 5.5 Papelera

| Acción | Qué hace |
|---|---|
| **Eliminar (a la papelera)…** | Mueve la carpeta a `.trash\<fecha>__<usuario>` (instantáneo, mismo disco). La cuenta queda como *Eliminada* y sin carpeta. Bloqueada si está en un lote en ejecución, tiene datos pendientes en el almacén o G: no está disponible. |
| **Biblioteca → Papelera…** | Lista lo eliminado (ficheros, tamaño, fecha, **caducidad**, sitio original). **Restaurar** devuelve la carpeta si su sitio sigue libre. **Eliminar definitivamente / Vaciar papelera… / Vaciar caducadas…** borra de verdad y exige escribir `ELIMINAR`; después pregunta si quitar también las cuentas del **catálogo** (se conservan las que estén en algún lote). La caducidad se configura en Ajustes → Catálogo; la app **nunca borra sola**, solo avisa. |
| **Eliminar del catálogo (ya fusionada)…** | Para una cuenta que quedó listada tras fusionarla (*Revisar ids repetidos…* o *Cambió de username…*). Solo funciona si su carpeta **ya no está en disco** y hay una fusión suya en *Operaciones de disco*; si no, explica por qué. Pide confirmación, pasa sus lotes, URLs y nombre anterior a la cuenta destino y borra su fila. No toca archivos y no se puede deshacer. |

Para quitar una cuenta del **catálogo y del disco**: *Eliminar (a la papelera)…* y después *Papelera… → Vaciar* (la carpeta se borra de G:). La fila de la cuenta queda en el catálogo como *Eliminada* (no se borra de la base de datos).

### 5.5b Barra de desplazamiento

El catálogo (lista y árbol) tiene una barra vertical siempre visible a la derecha: arrástrala o haz clic para subir/bajar rápido sin la rueda del ratón.

### 5.6 Vista lista

Clic derecho sobre un nombre: mismo menú de cuenta (las acciones de carpeta y la selección múltiple requieren la vista árbol).

---

## 5.7 Cuarentena de cuentas (`07.QUARANTINE`, v4.46.0)

Para cuentas que dejan de estar disponibles (bloqueadas o canceladas; a veces vuelven a los pocos días). No se pierde nada: URLs completadas y pendientes, datos de renombrado, ficheros y la fecha, instancia, motivo y respuesta de cada comprobación.

**Cómo entra una cuenta**

| Vía | Cuándo |
|---|---|
| Automática, antes de la cuenta | La cuenta tiene **más de 30** URLs pendientes: se comprueba antes de enviar la primera. |
| Automática, durante la cuenta | Tras **3 errores seguidos** «Media not found or unavailable». |
| Tabla del lote → **Poner en cuarentena…** | Manual. Primero verifica; si no puede confirmar que no existe, pregunta si ponerla igualmente. No disponible durante una ejecución. |
| Catálogo (clic derecho en una cuenta) → **Poner en cuarentena…** | Igual, y mueve ya su carpeta. |
| *Estado de las cuentas* → **Mover a cuarentena** | Las filas seleccionadas: se verifican otra vez; con varias, solo entran las confirmadas como no disponibles. |

La automática solo actúa si la cuenta no existe **y** una cuenta que sabemos que existe sí responde. Con duda (red caída, límite de peticiones) la descarga sigue. Todo se ajusta en *Configuración > Ejecución > Cuarentena de cuentas*: activar/desactivar, URLs para comprobar antes (30), errores seguidos (3), lista de errores que cuentan, cuenta de control (`instagram`).

**En el catálogo** (vista árbol) aparece el nodo **07.QUARANTINE (N)**, dentro de la raíz de la biblioteca (`4K Stogram`) y en su orden entre las demás carpetas. Cada fila indica si es *cuenta nueva* o *cuenta existente*, si no se descargó nada o hay descargas y pendientes, y además *Disponible de nuevo*, *continuando en <lote>* o *pendiente de mover*. Una cuenta nueva solo se ve ahí; una existente sigue también en su carpeta, marcada *[en cuarentena]* y con color propio (sus opciones habituales no cambian). Doble clic: información. No se puede arrastrar.

| Clic derecho en una cuenta de 07.QUARANTINE | Qué hace |
|---|---|
| **Ver información** | Todos los datos guardados, historial (cuándo entró, en qué instancia, qué respondió la comprobación) y URLs con su estado. Botón *Copiar*. |
| **Verificar existencia** | Comprueba ahora. Si vuelve a estar, queda marcada *Disponible de nuevo*; **no sale sola**. |
| **Cambiar username…** | Para cuando la reconoces con otro nombre. Verifica el nuevo, compara el id de Instagram (avisa si es distinto) y muestra la vista previa. Si el nombre ya está en el catálogo, usa *Unificar*. |
| **Continuar descarga…** | Verifica antes. Añade las URLs no completadas (incluidas las «no disponibles» y highlights) a un lote nuevo o a un lote guardado que no se haya ejecutado. La cuenta sigue en cuarentena hasta renombrar ese lote. |
| **Renombrado selectivo…** | Renombra lo descargado (en `07.QUARANTINE`) con los datos guardados y lo mueve a su destino. Si quedan URLs pendientes, sigue en cuarentena. |
| **Unificar con otra cuenta…** | Pasa URLs, historial y ficheros a una cuenta existente. Con ids de Instagram distintos pide una segunda confirmación. Los ficheros sin renombrar siguen en cuarentena hasta renombrarlos. Si las dos cuentas tienen carpeta en la biblioteca, también se fusionan (se ve en la vista previa). |
| **Mover a la carpeta de cuarentena** | Solo si está *pendiente de mover*. |
| **Sacar de cuarentena** | Los ficheros sin renombrar vuelven a la carpeta de Telegram y la cuenta deja de estar en cuarentena; las URLs pendientes quedan en su lote de origen. |
| **Eliminar…** | Solo los ficheros de cuarentena van a la **papelera** (recuperables; restaurar la devuelve a cuarentena). La base conserva historial y URLs. Cuenta nueva: queda como eliminada. Cuenta existente: su carpeta no se toca y se pregunta si marcarla *Eliminada en Instagram*. |
| **Abrir carpeta** / **Abrir en Chrome** | La carpeta de sus ficheros / su perfil. |

Clic derecho en **07.QUARANTINE**: **Verificar todas** (con la espera de *Estado de cuentas* entre una y otra; se detiene ante un límite de peticiones), **Detener la verificación** y **Abrir carpeta**. La revisión es siempre manual.

**Renombrar un lote** con cuentas en cuarentena pide confirmación: «se moverán a 07.QUARANTINE **sin renombrar**» (si no descargaron nada se crea la carpeta vacía). Si el lote continúa una cuenta en cuarentena, sus ficheros anteriores vuelven a la carpeta de Telegram, se renombran con los nuevos y la cuenta sale de cuarentena. Con `G:` desconectada el movimiento queda pendiente.

**En la tabla del lote** la cuenta sale como *En cuarentena*; **Completar**, *Completar por bot/http*, *Pausar* y *Mover a lote guardado* quedan desactivados y **Información de cuarentena** abre su ficha. Si está en otro lote pendiente, al ejecutarlo se omite con aviso. Al agregarla desde el editor, la app lo avisa y ofrece *Continuar descarga* (las URLs escritas se suman a las pendientes si la verificación confirma que existe).

**Entre instancias:** si inst1 pone una cuenta en cuarentena, el package publicado lo incluye; al importarlo en PC1 aparece en cuarentena y el resultado del pull indica desde cuándo, en qué instancia y por qué. Vuelve a verificarla en PC1. Las dos instancias necesitan **4.46.0** o posterior.

---

## 6. Tabla «Cuentas del lote actual»

El clic derecho está agrupado: **Abrir en Chrome**; **Carpeta ▸** (*Abrir carpeta*, *Ver en el visor: descargas*, *Ver en el visor: biblioteca*); **Ejecutar / Parar / Renombrar**; y cuatro submenús: **Completar cuenta ▸** (*Completar*, *Completar por bot…*, *Descargar por http…*), **Sacar del lote ▸** (*Pausar…*, *Mover a nuevo lote guardado…*), **Ver URLs ▸** (pendientes, completadas, en reintento, fallidas) y **Cuarentena ▸** (*Poner en cuarentena…*, *Información de cuarentena*). Las filas de la tabla de abajo siguen describiendo cada opción por su nombre.

| Elemento | Qué hace |
|---|---|
| Doble clic | **Abre el perfil de la cuenta en Chrome** (como *Abrir en Chrome*). Antes abría *Ver URLs…*; ahora está en el clic derecho. |
| Clic derecho → **Abrir en Chrome** | Abre `instagram.com/<usuario>/` en una pestaña nueva de Chrome (o del navegador por defecto si no hay Chrome). |
| Clic derecho → **Completar** | Marca la cuenta como completada manualmente: lo que no terminó queda como fallido definitivo y las URLs ya fallidas conservan su error. Vale en lotes interrumpidos o fallidos y, desde v4.45.1, en lotes *POR RENOMBRAR* (p. ej. importados de otra instancia con cuentas incompletas), que siguen en ese estado. En un lote *POR RENOMBRAR*, **Ejecutar** no descarga nada: explica el estado y las opciones. |
| Clic derecho → **Ejecutar** / **Parar** / **Renombrar** (v4.25.0) | Bloque juntas, sobre una cuenta o varias seleccionadas de un lote guardado. Solo en la instancia local **MAIN** (en WORKER salen desactivadas) y solo aquí, no en la modal de lotes. **Ejecutar** descarga las seleccionadas no completadas ni renombradas (pide confirmar; una ejecución a la vez). **Parar ejecución cuenta** (antes *Parar*; desde v4.40.0 en cualquier instancia) detiene una ejecución de cuenta iniciada así o un *Completar por http…* en curso (la del lote entero se para con la barra); las paradas se reanudan con Ejecutar o desde el lote. **Renombrar** solo cuentas completadas y sin renombrar: abre la vista previa del renombrado integrado, limitada a ellas, y las marca *Renombrada x/y* sin cerrar el lote; el renombrado del lote y *Sacar completadas…* ya no las cuentan. |
| **Agregar a la publicación** (v4.41.0, solo WORKER) | Aparece sola al terminar *Completar por bot…* o *Completar por http…* con descargas nuevas, si el lote ya se publicó en un package: «¿Agregar lo descargado ahora de @X a ese package?». **Sí** copia a ese mismo package solo los ficheros nuevos de la cuenta, sube su revisión y confirma «La cuenta @X ha sido agregada al package Y». **No** solo deja lo descargado en la carpeta de trabajo (se podrá agregar completando otra vez). No se crea otro package. |
| Clic derecho → **Poner en cuarentena…** / **Información de cuarentena** (v4.46.0) | Aparta una cuenta que ya no está disponible, o abre su ficha de cuarentena. Ver §5.7. |
| Cuentas completadas con fallidas (v4.46.0) | El estado muestra «· N fallida(s)». Al importar de otra instancia, una cuenta sin pendientes y con descargas llega completada; si todo falló sin confirmar que no exista, sigue fallida. |
| Clic derecho → **Completar por bot…** (v4.40.0) | En cualquier instancia (MAIN o WORKER), sobre **una** cuenta con URLs fallidas (`FAILED_FINAL`, p. ej. «Media not found» del bot) en un lote no finalizado y sin ejecución en marcha. La modal pide *todas* o *las primeras N* URLs y **Parar tras N fallos seguidos** (3 por defecto, 0 = nunca; solo para esa ejecución). Reabre esas URLs y lanza el bot solo para esa cuenta; en la barra de estado se ve `Bot @cuenta: URL 7/35 · ok 4 · media not found 3 · otros 0 · último: …` (cuenta intentos, reintentos incluidos) y cada URL queda en la consola. Se detiene con **Parar ejecución cuenta** o al llegar al límite de fallos seguidos; lo no alcanzado vuelve a quedar como fallido y puedes seguir con **Completar por http…**. Si la cuenta ya estaba renombrada y descarga archivos nuevos, vuelve a *Por renombrar* (también tras un *Completar por http…* con descargas). Si la cuenta sigue fallida, ciérrala con **Completar** como siempre. |
| **Lote ▸ Ejecutar por HTTP…** (v5.40.0; Run normal desde v5.40.1) | Con el bot caído: ejecuta el lote abierto **como el Run normal** (mismo orden: de menos a más URLs; misma barra de estado y tabla en vivo; **Run desactivado y Detener/Pausar activos**) pero descargando por HTTP, sin Telegram. La modal explica las cifras (cuentas y URLs del lote, ya completadas, posts/reels por bajar y de cuántas cuentas, stories que se quedan para el bot) y pide *todas / primeras N* y la espera entre URLs (solo esta ejecución). Las cuentas con todas sus URLs bajadas pasan a Completadas y, si todas lo están, el lote a *Por renombrar*; stories y highlights quedan pendientes. Sin sesión HTTP se detiene con el aviso. |
| Clic derecho → **Descargar por http…** (antes *Completar por http…*, v4.21.0; v5.40.0: vale también con URLs *Pendientes* sin ejecutar; v5.40.1: se ejecuta como un Run de esa cuenta, con Detener) | Con el bot caído: descarga por HTTP los posts y reels que faltan de la cuenta, en cualquier estado. Pide *Descargar todas* o *Solo las primeras N* y la *Espera entre URLs* (solo para esa ejecución, no se guarda). El avance sale en la barra de estado. **Desde v4.23.0** la modal muestra en vivo «N URLs × X s = duración · terminaría hacia las HH:MM» (se recalcula al cambiar *todas*, *N* o la espera, y cada 15 s); cuenta solo la espera, no lo que tarda cada descarga. Requiere la sesión de *Configuración > Ejecución > Sesión HTTP* y que no haya ejecución en marcha. |
| Clic derecho → **Pausar (mover a lote guardado)…** | Selecciona una o varias cuentas **sin empezar** (estado pendiente, ninguna URL enviada) —también con el lote en ejecución— y pide confirmación. Las cuentas salen del lote y pasan a un lote **GUARDADO** (borrador) llamado `<lote>_PAUSA` (se amplía si ya existe; `_PAUSA2`… si el nombre está ocupado). El lote actual se da por terminado sin ellas y queda listo para renombrar; el lote guardado se ejecuta después desde *Lotes guardados*. Deshabilitado si alguna cuenta ya empezó o si pausarías todas. |
| Clic derecho → **Mover a nuevo lote guardado…** | Igual que *Pausar* (mismas condiciones: cuentas sin empezar, también con el lote en ejecución) pero **pregunta el nombre** del lote GUARDADO destino. Propone `<lote>_PARTE2` (o `_PARTE3`… si está usado); si escribes el nombre de un borrador existente, las cuentas se añaden a él. Rechaza el nombre del propio lote, el de un lote ya no borrador o un nombre vacío. |
| **Ver URLs pendientes…** (v4.21.0) | Igual que las siguientes, pero con todas las URLs que no están completadas, sea cual sea su estado (450 URLs y 200 completadas → 250). Incluye **Descargar por HTTP**. |
| **Ver URLs completadas / en reintento / fallidas…** | Modal con las URLs de ese estado; clic derecho en una URL: **Copiar**, **Abrir en Chrome**, **Copiar todas**. En *completadas*, *en reintento* y *pendientes* hay además selección múltiple y el botón **Descargar por HTTP** (v4.20.0): descarga las URLs elegidas (solo posts y reels) con la sesión de *Configuración > Ejecución > Sesión HTTP*, una cada 30 s (la franja nocturna usa su pausa), mostrando el avance; **Detener HTTP** la corta. La tabla se refresca sola y las URLs que se completan desaparecen de *en reintento*. En *completadas* pide confirmación (se vuelven a descargar; los archivos existentes se conservan). |
| **Abrir carpeta** | Abre la carpeta de descargas de la cuenta. |
| **Ver en el visor: descargas** / **biblioteca** | Abre el visor en la carpeta de la cuenta, también a media descarga (v5.30.0). |
| Botón **Eliminar** | Quita la cuenta del lote. |
| Colores | Verde = completada, ámbar = reintento, azul = procesando, gris = pendiente, rojo = fallida. |

---

## 7. Renombrar, mover y volcar

### 7.1 Renombrar descargas (modal)

| Elemento | Qué hace |
|---|---|
| **¿Dónde están los ficheros?** | Mi carpeta de trabajo, carpetas de instancias registradas, o cualquier ruta (*Examinar…*). |
| **Eliminar duplicados** | Borra los `_duplicated`. |
| **Mover a la biblioteca** | Mueve cada carpeta renombrada a su sitio. |
| **Resolver carpetas…** | (v4.30.0) Abre la modal de carpetas sin fecha de referencia (se abre sola al calcular la vista previa): fecha de inicio sugerida por carpeta (editable), «usar en todas» y «omitir cuenta». Si una carpeta no tiene ningún fichero con fecha en el nombre, sus ficheros con solo media id se tratan como nuevos desde esa fecha. |
| **⚠️ / ✅ junto a la cuenta** | (v4.30.0) ⚠️ si hay aviso o conflicto (la cuenta se abre sola), ✅ si no. Clic en una fila muestra el mensaje completo abajo (seleccionable); clic derecho o Ctrl+C para copiar el mensaje o todo. |
| **Forzar como nuevas** | (v4.29.0) Renombra como cuenta nueva aunque ya esté registrada. |
| **⚠ filas de aviso** | (v4.29.0) Cuentas que no se podrían renombrar (Owner Id inválido, sin fecha, ficheros `_unknown_`, errores). Al ejecutar se pregunta; si aceptas, esas carpetas solo se mueven sin renombrar. |

**Regla (v4.30.0):** ningún archivo descargado con solo media id pasa a la biblioteca sin que lo aceptes; si no se pudo renombrar, la cuenta no se mueve y el resultado dice «NEEDS_DECISION».

**Owner Id (v4.29.0):** en todos los campos editables solo se admiten dígitos 0-9; si se escribe o pega otra cosa, se rechaza y se avisa.
| **Usar el índice de la app** | Usa el índice en lugar de leer G:. Automático si G: no está. |
| **Destino de las procesadas** | *Biblioteca (G:)* o *Almacén (volcar después)*. |
| **Vista previa / Otra semilla** | Calcula todo sin tocar nada (árbol cuenta → fichero → nombre nuevo → fecha). Cualquier cambio de opción invalida la vista previa. |
| **Ejecutar** | Confirma y renombra en segundo plano; resumen por cuenta. Si la unidad de la biblioteca (G:) **no está conectada**, antes de empezar sale una modal: «se renombrará pero no se moverá a G:». **Aceptar** renombra las carpetas en su sitio (quedan pendientes de mover); **Cancelar** no hace nada. |

Estados: *Renombrar*, *Cuenta nueva*, *Renew* (cuenta existente renombrada otra vez desde la fecha del primer post; ficheros de `G:` solo-id + descargados), *Omitida* (con motivo), aviso `!`, *Conflicto al mover*, *Pendiente de mover*, *Referencia: índice*.

### 7.2 Mover renombradas pendientes
Con G: conectada, mueve las carpetas que se renombraron mientras no estaba. Nunca sobrescribe; un choque deja esa cuenta pendiente.

### 7.3 Pendiente de volcar a G: (almacén)
Lista del almacén: ficheros, tamaño, destino (*Nueva*, *Fusionar*, *Conflicto*, *Falta*) y estado. **Actualizar**, **Volcar seleccionadas**, **Volcar todo**, **Quitar volcadas de la lista**. Copia, verifica el tamaño y solo entonces borra del almacén; reanudable.

---

## 7b. Visor multimedia (v5.24.0; borrado v5.25.0; descartados v5.26.0; «Mostrar solo» v5.27.0; biblioteca v5.28.0; agrupaciones v5.29.0; abrir desde la app v5.30.0; borrar en la biblioteca v5.31.0; carpetas y ficha v5.32.0; duplicados v5.33.0; borrar duplicados v5.34.0; contenido idéntico v5.35.0; nueva carpeta v5.36.0; mover a… v5.37.0; mover varias v5.38.0; arrastrar y soltar v5.39.0)

**Ver → Visor multimedia…** o el botón con el icono de una foto. Es una ventana aparte, sobre la carpeta de descargas de Telegram (`TELEGRAM_DESKTOP_DOWNLOAD_FOLDER`) y sobre la biblioteca (`G:`). Se puede usar mientras corre un lote o un escaneo. Permite borrar (a una papelera propia en cada disco); no mueve ni renombra.

| Zona | Qué hace |
|---|---|
| Árbol (izquierda) | *Descargas* y sus subcarpetas con el número de elementos, *★ Favs*, *Inactivas*, *Deleted* y *Biblioteca (G:)*; buscador de carpeta o cuenta y filtro **Carpetas**. |
| Centro | Miniaturas (tamaño con el deslizador o **Ctrl+rueda**) o **Detalles** (columnas ordenables). *Ordenar* por antigüedad, nombre o tamaño; *Filtro* fotos / vídeos / otros; buscador; **Ver todo junto** reúne raíz, `reels`, `story` y `highlights` con etiqueta de origen. |
| Derecha | Vista previa y datos (fecha, tamaño, medidas, duración, media id, ruta). Se oculta con el botón *Vista previa*. |
| Vista grande | Doble clic o **Enter**. **←/→** anterior y siguiente, **Espacio** reproducir/pausar, **F** pantalla completa, rueda para zoom y arrastrar (fotos), **Esc** volver. |
| Clic derecho | Fichero: *Ver*, *Pantalla completa*, *Copiar ▸* (nombre, ruta, media id), *Abrir en el Explorador*, *Mover a…*, *Renombrar…* (`F2`), *Cambiar extensión ▸*, *Convertir…*, *Eliminar*. Carpeta: *Abrir*, *Mostrar solo ▸*, *Duplicados ▸*, *Nueva carpeta…* (solo carpetas de la biblioteca que no son una cuenta), *Mover a…* (cuentas y carpetas de la biblioteca, salvo las categorías de primer nivel), *Copiar ruta*, *Abrir en el Explorador*, *Eliminar*. |
| Teclas | **Retroceso** sube, **F5** actualiza, **Ctrl+A** todo, **Ctrl+I** invierte la selección, 🌙 tema oscuro. |
| Borrar | Botón **Eliminar**, **Supr**, clic derecho o el botón de la vista grande (ahí pasa al siguiente). **Seleccionar** pone casillas: cada clic marca o desmarca. **Ctrl+Z** deshace el último borrado de la sesión. |
| 🎞 Mostrar solo | **Storys / reels / posts / highlights** de todas las cuentas de debajo, juntos y con la etiqueta de la cuenta. Actúa sobre las carpetas seleccionadas; si no hay, sobre la que estás viendo (también por clic derecho en una carpeta). *Posts* es lo que no está en `reels`, `story` ni `highlights`. *Ordenar ▸ Cuenta* y el buscador funcionan por cuenta. Se sale con el árbol, la ruta superior o **Retroceso**. |
| 🗑 Papelera | Lista lo borrado (nombre, dónde estaba, tamaño, fecha). **Restaurar** uno o varios; **Vaciar…** borra para siempre, con confirmación. Nunca se vacía sola. |

**Borrar en la biblioteca** (v5.31.0)

* Igual que en Descargas (botón **Eliminar**, `Supr`, clic derecho), sobre **ficheros** de carpetas de cuentas y sobre carpetas de cuenta **ya vacías**. No se borran carpetas con ficheros ni contenedoras.
* Siempre confirma: ficheros, tamaño, cuentas y destino (`.trash\files` dentro de la biblioteca, en el mismo disco).
* El índice, los contadores y el *último contenido* de la cuenta se actualizan solos. Lo borrado no se vuelve a descargar (si no queda otra copia).
* **Deshacer** (`Ctrl+Z`) y **Papelera ▸ Restaurar** lo devuelven a la carpeta actual de la cuenta. **Vaciar** borra para siempre las dos papeleras.
* No deja borrar mientras la app está moviendo carpetas de la biblioteca o renombrando.

**Nueva carpeta** (v5.36.0)

* Clic derecho en una carpeta de la biblioteca (un grupo o una carpeta de persona; no en una cuenta ni en una agrupación) → **Nueva carpeta…**. Pide el nombre y enseña una **vista previa**; solo se crea al pulsar **Ejecutar**.
* Usa las mismas operaciones de disco que el catálogo de la app: queda en el diario y la carpeta aparece también en el catálogo. Nunca sobrescribe: si ya existe, o el nombre no es válido, el plan sale marcado con ✖ y no se puede ejecutar.
* **Ctrl+Z** la quita (solo si sigue vacía). No funciona mientras la app mueve carpetas de la biblioteca ni con `G:` desconectado.

**Mover a…** (v5.37.0)

* Clic derecho en una **cuenta** o en una **carpeta** de la biblioteca → **Mover a…**. Se abre el árbol de carpetas del catálogo (con buscador y un botón **Nueva carpeta…** para crear el destino ahí mismo); la carpeta que mueves y lo que tiene dentro no se ofrecen.
* La **vista previa** enseña el movimiento y, aparte, las cuentas que **cambian de estado**: al llevarlas a una carpeta `…-Inactive` pasan a *Inactiva*, a `…-Deleted` (o la de eliminadas) a *Eliminada*, y al sacarlas de ahí vuelven al estado que tenían. Solo se mueve al pulsar **Ejecutar**.
* Nunca sobrescribe: si el destino ya tiene una carpeta con ese nombre, el plan sale con ✖ y no se puede ejecutar. Las categorías de primer nivel (`00.MODELS-A`…) no se mueven. Una cuenta en un lote en ejecución tampoco.
* **Varias a la vez** (v5.38.0): selecciona cuentas o carpetas en el centro (casillas, `Ctrl`, `Mayús` o recuadro) y pulsa **📂 Mover…** de la barra, o clic derecho → **Mover a… (N)**. Todo va en una sola vista previa y se deshace con un solo `Ctrl+Z`. Mezclar cuentas y carpetas vale. Lo que va dentro de otra carpeta seleccionada viaja con ella; lo que no se puede mover (una categoría, algo que no está en el catálogo, un nombre que ya existe en el destino, una cuenta en un lote en ejecución) se **omite** con una nota en la vista previa y el resto se mueve. Si no queda nada, no se puede ejecutar.
* **Arrastrar y soltar** (v5.39.0): arrastra una o varias cuentas o carpetas (desde el centro o desde el propio árbol) y suéltalas sobre una carpeta **de la biblioteca** en el árbol de la izquierda. El árbol solo resalta las carpetas donde se puede soltar (no las cuentas, ni *Favs* / *Inactivas* / *Deleted*, ni Descargas, ni la propia carpeta). **Soltar no mueve nada todavía**: abre la misma vista previa que *Mover a…* y solo se mueve al pulsar **Ejecutar**. Se deshace con `Ctrl+Z`.
* Las carpetas contenedoras o de persona que se quedan sin cuentas **se conservan**; bórralas tú si quieres (con **Eliminar**, si están vacías).
* **Ctrl+Z** lo deshace (y devuelve el estado). Los hashes de duplicados de lo movido se olvidan y se recalculan cuando haga falta.
* No mueve mientras la app o un lote mueve carpetas de la biblioteca ni con `G:` desconectado. Antes de mover suelta la vista grande.

**Renombrar y cambiar extensión** (v5.41.0)

* Un fichero (varios, más abajo): `F2`, clic derecho → **Renombrar…** o el botón **✏ Renombrar**. En **Cambiar extensión ▸** hay `.jpeg` y `.jpg` (fotos), `.mp4` (vídeos) y **Otra…**.
* El diálogo enseña `nombre actual → nombre nuevo` y los avisos antes de aceptar. **Cambiar la extensión no convierte el contenido** (un `.webp` llamado `.jpeg` sigue siendo WEBP, y el diálogo lo dice).
* Avisa si el fichero deja de llamarse `{id}.ext` (deja de estar retenido antes de pasar a `G:`), si deja de cumplir `AAAA-MM-DD HH.MM.SS id_owner.ext`, si se pierde el media id (puede volver a descargarse) o si la extensión no la admite la app.
* Nunca sobrescribe: en Descargas, si el nombre existe no se renombra; en la biblioteca se añade ` (1)` y lo dice antes.
* No renombra: ficheros cambiados hace menos de 30 s o `.part`, la raíz de Descargas durante una ejecución, la biblioteca mientras la app mueve ficheros, ni desde la vista de Duplicados.
* `Ctrl+Z` deshace (solo en la sesión). Cada cambio queda anotado en `.trash\ops` (biblioteca) o `.visor_ops` (junto a Descargas).

**Renombrar varios** (v5.42.0)

* Selecciona ficheros y pulsa `F2`, **✏ Renombrar** o clic derecho → **Renombrar… (N)**. **Cambiar extensión ▸** también actúa sobre todos (`.jpeg`/`.jpg` si son fotos, `.mp4` si son vídeos; si hay mezcla, solo **Otra…**).
* **Patrón:** `{nombre}` el actual, `{id}` el media id, `{n}` un contador (`{nnn}` → `001`). La **extensión** va en su casilla (vacía: cada fichero conserva la suya). El contador sigue el orden en que se ven en pantalla.
* La vista previa enseña cada nombre; los **omitidos** (✖) y los que llevan avisos salen primero. El botón dice cuántos se van a renombrar.
* Un nombre que ya existe, aunque ese fichero también se vaya a renombrar, cuenta como ocupado: en Descargas se omite, en la biblioteca lleva sufijo. No hay intercambios de nombres.
* Un solo `Ctrl+Z` los devuelve todos. Los que en ese momento no se puedan devolver siguen pendientes para otro `Ctrl+Z`.
* Con muchos ficheros la vista previa tarda unos segundos.

**Convertir** (v5.43.0)

* Clic derecho en uno o varios ficheros → **Convertir…**. Fotos a `.jpeg` (una `.jpg` que por dentro es WEBP o PNG conserva el nombre y pasa a ser JPEG de verdad); vídeos a `.mp4`.
* Los vídeos se copian sin recodificar cuando se puede. La casilla **Recodificar los que no se puedan copiar** (marcada) permite hacerlo con los demás: tarda más y pierde algo de calidad. Hace falta `ffmpeg` en el PATH.
* La vista previa dice qué se omite: ya está en ese formato, imagen animada, falta `ffmpeg`, nombre ocupado (en la biblioteca lleva sufijo). La transparencia queda sobre blanco.
* El **original va a la papelera** del visor y el nuevo conserva la fecha del fichero. `Ctrl+Z` devuelve el original. **Vaciar** la papelera borra los originales y entonces ya no se puede deshacer.
* Mientras convierte hay barra de progreso y **Cancelar**: lo ya convertido se queda (se puede deshacer) y lo que estaba a medias se descarta.

**Mover ficheros** (v5.44.0)

* Selecciona uno o varios ficheros → clic derecho → **Mover a…** o botón **📂 Mover…**. Elige la carpeta (con buscador) y, si quieres, `reels`, `story` o `highlights`; debajo se ve la vista previa. También puedes **arrastrarlos** sobre una carpeta o cuenta del árbol: se abre la misma vista previa.
* Solo dentro del mismo árbol: de Descargas a Descargas o de la biblioteca a la biblioteca. En la biblioteca, el destino es una cuenta o una de sus tres subcarpetas.
* Los nombres no cambian. Si ya existe: en Descargas se omite; en la biblioteca lleva ` (1)`.
* La vista previa avisa al **pasar a otra cuenta** (la de origen puede volver a descargarlo) y dice qué **carpetas quedarán vacías** y se eliminarán (y la ficha, si la cuenta no está en ningún lote).
* `Ctrl+Z` devuelve los ficheros, las carpetas y la ficha.

**Duplicados** (v5.33.0)

* Botón **Duplicados ▾** (o clic derecho en una carpeta → **Duplicados ▸**) → *Mismo media id* o *Mismo tamaño y extensión*.
* Busca en las carpetas seleccionadas o, si no hay, en la que estás viendo, incluidas `reels`, `story` y `highlights`. Sirve una cuenta, *Favs*, *Inactivas*, *Deleted*, la biblioteca entera o Descargas (Descargas y biblioteca, por separado). Desde «Mostrar solo» busca solo ese tipo.
* Cada elemento muestra su cuenta, su ruta y su grupo; los grupos alternan el fondo. **se queda** marca el mayor (a igualdad, el más antiguo). **varias cuentas**: no se propone ninguno.
* La barra de estado resume grupos, cuántos sobrarían y su tamaño. **✖ Cancelar búsqueda** vuelve a la carpeta. **F5** repite la búsqueda.
* **Contenido idéntico** (v5.35.0): es la única comparación fiable, pero lee ficheros. Primero compara el tamaño, luego los primeros 64 KB y por último el fichero entero, y solo lee lo necesario. Si va a leer más de 256 MB, antes dice cuántos ficheros y cuántos GB (entre un mínimo y un máximo) y pregunta.
* Los hashes se guardan en `data/media_hashes.sqlite`: lo que no ha cambiado no se vuelve a leer, y si cancelas no pierdes lo calculado. Repetir una búsqueda es rápido. Si mueves una carpeta, se recalculan sus hashes.
* Con la biblioteca entera es cuestión de **horas** la primera vez (más de medio millón de ficheros comparten tamaño con otro). Hazlo por cuentas, carpetas o agrupaciones, y vuelve a lanzarlo cuando quieras.
* No lee ficheros modificados en los últimos 30 s; quedan contados como «no leídos».
* **Eliminar** (v5.34.0): como en el resto del visor, a la papelera y con `Ctrl+Z`.
* **☑ Marcar sobrantes** (solo *Mismo media id*) selecciona todos menos el que se queda; no marca grupos de varias cuentas y no borra nada. Revisa, quita o añade marcas con un clic y pulsa `Supr`.
* Antes de borrar se comprueba que la copia que se queda sigue en disco; si no, ese grupo no se toca. La confirmación avisa si algún grupo se quedaría **sin ninguna copia**.
* Si queda una copia con el mismo media id, lo borrado **no** se anota como descartado. Si lo borras de una cuenta y la copia está en otra, el escaneo de la primera puede volver a descargarlo.
* Miles de ficheros tardan un rato (8.000: unos 20 s en un disco rápido); la ventana no responde mientras tanto.
* *Mismo tamaño y extensión* da falsos positivos, sobre todo entre cuentas distintas: revisa antes de fiarte.
* Con la biblioteca entera tarda entre 1 y 2 minutos.

**Carpetas vacías y ficha** (v5.32.0)

* Las carpetas que se quedan sin ficheros se eliminan (`reels`, `story`, `highlights`, `tagged`, `.thumb.stogram` y la de la cuenta). La confirmación las lista.
* Sin carpeta de cuenta, la **ficha se elimina** del catálogo. Si la cuenta está en algún lote, se **conserva sin carpeta**; para volver a descargarla en un lote habrá que declararla como cuenta nueva.
* La carpeta de la cuenta se conserva si tiene un lote sin terminar, datos en el almacén o cuarentena activa.
* **Deshacer** y **Restaurar** recuperan carpetas y ficha. Recarga el catálogo en la app para verlo.

**Abrirlo en una carpeta** (v5.30.0): desde el clic derecho de una cuenta (catálogo o lote) o de una carpeta del árbol del catálogo. Si ya está abierto, va a esa carpeta y pasa al frente; no se abre un segundo visor. Solo abre carpetas de Descargas o de la biblioteca.

**Biblioteca (G:)** (v5.28.0)

* El árbol sale del catálogo: categorías, carpetas de persona, cuentas (también las eliminadas) y sus `reels`, `story` y `highlights`. En las carpetas el número es de **cuentas**; en una cuenta, de **ficheros** según el último escaneo. Verde: favorita; amarillo: inactiva; rojo: eliminada.
* El contenido de cada carpeta se lee del disco. No se actualiza solo: **F5**. Una carpeta que no esté en el catálogo no sale en el árbol, pero sí al abrir la que la contiene.
* Permite eliminar ficheros y carpetas vacías (ver arriba); no mueve ni renombra. Sin `G:` aparece deshabilitada, igual que las agrupaciones; conéctalo y pulsa **F5**.

**Agrupaciones y filtro** (v5.29.0)

| Apartado | Qué reúne |
|---|---|
| ★ Favs | Cuentas favoritas. |
| Inactivas | Estado Inactiva o dentro de `05.INACTIVE` o de una carpeta `-Inactive`. |
| Deleted | Estado Eliminada o dentro de `09.DELETED` o de una carpeta `-Deleted`. |

* La etiqueta de cada cuenta es la carpeta donde está. Al abrir una, la ruta de arriba pasa a ser la de la biblioteca; para volver a la agrupación, usa el árbol.
* **Carpetas** (*Normal*, *+ Deleted*, *+ Inactive*, *+ Ambas*, *Solo …*) decide qué eliminadas e inactivas se ven en Favs, en la biblioteca y en su *Mostrar solo*. *Inactivas* y *Deleted* no cambian. Si abres a propósito algo oculto, se muestra.
* **Mostrar solo** también actúa aquí: sobre toda la biblioteca, una categoría, una cuenta, las carpetas seleccionadas o una agrupación. Se puede revisar mientras carga. Lee las cuentas del catálogo: una carpeta que no esté en él no entra. Se ordena por **Cuenta**; con la biblioteca entera tarda y puede ocupar más de 1 GB de memoria.

**Qué pasa al borrar**

* Un fichero con media id se borra sin preguntar. Se pregunta si es una carpeta con contenido, o si es una foto o vídeo **sin media id** en el nombre (no se podrá recordar que lo descartaste).
* Va a `.papelera_visor`, al lado de la carpeta de descargas. Restaurar no sobrescribe: si ya hay otro con ese nombre, añade ` (1)`.
* Se quitan las carpetas `story`/`reels`/`highlights` y de cuenta que queden vacías (restaurar las recrea). El catálogo no se toca: Descargas no forma parte de él.
* No se borra lo modificado hace menos de 5 segundos (puede estar descargándose). Con un lote o un renombrado en marcha, los ficheros de la raíz no se pueden borrar y las carpetas de cuenta vacías se dejan.
* **Lo descartado cuenta como descargado** (v5.26.0): el escaneo de Chrome y la importación de su resultado no lo vuelven a pedir. Si aun así vuelve a llegar (lote, HTTP, Chrome y, desde v5.45.0, *Traer descargas* o *Importar paquetes*), va solo a la papelera y la consola o el log lo indican.
* Si la carpeta de la cuenta **conserva otra copia** del mismo media id, lo que borras no se marca como descartado (v5.45.0); al borrar la última, sí. Los sueltos de la raíz se comparan solo con la raíz.
* Para recuperarlo, **Restaurar** en la papelera: deja de contar como descartado. **Vaciar** la papelera no borra la marca.
* Solo se recuerdan los ficheros con media id en el nombre. Para llevar las marcas a otra instancia: se envían y se aplican solas (v5.47.0); para verlo o forzarlo, *Lote ▸ Intercambio y almacén ▸ Descartes entre instancias…*. Si borras algo por error, restáuralo: el siguiente envío quita la marca.
* Lo que se envía es la **lista completa**: si restauras algo, al volver a enviar y aplicar la marca desaparece allí. Lo que la otra instancia ya mandó a su papelera no vuelve solo.
* En la instancia que recibe, esas marcas no adelantan el corte del escaneo (solo evitan volver a bajar ese contenido) y solo actúan en la carpeta de esa cuenta.

La lista se actualiza sola cuando llegan o se mueven ficheros, sin perder la posición. Recuerda tamaño de ventana y opciones (`data/media_viewer_ui.ini`).

**Instalación** (solo donde se use): `.venv\Scripts\python -m pip install -r requirements-viewer.txt`. Si el visor no arranca, el detalle queda en `data/media_viewer.log`.

## 8. Sincronizar con el disco, índice, hallazgos y operaciones

**Qué detecta la sincronización:** carpetas de cuenta nuevas, movidas o ausentes; cambios de id de Instagram; cambios en el contenido (contadores, último contenido e índice de ficheros). Es incremental (mira las fechas de las carpetas).

| Opción | Cuándo usarla |
|---|---|
| **Rápida** | Tras trabajar fuera de la app. |
| **Verificar categoría / cuenta seleccionada** | Cuando sabes dónde cambió algo. |
| **Verificación completa…** | Si dudas de todo; minutos. |
| **Hallazgos de sincronización…** | Modal con *Carpeta nueva*, *Carpeta movida/renombrada*, *Carpeta ausente*, *Id de Instagram distinto*, *Username repetido*. **Aceptar** hace que la app siga al disco; **Ignorar** lo descarta. |
| **Verificar índice con el disco** | Compara el índice de ficheros de una cuenta con su carpeta; lista altas/bajas y permite *aceptar el disco*. |
| **Operaciones de disco…** | Historial con filtros y **Deshacer** (revierte disco y app; un grupo entero a la vez). |

### Añadir ficheros a mano
No existe «Analizar carpeta» como opción propia: se usa la **sincronización**.
- Si la carpeta de una cuenta **ya está en el catálogo** y añades ficheros, *Rápida* o *Verificar cuenta* actualizan sus contadores, su último contenido y el índice.
- Si es una carpeta **nueva** con ficheros multimedia, la sincronización genera un hallazgo **Carpeta nueva**; al **Aceptar** se crea la cuenta (como *Archivada*) y la siguiente sincronización lee sus ficheros y su id. Una carpeta vacía no se considera cuenta.

---

## 9. Configuración (modal con pestañas)

| Pestaña | Opciones principales |
|---|---|
| **General** | Idioma (reinicia la app). |
| **Interfaz** | Colores del catálogo, posición de la ventana principal (izquierda/centro/derecha) y *Guardar posición*. |
| **Ejecución** | Todos los ajustes de la descarga, agrupados (pasa el ratón sobre cada uno para ver su ayuda; se aplican a la **próxima ejecución**): *Orden del lote* (*Priorizar stories (dos barridas)*: primero las stories —cuentas con prioridad, luego por orden de alta— y después posts/reels/highlights de la cuenta con menos URLs a la que más); *Reintentos* (cola global de reintentos al final del lote, máximo general, máximo para stories, para «Media not found», para «sin respuesta del bot», espera base y máxima); *Bot y descargas* (plazos de primera respuesta por tipo —reel/post, story, carrusel, highlights—, **pausa entre URLs** —2 s—, **detectar bot sin respuesta** y espera antes de probar de nuevo —10 s—, plazo sin mensajes nuevos, cómo dar por terminada una URL —por conteo/descripción o por silencio—, silencio breve, silencio para dar por terminado en modo antiguo, recibir por eventos, consulta de respaldo, descargas simultáneas, carpeta de descarga propia con botón «…»); *Vigilante de Telegram Desktop*; *Reels grandes* (descarga por enlace: activar, plazos, tamaño máximo); *Comprobación en Instagram*; *Estado de cuentas de Instagram* (espera entre cuentas —30 s— y plazo de cada consulta, para la modal 5.2b); *Telethon* (esperas automáticas de Telegram); *Descarga de respaldo por HTTP*, *Franja nocturna*, *Bot caído* y *Sesión HTTP* (v4.20.0, ver «Descarga de respaldo por HTTP» más abajo; la sesión incluye el botón **Probar sesión**); *Cuarentena de cuentas* (v4.46.0, ver §5.7); *Telemetría* (nivel y días de retención; botón *Purgar telemetría…* que borra todo lo medido). **Prioridad:** esta pestaña > `.env` > valor por defecto; solo se guardan los valores que cambias, y **Restablecer valores** borra lo guardado. Un valor no válido se rechaza al pulsar *Guardar* y no se guarda nada. |
| **Procesamiento** | **Motor de renombrado** (integrado o script externo) y **vista previa siempre**; *Vaciar tabla de ficheros descargados*. |
| **Catálogo** | Carpeta de cuentas eliminadas y *Conservar la carpeta de grupo*; **Mantener actualizado accounts_lite**; **Almacén** (carpeta local) y **Tras renombrar** (preguntar / almacén / biblioteca); **Papelera: días de retención** (0 = sin límite); **Estado de cuentas: reutilizar análisis de las últimas N horas** (48 = 2 días; 0 = no reutilizar). |
| **Modo fácil** (v4.43.0) | Qué elementos del editor reaccionan al pasar el cursor con el Modo fácil activo. Botones: *Pegar/Agregar*, *Agregar/Actualizar*, *Pegar URLs*, *Normalizar URLs*, *Limpiar editor*. Casillas: *Stories*, *Cuenta nueva*, *Actualizar*, *Renew*, *Prioridad*. Por defecto solo *Pegar/Agregar*, *Agregar/Actualizar* y *Stories*. Los demás botones no son configurables ni reaccionan. El catálogo no cambia. |
| **Notificaciones** | Aviso al terminar un lote: activar, destino, plantilla, errores del bot que avisan, *Enviar prueba*. **Para que suene en el móvil** rellena *Token del bot* y *Chat ID* (crea un bot con @BotFather → `/newbot`, pulsa Start en él y abre `https://api.telegram.org/bot<TOKEN>/getUpdates` para ver tu `chat.id`). Sin esos campos el aviso va a «Mensajes guardados» por tu propia cuenta y **no suena**. |
| **Instancias** | Registro de equipos: nombre, rol, es-local, carpeta de descargas, carpeta compartida (ruta desde este PC y en la propia), notas; *Añadir / Editar / Eliminar / Probar*. |

---

## 10. Preguntas frecuentes

**¿Cómo sabe la app que una carpeta está vacía?** Al deshacer la creación de una carpeta se usa el borrado de carpeta vacía del sistema operativo: solo se elimina si **no contiene nada** (ni ficheros ni subcarpetas). No se mira ningún `media_id`.

**¿Cómo cambio un ownerId equivocado?** Clic derecho en la cuenta → **Ficha de la cuenta…** → campo *Id de Instagram* → *Guardar*. No renombra ficheros. Si varias cuentas comparten id: *Catálogo → Revisar ids repetidos…*.

**Fusioné una cuenta y la antigua sigue en el catálogo.** Clic derecho en la antigua → **Eliminar del catálogo (ya fusionada)…**.

**¿Cómo elimino una cuenta del catálogo y del disco?** *Eliminar (a la papelera)…* y luego *Papelera… → Vaciar*.

**¿Cómo elimino una carpeta vacía?** Clic derecho sobre la carpeta (vista árbol) → **Eliminar carpeta vacía…**. Si tiene ficheros o cuentas, no se puede (el plan explica por qué).

**G: está apagada, ¿qué puedo hacer?** Descargar, renombrar (con índice) y dejar en el almacén o pendiente de mover; ver, filtrar y editar fichas. No se pueden mover/eliminar/sincronizar carpetas.


## Replicar el código en otra instancia (v4.18.0, dos partes desde v4.18.1)

No es una opción de la GUI; son dos dobles clics. **Parte 1, en este PC:** detén el batch de la instancia y ejecuta `inst_sync\empujar.bat` (la ruta de la instancia, vista desde este PC, está en `inst_sync\destino.txt`). Copia por red el código que cambió y avisa al final si además hay que ejecutar la parte 2 o si no hace falta; si todo coincide dice «Instancia sincronizada con el PC» y no mueve nada, por muchas veces que lo ejecutes. **Parte 2, en la instancia (solo si la parte 1 lo pide):** `inst_sync\sincronizar.bat` instala las dependencias, aplica los SQL pendientes y migra la base. Ambos aceptan `--simular` (solo informan).

## Descarga de respaldo por HTTP y bot caído (v4.20.0)

Cuando el bot no responde a un post o reel, la app puede descargarlo directamente de Instagram.

* **Configurar la sesión (una vez por instancia):** entra en instagram.com con Chrome, abre F12 > Application > Cookies > instagram.com y copia el valor de `sessionid` en *Configuración > Ejecución > Sesión HTTP*; pulsa **Probar sesión**. Desde v5.7.2 el servidor por defecto es `www.instagram.com` (el anterior `i.instagram.com` rechazaba la cookie del navegador); si lo habías cambiado a mano, **Restablecer valores** o vuelve a escribirlo. Puede ser de otra cuenta distinta a la tuya (mejor una secundaria). Si caduca, la app lo avisa con el mensaje *«cookie caducada: vuelve a entrar en Instagram y copia la nueva…»* y no vuelve a intentar HTTP en esa ejecución.
* **Qué hace en un lote:** si el bot no responde a una URL tras 2 intentos, se baja por HTTP (una petición cada 30 s). Tras 3 URLs seguidas así en una cuenta, se deja de preguntar al bot en esa cuenta y se pasa a otra; al final se terminan por HTTP. De 00:00 a 06:00 la pausa sube a 5 min.
* **Bot caído (v4.30.1):** el bot tiene un estado (UP → SUSPECT → DOWN, visible en la barra de estado). Si una URL no responde se prueba **la siguiente URL** (sin reenviar la primera); si esa tampoco, se envía la **URL de prueba**; si tampoco responde, el bot se marca **caído** y **no se envía nada más** al bot. Mientras tanto se descargan por HTTP los posts/reels pendientes (1 cada 2 min) hasta el máximo por ejecución (200). Cada *Espera si el bot está caído* (60 min) se envía **1 URL pendiente y la URL de prueba** (2–3 mensajes por hora en el chat); si el bot responde, se retoma el flujo normal. Agotado el máximo HTTP (o sin HTTP) y con el bot aún caído, las cuentas pendientes pasan a **FAILED** y la ejecución se detiene. La ronda de reintentos final respeta el mismo estado. Los ajustes *bloques*, *máx. bloques*, *umbral* e *intentos de espera* ya no se usan.
* La barra de estado muestra *«HTTP: …»* con lo que está pasando. Todos los valores son ajustes de *Configuración > Ejecución* (secciones nuevas), válidos desde la próxima ejecución.

## Pausa entre URLs y bot sin respuesta (v4.16.0)

* **Pausa entre URLs:** *Configuración > Ejecución > Bot y descargas > Pausa entre URLs (s)* (2 por defecto, 0 = sin pausa). La app espera ese tiempo entre una URL terminada y el envío de la siguiente, para no saturar al bot en cuentas con cientos de URLs.
* **Bot sin respuesta:** si el bot no contesta a una URL, la app espera *Espera antes de probar de nuevo (s)* (10) y envía otra (la siguiente o, si no queda ninguna, la misma). Si esa sí recibe respuesta, la anterior queda en la cola de reintentos. Si **tampoco** contesta, la **barra de estado** muestra *«Bot sin respuesta: en espera (no se envían más URLs hasta que conteste)…»* y la app no envía nada más hasta que el bot responda (puede ser minutos u horas; para salir usa **Pausar** o **Detener**). Al responder, recoge el contenido de las dos URLs, aunque lleguen desordenadas, y continúa con normalidad (*«El bot volvió a responder; se continúa.»*).
* Se desactiva con la casilla *Detectar bot sin respuesta* (entonces una URL sin respuesta va directa a reintentos, como antes). Los cambios se aplican a la **próxima ejecución**.

### Modal Preview (último post / último reel) · v4.32.0, navegación v4.33.0

Clic derecho sobre una cuenta del catálogo > **Preview** > *Preview last post* (archivos de la raíz de la carpeta de la cuenta) o *Preview last reel* (subcarpeta `reels`). Sirve para localizar en Instagram cuál fue la última publicación descargada.

* **Qué archivo muestra:** el que tiene en el nombre la fecha/hora más reciente (`YYYY-MM-DD HH.MM.SS id_owner.ext`). Si ningún archivo tiene ese formato, el de fecha de modificación más reciente (la modal lo avisa).
* **Contenido:** foto, o el primer fotograma del vídeo con el botón **▶ Play** (reproduce dentro de la modal, sin sonido; púlsalo de nuevo para detener). *Abrir con reproductor* lo abre en el programa de Windows (con sonido).
* **Navegación (v4.33.0):** botones **<** y **>** a los lados de la foto/vídeo y las teclas **←** / **→**. Recorren los archivos con fecha en el nombre en orden de filename: **<** va al anterior (más antiguo), **>** al siguiente (más nuevo). Abre en el último, así que **>** empieza desactivado; un contador («3 / 120») indica la posición. Si ningún archivo tiene fecha en el nombre, se recorren por fecha de modificación.
* **Cajas copiables** (con botón Copiar): **Fecha** (grande, solo `YYYY-MM-DD`, sin hora), archivo, tamaño y ruta.
* **Abrir carpeta contenedora:** abre el Explorador de Windows con el archivo seleccionado.
* **Alternar post/reel (v4.35.0):** el botón **Cambiar a último reel / Cambiar a último post** pasa al otro tipo sin cerrar la modal y abre en su último archivo.
* Solo lectura: no mueve ni cambia nada. Se cierra con el botón o Esc.

## Ventana «Preparar escaneo en Chrome»: tabla de cuentas (feat-gui-50, v5.3.0)

**Doble clic y clic derecho (v5.8.0):** doble clic en una cuenta de la tabla (fuera de la casilla) abre su perfil en Chrome. Clic derecho: **Abrir en Chrome** y **Quitar del scan** (solo cuentas aún sin escanear: sale de la tabla, del escaneo guardado y de las cuentas del *Modo scan*).

Se abre con clic derecho en una carpeta o en cuentas del catálogo (lista o árbol; varias con **Ctrl+clic / Mayús+clic**) > **Preparar escaneo en Chrome…**, con **Escaneo > Preparar escaneo en Chrome (favoritos)…** o reabriendo un escaneo con **Escaneo > Escaneos de Chrome guardados…**.

* **Arriba:** resumen (*N cuentas · escaneadas · pendientes · con fallo · URLs nuevas sin lote*; en un escaneo guardado, su id y estado) y las cuentas omitidas por no tener ficheros.
* **Opciones:** Dar like, Descargar stories, Verificar los últimos N (0/24/48), Velocidad (como antes).
* **Selección de cuentas:** *Marcar las primeras [N]* (con la casilla *saltando las escaneadas en las últimas 12 h*), *Marcar seleccionadas*, *Desmarcar seleccionadas*, *Ninguna* y el contador *Marcadas: X de Y (máximo 50 por job)*. No deja marcar más del máximo (50; con favoritos, todas las favoritas).
* **Tabla** (cabeceras ordenables): **✓** (☑/☐; clic en la casilla o barra espaciadora con filas seleccionadas; «–» = ya no es candidata), **Usuario**, **Estado** (Pendiente, En el job en curso, Procesada, No existe, Privada, Owner distinto, Corte no alcanzado, Error; fallos en rojo), **Hecha** (✔ procesada), **Stories** (✔ N bajadas; ✔ (N) ya bajadas antes; — ninguna), **URLs post**, **URLs reels** (nuevas, sin las que hay en disco), **Ya en disco**, **Último escaneo** (en cualquier escaneo), **Lote** (fondo naranja), **Carpeta**, **Motivo** (v5.9.0: causa en claro de un fallo; vacío si fue bien), **Notas**.
* **Reintentar (v5.9.0):** botón **Reintentar fallidas** (junto a *Ninguna*) y clic derecho > **Reintentar escaneo**: marca las cuentas fallidas seleccionadas (o todas las fallidas si no hay selección, excepto las marcadas como eliminadas) y lanza un nuevo escaneo solo con ellas, en el mismo escaneo guardado.
* **Automático (v5.11.0):** casilla **Automático: escanear → crear lote → ejecutar** (abajo, desmarcada por defecto). Con *Iniciar* (puente), al terminar el escaneo crea un lote nuevo y lo ejecuta en la ventana principal (cierra esta ventana). Se detiene con aviso en rojo si el escaneo se interrumpe, alguna cuenta del run no salió OK (incluida «No existe»), no hay URLs nuevas, falla el lote o ya hay una ejecución en curso.
* **Abrir Chrome y conectar solo** (v5.51.0; casilla apagada, se recuerda): al pulsar *Iniciar y esperar a Chrome* se abre una pestaña de Chrome que conecta sin pegar el código. Necesita el script **3.12.0** y la sesión de Instagram iniciada. Si en 60 s no conecta, la ventana avisa y puedes pegar el código como siempre.
* **Seguir aunque fallen cuentas** (v5.51.0; casilla apagada, se recuerda): solo afecta a *Automático: escanear → crear lote → ejecutar*. Las cuentas que no salgan bien se apuntan en la consola y el lote se crea con las demás. Si el escaneo se aborta (429, sesión caducada, checkpoint o 🛑), no se crea nada.
* **Por defecto** se marcan las primeras hasta el máximo, **sin** las escaneadas en las últimas 12 h (texto en azul; las horas y el color en *Configuración > Chrome*).
* **Zona de estado** (bajo la tabla): progreso del puente (*Cuenta N/M · @usuario*, URLs, stories, barra), el código de enlace con **Copiar**, y todos los mensajes de éxito, aviso o error en color. **No se abren ventanas emergentes** durante el escaneo.
* **La tabla se redibuja al terminar o al parar**, no con cada cuenta; pero cada cuenta se guarda en la base en cuanto Chrome la termina.
* **Lote con lo escaneado** (aparece cuando hay cuentas procesadas; v5.10.0): elige **Lote nuevo** o **Añadir a un lote guardado sin ejecutar** (lista de lotes GUARDADO sin ejecuciones; si la cuenta ya está en el lote se le suman solo las URLs nuevas; el botón pasa a **Añadir al lote**). **Abrir lote** carga el lote y **cierra esta ventana**. Nombre propuesto (solo lote nuevo), casilla *Guardar los owner id nuevos que vio Chrome*, **Crear lote** (solo con las cuentas escaneadas que aún no tienen lote) y **Abrir lote** (lo carga en la ventana principal; si hay un lote ejecutándose lo indica).
* **Cuentas eliminadas (v5.7.0):** si alguna cuenta sale **No existe**, abajo a la izquierda aparece **Marcar como eliminadas (N)…**. Abre la misma ventana que *Marcar como eliminada…* del catálogo: propone la carpeta `-Deleted` de la modelo o `09.DELETED`, y con **Cambiar destino…** puedes elegir otra carpeta o crear una nueva. Al **Ejecutar** se mueven las carpetas y las cuentas quedan marcadas; en la tabla siguen en gris como *No existe · marcada eliminada*.
  * **Sin filas seleccionadas** actúa sobre todas las *No existe*. **Selecciona filas** (Ctrl/Mayús+clic) para elegir cuáles, o para incluir otras con fallo (Privada, Owner distinto, Error…). Las *Procesada* y *Pendiente* nunca entran.
  * *No existe* también ocurre cuando una cuenta **cambia de nombre**: compruébalo antes. Se puede deshacer desde el historial de operaciones de disco.
  * El botón también está en **Archivo > Importar resultado de Chrome…** (tras *Comprobar*) y funciona en escaneos reabiertos.
* **Botones:** *Pedir confirmación antes de guardar el lote* (si está desmarcada, el lote se crea solo al recibir el resultado), **Iniciar y esperar a Chrome** (en un escaneo reabierto: **Continuar con las marcadas**), **Generar y copiar job**, **Detener el puente** (solo con el puente activo) y **Cerrar**. Con el puente o una sincronización en marcha la ventana no se cierra.
* **Parar y continuar:** 🛑 **Parar** en Chrome (script 3.6.0) envía lo escaneado; la cuenta a medias vuelve a *Pendiente*. Crea el lote con lo escaneado y, cuando quieras, **Continuar con las marcadas** (aquí o desde *Escaneos de Chrome guardados…*): el nuevo job (`<id>-r2`…) lleva solo las marcadas con el corte recalculado.
* El escaneo se guarda al pulsar *Iniciar y esperar a Chrome* o *Generar y copiar job*. Un resultado pegado en **Archivo > Importar resultado de Chrome…** rellena también su tabla y apunta el lote.

### Cuentas privadas en el escaneo (feat-gui-51, v5.4.0)

El bot no puede bajar los posts de una cuenta privada aunque tú la sigas. Ahora:
* **Al escanear en Chrome** (script 3.7.0) una cuenta marcada *Privada* (ficha de la cuenta) —o cuyos posts tienen el enlace largo de las privadas—, Chrome baja en ese momento sus posts/reels **nuevos** a la carpeta de trabajo (`<cuenta>\` y `<cuenta>\reels\`), igual que las stories. En las notas de la cuenta: «Cuenta privada: N bajada(s) en Chrome, M para HTTP».
* **Al crear el lote** esas URLs entran ya **completadas** (con sus archivos), así que no se envían al bot; la cuenta se renombra y se mueve con el lote. La vista previa de *Importar resultado de Chrome…* indica «N bajadas en Chrome (privada)». Si Chrome dijo haberlas bajado pero los archivos no están en la carpeta de trabajo, se avisa y quedan pendientes.
* **Al ejecutar el lote**, las URLs privadas que falten (fallo en Chrome, fijados antiguos, recuperadas) **no van al bot**: se descargan por HTTP con la *Sesión HTTP* de *Configuración > Ejecución* (debe ser una cuenta que siga a la privada). Sin sesión, van al bot como antes (y fallarán).

**Catálogo:** las cuentas escaneadas en Chrome en las últimas N horas (12 por defecto) tienen el **texto azul** en lista y árbol; si además están en el lote cargado conservan el fondo naranja. *Escaneada* no es *descargada*.

**Configuración > Chrome > Cuentas escaneadas recientemente:** *Resaltar en el catálogo las cuentas escaneadas en Chrome* (sí), *Se consideran recientes durante (horas)* (12; 0–720, 0 = nunca) y *Color del texto* (**Elegir color…**; azul por defecto). *Restaurar valores por defecto* también los repone.

## Escaneo de todas las favoritas (feat-gui-48, v5.1.0)

Menú superior **Escaneo > Preparar escaneo en Chrome (favoritos)…**. No hace falta seleccionar nada en el catálogo (da igual que esté en modo lista o árbol): la app busca sola todas las cuentas marcadas como **Favorito** y abre el diálogo *Preparar escaneo en Chrome* con ellas.

* **Sin el tope de 50:** solo en esta opción, el máximo de cuentas del job es el **número de favoritas** que pueden escanearse. El campo se llama *Tope de cuentas (1–N)*, viene ya con N y puedes bajarlo si quieres escanear menos (entran las primeras por orden de carpeta y nombre).
* La primera línea del diálogo lo indica: *«Origen: todas las cuentas favoritas (N); sin el tope de 50…»*.
* Entran las mismas favoritas que en cualquier escaneo: **activas**, fuera de `07.QUARANTINE` y de carpetas `-Deleted`/`-Inactive`, y **con ficheros en disco**. Las favoritas sin ficheros se listan aparte como omitidas. Si no queda ninguna, avisa *«No hay cuentas favoritas activas con ficheros en disco…»*.
* El resto del diálogo es igual (like, stories, verificar últimos N, velocidad, *Iniciar y esperar a Chrome* / *Generar y copiar job*). El lote importado se llama `Chrome_<fecha>_favorites`.
* **Tiempo:** con muchas favoritas el job dura horas (en Medio, 1–2 min por cuenta aprox.). El puente se cierra solo a las 12 h: si se agotara, Chrome deja el resultado en el modal *Copiar* y lo importas con **Archivo > Importar resultado de Chrome…**. Para jobs muy largos, elige un modo más rápido o baja el tope y escanea en dos tandas.
* Necesita el script de Chrome **v3.5.0** o superior: un script anterior recorta el job a 50 cuentas.

## Sincronizar las cuentas desfasadas desde «Preparar escaneo en Chrome» (feat-gui-49, v5.2.0)

Si alguna cuenta del escaneo lleva más de 7 días sin indexar, el diálogo avisa *«N cuentas con el índice de disco desfasado…»* y muestra **Sincronizar con disco**.

* **Qué sincroniza:** solo esas N cuentas (relee sus carpetas en `G:` aunque no hayan cambiado). No sincroniza la carpeta entera ni toda la biblioteca.
* **Mientras sincroniza:** el diálogo **sigue abierto**, con una barra de progreso y *«Sincronizando… x/N»*. Las opciones y los botones (Iniciar, Generar, Cancelar) quedan deshabilitados y la ventana no se puede cerrar; **Detener sincronización** la para (lo ya releído se conserva).
* **Al terminar** aparece el estado bajo las opciones:
  * **✔ Sincronización correcta:** el aviso de índice desfasado desaparece y los candidatos se recalculan (una cuenta que ya no tenga ficheros pasa a «omitidas»).
  * **⚠ Terminada con avisos:** dice qué cuentas siguen desfasadas, cuántas carpetas no se pudieron leer o no existen, y qué hacer (revisar *Escaneo > Sincronizar con el disco > Hallazgos de sincronización…*, comprobar `G:` y reintentar). Se puede escanear igualmente.
  * **✖ Falló:** el motivo y qué hacer: `G:` no disponible (conéctala y reintenta), otra sincronización en marcha (espera a que acabe), un lote ejecutándose (espera o detenlo) u otro error (mira la consola y reintenta).
  * **■ Detenida:** cuántas se releyeron; pulsa otra vez para terminar.
* Al terminar se refresca el catálogo y se anota en la consola.

## Verificar recientes (feat-gui-45, v4.51.0)

En **Preparar escaneo en Chrome…** elige *Verificar los últimos N del perfil contra el disco* (24 o 48), o usa el clic derecho de una cuenta > **Verificar últimos 48 en Chrome…**. Además de las URLs nuevas, Chrome revisa los N últimos posts no fijados (y Reels) y devuelve los que Instagram muestra pero no tienes en disco (p. ej. un post archivado y desarchivado después). Al importar aparecen en la vista previa como «recuperadas (antes ocultas)». Más páginas = más tiempo por cuenta.

## Modos de velocidad y Configuración > Chrome (feat-gui-47, v4.53.0)

* **Preparar escaneo en Chrome…** tiene un selector **Velocidad**: **Intenso**, **Medio** o **Moderado**. Debajo ves los tiempos que se aplicarán. El modo viaja dentro del job: en Chrome no se configura nada.
* **Configuración > Chrome** permite cambiar, para cada modo, la espera **entre cuentas** (segundos) y la pausa **entre pasos y likes** (milisegundos), cada una con mínimo y máximo (la espera real es aleatoria entre ambos). También eliges el modo por defecto y puedes restaurar los valores originales. Límites: entre cuentas 10–3600 s, entre pasos 1000–600000 ms, mínimo ≤ máximo.
* Valores iniciales: **Intenso** 10–25 s / 1,5–3,5 s · **Medio** 20–60 s / 2,5–6 s · **Moderado** 45–120 s / 5–12 s.
* Con Intenso y «Dar like» el riesgo de límite de Instagram es mayor (cada like es una página más). Si Instagram devuelve 429/403 el job se aborta solo.
* En un job no se usa el «Cooldown entre cuentas» de **⚙ Story** (es del uso manual); los otros tiempos de stories sí se heredan de ahí.

## Panel del script de Chrome: interruptor «Automatic» (feat-gui-46, v4.52.0)

La esquina superior derecha de instagram.com empieza siempre por el interruptor **Automatic**:

* **Desactivado (manual):** botones de descarga manual (Cerrar ❌, Username, URL, Story, Download story, Forzar, ⚙ Story, Atrás) y la botonera de iconos de abajo (flechas, Get URLs, etc.).
* **Activado (automático):** solo **▶ Escanear** (pegar el job), **🔌 Conectar** (puente con el GUI), **↻ Reanudar** y **🛑 Parar**; la botonera de iconos de abajo se oculta.

El grupo visible queda siempre debajo del interruptor. El script recuerda el modo; si hay un job en marcha en esa pestaña, se abre en automático.

## Puente con Chrome: «Iniciar y esperar a Chrome» (feat-gui-44, v4.50.0)

Quita el copiar/pegar del job y del resultado.

1. Clic derecho en carpeta/cuenta (o favoritos) > **Preparar escaneo en Chrome…** > **Iniciar y esperar a Chrome**. Desde v5.3.0 el **código de enlace** (`puerto:token`) aparece en la misma ventana de escaneo (ya no hay ventana *Esperando a Chrome*); **Copiar** lo pone en el portapapeles.
2. En instagram.com, botón **🔌 Conectar** (esquina superior derecha, con **Automatic** activado) > pega el código con Ctrl+V. Tampermonkey pedirá permiso para 127.0.0.1 la primera vez («Permitir siempre»).
3. El script descarga el job y escanea; la ventana del GUI muestra cuenta N/M, URLs, stories y la última URL. Solo acepta conexiones de este equipo.
4. Al terminar (o abortar por 429, o al pulsar 🛑 Parar en Chrome) la tabla muestra el resultado y el recuadro *Lote con lo escaneado* permite **Crear lote** `Chrome_<fecha>_<carpeta>`, listo para RUN. Sin la casilla *Pedir confirmación antes de guardar el lote* (también en **Configuración > Chrome**) se crea solo.
5. **Detener el puente** cierra el servidor (lo ya escaneado queda guardado); también se cierra solo a las 12 h. Si el puente no responde en Chrome, el resultado aparece en el modal Copiar y se importa con **Archivo > Importar resultado de Chrome…**.

## Script de Chrome: «▶ Escanear job» (feat-gui-43)

El script `userscript/tampermonkey-save-url.js` (instálalo en Tampermonkey copiando su contenido) recorre en Chrome las cuentas de un job generado con **Preparar escaneo en Chrome…**.

1. En instagram.com, panel de la esquina superior derecha: **▶ Escanear job** → pega el job con Ctrl+V → **Iniciar**.
2. El script usa **esta pestaña** y navega de cuenta en cuenta (perfil → stories → posts → reels). Deja la **ventana visible**; puede tardar horas (esperas largas a propósito). El estado se ve debajo de los botones.
3. **🛑** (o mantener Escape 1,5 s) detiene el job limpiamente y muestra el resultado parcial (con el puente, script 3.6.0, lo envía a la app y el escaneo se continúa desde la app). **Reanudar job** continúa por la cuenta en curso (también tras F5 o reabrir Chrome); si el job ya acabó, vuelve a mostrar el resultado.
4. Al terminar aparece el resultado `ig-scan-result/1`: **Copiar** (o **Descargar .json**) y pégalo en **Archivo > Importar resultado de Chrome…**.
5. Ante 429/401/403/checkpoint/login el job se **aborta entero** y entrega lo recogido (`aborted`).
6. Los posts **fijados** siempre entran en las URLs del resultado; al importar, el GUI descarta los que ya tienes (consulta la base, no el disco `G:`).

## Ventana «Escanear Para ti» (feat-gui-62, v5.15.0)

**Escaneo > Escanear Para ti…** (necesita el script de Tampermonkey 3.10.0 y la sesión de Instagram iniciada en Chrome).

1. Elige los **límites** (se recuerdan): **Stories** (cuentas de la app con stories nuevas que bajar; 0 = no bajar), **Posts/reels sin descargar** (solo de cuentas de la app) y **Cuentas nuevas** (usernames que no están en la app ni guardados antes; una cuenta cuenta una vez aunque salgan varios posts suyos y sus posts nunca entran al lote). *Saltar stories ya vistas* (marcada) ignora las cuentas cuya historia la bandeja marca como vista. Elige la **velocidad**.
2. **Iniciar**: aparece el **código de enlace**. Abre una pestaña con `https://www.instagram.com/robots.txt` (página de texto de Instagram, sin feed: sirve de «pestaña en blanco»; ahí el modo *Automatic* va activado solo y se ven los botones), pulsa **▶ Feed** y pega el código. (También vale cualquier página de instagram.com con *Automatic* activado.) El script va a instagram.com, baja las stories de la bandeja (solo avanza la bandeja si no quedan cuentas por tratar entre las visibles). Recarga instagram.com, baja las stories (sin abrirlas, no se marcan como vistas) y recorre el feed con una pulsación de PageDown por paso. La ventana muestra el progreso.
3. Termina al llegar al **límite de posts** (si lo pones a 0, al de cuentas nuevas), al no aparecer posts nuevos tras varias pulsaciones seguidas o al llegar al máximo de pasos (los dos últimos, en **Configuración > Chrome > Escanear Para ti**). 🛑 Parar en Chrome envía lo hecho.
4. Al terminar: las cuentas nuevas con posts se guardan como **posibles cuentas a seguir** y se abre el **Informe del feed** (ver abajo). Desde él, **Preparar lote…** abre la **ventana de escaneo** con las cuentas de la app y su resultado, lista para **Crear lote**. Con *Automático: escanear → crear lote → ejecutar* se prepara, se crea el lote y se ejecuta solo (se detiene ante cualquier problema, como en el escaneo normal); el informe queda abierto.

Sin el puente conectado el modo no funciona: el script consulta a la app qué posts están ya descargados.

## Informe del feed (feat-gui-64, v5.17.0)

Se abre solo al terminar un *Escanear Para ti…* y desde **Escaneo > Informes del feed…** (elige otro informe guardado en el desplegable de arriba). Responde a «¿qué había en mi feed y qué pasó con cada cosa?»: una fila por **historia de la bandeja** o **post/reel** visto, en el orden del feed, hasta donde se cortó el escaneo.

* **Columnas:** #, tipo, cuenta, post, **resultado**, candidata (estado en *Posibles cuentas a seguir*) y **por qué**. Al seleccionar una fila, el texto completo sale debajo.
* **Resultados:** *Descargada (n)* / *Añadido al lote*; *Ya descargado*, *Sin novedades* u *Omitida (vista)*; *No añadido (límite)* / *No tratada (límite)*; *Cuenta no controlada* (está en el catálogo, pero su estado no es ENABLED o está en cuarentena/-Deleted/-Inactive); *Cuenta nueva* (no está en la base de datos: guardada, ya candidata o sin guardar por el límite de cuentas nuevas).
* **Filtros** (con contador): Todo · Descargado / al lote · Ya existente / sin novedad · No descargado · Cuentas nuevas. Cabeceras ordenables.
* **Cuentas nuevas:** selecciona filas y pulsa **Guardar cuenta** (queda como candidata aprobada, para descargar todo su contenido cuando exista el escáner de cuentas nuevas) o **Descartar cuenta** (no vuelve a salir como nueva). Funciona también con cuentas que solo salieron en historias. Doble clic abre el perfil en Chrome; *Abrir post* (botón o clic derecho) abre el post.
* **Renombrada y cuentas no controladas (v5.18.0):** el botón **Renombrada** saca la cuenta de *Pendientes* porque no es nueva. El filtro *En la app sin controlar* lista cuentas del catálogo (borradas, inactivas, en cuarentena…) que han vuelto a salir en el feed: se guardan como candidatas con ⚠ (puede que estén activas otra vez; actualízalas) y admiten Guardar / Descartar / Renombrada. Al seleccionar una fila, el texto de abajo añade la pista (nombre anterior, post ya en disco, nombre parecido).
* **Preparar lote…:** abre la ventana de escaneo con lo importable (stories descargadas y posts nuevos de cuentas controladas). En un informe guardado se puede repetir; el GUI vuelve a filtrar lo ya descargado.
* Un resultado de un script antiguo (sin el detalle de lo visto) no genera informe: va directo a la ventana de escaneo, como antes.

## Ventana «Posibles cuentas a seguir» (feat-gui-63, v5.16.0)

**Escaneo > Posibles cuentas a seguir…** (también desde un botón de la ventana *Escanear Para ti*). Lista las cuentas que el escaneo del feed encontró y que no están en la app, con las veces que han salido, si Instagram mostraba el botón «Seguir» y un post de ejemplo.

* **Filtro** arriba: *Pendientes* (por defecto), *Guardadas*, *Descartadas* o *Todas*, con su número. Pulsa una cabecera para ordenar.
* **Doble clic** en una cuenta, o **Abrir en Chrome**, abre su perfil en Chrome (hasta 10 a la vez). Clic derecho > *Abrir post de ejemplo*.
* **Casillas** (v5.19.0, primera columna): marcan las cuentas que se escanearán como *cuentas nuevas*; son independientes de la fila seleccionada y de Guardar/Descartar (se conservan al cambiar de filtro). Un clic en la casilla marca/desmarca; las *Descartadas* y *Renombradas* (–) no se pueden marcar. **Marcar visibles** marca las visibles que pueden ser nuevas (no las que ya están en el catálogo, que avisan al marcarlas a mano); **Desmarcar** quita todas. **Escanear cuentas nuevas…** (activo con ≥ 1 marcada) arma el plan —usuarios, ruta, velocidad por defecto— y abre la ventana **Escaneo de cuentas nuevas** (v5.21.0, ver abajo). La ruta por defecto (`G:\4K Stogram\02.NEWS`) se cambia en *Configuración > Chrome > Cuentas nuevas: ruta por defecto*.
* **Guardar:** la marca como aprobada. **Descartar:** no vuelve a salir como nueva en próximos escaneos. **Renombrada** (v5.18.0): la cuenta no es nueva, cambió de usuario; sale de *Pendientes* y no vuelve (filtro *Renombradas*). **Volver a pendiente** deshace cualquiera de las tres.
* **Aviso** (v5.18.0, columna): ⚠ = la cuenta ya estaba en la app pero no se controla (borrada, inactiva, en cuarentena…) y ha vuelto a salir en el feed: puede estar activa otra vez, hay que actualizarla. También avisa si el nombre fue antes de otra cuenta, si su post ya está en disco bajo otra cuenta o si se parece mucho a una cuenta de la app (posible renombrado). Se calcula con datos locales, sin consultar Instagram. Funcionan con varias cuentas seleccionadas (Ctrl/Mayús+clic).

## Ventana «Escaneo de cuentas nuevas» (feat-gui-68, v5.21.0)

Se abre con **Escanear cuentas nuevas…** de *Posibles cuentas a seguir* (no tiene entrada de menú propia). Lee cada cuenta marcada en Chrome, **solo lectura**: owner id, fecha del primer post y URLs de publicaciones, reels y highlights.

* **Opciones:** *Ruta para todas* (por defecto `G:\4K Stogram\02.NEWS`, ajuste en *Configuración > Chrome*; **Aplicar a todas**), *Velocidad* y *Tope de páginas por pestaña* (seguridad para cuentas enormes: si se alcanza, la cuenta queda sin fecha y no entra al lote).
* **Iniciar escaneo:** arranca el puente local y muestra el **código de enlace**. En Chrome, con el script 3.11.0, abre `https://www.instagram.com/robots.txt`, activa *Automatic* y pulsa **▶ Cuentas nuevas**; pega el código. Cada cuenta se guarda al terminar (aunque el escaneo se corte). *Desconectar* corta el puente; **🛑 Parar** del script devuelve lo escaneado hasta ahí y la cuenta en curso queda *Pendiente* (otro *Iniciar escaneo* continúa por las pendientes).
* **Tabla** (una fila por cuenta): casilla *Lote*, cuenta, **Owner id**, **Primer post**, **Ruta**, **Posts**, **Reels**, **Highlights**, estado y **Falta / motivo**. Una cuenta con algo que falta (estado distinto de OK, sin owner id, sin fecha, sin ruta, sin URLs, o privada) sale en rojo y **no se puede marcar**; las completas se marcan solas al llegar. Texto de resumen: «N cuenta(s) completa(s), M con problemas, P pendiente(s)».
* **Doble clic** abre el perfil en Chrome. **Clic derecho:** *Abrir en Chrome*, *Editar ruta…*, *Editar owner id…*, *Editar fecha del primer post…* (a mano, con validación; una cuenta que se completa así se marca), *Reescanear* (borra lo leído de las filas elegidas y lanza otro escaneo) y *Quitar de la lista*.
* **Crear lote** (v5.22.0): escribe el *Nombre del lote* (propuesto `Chrome_<fecha>_NEWS`) y pulsa **Crear lote con las marcadas**. Cada cuenta marcada entra como **cuenta nueva** (Owner Id, Fecha del primer post y Ruta de la fila, URLs de posts y reels de más nuevo a más antiguo y después los highlights; sin stories). Al guardarse el lote las cuentas quedan registradas en el catálogo, como al marcar *New account* a mano. Las URLs que ya estén COMPLETADAS en otro lote para esa cuenta no se repiten; una cuenta que se queda sin URLs nuevas se deja fuera (y se avisa). Las filas del lote pasan a azul («En el lote …») y no se pueden volver a marcar. **Abrir lote** lo carga en la ventana principal.
* En *Posibles cuentas a seguir* las cuentas que entraron en un lote salen de *Pendientes* (pasan a *Guardadas*, si estaban pendientes) y muestran el lote en la columna **Lote**; no se marcan con *Marcar visibles*.

## Escaneo programado (v5.52.0)

Menú **Escaneo ▸ Escaneo programado…**

* **Activar**, **Horas** (p. ej. `03:00, 15:00`), **Cuentas por tanda** (1-50) y **Cuentas** (todas las activas o solo favoritas). *Guardar*.
* **Lanzar una tanda ahora** sirve para probarlo.
* La app tiene que estar abierta y Chrome con la sesión de Instagram y el script 3.12.0.
* Si a la hora hay un lote o un escaneo en marcha (o la ventana de escaneo abierta), espera hasta 60 minutos; pasado ese tiempo, la tanda se salta.
* Se desactiva solo si Instagram corta el escaneo (429, sesión, checkpoint), si pulsas 🛑 o si Chrome no responde en 2 tandas seguidas. La ventana muestra el motivo; al volver a *Guardar* con la casilla marcada se reactiva.

## Lo que otra instancia ya bajó (v5.53.0)

Es automático, sin menú. La instancia deja en la carpeta compartida lo que ha descargado en los últimos 30 días y el PC principal no lo incluye en los lotes nuevos (la consola lo dice al recibirlo). En la ventana del escaneo, junto a *Crear lote*, la casilla **Incluir N publicación(es) que ya bajó otra instancia** permite bajarlas igualmente. No cubre stories.

**Instancia secundaria (v5.53.1):** una vez recibido el estado de escaneo del PC principal, en la instancia solo se escanean las cuentas que el PC tiene activas; la ventana nombra las que quedan fuera. Las cuentas nuevas creadas allí entran cuando el PC las tenga y vuelva a enviar el estado.

**Stories (v5.54.0):** en la instancia secundaria, el escaneo salta las stories que el PC principal ya tenía en las últimas 48 h (necesita el script 3.13.0). El escaneo del feed *Para ti* no lo aplica.
