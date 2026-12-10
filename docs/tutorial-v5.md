# Tutorial de la serie v5

Guía de uso de lo que trae la serie v5, paso a paso: **dónde está cada opción, qué hace, qué rellenar y cómo probarla**.
Se amplía con cada feat de la serie v5 (un feat v5 no está cerrado sin su sección aquí). Lo anterior sigue en `docs/tutorial-v3.md` (series v3 y v4); el detalle técnico de las piezas de Chrome (contrato del job, runner del script, puente) está en su apartado «Escaneo automático desde Chrome».

| Feat | Versión | Sección |
|---|---|---|
| Base de v5 · Crear lotes automáticamente desde Chrome | v5.0.0 | [Crear lotes desde Chrome](#1-crear-lotes-automáticamente-desde-chrome-v500) |
| gui-48 · Escanear todas las favoritas sin tope de 50 | v5.1.0 | [Feat gui-48](#feat-gui-48--escanear-todas-las-favoritas-sin-tope-de-50-v510) |
| gui-49 · Sincronizar solo las cuentas desfasadas sin cerrar el diálogo | v5.2.0 | [Feat gui-49](#feat-gui-49--sincronizar-solo-las-cuentas-desfasadas-sin-cerrar-el-diálogo-v520) |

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
2. Crea un script nuevo y pega el contenido de `userscript/tampermonkey-save-url.js` (versión que figura en su cabecera `@version`; desde v5.1.0, **3.5.0**). Guarda.
3. En Tampermonkey > Configuración, **Modo de descarga = «Browser API»** (para que las stories se guarden en subcarpetas).
4. Abre instagram.com con tu sesión iniciada. Arriba a la derecha aparece el interruptor **Automatic**: actívalo. Verás cuatro botones: **▶ Escanear**, **🔌 Conectar**, **↻ Reanudar**, **🛑 Parar**.
5. En la app, conviene que el índice de disco esté al día: **Catálogo > Sincronizar con el disco** (la app avisa si una cuenta lleva más de 7 días sin indexar).

### 1.2 Elegir qué cuentas escanear

Tienes tres formas de abrir el diálogo **Preparar escaneo en Chrome**:

| Quiero escanear… | Dónde |
|---|---|
| Una carpeta entera (con sus subcarpetas) | Catálogo en modo **árbol** > clic derecho en la carpeta > **Preparar escaneo en Chrome…** |
| Una o varias cuentas | Selecciónalas en el catálogo (lista o árbol) > clic derecho > **Preparar escaneo en Chrome…** |
| **Todas mis favoritas** | Menú superior **Catálogo > Preparar escaneo en Chrome (favoritos)…** (sin seleccionar nada; ver [feat gui-48](#feat-gui-48--escanear-todas-las-favoritas-sin-tope-de-50-v510)) |

Solo entran cuentas **activas**, fuera de `07.QUARANTINE` y de carpetas `-Deleted`/`-Inactive`, y **con ficheros en disco** (sin ficheros no hay «corte» desde el que buscar lo nuevo; esas se listan como omitidas).

### 1.3 El diálogo «Preparar escaneo en Chrome»

| Campo | Qué hace | Por defecto |
|---|---|---|
| Resumen (arriba) | Cuántas cuentas candidatas hay y cuántas quedan fuera por el tope. | — |
| **Tope de cuentas (1–50)** | Máximo de cuentas del job; entran las primeras por orden de carpeta y nombre. Con *(favoritos)* el máximo es el número de favoritas. | 50 (o todas las favoritas) |
| **Dar like a las URLs nuevas** | Chrome abre cada URL nueva y le da like (máx. 30 por cuenta). Alarga el escaneo. | No |
| **Descargar stories desde Chrome** | Baja las stories activas de cada cuenta. El lote importado nunca vuelve a pedir stories al bot. | Sí |
| **Verificar los últimos N** (0/24/48) | Además de lo nuevo, revisa los N últimos posts y recupera los que Instagram muestra y tú no tienes. | 0 |
| **Velocidad** | Intenso / Medio / Moderado: esperas entre cuentas y entre pasos (editables en *Configuración > Chrome*). | El de Configuración |
| Aviso de índice desfasado + **Sincronizar con disco** | Aparece si alguna cuenta lleva más de 7 días sin indexar. El botón relee **solo esas cuentas** sin cerrar el diálogo ([feat gui-49](#feat-gui-49--sincronizar-solo-las-cuentas-desfasadas-sin-cerrar-el-diálogo-v520)). | — |

Botones:

* **Iniciar y esperar a Chrome** (recomendado): abre el puente con Chrome; sin copiar ni pegar.
* **Generar y copiar job**: plan B; copia el job al portapapeles para pegarlo en Chrome con **▶ Escanear**.
* **Cancelar**.

### 1.4 Escanear con el puente (lo normal)

1. Pulsa **Iniciar y esperar a Chrome**. Se abre la ventana *Esperando a Chrome* con un **código de enlace**; pulsa **Copiar**.
2. En instagram.com (Automatic activado) pulsa **🔌 Conectar** y pega el código con Ctrl+V. La primera vez Tampermonkey pide permiso para `127.0.0.1`: **Permitir siempre**.
3. Chrome recorre las cuentas en esa misma pestaña. En la app ves *Cuenta N/M · @usuario*, URLs encontradas y stories bajadas. **Deja la ventana de Chrome visible**; puede tardar horas (las esperas son largas a propósito).
4. Al terminar, la app enseña la vista previa (si tienes activado *Configuración > Chrome > pedir confirmación antes de guardar el lote*, activo por defecto) y **guarda el lote** `Chrome_<fecha>_<carpeta>`. Te ofrece abrirlo.
5. Pulsa **RUN** como con cualquier lote.

Si algo se interrumpe:

* **F5, pestaña colgada o Chrome cerrado:** **↻ Reanudar** sigue por la cuenta en curso.
* **🛑 Parar** (o mantener Escape 1,5 s): para limpiamente; con ↻ Reanudar continúa.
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

### 1.7 Cómo probarlo

1. Escanea **una** cuenta que acabes de descargar: el resultado debe ser «No hay URLs nuevas».
2. Escanea una cuenta con publicaciones nuevas: se crea un lote guardado solo con esas URLs y con stories desactivadas.
3. Pruebas automáticas: `python -m pytest tests/chrome_scan tests/userscript -q` y `node userscript/tests/test_pure_core.js`.

---

## Feat gui-48 · Escanear todas las favoritas sin tope de 50 (v5.1.0)

**Para qué:** revisar de una vez todas las cuentas marcadas como **Favorito**, sin seleccionarlas una a una y sin el límite de 50 cuentas por job.

**Dónde:** menú superior **Catálogo > Preparar escaneo en Chrome (favoritos)…**. Funciona igual con el catálogo en modo lista o árbol, y no depende de lo que tengas seleccionado.

**Paso a paso:**

1. Marca tus cuentas como favoritas (clic derecho en la cuenta > **Favorito**, o en su ficha).
2. **Catálogo > Preparar escaneo en Chrome (favoritos)…**.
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
| **⚠ Terminada con avisos** (naranja) | Alguna sigue desfasada: su carpeta no está en disco o no se pudo leer. Lista las cuentas. | Revisar *Catálogo > Sincronizar con el disco > Hallazgos de sincronización…* (carpeta movida o borrada), comprobar `G:` y volver a pulsar. O escanear igualmente. |
| **✖ Falló** (rojo) | No se pudo sincronizar, con el motivo. | `G:` no disponible → conéctala y reintenta. Otra sincronización en marcha → espera a que acabe. Lote ejecutándose → espera o detenlo. Otro error → mira la consola y reintenta. |
| **■ Detenida** (naranja) | La paraste: dice cuántas se releyeron. | Pulsa otra vez para terminar las que faltan. |

**Cómo probarlo:**

1. Busca (o fuerza, en una copia de la base) una cuenta con el índice de más de 7 días y ábrela con *Preparar escaneo en Chrome…*: debe salir el aviso con el número de cuentas.
2. Pulsa **Sincronizar con disco**: mira que la barra avanza, que no puedes tocar nada más y que el diálogo sigue abierto. Al acabar: «✔ …» y sin aviso.
3. Con `G:` desconectada (o en una instancia sin biblioteca): debe salir «✖ La sincronización falló: la biblioteca (G:) no está disponible» con la indicación de qué hacer, y el diálogo sigue usable.
4. Pruebas automáticas: `python -m pytest tests/chrome_scan/test_stale_sync.py -q` (solo las desfasadas, relectura aunque la carpeta no cambie, carpeta que falta → avisos, detener, textos con indicaciones y el diálogo real con Tk).
