# Tutorial de la serie v5

Guía de uso de lo que trae la serie v5, paso a paso: **dónde está cada opción, qué hace, qué rellenar y cómo probarla**.
Se amplía con cada feat de la serie v5 (un feat v5 no está cerrado sin su sección aquí). Lo anterior sigue en `docs/tutorial-v3.md` (series v3 y v4); el detalle técnico de las piezas de Chrome (contrato del job, runner del script, puente) está en su apartado «Escaneo automático desde Chrome».

| Feat | Versión | Sección |
|---|---|---|
| Base de v5 · Crear lotes automáticamente desde Chrome | v5.0.0 | [Crear lotes desde Chrome](#1-crear-lotes-automáticamente-desde-chrome-v500) |
| gui-70 · Visor multimedia de las descargas (solo lectura) | v5.24.0 | [Feat gui-70](#feat-gui-70--visor-multimedia-de-las-descargas-v5240) |
| uc2-35 · Borrar, papelera y deshacer en el visor | v5.25.0 | [Feat uc2-35](#feat-uc2-35--borrar-y-papelera-en-el-visor-v5250) |
| gui-71 · Mostrar solo storys, reels, posts o highlights | v5.27.0 | [Feat gui-71](#feat-gui-71--mostrar-solo-v5270) |
| gui-72 · La biblioteca en el visor, solo lectura | v5.28.0 | [Feat gui-72](#feat-gui-72--la-biblioteca-en-el-visor-v5280) |
| gui-73 · Favs, Inactivas, Deleted y Mostrar solo en la biblioteca | v5.29.0 | [Feat gui-73](#feat-gui-73--agrupaciones-y-mostrar-solo-en-la-biblioteca-v5290) |
| gui-74 · Abrir el visor en una carpeta desde la app | v5.30.0 | [Feat gui-74](#feat-gui-74--abrir-el-visor-en-una-carpeta-v5300) |
| uc2-38 · Carpetas vacías y ficha en la biblioteca | v5.32.0 | [Feat uc2-38](#feat-uc2-38--carpetas-vacías-y-ficha-v5320) |
| uc2-39 · Duplicados por media id y tamaño | v5.33.0 | [Feat uc2-39](#feat-uc2-39--duplicados-por-media-id-y-tamaño-v5330) |
| uc2-40 · Marcar sobrantes y borrar duplicados | v5.34.0 | [Feat uc2-40](#feat-uc2-40--marcar-sobrantes-y-borrar-v5340) |
| uc2-41 · Duplicados por contenido idéntico | v5.35.0 | [Feat uc2-41](#feat-uc2-41--contenido-idéntico-v5350) |
| uc2-48 · Mover ficheros | v5.44.0 | [Feat uc2-48](#feat-uc2-48--mover-ficheros-v5440) |
| uc2-47 · Convertir imagen y vídeo | v5.43.0 | [Feat uc2-47](#feat-uc2-47--convertir-v5430) |
| uc2-46 · Renombrar una selección con patrón | v5.42.0 | [Feat uc2-46](#feat-uc2-46--renombrar-varios-v5420) |
| uc2-45 · Renombrar y cambiar extensión desde el visor | v5.41.0 | [Feat uc2-45](#feat-uc2-45--renombrar-v5410) |
| run-45 · Ejecutar por HTTP (cuenta o lote) sin bot | v5.40.0 | [Feat run-45](#feat-run-45--ejecutar-por-http-v5400) |
| gui-75 · Arrastrar y soltar sobre el árbol del visor | v5.39.0 | [Feat gui-75](#feat-gui-75--arrastrar-y-soltar-v5390) |
| uc2-44 · Mover varias cuentas o carpetas desde el visor | v5.38.0 | [Feat uc2-44](#feat-uc2-44--mover-varias-v5380) |
| uc2-43 · Mover a… una cuenta o carpeta desde el visor | v5.37.0 | [Feat uc2-43](#feat-uc2-43--mover-a-v5370) |
| uc2-42 · Nueva carpeta en la biblioteca desde el visor | v5.36.0 | [Feat uc2-42](#feat-uc2-42--nueva-carpeta-v5360) |
| uc2-37 · Borrar ficheros en la biblioteca desde el visor | v5.31.0 | [Feat uc2-37](#feat-uc2-37--borrar-en-la-biblioteca-v5310) |
| uc2-36 · Lo descartado no se vuelve a descargar | v5.26.0 | [Feat uc2-36](#feat-uc2-36--lo-descartado-no-se-vuelve-a-descargar-v5260) |
| uc2-34 · El estado sigue a la carpeta (eliminadas / inactivas) | v5.23.0 | [Feat uc2-34](#feat-uc2-34--el-estado-sigue-a-la-carpeta-v5230) |
| gui-48 · Escanear todas las favoritas sin tope de 50 | v5.1.0 | [Feat gui-48](#feat-gui-48--escanear-todas-las-favoritas-sin-tope-de-50-v510) |
| gui-49 · Sincronizar solo las cuentas desfasadas sin cerrar el diálogo | v5.2.0 | [Feat gui-49](#feat-gui-49--sincronizar-solo-las-cuentas-desfasadas-sin-cerrar-el-diálogo-v520) |
| gui-50 · Tabla de cuentas del escaneo, escaneos guardados y cuentas escaneadas recientemente | v5.3.0 | [Feat gui-50](#feat-gui-50--tabla-de-cuentas-escaneos-guardados-y-escaneadas-recientemente-v530) |
| gui-51 · Posts y reels de cuentas privadas bajados en Chrome (y por HTTP si no) | v5.4.0 | [Feat gui-51](#feat-gui-51--posts-y-reels-de-cuentas-privadas-v540) |
| gui-52 · Modo scan: preparar cuentas con clics en el catálogo | v5.5.0 | [Feat gui-52](#feat-gui-52--modo-scan-v550) |
| gui-53 · Botón «Copiar username» en el feed de Instagram | v5.6.0 | [Feat gui-53](#feat-gui-53--copiar-username-en-el-feed-v560) |
| gui-65 · Posibles cuentas a seguir: «Renombrada» y avisos de cuentas que no son nuevas | v5.18.0 | [Feat gui-65](#feat-gui-65--posibles-cuentas-a-seguir-renombrada-y-avisos-v5180) |
| gui-64 · Informe del feed «Para ti» (todo lo visto, qué se descargó y por qué) | v5.17.0 | [Feat gui-64](#feat-gui-64--informe-del-feed-para-ti-v5170) |
| gui-63 · Escaneo del feed «Para ti», fase 5 (Posibles cuentas a seguir) | v5.16.0 | [Feat gui-63](#feat-gui-63--escaneo-del-feed-para-ti-fase-5-v5160) |
| gui-62 · Escaneo del feed «Para ti», fase 4 (ventana «Escanear Para ti…») | v5.15.0 | [Feat gui-62](#feat-gui-62--escaneo-del-feed-para-ti-fase-4-v5150) |
| gui-61 · Escaneo del feed «Para ti», fase 3 (runner y botón «▶ Feed») | v5.14.0 | [Feat gui-61](#feat-gui-61--escaneo-del-feed-para-ti-fase-3-v5140) |
| gui-60 · Escaneo del feed «Para ti», fase 2 (puente `/check`) | v5.13.0 | [Feat gui-60](#feat-gui-60--escaneo-del-feed-para-ti-fase-2-v5130) |
| gui-59 · Escaneo del feed «Para ti», fase 1 (contrato y núcleo, sin UI) | v5.12.0 | [Feat gui-59](#feat-gui-59--escaneo-del-feed-para-ti-fase-1-v5120) |
| gui-58 · Flujo automático escanear → lote → ejecutar | v5.11.0 | [Feat gui-58](#feat-gui-58--flujo-automático-escanear--crear-lote--ejecutar-v5110) |
| gui-57 · Añadir a un lote existente y abrir lote | v5.10.0 | [Feat gui-57](#feat-gui-57--añadir-a-un-lote-existente-y-abrir-lote-v5100) |
| gui-56 · Motivo del fallo y reintentar fallidas | v5.9.0 | [Feat gui-56](#feat-gui-56--motivo-del-fallo-y-reintentar-fallidas-v590) |
| gui-55 · Doble clic para abrir en Chrome y quitar cuentas del scan | v5.8.0 | [Feat gui-55](#feat-gui-55--abrir-en-chrome-y-quitar-del-scan-v580) |
| gui-54 · Marcar como eliminadas las cuentas que el escaneo no encuentra | v5.7.0 | [Feat gui-54](#feat-gui-54--marcar-eliminadas-tras-el-escaneo-v570) |

---

## Qué cambia con v5

Hasta v4, crear un lote era manual: abrir cada perfil en Instagram, buscar por dónde te quedaste, copiar las URLs nuevas y pegarlas en la app. **En v5 eso lo hacen la app y Chrome juntos**:

* La app sabe qué tienes en disco (el post más reciente descargado de cada cuenta) y prepara un **job** con las cuentas a revisar.
* El script de Tampermonkey en Chrome recorre esas cuentas en Instagram con tu sesión, baja las stories y apunta las URLs **nuevas**.
* La app recibe el resultado, descarta lo que ya tienes y **crea y guarda el lote**, listo para **RUN** como siempre.

Tú solo eliges qué cuentas escanear, dejas Chrome trabajando y luego ejecutas el lote.

---

## 1. Crear lotes automáticamente desde Chrome (v5.0.0)

### 1.1 Preparación (una sola vez)

1. Instala **Tampermonkey** en Chrome.
2. Crea un script nuevo y pega el contenido de `userscript/tampermonkey-save-url.js` (versión que figura en su cabecera `@version`; desde v5.3.0, **3.6.0**). Guarda.
3. En Tampermonkey > Configuración, **Modo de descarga = «Browser API»** (para que las stories se guarden en subcarpetas).
4. Abre instagram.com con tu sesión iniciada. Arriba a la derecha aparece el interruptor **Automatic**: actívalo. Verás cuatro botones: **▶ Escanear**, **🔌 Conectar**, **↻ Reanudar**, **🛑 Parar**.
5. En la app, conviene que el índice de disco esté al día: **Escaneo > Sincronizar con el disco** (la app avisa si una cuenta lleva más de 7 días sin indexar).

### 1.2 Elegir qué cuentas escanear

Tienes tres formas de abrir el diálogo **Preparar escaneo en Chrome**:

| Quiero escanear… | Dónde |
|---|---|
| Una carpeta entera (con sus subcarpetas) | Catálogo en modo **árbol** > clic derecho en la carpeta > **Preparar escaneo en Chrome…** |
| Una o varias cuentas (1, 2, 20…) | Selecciónalas en el catálogo, en **lista o árbol**, con Ctrl+clic / Mayús+clic > clic derecho > **Preparar escaneo en Chrome…** (la lista admite selección múltiple desde v5.3.0) |
| **Todas mis favoritas** | Menú superior **Escaneo > Preparar escaneo en Chrome (favoritos)…** (sin seleccionar nada; ver [feat gui-48](#feat-gui-48--escanear-todas-las-favoritas-sin-tope-de-50-v510)) |

Solo entran cuentas **activas**, fuera de `07.QUARANTINE` y de carpetas `-Deleted`/`-Inactive`, y **con ficheros en disco** (sin ficheros no hay «corte» desde el que buscar lo nuevo; esas se listan como omitidas).

### 1.3 El diálogo «Preparar escaneo en Chrome»

| Campo | Qué hace | Por defecto |
|---|---|---|
| Resumen (arriba) | Cuántas cuentas hay, cuántas escaneadas, pendientes, con fallo y URLs nuevas sin lote. | — |
| **Tabla de cuentas** (v5.3.0) | Todas las cuentas implicadas, con casilla ☐/☑ para elegir cuáles entran (máximo 50 por job; con *(favoritos)*, todas las favoritas). Detalle en [feat gui-50](#feat-gui-50--tabla-de-cuentas-escaneos-guardados-y-escaneadas-recientemente-v530). | Marcadas las primeras hasta el máximo, salvo las escaneadas en las últimas 12 h |
| **Dar like a las URLs nuevas** | Chrome abre cada URL nueva y le da like (máx. 30 por cuenta). Alarga el escaneo. | No |
| **Descargar stories desde Chrome** | Baja las stories activas de cada cuenta. El lote importado nunca vuelve a pedir stories al bot. | Sí |
| **Verificar los últimos N** (0/24/48) | Además de lo nuevo, revisa los N últimos posts y recupera los que Instagram muestra y tú no tienes. | 0 |
| **Velocidad** | Intenso / Medio / Moderado: esperas entre cuentas y entre pasos (editables en *Configuración > Chrome*). | El de Configuración |
| Aviso de índice desfasado + **Sincronizar con disco** | Aparece si alguna cuenta lleva más de 7 días sin indexar. El botón relee **solo esas cuentas** sin cerrar el diálogo ([feat gui-49](#feat-gui-49--sincronizar-solo-las-cuentas-desfasadas-sin-cerrar-el-diálogo-v520)). | — |

Botones:

* **Iniciar y esperar a Chrome** (recomendado): abre el puente con Chrome; sin copiar ni pegar. En un escaneo reabierto se llama **Continuar con las marcadas**.
* **Generar y copiar job**: plan B; copia el job al portapapeles para pegarlo en Chrome con **▶ Escanear**.
* **Cerrar**.

### 1.4 Escanear con el puente (lo normal)

1. Pulsa **Iniciar y esperar a Chrome**. En la **misma ventana** aparece el **código de enlace**; pulsa **Copiar** (desde v5.3.0 ya no se abre una ventana aparte).
2. En instagram.com (Automatic activado) pulsa **🔌 Conectar** y pega el código con Ctrl+V. La primera vez Tampermonkey pide permiso para `127.0.0.1`: **Permitir siempre**.
3. Chrome recorre las cuentas en esa misma pestaña. En la app ves *Cuenta N/M · @usuario*, URLs encontradas y stories bajadas, y una barra de progreso. **Deja la ventana de Chrome visible**; puede tardar horas (las esperas son largas a propósito). La tabla no se redibuja con cada cuenta: se actualiza al terminar o al parar.
4. Al terminar, la tabla muestra el estado de cada cuenta y aparece el recuadro **Lote con lo escaneado**. Si tienes activado *Pedir confirmación antes de guardar el lote* (casilla abajo a la izquierda, activa por defecto) revisas y pulsas **Crear lote**; si no, se crea solo `Chrome_<fecha>_<carpeta>`. **Abrir lote** lo carga en la ventana principal.
5. Pulsa **RUN** como con cualquier lote.

Si algo se interrumpe:

* **F5, pestaña colgada o Chrome cerrado:** **↻ Reanudar** sigue por la cuenta en curso.
* **🛑 Parar** (o mantener Escape 1,5 s): para limpiamente. Con el puente (script 3.6.0), Chrome entrega lo escaneado a la app: puedes crear el lote con eso y continuar las restantes desde la app ([feat gui-50](#feat-gui-50--tabla-de-cuentas-escaneos-guardados-y-escaneadas-recientemente-v530)). Sin puente, ↻ Reanudar continúa.
* **Instagram limita (429/403, login, checkpoint):** el job se aborta entero y entrega lo recogido; la app importa eso y te dice qué cuentas faltaron.
* **La app no responde al final:** Chrome deja el resultado en el modal *Copiar*; impórtalo con **Archivo > Importar resultado de Chrome…**.

### 1.5 Escanear sin puente (plan B)

1. **Generar y copiar job**.
2. En Chrome: **▶ Escanear** > Ctrl+V > **Iniciar**.
3. Al terminar, **Copiar** el resultado del modal.
4. En la app: **Archivo > Importar resultado de Chrome…** > **Pegar** > **Vista previa** > **Crear lote**.

### 1.6 Qué hace la app con el resultado

* Descarta las URLs que ya tienes en disco (según la base de datos, sin tocar `G:`), incluidos los **carruseles**.
* Las cuentas con problemas no entran al lote y se listan: `OWNER_MISMATCH` (la cuenta cambió de nombre o es otra: usa *Username cambiado*), `NOT_FOUND`, `PRIVATE_NO_ACCESS`, `CUTOFF_NOT_REACHED` (no llegó a donde te quedaste), `ERROR`.
* Si Chrome vio un owner id que el catálogo no tenía, te ofrece guardarlo.
* Si no hay nada nuevo, no crea lote.

**Publicaciones ya descargadas (v5.7.1):** además de lo que hay en disco, se descartan las publicaciones que ya se completaron en un lote anterior de la misma cuenta (fijados antiguos y carruseles que antes se volvían a bajar). Se cuentan como *ya en disco*. Si borraste esos archivos y los quieres otra vez, añade la URL a mano en un lote.

### 1.7 Cómo probarlo

1. Escanea **una** cuenta que acabes de descargar: el resultado debe ser «No hay URLs nuevas».
2. Escanea una cuenta con publicaciones nuevas: se crea un lote guardado solo con esas URLs y con stories desactivadas.
3. Pruebas automáticas: `python -m pytest tests/chrome_scan tests/userscript -q` y `node userscript/tests/test_pure_core.js`.

---

## Feat gui-48 · Escanear todas las favoritas sin tope de 50 (v5.1.0)

**Para qué:** revisar de una vez todas las cuentas marcadas como **Favorito**, sin seleccionarlas una a una y sin el límite de 50 cuentas por job.

**Dónde:** menú superior **Escaneo > Preparar escaneo en Chrome (favoritos)…**. Funciona igual con el catálogo en modo lista o árbol, y no depende de lo que tengas seleccionado.

**Paso a paso:**

1. Marca tus cuentas como favoritas (clic derecho en la cuenta > **Favorito**, o en su ficha).
2. **Escaneo > Preparar escaneo en Chrome (favoritos)…**.
3. El diálogo se abre con todas las favoritas escaneables. Arriba pone *«Origen: todas las cuentas favoritas (N); sin el tope de 50, el máximo es el número de favoritas.»* y debajo *«N cuentas candidatas · tope N por job»*.
4. *Tope de cuentas (1–N)* viene con N: entran **todas**. Si quieres menos, bájalo (entran las primeras por carpeta y nombre; el resto sale en «quedan fuera por el tope»). No se puede subir por encima de N.
5. Ajusta like, stories, verificar últimos y velocidad como en cualquier escaneo, y sigue con **Iniciar y esperar a Chrome** (o **Generar y copiar job**).
6. El lote se guarda como `Chrome_<fecha>_favorites`.

**Qué favoritas entran:** las activas, fuera de cuarentena y de carpetas `-Deleted`/`-Inactive`, con ficheros en disco. Las favoritas sin ficheros salen en la lista de omitidas. Si no queda ninguna: *«No hay cuentas favoritas activas con ficheros en disco…»*.

**Ten en cuenta:**

* **Script v3.5.0 o superior.** Un script anterior recortaría el job a 50 cuentas. Actualízalo pegando de nuevo `userscript/tampermonkey-save-url.js` en Tampermonkey.
* **Duración.** Con muchas favoritas el job dura horas (en *Medio*, del orden de 1–2 minutos por cuenta). El puente se cierra solo a las **12 h**; si se agotara, el resultado no se pierde: Chrome lo deja en el modal *Copiar* y lo importas con **Archivo > Importar resultado de Chrome…**. Para listas muy largas usa un modo más rápido o haz dos tandas bajando el tope.
* El tope de 50 sigue igual para carpetas y cuentas seleccionadas.

**Cómo probarlo:**

1. Con 3–4 favoritas: abre la opción, comprueba que salen todas y que el tope es *1–4*; baja a 2 y verás «2 cuentas quedan fuera por el tope».
2. Con más de 50 favoritas (o en una copia de la base con favoritas de prueba): el tope llega a su número y *Generar y copiar job* indica ese número de cuentas; al pegarlo en Chrome con **▶ Escanear**, el script v3.5.0 las recorre todas.
3. Quita todas las favoritas (en una copia) y abre la opción: debe salir el aviso de que no hay favoritas.
4. Pruebas automáticas: `python -m pytest tests/chrome_scan -q` (`test_favorites_job_has_no_50_cap`, `test_folder_job_keeps_the_50_cap`) y `node userscript/tests/test_pure_core.js` («favoritas sin el tope de 50»).

---

## Feat gui-49 · Sincronizar solo las cuentas desfasadas sin cerrar el diálogo (v5.2.0)

**Para qué:** antes de escanear en Chrome, poner al día el índice de disco de las cuentas que lo tienen viejo, sin perder el diálogo ni sincronizar toda la biblioteca.

**Por qué importa:** la app calcula el «corte» de cada cuenta con lo último que tiene indexado. Si el índice tiene más de 7 días, el corte puede ser antiguo: Chrome bajaría más páginas de las necesarias (al importar no habría duplicados, pero el escaneo es más largo).

**Antes (hasta v5.1):** el botón cerraba el diálogo y lanzaba una sincronización de la carpeta, de la cuenta o **de toda la biblioteca** (con varias cuentas o favoritas). Además, si la carpeta no había cambiado no se releía, y el aviso podía seguir saliendo.

**Ahora:**

1. Abre **Preparar escaneo en Chrome…** (carpeta, cuentas o favoritas). Si hay cuentas desfasadas verás *«N cuentas con el índice de disco desfasado… «Sincronizar con disco» relee solo esas N cuentas.»*.
2. Pulsa **Sincronizar con disco**. El diálogo **no se cierra**: aparece una barra de progreso y *«Sincronizando con el disco solo las cuentas desfasadas… x/N»*. Todo lo demás queda deshabilitado (opciones, Iniciar, Generar, Cancelar y la X de la ventana).
3. Si necesitas pararla: **Detener sincronización** (lo ya releído se queda).
4. Al terminar verás uno de estos estados:

| Estado | Qué significa | Qué hacer |
|---|---|---|
| **✔ Sincronización correcta** (verde) | Todas releídas. El aviso desaparece y la lista de candidatas se recalcula. | Seguir con *Iniciar y esperar a Chrome*. |
| **⚠ Terminada con avisos** (naranja) | Alguna sigue desfasada: su carpeta no está en disco o no se pudo leer. Lista las cuentas. | Revisar *Escaneo > Sincronizar con el disco > Hallazgos de sincronización…* (carpeta movida o borrada), comprobar `G:` y volver a pulsar. O escanear igualmente. |
| **✖ Falló** (rojo) | No se pudo sincronizar, con el motivo. | `G:` no disponible → conéctala y reintenta. Otra sincronización en marcha → espera a que acabe. Lote ejecutándose → espera o detenlo. Otro error → mira la consola y reintenta. |
| **■ Detenida** (naranja) | La paraste: dice cuántas se releyeron. | Pulsa otra vez para terminar las que faltan. |

**Cómo probarlo:**

1. Busca (o fuerza, en una copia de la base) una cuenta con el índice de más de 7 días y ábrela con *Preparar escaneo en Chrome…*: debe salir el aviso con el número de cuentas.
2. Pulsa **Sincronizar con disco**: mira que la barra avanza, que no puedes tocar nada más y que el diálogo sigue abierto. Al acabar: «✔ …» y sin aviso.
3. Con `G:` desconectada (o en una instancia sin biblioteca): debe salir «✖ La sincronización falló: la biblioteca (G:) no está disponible» con la indicación de qué hacer, y el diálogo sigue usable.
4. Pruebas automáticas: `python -m pytest tests/chrome_scan/test_stale_sync.py -q` (solo las desfasadas, relectura aunque la carpeta no cambie, carpeta que falta → avisos, detener, textos con indicaciones y el diálogo real con Tk).

---

## Feat gui-50 · Tabla de cuentas, escaneos guardados y escaneadas recientemente (v5.3.0)

**Para qué:** ver en *Preparar escaneo en Chrome* todas las cuentas implicadas con su estado (como en *Estado de las cuentas*), elegir exactamente cuáles escanear, poder **parar, crear el lote con lo escaneado y continuar más tarde** con el resto, y saber qué cuentas ya se escanearon hace poco.

### Abrir el escaneo

| Quiero… | Dónde |
|---|---|
| Una carpeta contenedora | Catálogo en **árbol** > clic derecho en la carpeta > **Preparar escaneo en Chrome…** |
| Cuentas sueltas (1, 2, 10, 20…) | Selecciónalas con **Ctrl+clic / Mayús+clic** en la **lista** o en el **árbol** > clic derecho > **Preparar escaneo en Chrome…** |
| Todas las favoritas | **Escaneo > Preparar escaneo en Chrome (favoritos)…** |
| Retomar un escaneo parado | **Escaneo > Escaneos de Chrome guardados…** > doble clic (o **Abrir**) |

### La tabla

| Columna | Qué muestra |
|---|---|
| **✓** | ☑ = entra en el próximo job, ☐ = no. Clic en la casilla, o selecciona filas y pulsa la **barra espaciadora** / *Marcar seleccionadas* / *Desmarcar seleccionadas*. «–» = ya no se puede escanear (dejó de ser candidata). |
| **Usuario** | La cuenta. |
| **Estado** | Pendiente · En el job en curso · Procesada · No existe · Privada · Owner distinto · Corte no alcanzado · Error. Los fallos salen en rojo. |
| **Hecha** | ✔ si Chrome ya la procesó. |
| **Stories** | ✔ N = bajó N stories; ✔ (N) = había N stories ya bajadas; — = sin stories. |
| **URLs post / URLs reels** | URLs nuevas encontradas (ya sin las que tienes en disco). |
| **Ya en disco** | URLs que Chrome vio y ya tenías. |
| **Último escaneo** | Fecha del último escaneo en Chrome de esa cuenta (en cualquier escaneo). |
| **Lote** | Lote en el que entraron sus URLs (fondo naranja). |
| **Carpeta / Notas** | Carpeta de la cuenta y notas de Chrome (p. ej. `FIN_DEL_GRID`, motivo del error). |

Se ordena pulsando la cabecera. Arriba a la derecha, **Marcar las primeras [N]** (con *saltando las escaneadas en las últimas 12 h*) y **Ninguna**; el contador dice *Marcadas: X de Y (máximo 50 por job)*. Si intentas pasar del máximo, lo dice abajo en naranja.

**Por defecto** se marcan las primeras cuentas hasta el máximo (50, o todas las favoritas), **saltando las escaneadas en las últimas 12 h**, que salen con el **texto en azul**. Puedes marcarlas a mano.

### Mensajes

Todo (progreso, fallos, éxito, lote creado) sale en la **zona de estado de la propia ventana**, en color: gris = en curso, verde = bien, naranja = parado / aviso, rojo = error. No hay ventanas emergentes durante el escaneo. Mientras el puente está activo la ventana no se cierra (usa **Detener el puente**).

### Parar, crear el lote y continuar

1. Durante el escaneo, en Chrome pulsa **🛑 Parar** (script **3.6.0**). Chrome envía a la app lo escaneado; la cuenta que estaba a medias vuelve a *Pendiente*.
2. La tabla se actualiza: *■ Escaneo detenido (user_stop)…* y cuántas quedan pendientes.
3. En **Lote con lo escaneado** pulsa **Crear lote** (el nombre se propone solo; la casilla *Guardar los owner id nuevos que vio Chrome* sustituye a la antigua pregunta). Las cuentas añadidas muestran el lote en la columna **Lote**. **Abrir lote** lo carga en la ventana principal.
4. Cuando quieras seguir: en la misma ventana pulsa **Iniciar y esperar a Chrome**, o más tarde **Escaneo > Escaneos de Chrome guardados…** > **Abrir**: verás las escaneadas y las pendientes (marcadas) y el botón **Continuar con las marcadas**. Se genera un job nuevo (`<id>-r2`, `-r3`…) solo con las marcadas, con el corte recalculado.
5. Al crear otro lote del mismo escaneo, solo entran las cuentas escaneadas que aún no tienen lote.

Además: cada cuenta se guarda en la base **en cuanto Chrome la termina** (aunque la tabla solo se redibuja al final), así que si el puente se cae o pulsas **Detener el puente** en la app, lo escaneado no se pierde. Para que Chrome entregue también la cuenta en curso, para desde Chrome.

### Escaneos guardados

**Escaneo > Escaneos de Chrome guardados…** lista cada escaneo con su origen, estado (*Preparado, En curso, Detenido, Terminado*), cuentas, escaneadas, pendientes y en lote. **Abrir** (o doble clic) lo muestra; **Borrar** elimina solo su tabla (no toca lotes ni stories). Un escaneo se guarda al pulsar *Iniciar y esperar a Chrome* o *Generar y copiar job*. Un resultado pegado con **Archivo > Importar resultado de Chrome…** también rellena su tabla y marca el lote.

### Cuentas escaneadas en el catálogo

En el catálogo (lista y árbol), las cuentas escaneadas en Chrome en las últimas 12 h tienen el **texto en azul**. *Escaneada no es descargada*: si además está en el lote cargado, conserva el **fondo naranja** de «en lote» con el texto azul.

**Configuración > Chrome > Cuentas escaneadas recientemente:** activar/desactivar el resaltado, las horas (12 por defecto; 0 = ninguna se considera reciente) y el color del texto (*Elegir color…*). Las horas valen también para qué cuentas no se marcan por defecto en la tabla.

### Cómo probarlo

1. Actualiza el script a **3.6.0** en Tampermonkey.
2. En el catálogo en **lista**, selecciona 3 cuentas con Ctrl+clic > **Preparar escaneo en Chrome…**: la tabla muestra las 3 marcadas. Desmarca una con clic en ☑.
3. **Iniciar y esperar a Chrome** > en Chrome **🔌 Conectar**. Tras la primera cuenta pulsa **🛑 Parar** en Chrome: la tabla muestra 1 *Procesada* y el resto *Pendiente*; **Crear lote** crea el lote con esa cuenta.
4. Cierra la ventana. **Escaneo > Escaneos de Chrome guardados…** > **Abrir**: salen las pendientes marcadas; **Continuar con las marcadas** escanea solo esas.
5. En el catálogo, la cuenta escaneada aparece en azul; en *Configuración > Chrome* cambia el color o pon 0 horas y desaparece.
6. Una carpeta con más de 50 cuentas: la tabla las lista todas y marca 50.
7. Pruebas automáticas: `python -m pytest tests/chrome_scan -q` (`test_scan_jobs.py`: almacén, parada y continuación, lote desde lo guardado, recientes, filas de la tabla, ventana Tk real con puente) y `node userscript/tests/test_pure_core.js`.

---

## Feat gui-51 · Posts y reels de cuentas privadas (v5.4.0)

**Problema:** de una cuenta privada que sigues, Chrome ve y escanea todo y baja las stories, pero el bot no puede con sus posts/reels (siempre «Media not found»). Sus enlaces son largos: `https://www.instagram.com/p/DVrVbqHDT_Gd25OuRolNqzR9IJ4QSvS70Dim4Y0/`.

**Qué hace ahora:**
1. **Escaneo en Chrome (script 3.7.0):** si la cuenta está marcada *Privada* en su ficha o sus posts tienen enlace largo, tras escanear posts y reels Chrome descarga los **nuevos** (los posteriores al corte) uno a uno, con la pausa entre pasos del modo de velocidad. Van a la carpeta de descarga de Chrome, que es la de trabajo: fotos y posts en `<cuenta>\<id>.jpg`, reels en `<cuenta>\reels\<id>.mp4`; un carrusel, un archivo por diapositiva.
2. **Crear lote:** esas URLs entran **completadas** (no van al bot); las que Chrome no pudo bajar, los fijados antiguos y las recuperadas entran pendientes.
3. **Ejecutar:** las pendientes de una cuenta privada se bajan **por HTTP** (sin bot) con la *Sesión HTTP* (*Configuración > Ejecución*), una cada 30 s aprox. Después, renombrar y mover como siempre.

**Requisitos:** script 3.7.0 en Tampermonkey con *Modo de descarga = Browser API* (como para las stories); la carpeta de descarga de Chrome debe ser la carpeta de trabajo de la app; la *Sesión HTTP* de una cuenta que siga a la privada (para lo que Chrome no baje).

### Cómo probarlo
1. Actualiza el script a **3.7.0**. Comprueba que la cuenta (p. ej. `irene_fit14`) está marcada *Privada* en su ficha.
2. *Preparar escaneo en Chrome…* sobre esa cuenta > **Iniciar y esperar a Chrome** > en Chrome **🔌 Conectar**. Tras los reels verás «Cuenta privada: descargando 1/N» y los archivos aparecen en `<carpeta de trabajo>\irene_fit14\`.
3. **Crear lote**: el mensaje dice «N URL(s) de cuentas privadas ya descargadas por Chrome: entran como completadas». Abre el lote: esas URLs están completadas.
4. Para probar la ruta HTTP: borra uno de los archivos bajados antes de crear el lote (sale el aviso y queda pendiente) y ejecuta el lote: en la consola, «Cuenta privada: … se descarga por HTTP (el bot no puede)».
5. Pruebas automáticas: `python -m pytest tests/chrome_scan/test_private_downloads.py tests/http_fallback -q` y `node userscript/tests/test_pure_core.js`.

**Limitaciones:** si Chrome baja parte de un carrusel y falla, los archivos parciales quedan en la carpeta y la descarga HTTP posterior los repite con sufijo `_1` (revisar antes de renombrar). Un 429/401/403 al bajar una privada aborta el escaneo entero (como en stories).

---

## Feat gui-52 · Modo scan (v5.5.0)

**Problema:** para escanear las cuentas que ves con stories en Instagram había que buscarlas con la vista en el árbol o la lista y seleccionarlas de golpe.

**Qué hace:** casilla **Modo scan** justo debajo de *Modo fácil* (apagada al arrancar). Con ella activa, cada cuenta que pulses en el catálogo (lista o árbol; Mayús/Ctrl+clic para varias) se **suma** a las cuentas preparadas y se marca en azul; el texto de la casilla muestra cuántas hay. Busca otra en el filtro, púlsala, y así. Al terminar, *Escaneo > Preparar escaneo en Chrome…* abre la ventana con esas cuentas. Ctrl+clic sobre una preparada la quita.

**Cuándo se desactiva:** al desmarcarla (si hay cuentas preparadas, pregunta porque se pierden); al cargar un lote (avisa de que se pierden; el lote creado desde la ventana de escaneo no cuenta); y al terminar de ejecutarse el lote creado con esas cuentas.

### Cómo probarlo
1. Marca *Modo scan*, pulsa 3 cuentas (una con Mayús+clic en rango): quedan en azul y la casilla dice «Modo scan (N)».
2. *Escaneo > Preparar escaneo en Chrome…*: la tabla lista exactamente esas cuentas.
3. Desmarca la casilla: avisa. Cancela y siguen preparadas.
4. Pruebas automáticas: `python -m pytest tests/test_scan_mode.py -q`.

**Limitaciones:** el escaneo de favoritas ignora las preparadas; el color azul de preparada sustituye al de otras marcas mientras está activo; no se recuerda entre sesiones.

---

## Feat gui-53 · Copiar username en el feed (v5.6.0)

**Qué es:** en `https://www.instagram.com/` («Para ti»), cada post/reel muestra un botón pequeño de copiar a la derecha de Compartir. Copia el username del autor.

**Cómo probarlo:** reinstala el script (`userscript/tampermonkey-save-url.js`, versión 3.8.0) en Tampermonkey, abre la página principal, haz scroll y pulsa el icono: debe salir «Copiado a portapapeles» y el portapapeles tener solo el username. Si no se encuentra, avisa «No se encontró el username».

## Feat gui-54 · Marcar eliminadas tras el escaneo (v5.7.0)

**Qué es:** las cuentas que Chrome no encuentra (*No existe*) se pueden marcar como eliminadas y mover a su carpeta desde la propia ventana del escaneo.

**Dónde está:** botón **Marcar como eliminadas (N)…**, abajo a la izquierda de *Preparar escaneo en Chrome* (y en *Importar resultado de Chrome…*).

**Ejemplo:** escaneas 20 cuentas y 2 salen *No existe*. Pulsa el botón: cada una trae su destino propuesto (`Modelo-Deleted` si existe; si no, `09.DELETED`). Selecciona una fila > **Cambiar destino…** para elegir o crear otra carpeta. **Ejecutar**.

**Cómo probarlo:** reabre un escaneo con alguna cuenta *No existe* (*Escaneo > Escaneos de Chrome guardados…*), comprueba antes en Chrome que el perfil de verdad no existe, márcala y revisa que la carpeta se movió. Para deshacer: historial de operaciones de disco.


---

## Feat gui-55 · Abrir en Chrome y quitar del scan (v5.8.0)

**Qué hace:** en la ventana de escaneo, doble clic en una cuenta (en cualquier columna menos la casilla) abre su perfil de Instagram en Chrome; sirve también para las eliminadas o «No existe». Clic derecho: **Abrir en Chrome** y **Quitar del scan**. En el catálogo, con *Modo scan* activo, el clic derecho tiene **Añadir al scan** y **Quitar del scan**.

**Reglas:** «Quitar del scan» solo vale para cuentas sin escanear; las quita de la tabla, del escaneo guardado y de las cuentas preparadas del Modo scan. Las ya escaneadas se quedan (son historial).

### Cómo probarlo
1. Modo scan, prepara 3 cuentas, *Preparar escaneo en Chrome…*.
2. Doble clic en una cuenta: se abre en Chrome.
3. Clic derecho > *Quitar del scan*: desaparece y deja de estar en azul en el catálogo.
4. Pruebas: `python -m pytest tests/chrome_scan/test_scan_edit.py tests/test_scan_mode.py -q`.


---

## Feat gui-56 · Motivo del fallo y reintentar fallidas (v5.9.0)

**Qué hace:** la tabla de la ventana de escaneo tiene una columna **Motivo** que explica por qué una cuenta no se escaneó (p. ej. «El perfil no existe en Instagram», «Cuenta privada y la sesión de Chrome no la sigue», «La página del perfil no terminó de cargar»). **Reintentar fallidas** (botón, o clic derecho > *Reintentar escaneo*) vuelve a escanear solo las cuentas fallidas marcadas, o todas las fallidas si no marcas ninguna, como un run nuevo del mismo escaneo guardado.

**Reglas:** las cuentas marcadas como eliminadas y las que ya no son candidatas no se reintentan. Al repetirse una cuenta se sustituye su resultado anterior.

### Cómo probarlo
1. Escanea cuentas incluyendo una inexistente y otra con red lenta.
2. Mira la columna *Motivo*; marca una fallida y pulsa *Reintentar fallidas*.
3. Pruebas: `python -m pytest tests/chrome_scan/test_retry.py -q`.


---

## Feat gui-57 · Añadir a un lote existente y abrir lote (v5.10.0)

**Qué hace:** al terminar un escaneo, el recuadro *Lote con lo escaneado* permite crear un lote nuevo o **añadir las cuentas a un lote guardado que aún no se ejecutó**. **Abrir lote** carga el lote en la ventana principal y cierra la ventana de escaneo.

**Reglas:** solo aparecen lotes en estado GUARDADO sin ejecuciones ni URLs procesadas (si no, se perderían al regrabarlo). Una cuenta ya presente en el lote recibe solo las URLs nuevas (sin duplicar); las demás se añaden al final.

### Cómo probarlo
1. Guarda un lote vacío (o con cuentas) sin ejecutarlo.
2. Escanea, elige *Añadir a un lote guardado…*, selecciona el lote y pulsa *Añadir al lote*.
3. *Abrir lote*: se carga y la ventana se cierra.
4. Pruebas: `python -m pytest tests/chrome_scan/test_append_batch.py -q`.


---

## Feat gui-58 · Flujo automático escanear → crear lote → ejecutar (v5.11.0)

**Qué hace:** marca **Automático: escanear → crear lote → ejecutar** antes de *Iniciar* (puente). Al acabar el escaneo, si todo fue bien, crea el lote, cierra la ventana y lo ejecuta.

**Se detiene** (aviso rojo «Flujo automático detenido: …») si el escaneo se interrumpe, si alguna cuenta del run no salió OK (incluida «No existe»), si no hay URLs nuevas, si falla la creación del lote o si ya hay una ejecución en curso. Entonces puedes mirar *Motivo*, *Reintentar fallidas* y crear el lote a mano. Solo actúa en escaneos por puente (no con *Generar job* / pegar el resultado).

### Cómo probarlo
1. Marca 2-3 cuentas, activa *Automático* e *Iniciar*, conecta Chrome.
2. Con todo OK: se crea el lote y empieza a ejecutarse.
3. Repite incluyendo una cuenta inexistente: el flujo se detiene antes de crear el lote.
4. Pruebas: `python -m pytest tests/chrome_scan/test_retry.py -q`.

---

## Feat gui-59 · Escaneo del feed «Para ti», fase 1 (v5.12.0)

**Qué es:** primera de las 5 fases del escaneo del feed (`tasks/spikes/spike_foryou_scan.md`). Solo deja listos el contrato y la lógica; **todavía no hay menú ni botón**.

**Qué hay:** `ig-feed-job/1` (límites de stories, posts y cuentas nuevas; `known_accounts` = cuentas controladas), `ig-feed-result/1`, comprobación de posts contra la base (`check_posts`), tabla `feed_candidate_accounts` y el núcleo puro del userscript (contadores; fin por límites, `FIN_DEL_FEED` o `MAX_STEPS`).

### Cómo probarlo
1. `python -m pytest tests/chrome_scan/test_feed.py -q`
2. `node --check userscript/tampermonkey-save-url.js` y `node userscript/tests/test_pure_core.js`
3. Pendiente (fase 3): comprobar a mano el aria-label exacto de una story ya vista y la paginación de la bandeja.

---

## Feat gui-60 · Escaneo del feed «Para ti», fase 2 (v5.13.0)

**Qué es:** el puente local aprende a atender el escaneo del feed. **Sin menú ni botón todavía.**

**Qué hay:** `POST /check` (el script pregunta por cada post que ve si ya está descargado, es pendiente, de cuenta desconocida…), validación del resultado `ig-feed-result/1` y el cliente del script (`feedConsultarPosts`). El GUI contestará con su propia conexión a SQLite (`feed.database_checker`).

### Cómo probarlo
1. `python -m pytest tests/chrome_scan/test_bridge_feed.py -q`
2. `node userscript/tests/test_pure_core.js`
3. Pendiente (fase 3): probar `GM_xmlhttpRequest` → `/check` con Tampermonkey real.

---

## Feat gui-61 · Escaneo del feed «Para ti», fase 3 (v5.14.0)

**Qué es:** el userscript (3.9.0) ya sabe escanear el feed. Botón **▶ Feed** en la botonera A (modo Automatic). Todavía no hay ventana en el GUI que prepare el job (fase 4).

**Qué hace:** recarga instagram.com, baja las stories de las cuentas controladas por la API (sin abrirlas), recorre el feed con una pulsación de PageDown por paso, pregunta al GUI por cada post nuevo y cuenta posts no descargados y cuentas nuevas por separado. Termina por límites, fin del feed o tope de pasos; 🛑 Parar envía lo hecho.

### Cómo probarlo (a mano)
1. Instala el script 3.9.0 en Tampermonkey y abre instagram.com con sesión.
2. Con un `ig-feed-job/1` servido por un `ScanBridge` (hasta la fase 4 solo desde consola Python: `plan_feed_job` + `ScanBridge(job, checker=database_checker(db))`), pulsa **▶ Feed** y pega el código.
3. Comprueba: bandeja leída (consola `[Feed] Bandeja: …`), stories bajadas, contadores en el panel, que no aparezca ninguna story «vista» por la acción del script y que el resultado llegue al puente.
4. Pendiente de confirmar: texto exacto de «vista» en el aria-label y paginación de la bandeja.

---

## Feat gui-62 · Escaneo del feed «Para ti», fase 4 (v5.15.0)

**Qué es:** la ventana **Escaneo > Escanear Para ti…** (límites, velocidad, puente y progreso) y el cierre: las cuentas nuevas van a `feed_candidate_accounts` y las cuentas de la app pasan a la ventana de escaneo normal (`apply_scan_result`) para crear el lote.

### Cómo probarlo
1. `python -m pytest tests/chrome_scan/test_feed_gui.py -q` (ventana, puente HTTP real, flujo automático con `_start_batch` simulado).
2. A mano: Escaneo > Escanear Para ti… > límites pequeños (p. ej. 3 / 5 / 2) > Iniciar; en Chrome, **▶ Feed** + código. Comprueba el progreso, que aparezca la ventana de escaneo con las cuentas, y `SELECT * FROM feed_candidate_accounts` en la base de la GUI.
3. Repite con *Automático* y con 🛑 Parar en mitad del escaneo.

---

## Feat gui-63 · Escaneo del feed «Para ti», fase 5 (v5.16.0)

**Qué es:** la ventana **Escaneo > Posibles cuentas a seguir…** para revisar `feed_candidate_accounts`: abrir el perfil en Chrome (doble clic), **Guardar** (`APPROVED`) o **Descartar** (`DISMISSED`). Cierra la serie del escaneo del feed (fases 1–5, feat-gui-59 a 63).

### Cómo probarlo
1. `python -m pytest tests/chrome_scan/test_feed_gui.py -q`
2. A mano: tras un escaneo del feed con cuentas nuevas, abre la ventana, haz doble clic en una cuenta (debe abrirse en Chrome), guarda una y descarta otra; vuelve a escanear y comprueba que la descartada no cuenta como nueva.

## Feat gui-64 · Informe del feed «Para ti» (v5.17.0)

**Qué es:** al terminar *Escaneo > Escanear Para ti…* se abre el **Informe del feed**: todo lo que el feed mostró (historias de la bandeja y posts) hasta el corte, qué se descargó, qué no y **por qué** (ya descargado, límite lleno, cuenta no controlada, cuenta que no está en la base de datos…). **Escaneo > Informes del feed…** reabre los guardados. Desde el informe, **Preparar lote…** abre la ventana de escaneo de siempre. Requiere el userscript **3.10.0** (vuelve a copiarlo en Tampermonkey).

Además, el script ya no recorre toda la bandeja de stories (solo avanza si faltan cuentas por tratar), el **límite de posts manda** (corta el escaneo al llegar a él) y `https://www.instagram.com/robots.txt` sirve de «pestaña en blanco» con los botones visibles (▶ Feed navega a instagram.com).

### Cómo probarlo
1. `python -m pytest tests/chrome_scan/test_feed_report.py tests/chrome_scan/test_feed.py -q` y `node userscript/tests/test_pure_core.js`.
2. A mano: copia el script 3.10.0, abre `https://www.instagram.com/robots.txt` (deben verse los botones con *Automatic* activado), *Escanear Para ti…* con stories 2 / posts 5 / cuentas nuevas 2, **Iniciar**, pega el código con **▶ Feed**. Debe bajar 2 stories sin pulsar «Siguiente» (hay ≥ 6 visibles) y parar al llegar a 5 posts nuevos. En el informe comprueba: historias de cuentas no controladas (*Cuenta nueva* / *Cuenta no controlada*), posts *Ya descargado*, los 5 *Añadido al lote* y cuentas nuevas con *Guardar cuenta*.
3. **Preparar lote…** debe abrir la ventana de escaneo solo con las cuentas controladas. Reabre el informe desde el menú y vuelve a prepararlo.

## Feat gui-65 · Posibles cuentas a seguir: «Renombrada» y avisos (v5.18.0)

**Qué es:** en *Escaneo > Posibles cuentas a seguir…* (y en el *Informe del feed*) hay un botón **Renombrada** para las «nuevas» que en realidad cambiaron de usuario, y una columna **Aviso** que explica por qué una cuenta quizá no es nueva: ⚠ estaba en la app como borrada/inactiva/en cuarentena y ha vuelto a salir en el feed (puede estar activa: actualízala); antiguo nombre de otra cuenta; su post ya está en disco bajo otra cuenta; nombre casi igual a uno del catálogo. Todo con datos locales, sin consultar Instagram.

### Cómo probarlo
1. `python -m pytest tests/chrome_scan/test_feed_report.py tests/chrome_scan/test_feed_gui.py -q`.
2. A mano: *Escanear Para ti…*; si en el feed sale una cuenta de la app marcada DELETED/INACTIVE aparece en el informe (filtro *En la app sin controlar*) y en *Posibles cuentas a seguir* con ⚠. Márcala **Renombrada** y comprueba que desaparece de *Pendientes* y no vuelve en el siguiente escaneo.

## Feat gui-66 · Casillas y plan de «Escanear cuentas nuevas» (v5.19.0)

**Qué es:** en *Escaneo > Posibles cuentas a seguir…* cada cuenta tiene una **casilla** (primera columna) para elegir qué cuentas escanear como nuevas. **Escanear cuentas nuevas…** arma el plan (`ig-newscan-job/1`: usuarios, ruta, velocidad) y lo guarda en `data/chrome_jobs/`. La ruta por defecto es `G:\4K Stogram\02.NEWS` (*Configuración > Chrome*).

### Cómo probarlo
1. `python -m pytest tests/chrome_scan/test_newaccounts.py -q`.
2. A mano: abre la ventana, marca dos cuentas con un clic en la casilla, pulsa *Escanear cuentas nuevas…* y comprueba el aviso con la ruta del `.json`; cambia de filtro y vuelve: las casillas siguen marcadas.

## Feat gui-67 · Runner «▶ Cuentas nuevas» y contrato `ig-newscan-result/1` (v5.20.0)

**Qué es:** el userscript (3.11.0) escanea cuentas nuevas **solo leyendo**: owner id, fecha del primer post y URLs de publicaciones, reels y highlights, y las devuelve al GUI por el puente (`ig-newscan-result/1`, cuenta a cuenta por `/progress`). Botón **▶ Cuentas nuevas** en la botonera A (modo Automatic). La ventana de verificación llega en v5.21.0.

### Cómo probarlo
1. `node userscript/tests/test_pure_core.js` y `python -m pytest tests/chrome_scan/test_newscan_result.py -q`.
2. A mano (solo con consola Python hasta v5.21.0): sirve el `.json` de `data/chrome_jobs/*-newscan.json` con `ScanBridge(job).start()`, abre `https://www.instagram.com/robots.txt`, pulsa **▶ Cuentas nuevas** y pega `puerto:token`. Con una cuenta pública pequeña comprueba que el resultado trae `owner_id`, `first_post_date`, `posts`/`reels` sin repetidos y `highlights`.

## Feat gui-68 · Ventana «Escaneo de cuentas nuevas» y verificación (v5.21.0)

**Qué es:** *Posibles cuentas a seguir* > **Escanear cuentas nuevas…** abre una ventana con una fila por cuenta. Tras **Iniciar escaneo** (código de enlace + **▶ Cuentas nuevas** del script) cada cuenta aparece con owner id, primer post, ruta, número de posts/reels/highlights y lo que le falta. Las completas se marcan solas; las incompletas no se pueden marcar (se arreglan a mano con clic derecho o se reescanean).

### Cómo probarlo
1. `python -m pytest tests/chrome_scan/test_newscan_window.py -q`.
2. A mano: marca 2 cuentas, abre la ventana, **Iniciar escaneo**, conecta el script 3.11.0 y mira cómo llegan las filas. Para(🛑) a mitad: la cuenta en curso queda *Pendiente*; **Iniciar escaneo** continúa por las pendientes. Edita el owner id de una fila a algo no numérico y comprueba el rechazo.

## Feat gui-69 · Crear el lote de cuentas nuevas (v5.22.0)

**Qué es:** en la ventana *Escaneo de cuentas nuevas*, las cuentas completas y marcadas se convierten en un lote de **cuentas nuevas** (Owner Id, fecha del primer post y ruta de cada fila; URLs de posts, reels y highlights). Al guardar el lote las cuentas se registran en el catálogo. Las candidatas salen de *Pendientes* y muestran su lote.

### Cómo probarlo
1. `python -m pytest tests/chrome_scan/test_newscan_batch.py -q`.
2. A mano (copia de la base, nunca `G:` real): tras escanear 2 cuentas, **Crear lote con las marcadas**; comprueba en *Abrir lote* que cada cuenta tiene *New account* con su Owner Id/fecha/ruta, y en *Posibles cuentas a seguir* que salieron de *Pendientes* y tienen el lote en la columna *Lote*.

## Feat uc2-34 · El estado sigue a la carpeta (v5.23.0)

**Qué es:** una cuenta en `09.DELETED` o en una carpeta `-Deleted` queda **Eliminada**; en `05.INACTIVE` o `-Inactive`, **Inactiva**.

**Dónde:** *Catálogo > Cuentas eliminadas de Instagram ▸ Corregir estados según carpeta…* (vista previa). *Escaneo > Sincronizar con el disco* la aplica sola.

**Ojo:** las Eliminadas no salen en el catálogo en modo lista (en árbol sí, con el filtro de *Carpetas*). Una Inactiva procesada en un lote real vuelve a Activa; la siguiente sincronización la marca otra vez.

### Cómo probarlo
1. `python -m pytest tests/library/test_status_alignment.py -q`.
2. A mano: abre la vista previa, revisa la tabla y pulsa **Cancelar** (nada cambia) o **Aplicar** (la segunda vez dice que no hay nada).

## Feat gui-70 · Visor multimedia de las descargas (v5.24.0)

**Qué es:** una ventana para revisar las fotos y vídeos de `Telegram_Desktop` mientras la app descarga. Por ahora solo mira.

**Dónde:** *Ver → Visor multimedia…* o el botón de la barra. Controles: manual §7b.

**Antes (una vez):** `.venv\Scripts\python -m pip install -r requirements-viewer.txt`.

### Cómo probarlo
1. `python -m pytest tests/media_viewer -q` (con el Python del `.venv`).
2. A mano: ábrelo, entra en una cuenta, doble clic en una foto y en un vídeo (comprueba el sonido), **F** y **Esc**. Marca *Ver todo junto* en una cuenta con `story`.
3. Refresco: con el visor abierto, copia un fichero a una subcarpeta desde el Explorador; aparece solo en 1-2 s.

---

## Feat uc2-35 · Borrar y papelera en el visor (v5.25.0)

**Dónde:** *Ver → Visor multimedia…*. Detalle completo en `manual-usuario.md` §7b.

| Acción | Cómo |
|---|---|
| Borrar | **Supr**, botón **Eliminar**, clic derecho, o el botón de la vista grande |
| Marcar varios | casilla **Seleccionar** de la barra |
| Deshacer | **Ctrl+Z** |
| Restaurar o vaciar | botón **🗑 Papelera** |

**Cómo probarlo** (con ficheros que no te importen)
1. Abre una cuenta y pulsa **Supr** sobre una foto: desaparece y queda marcada la siguiente.
2. **Ctrl+Z**: vuelve.
3. Borra todo lo de una carpeta `story`: la carpeta desaparece; restaurarla desde la papelera la recrea.
4. Con un lote en marcha, intenta borrar un fichero suelto de la raíz: avisa de que es de solo lectura.

---

## Feat uc2-36 · Lo descartado no se vuelve a descargar (v5.26.0)

**Dónde:** no tiene menú ni ajustes. Actúa sobre lo que borras en el visor (*Ver → Visor multimedia…*).

| Momento | Qué pasa |
|---|---|
| Preparar escaneo en Chrome | Los posts y reels descartados suben el corte (sin saltarse una URL pendiente) |
| Importar el resultado o el feed | Cuentan como *Ya en disco* |
| Vuelven a descargarse | Van a la papelera del visor |
| Restaurar | Vuelve a contar como fichero normal |

**Cómo probarlo** (con una cuenta que no te importe)
1. Borra en el visor un post recién descargado.
2. Importa otra vez el mismo resultado de Chrome (*Importar resultado de Chrome…*): ese post ya no está entre las URLs.
3. Crea un lote con su URL a mano y ejecútalo: se completa y el fichero aparece en **🗑 Papelera**, no en la carpeta.
4. **Restaurar** el fichero en la papelera: vuelve a su carpeta y se olvida el descarte.

---

## Feat gui-71 · Mostrar solo (v5.27.0)

**Dónde:** *Ver → Visor multimedia…*, botón **🎞 Mostrar solo** o clic derecho en una carpeta.

**Cómo probarlo**
1. Con la carpeta *Descargas* abierta, elige **Mostrar solo → Solo storys**: aparecen las de todas las cuentas, cada una con su etiqueta.
2. *Ordenar → Cuenta* y escribe parte de un usuario en el buscador.
3. Elige **Solo reels**: cambia el tipo sobre las mismas carpetas.
4. **Retroceso** vuelve a la carpeta. Marca dos cuentas y repite: solo salen esas dos.

---

## Feat gui-72 · La biblioteca en el visor (v5.28.0)

**Dónde:** *Ver → Visor multimedia…*, apartado **Biblioteca (G:)** del árbol.

**Cómo probarlo**
1. Despliega *Biblioteca (G:)* y abre una categoría y luego una cuenta: miniaturas, vista grande y *Ver todo junto* funcionan como en Descargas.
2. Escribe parte de un usuario en el buscador del árbol.
3. Selecciona ficheros: **Eliminar** está apagado y **Supr** solo avisa.
4. Vuelve a *Descargas*: se puede borrar como siempre.

---

## Feat gui-73 · Agrupaciones y «Mostrar solo» en la biblioteca (v5.29.0)

**Dónde:** *Ver → Visor multimedia…*, apartados **★ Favs**, **Inactivas** y **Deleted** del árbol y filtro **Carpetas**.

**Cómo probarlo**
1. Abre *Deleted*: cada cuenta lleva la etiqueta de su carpeta. Abre una y vuelve con el árbol.
2. Clic derecho en *★ Favs* → **Mostrar solo → Solo storys**: se puede revisar mientras carga.
3. Cambia **Carpetas** a *Normal*: el árbol y la lista dejan de mostrar eliminadas e inactivas.
4. En una categoría, marca dos carpetas y elige **Mostrar solo → Solo reels**.

---

## Feat gui-74 · Abrir el visor en una carpeta (v5.30.0)

**Dónde:** clic derecho de una cuenta del catálogo o del lote ▸ **Carpeta**; clic derecho de una carpeta del árbol del catálogo ▸ **Ver / copiar**.

**Cómo probarlo**
1. En el catálogo, clic derecho en una cuenta ▸ **Carpeta ▸ Ver en el visor: biblioteca**.
2. Sin cerrar el visor, repite con otra cuenta: el mismo visor cambia de carpeta y pasa al frente.
3. En las cuentas del lote, **Carpeta ▸ Ver en el visor: descargas**.
4. Prueba una cuenta sin descargas: avisa y no abre nada.

---

## Feat uc2-37 · Borrar en la biblioteca (v5.31.0)

**Dónde:** visor multimedia, árbol **Biblioteca**, Favs, Inactivas o Deleted. Botón **Eliminar**, `Supr` o clic derecho.

**Cómo probarlo** (empieza con un fichero que no te importe)
1. Abre una cuenta en el visor, elige un fichero y pulsa `Supr`: revisa la confirmación y acepta.
2. En unos segundos baja el contador de la carpeta. En el catálogo de la app, recarga para verlo.
3. Pulsa `Ctrl+Z`: el fichero vuelve y el contador sube.
4. Borra otro y abre **Papelera**: aparece marcado como *Biblioteca*; restáuralo desde ahí.

---

## Feat uc2-38 · Carpetas vacías y ficha (v5.32.0)

**Dónde:** visor multimedia, biblioteca. Al borrar ficheros, o con **Eliminar** sobre una carpeta de cuenta vacía.

**Cómo probarlo** (con una cuenta de pocos ficheros que no te importe)
1. Abre su carpeta `story` en el visor, selecciona todo (`Ctrl+A`) y pulsa `Supr`: la confirmación avisa de que la carpeta se elimina.
2. Haz lo mismo con el resto de la cuenta: la confirmación dice si la ficha se elimina o se conserva.
3. Pulsa `Ctrl+Z`: vuelven los ficheros, las carpetas y la ficha.
4. Recarga el catálogo en la app para comprobarlo.

## Feat uc2-39 · Duplicados por media id y tamaño (v5.33.0)

**Dónde:** visor multimedia → botón **Duplicados ▾**, o clic derecho en una carpeta → **Duplicados ▸**.

**Campos:** *Mismo media id* (lo saca del nombre) y *Mismo tamaño y extensión*.

**Cómo probarlo:**
1. **Ver → Visor multimedia…**, abre una cuenta de la biblioteca.
2. **Duplicados ▾ → Mismo media id**. Cada grupo muestra cuál se queda y la ruta de cada copia.
3. Repite sobre *Favs* o sobre **Biblioteca** y prueba **✖ Cancelar búsqueda**.

No borra nada.

## Feat uc2-40 · Marcar sobrantes y borrar (v5.34.0)

**Dónde:** visor → vista de duplicados → **☑ Marcar sobrantes** y `Supr`.

**Cómo probarlo** (empieza por una sola cuenta):
1. **Duplicados ▾ → Mismo media id** sobre una cuenta con pocos grupos.
2. **☑ Marcar sobrantes**, revisa las marcas y pulsa `Supr`. La confirmación lista cuántos, de qué cuentas y adónde van.
3. Comprueba que queda una copia de cada grupo y pulsa `Ctrl+Z`: vuelven todos.

## Feat uc2-41 · Contenido idéntico (v5.35.0)

**Dónde:** visor → **Duplicados ▾ → Contenido idéntico**, o clic derecho en una carpeta → **Duplicados ▸**.

**Cómo probarlo** (empieza por una cuenta):
1. Abre una cuenta con muchos ficheros y lanza **Contenido idéntico**. Mira el avance (etapa 1 de 2, ficheros y GB leídos).
2. Repite la búsqueda: tarda una fracción, porque los hashes están en `data/media_hashes.sqlite`.
3. Prueba **Cancelar búsqueda** a medias y vuelve a lanzarla: continúa donde iba.
4. **☑ Marcar sobrantes**, revisa y `Supr`; `Ctrl+Z` lo devuelve.
5. Con una agrupación grande o la biblioteca, comprueba la pregunta previa (ficheros y GB) y responde que no.

## Feat uc2-42 · Nueva carpeta (v5.36.0)

**Dónde:** visor → clic derecho en una carpeta de la biblioteca → **Nueva carpeta…**. Es la base de F3 (mover carpetas y cuentas): trae el diálogo de vista previa, las comprobaciones y el deshacer que usarán los feats siguientes.

**Cómo probarlo** (sobre una copia de la biblioteca: `python -m ig_orchestrator.media_viewer --library <copia>`):
1. Clic derecho en una carpeta de grupo → **Nueva carpeta…**, escribe un nombre y **Cancelar** en la vista previa: no se crea nada.
2. Repite y pulsa **Ejecutar**: aparece en el árbol y en la lista. En el catálogo de la app, la carpeta existe.
3. Intenta crear una con un nombre que ya existe o con `:`: el plan sale con ✖ y *Ejecutar* queda desactivado.
4. `Ctrl+Z`: la carpeta desaparece. Con un lote o la app moviendo carpetas, el visor dice que espere.
5. Clic derecho en una cuenta: no ofrece *Nueva carpeta…*.

## Feat uc2-43 · Mover a… (v5.37.0)

**Dónde:** visor → clic derecho en una cuenta o carpeta de la biblioteca → **Mover a…**.

**Cómo probarlo** (solo sobre una copia: `python -m ig_orchestrator.media_viewer --library <copia>`; hay que tener el catálogo apuntando a esa copia):
1. Clic derecho en una cuenta → **Mover a…**, elige una carpeta normal y **Cancelar** en la vista previa: no se mueve nada.
2. Repite eligiendo una carpeta `…-Inactive`: la vista previa lista el movimiento y «Estado: @cuenta Inactiva». **Ejecutar**: la cuenta cambia de sitio en el árbol y de estado en el catálogo.
3. `Ctrl+Z`: vuelve a su sitio y a su estado.
4. Intenta mover a una carpeta donde ya hay otra con el mismo nombre: el plan sale con ✖.
5. Clic derecho en una categoría de primer nivel: no ofrece *Mover a…*. En el selector, prueba el buscador y **Nueva carpeta…**.
6. Mueve una carpeta con varias cuentas y comprueba que las carpetas de origen que quedan vacías no se borran.

## Feat uc2-44 · Mover varias (v5.38.0)

**Dónde:** visor → selecciona cuentas o carpetas de la biblioteca → botón **📂 Mover…** de la barra, o clic derecho → **Mover a… (N)**.

**Cómo probarlo** (solo sobre una copia de la biblioteca):
1. Abre una carpeta de grupo y selecciona 3 cuentas (con **Seleccionar** o `Ctrl`). Pulsa **📂 Mover…** y elige una carpeta `…-Inactive`.
2. La vista previa lista un paso por elemento y «Estado: Inactiva» para cada cuenta. **Cancelar** no mueve nada.
3. Selecciona además una carpeta que contenga otra de las cuentas seleccionadas: la cuenta no se mueve aparte (nota «va dentro de una carpeta seleccionada»).
4. Elige un destino donde ya existe una de ellas: se omite con nota y el resto se mueve.
5. `Ctrl+Z`: vuelven todas, con su estado.
6. Selecciona solo una categoría de primer nivel: no hay nada que mover y **Ejecutar** queda desactivado.

## Feat gui-75 · Arrastrar y soltar (v5.39.0)

**Dónde:** visor → arrastra cuentas o carpetas de la biblioteca (del centro o del árbol) sobre una carpeta del árbol de la izquierda.

**Cómo probarlo** (solo sobre una copia de la biblioteca; es lo único que no se ha podido probar con el ratón real):
1. Abre una carpeta de grupo, selecciona 2 cuentas y arrástralas sobre una carpeta `…-Inactive` del árbol. Solo se resalta si se puede soltar ahí.
2. Al soltar sale la vista previa de siempre (con «Estado: Inactiva»). **Cancelar**: no pasa nada.
3. Repite y **Ejecutar**; `Ctrl+Z` lo devuelve.
4. Intenta soltar sobre una cuenta, sobre *Favs*, sobre Descargas, sobre la propia carpeta o sobre una de sus subcarpetas: no deja.
5. Arrastra una carpeta del propio árbol sobre otra.
6. Arrastra ficheros (no carpetas): no se arrastran.


## Feat run-45 · Ejecutar por HTTP (v5.40.0)

Para cuando el bot está caído y quieres bajar posts y reels directamente de Instagram.

* **Una cuenta:** clic derecho en la cuenta ▸ *Completar cuenta ▸ Descargar por http…*. Vale aunque sus URLs estén *Pendientes* (no hace falta ejecutarla antes).
* **Todo el lote:** menú *Lote ▸ Ejecutar por HTTP…* con el lote abierto y sin ejecución en marcha. La modal resume el lote (cuentas, URLs, ya completadas, por bajar, stories fuera). Elige todas o las primeras N y la espera entre URLs; verás la estimación. Desde v5.40.1 corre como el Run normal: mismo orden (menos URLs primero), barra de estado y tabla en vivo, y **Detener** funciona.
* Requiere la sesión de *Configuración > Ejecución > Sesión HTTP*. Stories y highlights no se bajan por HTTP.
* Al terminar, las cuentas con todas sus URLs bajadas quedan Completadas; si todas lo están, el lote pasa a *Por renombrar*.
* **Probar:** abre un lote con URLs pendientes, usa *Ejecutar por HTTP…* con N=2 y espera 5 s; mira la barra de estado y la consola `[HTTP]`.

## Feat uc2-45 · Renombrar (v5.41.0)

**Dónde:** visor → un fichero → `F2`, clic derecho → **Renombrar…** / **Cambiar extensión ▸**, o el botón **✏ Renombrar**.

**Cómo probarlo (sobre copias):** copia unos ficheros a una carpeta de prueba dentro de Descargas.
1. `F2` en un `{id}.jpg`, escribe `prueba.jpg`: salen los avisos de retención y de media id. **Cancelar**: nada cambia.
2. Copia un `.webp` → **Cambiar extensión ▸ .jpeg**: avisa de que el contenido es WEBP. Acepta y pulsa `Ctrl+Z`.
3. Intenta dar el nombre de otro fichero de la carpeta: en Descargas no deja; en una copia de la biblioteca (`--library`) propone ` (1)`.
4. Guarda una foto nueva en esa carpeta (desde un editor; una copia del Explorador conserva la fecha antigua) e intenta renombrarla antes de 30 s: no deja.

## Feat uc2-46 · Renombrar varios (v5.42.0)

**Dónde:** visor → selecciona varios ficheros → `F2` o clic derecho → **Renombrar… (N)** / **Cambiar extensión ▸**.

**Cómo probarlo (sobre copias, en una carpeta de prueba dentro de Descargas):**
1. Selecciona tres fotos, `F2`, patrón `foto_{nn}`: revisa la vista previa y los avisos. Acepta y pulsa `Ctrl+Z`.
2. Patrón `igual`: solo se renombra la primera; las demás salen como omitidas.
3. Selecciona varios `.webp` → **Cambiar extensión ▸ .jpeg**: avisa de que el contenido no se convierte.
4. Patrón `{id}` sobre un fichero sin media id: sale omitido.

## Feat uc2-47 · Convertir (v5.43.0)

**Dónde:** visor → clic derecho en uno o varios ficheros → **Convertir…**.

**Cómo probarlo (sobre copias, en una carpeta de prueba dentro de Descargas):**
1. Un `.webp` → **Convertir…**: acepta, comprueba que aparece el `.jpeg` y que el original está en la **Papelera**. `Ctrl+Z`.
2. Un `.mov` → **Convertir…**: el `.mp4` se ve igual. Un `.mp4` normal sale como «ya está en ese formato».
3. Un vídeo grande: pulsa **Cancelar** a mitad; no queda nada a medias.

## Feat uc2-48 · Mover ficheros (v5.44.0)

**Dónde:** visor → selecciona ficheros → **Mover a…** / **📂 Mover…**, o arrástralos al árbol.

**Cómo probarlo (sobre copias, en dos carpetas de prueba dentro de Descargas):**
1. Selecciona dos ficheros → **Mover a…** → la otra carpeta → `reels`. Acepta y pulsa `Ctrl+Z`.
2. Mueve todos los de una carpeta: la vista previa avisa de que quedará vacía. `Ctrl+Z` la devuelve.
3. Arrastra un fichero a una carpeta del árbol: no se mueve hasta aceptar.
4. Con una copia de la biblioteca (`--library`), mueve entre dos cuentas y revisa los contadores.

## Feat uc4-9 · Lo descartado no vuelve desde otra instancia (v5.45.0)

**Dónde:** no tiene menú ni ajustes. Actúa en *Lote → Intercambio y almacén → Traer descargas…* y al borrar en el visor.

| Momento | Qué pasa |
|---|---|
| *Traer seleccionadas / todas* | Lo descartado que se copia va a la papelera del visor |
| *Importar paquetes* | Igual; el resumen dice cuántos |
| Borrar una de dos copias (Descargas) | No se marca como descartado |

**Cómo probarlo** (con una cuenta que no te importe)
1. Copia una foto `{id}.jpg` de una cuenta de Descargas a una carpeta de prueba `remoto\<cuenta>\`.
2. Borra la original en el visor.
3. *Traer descargas…* con origen `remoto`, marcando **Conservar copia en origen** → *Traer*. La foto aparece en **🗑 Papelera**, no en la carpeta, y la consola dice «1 descartado(s)…».
4. Restáurala: vuelve y deja de estar descartada.
5. Haz dos copias de una foto en la misma cuenta (`id.jpg` e `id (1).jpg`), borra una y repite el paso 3 con esa foto: no se manda a la papelera.

## Feat uc4-10 · Enviar los descartes a `inst1` (v5.46.0)

**Dónde:** *Lote → Intercambio y almacén → Descartes entre instancias…*, en PC1 y en `inst1`.

**Antes:** `empujar.bat` desde PC1; en *Configuración → Instancias*, `inst1` marcada como local en `inst1` (con su carpeta compartida) y, en PC1, `INST1` con rol WORKER y su ruta compartida.

**Cómo probarlo**
1. En PC1, borra en el visor un post de una cuenta que no te importe. Abre la ventana: el recuento sube. **Enviar ahora**.
2. En `inst1`, abre la ventana: «+1». **Aplicar ahora**.
3. En `inst1`, crea un lote con la URL de ese post y ejecútalo: se completa y el fichero va a la papelera.
4. En PC1, restaura el fichero y **Enviar ahora**; en `inst1`, «−1» → **Aplicar ahora**.
5. Vuelve a abrir la ventana en `inst1`: «Ya aplicado».

## Feat uc4-11 · Descartes automáticos (v5.47.0)

**Dónde:** no hay nada nuevo que pulsar; la consola dice «Enviadas N marcas a: …» o «Aplicado lo de PC1…».

**Cómo probarlo**
1. En PC1, abre el visor, borra un post y **cierra el visor**: la consola dice que se envió.
2. Cierra y abre la app: no vuelve a enviar (no cambió nada).
3. En `inst1`, abre la app o ejecuta un lote: la consola dice lo aplicado.
4. En PC1, restaura el fichero y cierra el visor; en `inst1`, ejecuta otro lote: «−1».

## Feat uc4-12 · Estado de escaneo entre instancias (v5.48.0)

**Dónde:** *Lote → Intercambio y almacén → Estado de escaneo entre instancias…*, en PC1 y en `inst1`.

**Qué es:** PC1 envía, por cada cuenta activa, desde dónde escanear y qué publicaciones ya tiene. De momento `inst1` solo lo guarda; el escaneo lo usará en el siguiente feat.

**Antes:** `empujar.bat` desde PC1 y abrir la app en `inst1`. En *Configuración → Instancias*, lo mismo que para los descartes.

**Cómo probarlo**
1. En PC1, abre la ventana: «Cuentas que se enviarían: N». **Enviar ahora**. En la carpeta compartida aparece `scan_state_PC1.json`.
2. En `inst1`, abre la ventana: dice cuántas cuentas llegan, cuántas están en su catálogo y cuántas tienen índice propio. **Aplicar ahora** (si no se aplicó ya sola al abrir la app).
3. Vuelve a abrirla: «Ya aplicado».
4. Anota esos tres números: dicen qué datos tiene `inst1`.

## Feat uc4-13 · `inst1` escanea con lo que envía PC1 (v5.49.0)

**Dónde:** nada nuevo que pulsar; es el escaneo de Chrome de siempre, en `inst1`.

**Antes:** `empujar.bat`; en PC1, *Estado de escaneo entre instancias… → Enviar ahora*.

**Cómo probarlo** (con 2 o 3 cuentas)
1. En `inst1`, abre la app y prepara un escaneo de esas cuentas. La ventana dice «N cuentas escanean con el estado recibido…».
2. Compara la columna del corte con el mismo escaneo preparado en PC1: deben coincidir (no hace falta escanear en PC1).
3. Escanea en `inst1` y crea el lote: no deben aparecer URLs de publicaciones que PC1 ya tiene.
4. Ejecuta el lote y vuelve a escanear: el corte sube hasta lo que acaba de bajar.

**Límites:** las cuentas que no están en el catálogo de `inst1` no se crean ni se escanean; las stories que PC1 ya tiene se pueden volver a bajar (feat-uc4-16).

## Feat uc4-14 · Las stories sin lote viajan a PC1 (v5.50.0)

**Dónde:** *Lote → Intercambio y almacén → Publicar descargas…* en `inst1` (o sola, con la publicación automática).

**Antes:** `empujar.bat`.

**Cómo probarlo**
1. En `inst1`, escanea una cuenta que tenga stories y ninguna publicación nueva.
2. Sin publicación automática: abre *Publicar descargas…*. Dice «Stories sin lote: 1 cuenta(s)…». **Publicar**.
3. Con ella: la consola publica sola al terminar el escaneo.
4. En PC1, *Traer descargas…* → *Importar paquetes*: el paquete sale como «stories sin lote» y las stories quedan en `<descargas>\<cuenta>\story`.
5. Vuelve a publicar en `inst1`: no hay nada que enviar.

## Feat gui-76 · Chrome conecta solo (v5.51.0)

**Dónde:** ventana del escaneo de Chrome, casillas **Abrir Chrome y conectar solo** y **Seguir aunque fallen cuentas**.

**Antes:** pega el script **3.12.0** en el Tampermonkey de cada equipo que escanee.

**Cómo probarlo**
1. Prepara un escaneo de 2 cuentas, marca **Abrir Chrome y conectar solo** e *Iniciar*. Debe abrirse una pestaña y empezar el escaneo sin pegar nada; el `#tm-bridge…` desaparece de la dirección.
2. Si no conecta, la ventana avisa a los 60 s: comprueba la versión del script y pega el código a mano.
3. Marca además **Automático** y **Seguir aunque fallen cuentas**, e incluye una cuenta que no exista: el lote se crea y se ejecuta con las otras, y la consola nombra la que quedó fuera.

## Feat gui-77 · Escaneo programado por tandas (v5.52.0)

**Dónde:** menú **Escaneo ▸ Escaneo programado…**

| Campo | Ejemplo |
|---|---|
| Horas | `03:00, 09:00, 15:00` |
| Cuentas por tanda | `5` para probar |
| Cuentas | Solo favoritas |

**Cómo probarlo**
1. Pon 3 cuentas por tanda y pulsa **Lanzar una tanda ahora**: se abre la ventana de escaneo y Chrome, escanea, crea el lote y lo ejecuta.
2. Pon como hora la de dentro de 2 minutos, marca **Activar** y *Guardar*. Espera sin tocar nada.
3. Cierra Chrome o quita el script y lanza dos tandas: a la segunda se desactiva y explica por qué.

## Feat uc4-15 · No repetir lo que inst1 ya bajó (v5.53.0)

**Dónde:** automático; casilla en la ventana del escaneo del PC principal.

**Cómo probarlo** (con las dos instancias actualizadas)
1. En inst1, escanea y ejecuta una cuenta con un post nuevo.
2. Abre la app en el PC: la consola dice que INST1 ya bajó N publicaciones.
3. Escanea esa cuenta en el PC: el post no entra en el lote y aparece la casilla para incluirlo.

## Feat uc4-16 · No repetir stories (v5.54.0)

**Dónde:** automático en inst1, con el script 3.13.0.

**Cómo probarlo**
1. En el PC, escanea una cuenta que tenga stories y espera a que la consola diga que envió el estado.
2. Abre la app en inst1 y escanea esa cuenta: esas stories cuentan como omitidas; solo bajan las nuevas.
