# Tutorial de la serie v3

> Desde v5 los feats nuevos se documentan en [`tutorial-v5.md`](tutorial-v5.md) (empieza por «Crear lotes automáticamente desde Chrome»).

Guía de uso, feat a feat: **dónde está la opción, qué hace cada botón, qué rellenar y cómo probarla**.
Se amplía con cada feat terminado (regla del plan: un feat no está cerrado sin su sección aquí).

| Feat | Versión | Sección |
|---|---|---|
| 1 · Auditoría de biblioteca | v3.1.0 | [Feat 1](#feat-1--auditar-biblioteca-v310) |
| 2 · Instancias y «Traer descargas» | v3.2.0 | [Feat 2](#feat-2--instancias-y-traer-descargas-v320) |
| 3 · Catálogo completo en la app | v3.3.0 | [Feat 3](#feat-3--catálogo-completo-en-la-app-v330) |
| 4 · Operaciones de disco desde el catálogo | v3.4.0 | [Feat 4](#feat-4--operaciones-de-disco-desde-el-catálogo-v340) |
| 5 · Cuenta eliminada en Instagram | v3.5.0 | [Feat 5](#feat-5--cuenta-eliminada-en-instagram-v350) |
| 6 · La laptop entrega sola (paquetes) | v3.6.0 | [Feat 6](#feat-6--la-laptop-entrega-sola-paquetes-v360) |
| 7 · Cuenta que cambió de username | v3.7.0 | [Feat 7](#feat-7--cuenta-que-cambió-de-username-v370) |
| 8 · Sincronizar con el disco | v3.8.0 | [Feat 8](#feat-8--sincronizar-con-el-disco-v380) |
| 9 · Renombrado integrado | v3.9.0 | [Feat 9](#feat-9--renombrado-integrado-v390) |
| 10 · Renombrar sin G: | v3.10.0 | [Feat 10](#feat-10--renombrar-sin-la-unidad-g-v3100) |
| 11 · Almacén y volcado | v3.11.0 | [Feat 11](#feat-11--almacen-y-volcado-a-g-v3110) |
| 12 · Catálogo avanzado | v3.12.0 | [Feat 12](#feat-12--catalogo-avanzado-v3120) |
| 13 · Mover con sugerencias | v3.13.0 | [Feat 13](#feat-13--mover-con-sugerencias-busqueda-y-seleccion-multiple-v3130) |
| 14 · Estado según carpeta y ventanas centradas | v3.14.0 | [Feat 14](#feat-14--estado-segun-carpeta-color-unico-y-ventanas-centradas-v3140) |
| 15 · Estado también con -Inactive | v3.15.0 | [Feat 15](#feat-15--el-estado-tambien-sigue-a-las-carpetas--inactive-v3150) |
| 16 · Cierre de pendientes | v3.16.0 | [Feat 16](#feat-16--cierre-de-pendientes-v3160) |
| 17 · Pausa y reanudación de lotes | v3.17.0 | [Feat 17](#feat-17--pausa-y-reanudacion-de-lotes-v3170) |
| 18 · Pausar cuentas de un lote | v3.18.0 | [Feat 18](#feat-18--pausar-cuentas-de-un-lote-v3180) |
| 19 · Mover cuentas a un nuevo lote | v3.19.0 | [Feat 19](#feat-19--mover-cuentas-a-un-nuevo-lote-guardado-v3190) |
| 20 · Buscar por Owner ID | v3.20.0 | [Feat 20](#feat-20--buscar-por-owner-id-v3200) |
| 21 · Gestión de lotes en la modal (sin colas) | v3.21.0 | [Feat 21](#feat-21--gestion-de-lotes-en-la-modal-sin-colas-v3210) |

---

## Feat 1 · Auditar biblioteca (v3.1.0)

**Para qué sirve:** chequeo de salud de la biblioteca. Compara la app (`bdapp`), `accounts_lite`, `accounts_complete` y las carpetas reales de `G:`. **Solo lee; no cambia nada.**

**Dónde está:** menú `Catálogo → Auditar biblioteca…`  ·  consola: `python -m ig_orchestrator audit-library`.

### Campos y botones

| Elemento | Qué es |
|---|---|
| `accounts_lite` | Ruta de la base `accounts_lite.sqlite` de `G:\4K Stogram`. Se rellena sola con la del «Organizar stories». |
| `accounts_complete (opcional)` | Normalmente `G:\4K Stogram\accounts_complete.sqlite`. Si no existe, se omite esa parte. |
| **Auditar** | Lanza la comprobación (tarda ~1 s con `G:` conectada). |
| **Código** | Filtra la tabla por tipo de hallazgo. |
| **Exportar Markdown / CSV** | Guarda el informe (el CSV se abre en Excel). |
| **Abrir en Explorer** | Abre la carpeta de la fila seleccionada (o la carpeta existente más cercana). |

### Qué significa cada código

| Código | Significado | ¿Qué hacer? |
|---|---|---|
| `PATH_MISSING` | La base dice que la carpeta existe y en disco no está. | Revisar si se borró/movió; se arreglará en feats posteriores. |
| `OWNER_DUP` | Varias carpetas con el mismo id de Instagram (cuenta renombrada o duplicada). `SAME_CATEGORY` / `DELETED_PAIR` / `ALL_DELETED` / `CROSS_CATEGORY` es solo una pista. | Anotarlo; lo resuelve el feat 7. |
| `OWNER_MISMATCH` | La app y `G:` tienen un id de Instagram distinto para el mismo username. | Revisar a mano. |
| `FOLDER_MISMATCH` | La carpeta de la app no coincide con la de `G:`. | Revisar a mano. |
| `ONLY_IN_APP` / `ONLY_IN_LITE` | Cuenta solo en la app / solo en `G:`. `ONLY_IN_LITE` es informativo (cuentas que la app aún no gestiona). | El feat 3 las traerá. |
| `COMPLETE_STALE` | `accounts_complete` está desfasado respecto a lite. | Volver a ejecutar sc1 antes del feat 3. |
| `LAST_MODIFIED_MIXED` | Dos formatos de fecha en lite (informativo). | Nada. |
| `NAME_CASE`, `USERNAME_DUP` | Mayúsculas distintas / mismo username en dos rutas. | Revisar. |
| `DISK_OFFLINE` | `G:` no está conectada: solo se compararon bases de datos. | Conectar `G:`. |

**Cuándo usarlo:** antes del feat 3 (foto de partida), después de cada feat que toque carpetas, y si sospechas que algo no cuadra.

**Cómo probarlo:** abre el menú, pulsa **Auditar** y compara con los números de `tasks/done/v3/feat-uc3-1.md`.

---

## Feat 2 · Instancias y «Traer descargas» (v3.2.0)

**Para qué sirve:** eliminar el paso manual de copiar a mano las carpetas de la otra máquina. Desde este PC, la app **trae** las carpetas que la laptop dejó en su carpeta compartida hasta tu carpeta de trabajo.

### Cómo funciona tu flujo (con tus rutas)

```
LAPTOP (inst1)                                              ESTE PC (pc1)
Descarga en:                                                Carpeta de trabajo (WORKING):
C:\Users\eduba\Downloads\DW\Telegram_Desktop                C:\Users\eduba\Downloads\DW\Telegram_Desktop
        │  (tú mueves las carpetas, como ahora)                     ▲
        ▼                                                           │  «Traer descargas…» (la app)
C:\Eduardo\ig_orchestrator\tmp  ── compartida como ──►  \\DESKTOP-OM856P7\ig_orchestrator\tmp
```

Lo único que cambia respecto a hoy: el paso «cortar de la compartida y pegar en mi carpeta de trabajo» lo hace la app (verificado, sin sobrescribir). El paso en la laptop (mover de `Telegram_Desktop` a `tmp`) sigue siendo manual hasta el feat 6.

> **No hace falta tocar nada en la laptop** para este feat: se instala y configura solo en este PC.

### Paso 1 · Registrar las instancias — `Ajustes → Instancias`

Pulsa **Añadir** dos veces. El significado de cada campo:

| Campo | Qué poner | ¿Se usa? |
|---|---|---|
| **Nombre** | Un nombre corto: `pc1`, `inst1`. | Sí (se muestra en listas). |
| **Rol** | `MAIN` = la principal (este PC). `WORKER` = la que solo descarga (laptop). | Informativo por ahora. |
| **Es esta instancia (local)** | Márcalo **solo** en la fila de este PC. | Sí: la local nunca aparece como origen. |
| **Su carpeta de descargas** | La carpeta donde ESA máquina descarga. | Solo informativa. |
| **Carpeta compartida: ruta desde ESTE PC** | La ruta de red por la que ESTE PC ve la carpeta compartida. | **Sí, es la que usa «Traer descargas».** |
| **Carpeta compartida: ruta en ELLA misma** | La misma carpeta tal como la ve la laptop. | Solo informativa. |
| Notas | Libre. | No. |

**Instancia 1 — este PC**

| Campo | Valor |
|---|---|
| Nombre | `pc1` |
| Rol | `MAIN` |
| Es esta instancia (local) | ✔ |
| Su carpeta de descargas | `C:\Users\eduba\Downloads\DW\Telegram_Desktop` |
| Carpetas compartidas | *(vacías)* |

**Instancia 2 — la laptop**

| Campo | Valor |
|---|---|
| Nombre | `inst1` |
| Rol | `WORKER` |
| Es esta instancia (local) | *(sin marcar)* |
| Su carpeta de descargas | `C:\Users\eduba\Downloads\DW\Telegram_Desktop` |
| Carpeta compartida: ruta desde ESTE PC | `\\DESKTOP-OM856P7\ig_orchestrator\tmp` |
| Carpeta compartida: ruta en ELLA misma | `C:\Eduardo\ig_orchestrator\tmp` |

Selecciona `inst1` y pulsa **Probar**: debe decir *accesible · escritura: Sí · libre: X GB*. Si dice «No existe o no es accesible», la laptop está apagada o la carpeta no está compartida con permisos de lectura y escritura. Los cambios se guardan al instante (no hace falta pulsar «Guardar» de Ajustes).

### Paso 2 · Traer las descargas — `Lote → Traer descargas…`

(También hay un botón **Traer descargas…** en el diálogo de lotes, que preselecciona el lote elegido.)

| Elemento | Qué hace |
|---|---|
| **Instancia** | Elige `inst1`; el campo *Origen* se rellena con su carpeta compartida. «(ruta libre)» te deja escribir cualquier carpeta. |
| **Origen** + *Examinar…* | Carpeta de la que traer. **Escanear** la lista (se escanea sola al abrir). |
| **Destino** | Siempre tu carpeta de trabajo (`WORKING_FOLDER` del `.env`). Solo se muestra. |
| **Conservar copia en origen** | Marcado = copia (la laptop mantiene sus carpetas). Desmarcado (por defecto) = mueve, como tu «cortar». |
| **Comparar con lote** | Elige un lote **de este PC** (el mismo que enviaste a la laptop). La tabla añade la columna **En el lote** y las cuentas del lote que **aún no han llegado** salen como filas en gris «Falta (aún no llega)». Debajo, un resumen: «N de M cuentas ya están en la carpeta compartida · faltan X · Y carpetas no pertenecen al lote». Las filas en gris no se pueden traer (no existen todavía en la compartida). |
| Tabla | Una fila por carpeta que hay **en la carpeta compartida**: ficheros, MB, estado y (si elegiste lote) si pertenece al lote. |
| **Traer seleccionadas** | Trae solo las filas que marques (Ctrl/Mayús para varias). |
| **Traer todas las listas** | Trae todas las que estén *Lista* o *Ya existe en destino*. |
| **Cancelar** | Detiene el traspaso: lo no procesado sigue en la laptop y no quedan ficheros a medias. |
| **Renombrar** (v4.39.0) | Se habilita tras **Importar paquetes** si el lote importado sigue *Por renombrar* y sin cuentas renombradas. Cierra la modal, carga el lote y lanza el renombrado como si pulsaras Renombrar en la ventana principal. Si importaste varios, pregunta cuál. Un paquete ya importado antes, o un lote ya procesado, no lo habilita. |
| **Solo nuevos** (v4.39.0) | Activa por defecto: oculta de la tabla los paquetes ya importados (marcados con `imported.json` o registrados en `exchange_imports`). Desmárcala para verlos. Los paquetes incompletos o dañados siguen visibles. |
| **Limpiar importados…** (v4.39.0) | Calcula en segundo plano qué paquetes están importados y sin archivos, los lista y, tras confirmar, los borra de la carpeta compartida. Los importados con «Conservar copia en origen» (aún con archivos) no se tocan. **Cómo probarlo:** importa un paquete de prueba, pulsa *Limpiar importados…* y comprueba que su carpeta desaparece de la compartida. |

### Qué ve (y qué NO ve) la app — importante

Cada instancia tiene **su propia base de datos** y no se comunican. Por eso este diálogo **solo mira la carpeta compartida** (`tmp`) y tu carpeta de trabajo. **No sabe** qué lote está ejecutando la laptop ni qué cuentas ha terminado; **no ve** su carpeta de descargas (`Telegram_Desktop`), porque no está compartida.

Consecuencia práctica: **puedes ir trayendo mientras el lote sigue en la laptop**, pero solo lo que tú ya hayas movido a `tmp`. La app no puede saber si una cuenta está completa en la laptop; eso lo decides tú al moverla a `tmp`. «Comparar con lote» te ayuda: te dice cuántas cuentas del lote ya han llegado y cuáles faltan. (El feat 6 automatizará esto: la laptop publicará solo cuentas terminadas junto con un `manifest.json`.)

**Estados de cada carpeta** (se calculan solo con la carpeta compartida y tu carpeta de trabajo)

| Estado | Significa | Qué hace la app |
|---|---|---|
| **Lista** | Está en `tmp`, sin cambios recientes y no existe aún en tu carpeta de trabajo. | La trae. |
| **En uso** | Algún fichero de esa carpeta se modificó hace menos de 3× `DOWNLOAD_STABLE_SECONDS` (~30 s). Típico: **estás en medio de mover la carpeta a `tmp`** o la laptop sigue escribiendo. | Pide confirmación antes de traerla (riesgo de traerla incompleta). |
| **Ya existe en destino** | En **tu** carpeta de trabajo ya hay una carpeta con ese nombre (restos de otro lote o de un renombrado). | Fusiona sin sobrescribir: mismo nombre y tamaño → omite; otro tamaño → `nombre_1.ext`. |
| **Vacía** | La carpeta de `tmp` no tiene ficheros. | La ignora. |
| **Falta (aún no llega)** | Solo con «Comparar con lote»: cuenta del lote que no está en `tmp`. | Nada; es informativo. |

Al terminar, si elegiste un lote, la app pregunta si quieres marcarlo como **«Ejecutado en otra instancia»**. Con «Sí», el lote pasa a *Por renombrar* y ya puedes pulsar **Renombrar**.

### Paso 3 · Renombrar

Igual que siempre. Extra: si pulsas **Renombrar** con tu carpeta de trabajo vacía y la laptop tiene carpetas listas, la app te pregunta «¿Traer las descargas primero?».

### Cómo probarlo sin riesgo

1. Registra `inst1` y pulsa **Probar**.
2. En la laptop, deja **una** carpeta pequeña en `C:\Eduardo\ig_orchestrator\tmp` (p. ej. una cuenta con 2–3 ficheros) y espera 30 s.
3. `Lote → Traer descargas…` → debe aparecer *Lista* → **Traer seleccionadas**.
4. Comprueba que la carpeta está en tu trabajo y ya no está en la laptop.
5. Prueba también **Conservar copia en origen** y **Cancelar** con una carpeta grande.

### Problemas típicos

| Síntoma | Causa probable |
|---|---|
| «No existe o no es accesible» al Probar | Laptop apagada, red caída, carpeta no compartida o sin permiso de escritura. |
| «Sin respuesta en 8 s» | El nombre de red no resuelve; prueba la IP: `\\192.168.x.x\ig_orchestrator\tmp`. |
| No aparece ninguna instancia en el desplegable | Solo salen las **no locales** con carpeta compartida (o de descargas) rellena. |
| La carpeta sale «En uso» | Se modificó hace menos de ~30 s (p. ej. aún la estás moviendo a `tmp`); espera y pulsa **Escanear**. |
| Elijo un lote y casi todo sale «Falta» | Normal si aún no has movido esas cuentas a `tmp`; la tabla solo muestra lo que ya está en la compartida. |


---

## Feat 3 · Catálogo completo en la app (v3.3.0)

**Para qué sirve:** que la app (`bdapp`) conozca **toda** tu biblioteca de `G:` (no solo las 334 cuentas que gestionas) con su ruta, sus contadores y el **índice de ficheros** que usará el renombrado sin necesitar `G:`. Después de esto ya no se consulta `accounts_lite`/`accounts_complete` para nada (salvo para volver a importar).

**Qué NO hace:** no escribe en `G:` ni en `accounts_*`, no mueve ni renombra carpetas, no escanea el disco (solo lee las bases de `sc1`).

### Paso 0 · Refrescar `accounts_complete` (una vez, a mano)

La importación es tan buena como `accounts_complete`. Con `G:` conectada, en tu carpeta de `sc1` (GenerateDirMap):

1. `python generatedirmap.py --lite` (13–55 s) → actualiza rutas (la fuente de verdad de qué carpetas existen).
2. `python generatedirmap.py --update` (2–32 s) → añade/actualiza en complete las cuentas nuevas o movidas y sus ficheros.
   **`--update` no borra** de complete las carpetas que ya no existen en disco; si quieres complete limpio usa en su lugar `python generatedirmap.py --complete` (~8 min, reconstruye todo).

No hace falta que complete esté perfecto: **la importación usa lite para saber qué carpetas existen** y complete solo para enriquecer (contadores y ficheros). Las carpetas que complete conserva y lite no tiene se **ignoran** y se listan en el informe (sección SOBRAN).

### Paso 1 · Simular — `Catálogo → Importar desde bdsc1…`

| Elemento | Qué es |
|---|---|
| `accounts_lite` / `accounts_complete` | Rutas de las dos bases de `G:\4K Stogram`. Se rellenan solas. |
| **Incluir índice de ficheros** | Marcado = carga también los ~900 000 ficheros (necesario para renombrar sin `G:`). Tarda ~14 s. |
| **Simular** | Calcula todo y lo muestra **sin escribir nada**. Úsalo siempre primero. |
| **Importar** | Hace una copia de seguridad (`data/bkp/orchestrator_gui_pre_import_*.sqlite`) y aplica la importación. |

**Cómo leer el informe**

La primera línea es el veredicto:

| Veredicto | Significa |
|---|---|
| ✔ **CORRECTO: se puede importar.** | Sin avisos ni incidencias. |
| ✔ **SE PUEDE IMPORTAR (con avisos)** | Es seguro importar; los avisos/incidencias son cosas para revisar *después*. Lo habitual en tu biblioteca. |
| ✖ **NO IMPORTAR TODAVIA** | Más de la mitad de las rutas caen fuera de la raíz de la biblioteca: la raíz (`G:\4K Stogram`) es incorrecta. |

**¿Puede pasar algo malo al pulsar Importar?** No debería: solo *añade* cuentas archivadas y *rellena* rutas/contadores; nunca cambia estados, favoritos o fechas de tus cuentas, no toca `G:` y antes hace una copia en `data/bkp/` que puedes restaurar.

Secciones del informe (con las listas de carpetas; «Guardar informe completo…» las trae enteras):

| Sección | Significa |
|---|---|
| **SOBRAN en accounts_complete** | Carpetas que complete aún tiene pero que ya no están en lite (borradas o movidas). Se ignoran. Para limpiarlas de complete: `sc1 --complete`. |
| **FALTAN en accounts_complete** | Carpetas que están en lite pero complete no conoce: se importan **sin índice de ficheros**. Ejecuta `sc1 --update` y vuelve a importar. |

| Línea | Significa |
|---|---|
| Cuentas creadas | Cuentas que existen en `G:` y no estaban en la app. Entran como **Archivadas**. |
| Cuentas actualizadas | Cuentas que ya tenías: reciben ruta, contadores y fecha del último contenido. **No cambian de estado, favorito ni fecha de inicio.** |
| Carpetas creadas | Nodos del árbol (categorías/grupos) que faltaban. |
| Indice de ficheros | Cuentas cuyo listado de ficheros se (re)cargó / sin cambios. |
| Incidencias | Cosas que requieren tu atención (ver tabla). Se guardan en la tabla `library_import_issues`; **no se corrige nada solo**. |

| Incidencia | Significa | Lo resuelve |
|---|---|---|
| `OWNER_DUP` | Varias carpetas con el mismo id de Instagram (cuenta renombrada/duplicada). | Feat 7 |
| `OWNER_MISMATCH` | El id de la app y el de `G:` difieren para un username. **No se sobrescribe.** | Revisar a mano |
| `FOLDER_MISMATCH` | La carpeta de la app no es la de `G:`. | Revisar / feat 4 |
| `USERNAME_DUP` | El mismo username en dos carpetas: se importa una (la de categoría activa o más reciente) y se anota la otra. | Feat 7 |
| `ONLY_IN_APP` | Cuenta de la app que ya no está en `G:`. | Feats 5/8 |
| `OUTSIDE_ROOT` / `PATH_CLASH` | Ruta fuera de `G:\4K Stogram` / ruta ya usada por otra cuenta. | Revisar |
| `PARSE_ERROR` | Ficheros con nombre no reconocido (no entran en el índice). | Revisar |

### Paso 2 · Importar

Pulsa **Importar** y confirma. Es **idempotente**: si lo repites sin cambios en disco verás «0 creadas, 0 actualizadas». Desde consola: `python -m ig_orchestrator import-bdsc1 --dry-run` y luego sin `--dry-run`.

### Qué cambia en la app después

- **Catálogo:** sigue mostrando solo tus cuentas gestionadas. Para ver todas: menú `Ver → Mostrar biblioteca completa (archivadas)` (las archivadas salen en gris claro). No se recuerda entre sesiones.
- **Usar una cuenta archivada** (añadirla al editor o a un lote) la pasa automáticamente a **Habilitada**.
- **Organizar stories:** ya resuelve la carpeta de la cuenta desde la app (no usa `accounts_lite`). Desde v3.4.1 el diálogo solo pide la carpeta de stories; el campo de la base de cuentas antigua desapareció.
- **Búsqueda por id de Instagram:** el campo `instagram_user_id` está indexado (base del feat 7).

### Cómo probarlo

1. (Paso 0) Refresca `accounts_complete`.
2. `Catálogo → Importar desde bdsc1…` → **Simular**: comprueba que «Cuentas actualizadas» ≈ tus 331–334 gestionadas y que las incidencias coinciden con la auditoría (feat 1).
3. **Importar** → `Ver → Mostrar biblioteca completa`: debes ver ~1 250 cuentas; desmarca y vuelve a ver tus 334.
4. Repite **Importar**: debe decir 0 cambios.
5. `Organizar stories` con una imagen de una cuenta archivada: debe moverla a su carpeta `story`.

### Problemas típicos

| Síntoma | Causa |
|---|---|
| «No existe la base de datos: …» | Ruta mal o `G:` desconectada (puedes copiar las dos bases a local y apuntar ahí). |
| Muchas cuentas «creadas» en una segunda importación | Se movieron carpetas en `G:` y complete no se refrescó: repite el paso 0. |
| El informe dice «raíz de la biblioteca: …» distinta de `G:\4K Stogram` | Ajusta `path_roots.LIBRARY` o usa `--root`. |
| Quieres deshacer | Restaura la copia de `data/bkp/` (cierra la app antes). |


---

## Feat 4 · Operaciones de disco desde el catálogo (v3.4.0)

**Para qué sirve:** crear, renombrar y mover carpetas y cuentas **desde el catálogo**, y que se refleje a la vez en `G:` y en la app. Es la primera función que **escribe en tu biblioteca**, por eso todo pasa por una vista previa, queda registrado y se puede deshacer.

> **Primera vez:** pruébalo con algo pequeño y reversible (una carpeta nueva vacía, o una cuenta de `10.TEMP`). `G:` debe estar conectada.

### Dónde está

Necesitas la **vista de árbol** del catálogo (botón del árbol junto al título «Catálogo», o `Ver → Vista de árbol`).

| Qué seleccionas | Clic derecho → | Qué hace |
|---|---|---|
| Una **carpeta** (categoría o grupo) | **Nueva carpeta…** | Pide un nombre y crea la carpeta dentro de la seleccionada (en disco y en el catálogo). Ejemplo: clic derecho en `00.FAVORITES` → *Nueva carpeta…* → `Maria-Perez` → se crea `G:\4K Stogram\00.FAVORITES\Maria-Perez`. |
| Una **carpeta** | **Renombrar carpeta…** | Cambia el nombre en disco y actualiza las rutas de **todas** las cuentas y subcarpetas que cuelgan de ella. |
| Una **carpeta** | **Mover a…** | Elige otra carpeta destino en un árbol; mueve la carpeta entera con todo su contenido. |
| Una **cuenta** (en árbol o en lista) | **Mover a otra carpeta…** | Mueve la carpeta de la cuenta a otra categoría/grupo (p. ej. de `00.FAVORITES\Grupo` a `04.INACTIVE`). |

No hay (todavía) arrastrar y soltar, borrar, fusionar ni renombrar el *username* de una cuenta: eso llega en feats posteriores.

### La vista previa

Antes de tocar nada se abre una ventana con:

| Elemento | Significa |
|---|---|
| Título | Qué vas a hacer. |
| Cuentas / carpetas afectadas | Cuántas rutas cambiarán. |
| Tabla *Acción · De · A* | Lo que se hará exactamente (rutas relativas a `G:\4K Stogram`). |
| Texto en rojo | **Conflictos que bloquean** (ver tabla). Con alguno, **Ejecutar** está desactivado. |
| **Ejecutar / Cancelar** | Nada ocurre hasta que pulses Ejecutar. |

| Conflicto | Significa |
|---|---|
| `DEST_EXISTS` | Ya existe algo con ese nombre en el destino. **Nunca se sobrescribe ni se fusiona.** |
| `INVALID_NAME` | El nombre tiene caracteres no válidos en Windows (`< > : " / \ | ? *`), es un nombre reservado (`CON`, `NUL`…) o acaba en punto/espacio. |
| `INTO_ITSELF` | Intentas mover una carpeta dentro de sí misma. |
| `ACCOUNT_IN_ACTIVE_BATCH` | Una cuenta afectada está en un lote que se está ejecutando. |
| `OFFLINE` | `G:` no está disponible. |
| `NO_CHANGE` / `NO_PATH` | El destino es el mismo / la cuenta no tiene carpeta conocida. |

Si `G:` está desconectada, las opciones del menú aparecen **desactivadas** (o un aviso lo explica).

### Qué se actualiza solo

- La carpeta en `G:` (renombrado instantáneo, solo metadatos).
- La ruta de la cuenta/carpetas en la app, y el árbol del catálogo.
- **`accounts_lite`**: se actualiza la ruta de las cuentas afectadas para que *Organizar stories* y el renombrado antiguo (`sc2`) sigan funcionando sin pasos manuales. Si lite no está accesible, se rehace al abrir la app.

### Deshacer y recuperación — `Catálogo → Operaciones de disco…`

| Elemento | Qué hace |
|---|---|
| Tabla | Cada acción realizada (fecha, tipo, origen → destino, estado). |
| **Deshacer** | Revierte la acción seleccionada en disco y en la app. Solo si el estado actual coincide (p. ej. una carpeta creada solo se puede deshacer si sigue vacía). |

Si la app se cierra a mitad de una operación, **al abrirla** comprueba el disco: si el movimiento llegó a hacerse, completa la app; si no, lo descarta. Te avisa con un mensaje.

### Cómo probarlo

1. Árbol del catálogo → clic derecho en una categoría pequeña → **Nueva carpeta…** `Prueba` → vista previa → **Ejecutar**. Comprueba en el Explorador que existe y que sale en el árbol.
2. Clic derecho en `Prueba` → **Renombrar carpeta…** → `Prueba2`.
3. Clic derecho en una cuenta de `10.TEMP` → **Mover a otra carpeta…** → `Prueba2`. Comprueba el disco y que *Organizar stories* la encuentra.
4. `Catálogo → Operaciones de disco…` → selecciona cada una y **Deshacer** en orden inverso (mover → renombrar → crear).

### Problemas típicos

| Síntoma | Causa |
|---|---|
| No aparece el menú de carpetas | Estás en la vista de lista: cambia a vista de árbol. |
| Las opciones salen desactivadas | `G:` no está conectada o hay un proceso en ejecución. |
| «Ya existe en disco» | Hay una carpeta con ese nombre: elige otro nombre u otro destino (no se fusiona). |
| Una carpeta no se ve tras crearla | Solo se muestran carpetas con cuentas o recién creadas vacías; pulsa el filtro vacío para refrescar. |


---

## Feat 5 · Cuenta eliminada en Instagram (v3.5.0)

**Para qué sirve:** cuando una cuenta ya no existe en Instagram, un solo paso la marca como **eliminada** y mueve su carpeta a `G:\4K Stogram\09.DELETED`. Sustituye al proceso manual (marcar + mover en el Explorador + tocar las bases a mano). Usa el motor del feat 4: vista previa, historial y deshacer.

> **Primera vez:** pruébalo con una cuenta de `10.TEMP`, y luego pulsa **Deshacer** o **Restaurar**. `G:` debe estar conectada.

### Dónde está

| Acción | Dónde | Qué hace |
|---|---|---|
| **Marcar como eliminada…** | Clic derecho en la cuenta, o `Catálogo → Marcar como eliminada…` | Estado `DELETED` + mueve la carpeta a `09.DELETED\<cuenta>`. Quita el favorito. |
| **Marcar varias como eliminadas…** | `Catálogo` | Pega varios usernames (uno por línea o separados por comas) y obtienes **un solo** plan. |
| **Restaurar cuenta eliminada…** | Clic derecho / `Catálogo` | Devuelve la carpeta a su sitio anterior y el estado que tenía. Solo cuentas `DELETED`. |
| **Sugerir eliminadas…** | `Catálogo` | Lista cuentas que fallaron con «no encontrada» en **2 o más lotes** distintos y sin descargas correctas después. **Es solo una pista**: nunca actúa sola. Selecciona y pulsa *Vista previa…*. |
| **Etiquetar 09.DELETED…** (desde v5.23.0: *Corregir estados según carpeta…*) | `Catálogo` | Marca como `DELETED` las cuentas que **ya estaban** en `09.DELETED` (sin mover nada). Úsalo una vez tras importar. |
| **Ocultar** | Clic derecho / `Catálogo` | Antes se llamaba «Delete». Solo oculta la cuenta (`DISABLED`); **no mueve nada**. |

### Elegir el destino de la carpeta (v3.5.1)

Al pulsar **Marcar como eliminada…** se abre una ventana con una fila por cuenta: *Cuenta · De · A (carpeta destino) · Motivo*.

| Motivo | Cuándo se sugiere |
|---|---|
| **Carpeta -Deleted de la modelo** | Existe `<Modelo>-Deleted` (o `-Delete`) junto a la carpeta de la modelo. Ej.: la cuenta está en `00.FAVORITES\Valeria-Makusheva\lerabuns` y existe `00.FAVORITES\Valeria-Makusheva-Deleted` → se sugiere esa. |
| **Carpeta de eliminadas** | No existe la carpeta de la modelo con `-Deleted`, o la cuenta cuelga directamente de una categoría: se sugiere `09.DELETED`. |
| **Elegido por ti** | Cambiaste el destino. |
| **Ya está en una carpeta de eliminadas** | Solo cambiará el estado (no se mueve). |

| Botón | Qué hace |
|---|---|
| **Cambiar destino…** | Abre el árbol de carpetas para las filas seleccionadas. Elige una existente, o selecciona la carpeta padre y pulsa **Nueva carpeta aquí…** para escribir un nombre: la carpeta se **crea al ejecutar** y la cuenta se mueve dentro. |
| **Usar carpeta de eliminadas** | Pone `09.DELETED` (o la que tengas en Ajustes) en las filas seleccionadas. |
| **Restablecer sugerido** | Vuelve a la sugerencia automática. |
| **Usar sufijo _2 si ya existe** | Si ya hay una carpeta con ese nombre en el destino, usa `nombre_2` en vez de bloquear. |

Los avisos y bloqueos (favorita, id compartido, lote en ejecución, destino existente…) se muestran abajo y se recalculan al cambiar el destino; **Ejecutar** se desactiva mientras haya un bloqueo. Con varias cuentas puedes dar un destino distinto a cada una.

### Dónde se ven las cuentas eliminadas

En la **vista de árbol** las cuentas `DELETED` aparecen dentro de su carpeta (p. ej. `Adrianna-Eves-Deleted`) en color **lila**. En la **vista de lista** no salen (igual que las archivadas); para verlas ahí: `Ver → Mostrar biblioteca completa`.

### La vista previa (misma ventana del feat 4)

| Texto | Significa |
|---|---|
| Fila *Mover* `De → A` | La carpeta que se moverá a la carpeta de eliminadas. |
| Fila *Solo estado* | La cuenta no tiene carpeta en disco o ya está en `09.DELETED`: solo cambia el estado. |
| `era favorita` (aviso) | Dejará de ser favorita; se restaura si deshaces o restauras. |
| `el id … aparece también en @otra` (aviso) | Probablemente es un **renombrado**, no una eliminación: revísalo antes (feat 7 lo resolverá). No bloquea. |
| `lote borrador` (aviso) | La cuenta sigue en ese lote borrador; no se quita. |
| `ACCOUNT_IN_ACTIVE_BATCH` (rojo) | Está en un lote en ejecución: bloquea. |
| `DEST_EXISTS` (rojo) | Ya hay una carpeta con ese nombre en `09.DELETED`. La app pregunta si usar sufijo `_2`. |

### Ajustes — `Ajustes → Catálogo`

| Campo | Qué hace |
|---|---|
| Carpeta de cuentas eliminadas | Carpeta relativa a la biblioteca (por defecto `09.DELETED`). |
| Conservar la carpeta de grupo | Si lo marcas, usa `09.DELETED\<grupo>\<cuenta>` en vez de plano. Por defecto desmarcado (plano, como tus 134 actuales). |

### Deshacer

`Catálogo → Operaciones de disco…` → selecciona la operación → **Deshacer**: la carpeta vuelve a su sitio y la cuenta recupera su estado y su favorito anteriores. **Restaurar** hace lo mismo a posteriori, sin depender del historial.

### Si pasa algo raro

| Síntoma | Causa |
|---|---|
| Al abrir la app dice que completó una operación | Se cerró a mitad: la app lo comprobó en disco y lo dejó consistente. |
| La cuenta aparece movida pero sigue sin estado «eliminada» | Muy raro (corte entre el movimiento y el estado): usa **Corregir estados según carpeta…**. |
| «Restaurar» solo cambia el estado | La cuenta se etiquetó sin moverla: no se conoce su carpeta anterior. |
| Intentas añadir al editor una cuenta eliminada | La app pide confirmación explícita. |

### Cómo probarlo

1. `Ver → Mostrar biblioteca completa` y `Catálogo → Corregir estados según carpeta…`: clasifica las ~134 que ya estaban en esa carpeta (no mueve nada).
2. Clic derecho en una cuenta de `10.TEMP` → **Marcar como eliminada…** → revisa la vista previa → *Ejecutar*. Comprueba la carpeta en `09.DELETED`.
3. `Catálogo → Operaciones de disco…` → **Deshacer** (vuelve todo). Repite y esta vez usa **Restaurar cuenta eliminada…**.
4. Pega 2 usernames en **Marcar varias…** y revisa que sale un solo plan.


---

## Feat 6 · La laptop entrega sola (paquetes) (v3.6.0)

**Para qué sirve:** la laptop 24/7 (`inst1`) deja de necesitar que muevas carpetas a mano. Al terminar un lote, la app de la laptop **publica un paquete** en la carpeta compartida con las carpetas descargadas **y el resultado real de cada URL**. En tu PC, **Importar paquetes** copia los ficheros y crea el lote con esos resultados, listo para **Renombrar**. Se acabó el «Ejecutado en otra instancia» que marcaba todo como fallido.

> **Importante:** necesitas la **versión 3.6.0 o superior en las dos máquinas**. La laptop debe actualizarse para publicar; tu PC para importar. Cada máquina sigue con su propia base de datos.

### Cómo queda tu flujo

```
LAPTOP (WORKER)                                              TU PC (MAIN)
Descarga el lote (Telegram_Desktop = su carpeta de trabajo)
        │  al terminar, la app publica sola (o Lote → Publicar descargas…)
        ▼
C:\Eduardo\ig_orchestrator\tmp\inst1_<lote>_<fecha>\      ── compartida ──►   Lote → Traer descargas… → Importar paquetes
   manifest.json  +  data\<cuenta>\...                                                   (copia ficheros + crea el lote con estados reales)
                                                                                         ▼
                                                                              Renombrar (como siempre)
```

### Paso 1 · En la laptop: configurar (una vez)

`Ajustes → Instancias`:

| Qué | Valor (ejemplo con tus rutas) |
|---|---|
| Añadir la instancia local | Nombre `inst1` · Rol **WORKER** · marcada **«Es esta instancia (local)»** |
| Carpeta compartida: ruta en ELLA misma | `C:\Eduardo\ig_orchestrator\tmp` (**obligatoria para publicar**) |
| Casilla **Publicar automáticamente al terminar los lotes** | Marcada para que lo haga sola |
| Modo | **MOVE** (mueve: borra la carpeta de descargas solo después de verificar el 100 %) o **COPY** (conserva el origen) |
| **Máx. URLs pendientes para publicar solo** (v4.31.0, feat-uc4-8) | Por defecto **10**. Si un lote termina con más URLs sin descargar (p. ej. el bot cayó y se agotó el HTTP) **no** se publica solo; `0` = solo lotes terminados. Las `FAILED_FINAL` no cuentan |

> La auto-publicación solo funciona si la instancia **local** es `WORKER`. En tu PC (rol MAIN) la casilla no tiene efecto.

### Paso 2 · En la laptop: publicar

| Cómo | Qué pasa |
|---|---|
| **Automático** | Al terminar un lote (o una cola entera) sin errores, la consola dice «Publicando…» y luego «Paquete publicado: N cuenta(s), M fichero(s)». No bloquea el siguiente lote. |
| **Manual** — `Lote → Publicar descargas…` | Lista los lotes terminados sin publicar. Elige uno o varios, el modo (mover/copiar) y pulsa **Publicar**. |

Desde v4.31.0 (feat-uc4-8): si el lote termina con más pendientes que el máximo, la consola y la barra de estado dicen «Lote N NO publicado: quedan X URL(s) sin descargar (máximo 10)». Termínalo (p. ej. *Ver URLs pendientes… > Descargar por HTTP*) y publícalo a mano. En el diálogo manual, los lotes con pendientes piden confirmación. En el pull del PC principal, un paquete con pendientes se muestra como «Listo · N URL(s) pendientes». Cómo probarlo: pon el máximo en 0, termina un lote con una URL pendiente y comprueba que no se publica.

Si la compartida está apagada, no se pierde nada: el origen no se toca y puedes repetirlo con `Publicar descargas…`.

Reglas del paquete: se construye en una carpeta `*.partial`; el `manifest.json` se escribe el **último** y solo entonces se renombra. Si se corta la red, **no queda un paquete que parezca válido** (los `*.partial` viejos se limpian solos).

### Paso 3 · En tu PC: importar

`Lote → Traer descargas…` → elige `inst1` → **Escanear**. Verás dos tipos de fila:

| Fila | Qué es | Botón |
|---|---|---|
| Carpeta suelta (como antes) | Una carpeta de cuenta movida a mano | **Traer seleccionadas / todas** |
| **[Paquete]** `inst1 · <lote>` en azul | Un paquete publicado por la laptop: lote(s), nº de cuentas, ficheros y MB | **Importar paquetes** |

| Estado del paquete | Significa |
|---|---|
| **Paquete listo** | Se puede importar. |
| **Ya importado** | Ya se importó (no se duplica nada). |
| Texto de error (p. ej. «Incompleto (sin manifiesto)», «requiere la app 3.6.0…») | No se puede importar; el texto dice por qué. |

**Importar paquetes** (sin seleccionar nada importa todos los listos):

1. Comprueba el tamaño de cada fichero contra el manifiesto (si alguno falta o difiere, no importa nada).
2. Copia las carpetas a tu carpeta de trabajo sin sobrescribir (igual que «Traer»).
3. Crea el lote con los **estados reales** de cada URL (completadas, fallidas y por qué), las cuentas nuevas con sus datos de renombrado, y lo deja **POR RENOMBRAR**.
4. Marca el paquete como importado y borra los ficheros del paquete (con *Conservar copia en origen* se conservan).

Reglas del lote: si ya tenías el lote como **borrador** se le aplican los resultados; si existía terminado, se crea como `<lote>_inst1` (y se avisa). Las cuentas se buscan primero por **id de Instagram** y luego por username; las desconocidas se crean.

### Paso 4 · Renombrar

Igual que siempre: `Renombrar`. Las cuentas nuevas ya llevan su id, fecha de inicio y carpeta destino.

### «Ejecutado en otra instancia»

Sigue existiendo para lotes **sin paquete**, pero ahora avisa de que **descarta los resultados reales**. Si la laptop publicó un paquete, usa **Importar paquetes**.

### Cómo probarlo

1. Actualiza las dos máquinas a ≥ 3.6.0. En la laptop configura el Paso 1.
2. Lanza un lote pequeño en la laptop (o usa `Publicar descargas…` con uno terminado, en modo **COPY** la primera vez).
3. En tu PC: `Traer descargas…` → **Escanear** → debe aparecer la fila **[Paquete]** → **Importar paquetes**.
4. Comprueba en `Lote → Abrir lotes` que el lote está **POR RENOMBRAR** y que las URLs tienen sus estados reales (ninguna «Executed on another instance»); pulsa **Renombrar**.
5. Vuelve a escanear: el paquete sale **Ya importado**. Importarlo otra vez no hace nada.

### Problemas típicos

| Síntoma | Causa |
|---|---|
| «No hay carpeta compartida…» al publicar | La instancia local no tiene «ruta en ELLA misma» o no está marcada como local. |
| La publicación automática no se dispara | La instancia local no es WORKER, la casilla está desmarcada o el lote no terminó correctamente. |
| «El paquete requiere la app 3.6.0…» | Las dos máquinas deben estar en la misma versión o superior a la del paquete. |
| «Paquete dañado» | Algún fichero falta o cambió de tamaño tras publicar: vuelve a publicarlo. |
| Una cuenta no trae ficheros | No tenía carpeta en el trabajo de la laptop: se avisa al publicar («Sin carpeta descargada»). |


---

## Feat 7 · Cuenta que cambió de username (v3.7.0)

**Para qué sirve:** cuando una cuenta de Instagram cambia de nombre, lo resuelves **desde la app en un gesto**: se renombra (o se fusiona) la carpeta en `G:`, se actualiza la base de datos, el `accounts_lite` y la pantalla, **sin reiniciar la app**. El nombre antiguo queda como alias para no perder el historial.

> **Primera vez:** pruébalo con una cuenta de `10.TEMP` y luego **Deshacer** desde `Catálogo → Operaciones de disco…`. `G:` debe estar conectada.

### Dos casos

| Caso | Cuándo | Qué hace |
|---|---|---|
| **Renombrado simple** | No existe ninguna carpeta ni cuenta con el nombre nuevo | Renombra la carpeta. La cuenta **conserva su id interno** (la misma fila), cambia el username y el nombre antiguo pasa a alias. |
| **Fusión** | Ya existe `@nuevo` (típico: descargaste la cuenta con su nombre nuevo antes de enterarte) | Une las dos carpetas **sin perder ficheros** y deja una sola cuenta. |

### Cómo se hace — clic derecho en la cuenta → **Cambió de username…**

(también en el menú `Catálogo`). Escribe el username nuevo (sin @) y se abre la ventana de vista previa.

**En un renombrado simple** verás la acción *Renombrar* (de → a) y, si la cuenta tiene URLs de stories en lotes borrador, cuántas se actualizarán al nombre nuevo.

**En una fusión** además aparece:

| Elemento | Qué es |
|---|---|
| Tabla *Cuenta · Carpeta · Contenido · Último contenido* | Las dos cuentas, para decidir. |
| **Cuenta y carpeta que se conservan** | *Automático*: primero la ubicación que sigue en uso (no `09.DELETED`/`-Deleted`), luego la de más contenido. O elige *Esta cuenta* / *La que ya existe*. |
| Resumen | Ej.: «120 se mueven, 15 idénticos (se retiran del origen), 3 duplicados semánticos (a `_duplicates`), 2 con sufijo». |
| Casilla *Confirmo que son la misma cuenta* | Solo si falta el id de Instagram en una de las dos (no se puede comprobar). |

**Reglas de la fusión (nada se borra por error):**

| Situación del fichero | Qué pasa |
|---|---|
| Mismo nombre y mismo tamaño | Es idéntico: se retira del origen (queda el de la carpeta que se conserva). |
| Mismo nombre, otro tamaño | Se mueve con sufijo `_1`, `_2`… |
| Mismo id de publicación pero otro nombre | Duplicado: va a una carpeta `_duplicates` de la cuenta, **no se borra**. |
| Cualquier otro | Se mueve a la misma subcarpeta (story, reels, highlights…). |

**Bloqueos** (salen en rojo): los **ids de Instagram son distintos** (no se fusiona nunca), la cuenta está en un **lote en ejecución**, el username no es válido (letras, números, `.` y `_`, hasta 30), o `G:` no está disponible.

### Revisar ids repetidos — `Catálogo → Revisar ids repetidos…`

Lista las cuentas que comparten **el mismo id de Instagram** (probablemente la misma persona). Cada grupo trae una **pista**:

| Pista | Significa |
|---|---|
| **Renombrado probable** | Una está en uso y las otras archivadas (`09.DELETED`/`-Deleted`) o mucho más antiguas. |
| **Misma categoría** | Todas en la misma categoría: revisa y fusiona. |
| **Revisión manual** | Categorías distintas. |
| **Todas eliminadas** | Todas en `09.DELETED`: casi siempre se ignora. |

Botones: **Resolver…** (eliges cuál es el username **vigente** —la sugerida lleva ★— y se fusionan las demás en esa cuenta, una ventana de vista previa por cada una), **No es renombrado** (el grupo deja de aparecer) y **Actualizar**. Hoy tu base tiene 2 grupos.

Si las dos cuentas están en el **mismo lote**, sus filas se unen: de cada URL repetida queda la copia completada.

### La cuenta antigua sigue en el catálogo

Clic derecho en la antigua (o menú **Catálogo**) → **Eliminar del catálogo (ya fusionada)…**. Requisitos: `G:` disponible, su carpeta ya no existe y *Operaciones de disco* tiene una fusión suya. La confirmación indica en qué cuenta quedará su historial; no se toca ningún archivo y no se puede deshacer. Para probarlo con una cuenta que aún tiene carpeta: debe negarse y mostrar la ruta.

### Nombres antiguos (alias)

* **Editor:** si escribes un username antiguo, la app pregunta «@viejo ahora es @nuevo — ¿usar @nuevo?». *No* significa que es otra cuenta con ese nombre. Si el nombre lo usaron varias cuentas, no adivina.
* **Organizar stories:** un fichero con el nombre antiguo se mueve a la cuenta actual y el resultado dice `MOVED_VIA_ALIAS` («@viejo ahora es @nuevo»).

### Deshacer — `Catálogo → Operaciones de disco…`

Selecciona la operación → **Deshacer**: carpetas, ficheros, username, alias y (en fusiones) la cuenta eliminada vuelven a su estado, con los **mismos id**. No se puede deshacer si: ya moviste esos ficheros, se unieron filas del **mismo lote**, o la cuenta volvió a cambiar de nombre (se explica el motivo).

### Cómo probarlo

1. Crea en `10.TEMP` una cuenta de prueba con una imagen. Clic derecho → **Cambió de username…** → `prueba2`: comprueba la carpeta, el árbol (sin reiniciar) y `Catálogo → Operaciones de disco…`.
2. En el editor escribe el nombre antiguo y comprueba el aviso «@viejo ahora es @nuevo».
3. **Deshacer** y comprueba que todo vuelve.
4. Fusión: con dos cuentas de prueba con el mismo id de Instagram, renombra una al nombre de la otra, revisa el resumen y ejecuta; luego **Deshacer**.
5. `Revisar ids repetidos…` → **Resolver…** con tus 2 grupos reales (empieza por el «renombrado probable»).

### Problemas típicos

| Síntoma | Causa |
|---|---|
| «Los ids de Instagram son distintos» | No es la misma cuenta: no se fusiona. Si el id guardado es erróneo, corrígelo con *Update* en el editor. |
| Pide confirmar que son la misma cuenta | Falta el id en alguna: la app no puede comprobarlo; confirma solo si estás seguro. |
| «La fusión unió filas del mismo lote» al deshacer | Ya no se puede revertir automáticamente; restaura el backup si lo necesitas. |
| No sale en «ids repetidos» | Ya está resuelto, marcado como «No es renombrado», o falta el id de Instagram. |


---

## Feat 8 · Sincronizar con el disco (v3.8.0)

**Para qué sirve:** es tu **red de seguridad** por si alguna vez cambias algo en `G:` fuera de la app (con el Explorador). Detecta qué carpetas cambiaron y deja que la app las siga. **Sustituye a `sc1`** (`generatedirmap.py`): ya no necesitas ejecutarlo.

**Qué NO hace:** no mueve, renombra ni borra nada en el disco, y **nunca se ejecuta sola** (ni al abrir la app). Solo lee y actualiza la base de datos de la app.

> Si de ahora en adelante haces todo desde la app, casi nunca necesitarás esto: cada operación (mover, renombrar, borrar…) ya actualiza la base.

### Cómo es de rápida

En vez de leer los ~950 000 nombres de fichero (como `sc1 --complete`, unos 8 minutos), la app pregunta por la **fecha de modificación de cada carpeta de cuenta** (y de `story`, `reels`, `highlights`). Solo vuelve a leer las carpetas cuya fecha cambió. Con tus datos: **1 169 cuentas revisadas en medio segundo** (más en frío, por el disco USB).

### Dónde está — `Catálogo → Sincronizar con el disco`

| Opción | Qué hace |
|---|---|
| **Rápida (solo lo que cambió)** | Revisa todas las cuentas y relee solo las carpetas cambiadas; busca carpetas nuevas o ausentes. Es la que usarás. |
| **Verificar categoría seleccionada** | Lo mismo pero solo para una carpeta (selecciónala en la vista de árbol, o clic derecho → *Verificar categoría seleccionada*). |
| **Verificar cuenta seleccionada** | Una sola cuenta (clic derecho en la cuenta). Instantáneo. |
| **Verificación completa…** | Relee **todas** las carpetas aunque no hayan cambiado (equivale a `sc1 --complete`). Avisa del tiempo y pide confirmación. Úsala si dudas de los datos. |
| **Hallazgos de sincronización…** | Abre la lista de diferencias pendientes. |

También por consola: `python -m ig_orchestrator scan [--scope all|category|account] [--path 00.FAVORITES] [--account usuario] [--deep]`.

### La primera vez

Justo después de importar, la app **da por buena la importación**: solo anota la fecha de cada carpeta como punto de partida (por eso la primera «Rápida» es instantánea y dice «N tomadas como base»). Las cuentas **sin id de Instagram** sí se leen. A partir de ahí, cada sincronización relee solo lo que cambió. Si quieres comprobarlo todo desde cero: **Verificación completa**.

### Qué actualiza sola

* Los **contadores** (posts, reels, stories, highlights), la **fecha del último contenido**, el **id de Instagram si estaba vacío** y el **índice de ficheros** de las carpetas que cambiaron.
* Marca cada cuenta: `PRESENT`/`MISSING` (si la carpeta ya no está en disco).

### Hallazgos — lo que necesita tu decisión

Nunca se aplican solos. En `Hallazgos de sincronización…` selecciona y pulsa **Aceptar** (la app sigue al disco) o **Ignorar**.

| Hallazgo | Significa | «Aceptar» hace |
|---|---|---|
| **Carpeta nueva** | Hay una carpeta de cuenta en `G:` que la app no conoce. | Crea la cuenta como **archivada** (se lee en la próxima sincronización). |
| **Carpeta movida/renombrada** | Una cuenta conocida ya no está en su sitio y hay una carpeta con **el mismo username o el mismo id de Instagram** en otro. | Actualiza la ruta de la cuenta a la nueva. |
| **Carpeta ausente** | Una cuenta conocida ya no está en disco. | Nada: queda marcada como ausente (**no se borra la cuenta**). |
| **Id de Instagram distinto** | El id que hay en disco no es el que guarda la app. | Guarda el id del disco. |
| **Username repetido** | Hay dos carpetas con el mismo username. | Nada: resuélvelo con «Cambió de username…» (fusionar). |

Si hubo errores de lectura (disco USB con problemas), **no se marca ninguna cuenta como ausente** para evitar falsas alarmas. Con `G:` desconectada la sincronización está desactivada.

### Reglas (avanzado)

Las reglas heredadas de `sc1` ahora se pueden cambiar en la base (`app_settings`): `library.max_depth` (3), `library.media_subfolders` (`reels,story,highlights`), `library.media_extensions`, `library.non_account_names`.

### Cómo probarlo

1. `Catálogo → Sincronizar con el disco → Rápida`: la primera vez dice que tomó cuentas «como base»; debe terminar en segundos y sin hallazgos.
2. Repítela: debe leer **0 carpetas de cuentas** y no tener cambios.
3. En el Explorador crea una carpeta de cuenta con una imagen dentro (en una categoría de prueba como `10.TEMP`) y ejecuta *Rápida*: sale **Carpeta nueva**. *Aceptar* → aparece como cuenta archivada (`Ver → Mostrar biblioteca completa`).
4. Mueve una carpeta de cuenta con el Explorador y sincroniza: sale **Carpeta movida/renombrada**; *Aceptar* actualiza la ruta. (Muévela de vuelta después.)
5. Añade una foto a una cuenta y pulsa **Verificar cuenta**: los contadores se actualizan.

### Problemas típicos

| Síntoma | Causa |
|---|---|
| «La biblioteca (G:) no está disponible» | `G:` desconectada: no se puede sincronizar. |
| Una cuenta no se actualiza | Su fecha de carpeta no cambió (herramientas que no la tocan): usa **Verificar cuenta** o **Verificación completa**. |
| Muchas cuentas «con cambios» tras renombrar un lote | Normal por ahora: el renombrado antiguo no anota contadores; la sincronización rápida lo corrige en segundos. |
| Sale «Carpeta nueva» para algo que no es una cuenta | Una carpeta con ficheros multimedia sueltos cuenta como cuenta (igual que `sc1`): *Ignorar*. |


---

## feat-run-43 · Carpetas sin fecha de referencia (v4.30.0)

Dónde: *Lote → Renombrar* (y Renombrado selectivo) → vista previa. Si una carpeta del destino no tiene ningún fichero `AAAA-MM-DD HH.MM.SS id_owner.ext`, sale la modal con la fecha sugerida (la del fichero más antiguo según su media id). Ejemplo: cuenta `bob` registrada con la carpeta vacía y 3 descargas → sugiere la fecha del media id más antiguo; acepta → se renombran como nuevas con el Owner Id de `bob` y se mueven. Si hay ficheros con fecha y también solo-id en `G:`, los solo-id se renombran en sitio intercalados (aviso, sin preguntar). Probar con copias, nunca sobre `G:` real.

## Feat 9 · Renombrado integrado (v3.9.0)

**Para qué sirve:** el botón **Renombrar** ya no lanza el script externo `ManualRenameFiles` (`sc2`). Hace lo mismo **dentro de la app**, con el **mismo resultado** (está probado contra `sc2` con la misma semilla), pero con una **vista previa** donde ves cada fichero y su nombre nuevo antes de tocar nada, y usando solo la base de datos de la app (no `accounts_lite`).

> **Primera vez:** pruébalo con una descarga pequeña. La vista previa te enseña exactamente lo que se aplicará.

### Qué hace el renombrado (igual que `sc2`)

1. Para cada carpeta de cuenta descargada, mira los ficheros que ya hay en la biblioteca (`G:`) de esa cuenta.
2. Los ficheros descargados (`1234567890123.jpg`) cuyo **id ya existe** en la biblioteca son **duplicados**: se renombran `id_duplicated.jpg` (y se borran si marcas *Eliminar duplicados*).
3. El resto se agrupa por los 6 primeros dígitos del id y recibe una **fecha** interpolada entre los ficheros vecinos de la biblioteca (los más nuevos que el último, entre la fecha del último y tu fecha de inicio). Nombre final: `2026-10-10 14.22.07 3500...123_<idUsuario>_manual.jpg`.
4. Las **cuentas nuevas** reparten sus ficheros entre su *fecha de inicio* y la fecha del lote, con el id de propietario del lote.
5. La carpeta renombrada se **mueve a la biblioteca** (junto a la carpeta de la cuenta). Si ya existe, se fusiona sin sobrescribir; si algún nombre choca, esa cuenta no se mueve.

### Cómo se usa — botón **Renombrar** (igual que antes)

Se abre **Renombrar descargas**:

| Elemento | Qué es |
|---|---|
| **¿Dónde están los ficheros a renombrar?** | *Mi carpeta de trabajo* (por defecto), las carpetas de **otras instancias registradas** (descargas o compartida), o cualquier ruta con *Examinar…*. Así puedes renombrar directamente en la compartida de la laptop, sin traerla antes. |
| *Fecha de inicio* | La del lote (startNowDate); no se edita aquí. |
| **Eliminar duplicados** | Borra los `_duplicated` generados en esta ejecución. |
| **Mover a la biblioteca** | Mueve la carpeta de cada cuenta a su sitio en `G:`. Sin marcar, solo renombra. |
| **Vista previa** | Calcula todo **sin tocar el disco**: árbol *cuenta → fichero → nombre nuevo → fecha*, avisos y conflictos de movimiento. |
| **Otra semilla** | Los minutos y segundos de las fechas son aleatorios; con otra semilla salen otros. **Lo que ves es lo que se aplica.** |
| **Ejecutar** | Pide confirmación y renombra en segundo plano. |

En la lista, cada cuenta muestra su estado:

| Estado | Significa |
|---|---|
| **Renombrar** | Cuenta de la biblioteca: se renombrará y moverá (ves a qué carpeta). |
| **Cuenta nueva** | Estaba declarada como nueva en el lote: se registrará en la app. |
| **Renew** | Cuenta existente declarada *Renew*: se renombrarán sus ficheros solo-id de `G:` junto con los descargados (v4.17.0). |
| **Omitida** | No se tocará. La razón sale en la línea: *no está registrada y no se declaró como nueva*, *la carpeta registrada no existe*, *declarada como nueva pero ya está registrada*, *no está como carpeta en el origen*. |
| `!` (aviso) | Por ejemplo, una subcarpeta (como `story`) que no existe en la biblioteca: no se renombra. |
| ✖ Conflicto al mover | Algún fichero choca con uno de la biblioteca: la carpeta se queda sin mover. |

### Al terminar

* La consola y un resumen muestran, por cuenta: renombrados, duplicados, eliminados y si se movió. Las cuentas con problemas salen en un aviso.
* Las **cuentas nuevas** quedan registradas **una sola vez en la app** (id de Instagram, fecha de inicio, carpeta) y, si el espejo está activo, también en `accounts_lite`.
* Los **contadores** y el **índice de ficheros** de cada cuenta movida se actualizan al momento (no hace falta «Sincronizar con el disco»).
* El lote se marca como completado si todo salió bien; si quedan carpetas sin mover, **Renombrar** sigue disponible.
* Cada ejecución queda guardada (historial `rename_runs`).
* Si pulsas **Detener** durante el renombrado, para **antes de la siguiente cuenta** (la que está en curso termina).

### Ajustes — dónde están

**`Ajustes → Procesamiento`:**

| Opción | Qué hace |
|---|---|
| **Motor de renombrado** | *Integrado en la app* (por defecto) o *Script externo ManualRenameFiles (sc2)* (como antes, por si quieres comparar o hay un problema). |
| **Mostrar siempre la vista previa antes de renombrar** | Desmárcalo para renombrar directo con el botón, sin ventana (no recomendado al principio). |

**`Ajustes → Catálogo` → «Mantener actualizado accounts_lite»** (la casilla que pedías):

| Casilla | Efecto |
|---|---|
| **Marcada** (por defecto) | Cada vez que la app mueve, renombra, marca como eliminada o registra una cuenta, también actualiza `accounts_lite`. Mantiene vivos `sc2` y el resto de herramientas antiguas. |
| **Desmarcada** | La app **deja de escribir** en `accounts_lite`. Hazlo cuando ya no uses ni `sc1` ni el motor externo `sc2`. |

> Recomendación: usa el renombrado integrado unas semanas; cuando confirmes que todo va bien, elige motor *Integrado* y **desmarca** «Mantener actualizado accounts_lite».

### Cómo probarlo

1. Deja un par de carpetas de cuentas descargadas en tu carpeta de trabajo (o prueba con la compartida de la laptop).
2. Pulsa **Renombrar** → comprueba la lista → pulsa **Vista previa** si cambias algo → revisa unos cuantos nombres y fechas.
3. **Ejecutar** y mira la consola. Abre una de las carpetas en `G:`: los ficheros nuevos terminan en `_manual`.
4. Comprueba que las descargas ya no están en la carpeta de trabajo y que las cuentas nuevas aparecen en el catálogo con su carpeta.
5. (Opcional) Compara con el motor externo en otra descarga: `Ajustes → Procesamiento → Script externo`.

### Problemas típicos

| Síntoma | Causa |
|---|---|
| «Omitida — no está registrada…» | La carpeta descargada se llama como una cuenta que la app no conoce. Declárala como cuenta nueva en el lote o impórtala/regístrala. |
| «Conflicto al mover» | Un fichero con el mismo nombre ya existe en la biblioteca. Revisa esa cuenta; nada se sobrescribe. |
| Los ficheros de `story`/`reels` no se renombran | Esa subcarpeta no existe aún en la biblioteca para esa cuenta (igual que en `sc2`). Se avisa en la vista previa. |
| «Contadores no actualizados» | Había una sincronización en curso; ejecuta *Sincronizar con el disco → Rápida*. |
| Quiero volver al script de siempre | `Ajustes → Procesamiento → Motor → Script externo`. |


---

## Feat 10 · Renombrar sin la unidad G: (v3.10.0)

**Para qué sirve:** renombrar aunque el disco `G:` esté apagado o desconectado. La app guarda en su base de datos lo que el renombrado necesita saber de tu biblioteca (id, fecha y propietario de cada fichero), así que ya no hace falta leer el disco.

### Cómo funciona

| Situación | Qué hace la app |
|---|---|
| `G:` conectada | Lee la carpeta de la cuenta del disco (exacto), igual que antes. |
| `G:` desconectada y la cuenta tiene índice | Usa el índice. Renombra **en la carpeta de descargas** y deja la cuenta como **pendiente de mover**. |
| `G:` desconectada y la cuenta **no** tiene índice | La cuenta se **omite** (`NO_INDEX`). Conecta `G:` o sincroniza esa cuenta una vez. |
| Cuenta nueva | No necesita índice; se mueve y se registra cuando `G:` vuelva. |

### Dónde está cada opción

* **Renombrar descargas** (botón *Renombrar*): casilla **«Usar el índice de la app»** (fuerza el índice aunque `G:` esté conectada). En la vista previa, las cuentas muestran «Referencia: índice» y «Pendiente de mover (biblioteca no disponible)».
* **Lote → Mover renombradas pendientes…**: cuando vuelvas a conectar `G:`, pulsa aquí. Lista las carpetas pendientes, pide confirmación, las mueve (fusionando sin sobrescribir), registra las cuentas nuevas y actualiza contadores e índice. Si `G:` sigue sin estar disponible, te avisa y no hace nada.
* **Catálogo → Verificar índice con el disco** (selecciona una cuenta antes): compara el índice de esa cuenta con sus carpetas. Si hay diferencias (ficheros añadidos o borrados fuera de la app) las lista y te pregunta si **aceptar el disco**, que vuelve a indexar la cuenta.

### Qué se guarda

El índice guarda solo lo necesario (id, fecha, propietario, extensión y sufijo), por **id de cuenta**: renombrar la cuenta o moverla de carpeta no lo rompe. Cada fichero que renombra la app entra al índice al momento; los cambios hechos fuera de la app entran al sincronizar con el disco.

### Cómo probarlo

1. Prepara una descarga con una cuenta que ya esté en el catálogo.
2. Desconecta `G:` (o prueba con una copia). Pulsa **Renombrar**: la vista previa muestra «Referencia: índice» y «Pendiente de mover».
3. **Ejecutar**: los ficheros quedan renombrados en la carpeta de descargas y la cuenta como pendiente.
4. Vuelve a conectar `G:` → **Lote → Mover renombradas pendientes…** → confirma. Comprueba que la carpeta está en `G:` con los mismos nombres.
5. **Catálogo → Verificar índice con el disco** sobre esa cuenta: debe decir que coincide.

### Problemas típicos

| Síntoma | Causa |
|---|---|
| «NO_INDEX» | La cuenta nunca se sincronizó/importó, así que no hay índice. Conecta `G:` y pulsa *Sincronizar con el disco → Cuenta*. |
| «Conflicto al mover» al mover pendientes | Algún fichero ya existe en `G:` con el mismo nombre. Nada se sobrescribe; la carpeta sigue pendiente. |
| El renombrado asignó fechas algo distintas a lo esperado | El índice estaba desactualizado (cambios hechos fuera de la app). Usa *Verificar índice* y acepta el disco. |


---

## Feat 11 · Almacén y volcado a G: (v3.11.0)

**Para qué sirve:** separar *renombrar* de *entregar a la biblioteca*. Renombras en el día a día y las cuentas esperan en un **almacén** (una carpeta local, por ejemplo en un disco rápido). Solo conectas `G:` cuando quieres **volcar** todo de una vez.

### 1) Configurar el almacén — `Ajustes → Catálogo`

| Campo | Qué es |
|---|---|
| **Almacén de procesadas (carpeta local)** | Dónde se guardan las cuentas ya renombradas hasta volcarlas. Si está vacío, el almacén no se ofrece. |
| **Tras renombrar** | *Preguntar siempre* (por defecto), *Dejar en el almacén* o *Mover a la biblioteca* como valor inicial de la ventana de Renombrar. |

### 2) Renombrar hacia el almacén — botón *Renombrar*

En la ventana, **Destino de las procesadas**: *Biblioteca (G:)* o *Almacén (volcar después)*. Si cambias cualquier opción, la vista previa se invalida: pulsa **Vista previa** otra vez antes de **Ejecutar**.
Con *Almacén*, cada cuenta se mueve a `almacén\categoría\grupo\cuenta` (la misma estructura que `G:`); la biblioteca no se toca. El lote queda completado igual: no espera al volcado.

### 3) Volcar — `Lote → Pendiente de volcar a G:…`

| Elemento | Qué hace |
|---|---|
| Lista | Cada cuenta del almacén con ficheros, tamaño y **destino**: *Nueva* (la carpeta no existe en `G:`), *Fusionar* (ya existe), *Conflicto* (algún nombre ya existe en `G:`), *Falta* (la carpeta ya no está en el almacén). |
| **Actualizar** | Recalcula la lista (útil tras conectar `G:`). La cabecera dice si la biblioteca está conectada. |
| **Volcar seleccionadas / Volcar todo** | Pide confirmación con el resumen y vuelca en segundo plano. Se puede cerrar la ventana; el progreso sale en la consola. |
| **Quitar volcadas de la lista** | Limpia del panel las cuentas ya volcadas. |

Cómo vuelca: copia cada fichero, comprueba que el tamaño coincide y solo entonces lo borra del almacén. **Nunca sobrescribe**: si un nombre ya existe, esa cuenta queda en *Conflicto* y no se toca.
Si se corta la luz o cierras la app a mitad, vuelve a abrir el panel y pulsa *Volcar*: continúa sin duplicar ni perder ficheros.
Después se actualizan contadores e índice; las cuentas nuevas reciben su carpeta en el catálogo (y en `accounts_lite` si el espejo está activo).
Si moviste o renombraste la cuenta en el catálogo mientras esperaba, el volcado la lleva a su sitio nuevo.

### Cómo probarlo

1. Configura el almacén en Ajustes → Catálogo.
2. Renombra una descarga con **Destino = Almacén**. Comprueba que `G:` no cambió y que en el almacén aparece la carpeta de la cuenta.
3. Abre **Lote → Pendiente de volcar a G:…**: verás la cuenta como *Fusionar* o *Nueva*.
4. Con `G:` conectada, **Volcar todo**. El almacén queda vacío y la cuenta tiene los ficheros nuevos en `G:`.
5. (Opcional) Desconecta `G:`: *Volcar* avisa de que la biblioteca no está disponible y no hace nada.

### Problemas típicos

| Síntoma | Causa |
|---|---|
| «No hay almacén configurado» | Indica la carpeta en Ajustes → Catálogo. |
| Cuenta en *Conflicto* | Un fichero con el mismo nombre ya existe en `G:`. Revisa y decide a mano; el almacén conserva el original. |
| «No hay espacio suficiente en el almacén» al renombrar | El disco del almacén no tiene sitio para esa cuenta; la cuenta se queda sin mover. |
| Una cuenta nueva almacenada no se renombra por segunda vez | Hasta volcarla no tiene carpeta en el catálogo; vuélcala primero. |


---

## Feat 12 · Catálogo avanzado (v3.12.0)

**Para qué sirve:** gestionar la biblioteca desde el árbol del catálogo, sin el Explorador ni editar SQLite a mano.

### Ficha de la cuenta — clic derecho → *Ficha de la cuenta…* (o Catálogo → Ficha de la cuenta…)

| Campo | Qué hacer |
|---|---|
| **Id de Instagram** | Solo dígitos. Avisa si otro registro ya tiene ese id o si los ficheros de la cuenta son mayoritariamente de otro id. **No renombra ficheros.** |
| **Fecha del primer post** | `AAAA-MM-DD`, no futura. La usa el renombrado de cuentas nuevas. |
| **Favorita / Notas** | Libres. |
| Solo lectura | Estado, carpeta, estado de disco, contadores, último contenido, nombres anteriores, últimos lotes y últimas operaciones. |

Si hay avisos (no errores) puedes **guardar de todos modos**; los errores bloquean el guardado.

### Seleccionar varias cuentas y moverlas

En el árbol (vista árbol) usa **Ctrl** o **Mayús** para seleccionar varias cuentas → clic derecho → **Mover cuentas seleccionadas** → elige la carpeta destino.
Sale **un único plan**: las cuentas que no se pueden mover (ya están allí, carpeta repetida, lote en ejecución…) se omiten con una nota. Todo se guarda como **un grupo** en el historial, así que **Deshacer** revierte todas a la vez.

### Arrastrar y soltar

Arrastra una o varias cuentas seleccionadas (o una carpeta) sobre otra carpeta del árbol. Se abre la **vista previa del plan**; hasta que no pulses *Ejecutar* no se mueve nada. Con *Esc* cancelas el arrastre.

### Abrir carpeta / Copiar ruta

Clic derecho en una cuenta. *Copiar ruta* copia la ruta de cada cuenta seleccionada (una por línea).

### Papelera — clic derecho → *Eliminar (a la papelera)…* y Catálogo → *Papelera…*

* **Eliminar** mueve la carpeta a `G:\4K Stogram\.trash\<fecha>__<usuario>` (instantáneo, no copia nada) y la cuenta queda como *Eliminada* sin carpeta. Antes te lista cuáles se eliminarán y cuáles **están bloqueadas** (en un lote en ejecución, con datos pendientes de volcar en el almacén, o con `G:` desconectada).
* **Papelera…** muestra lo que hay (ficheros, tamaño, fecha, sitio original). **Restaurar** devuelve la carpeta a su sitio original si sigue libre.
* **Eliminar definitivamente / Vaciar papelera…** borra de verdad. Te muestra el recuento y exige **escribir `ELIMINAR`**.

### Cómo probarlo

1. Selecciona dos cuentas con Ctrl → arrástralas sobre otra carpeta → revisa el plan → *Ejecutar*. Luego *Historial de operaciones → Deshacer*.
2. Abre la **Ficha** de una cuenta, cambia el id a uno que tenga otra cuenta y comprueba el aviso.
3. Elimina una cuenta de prueba (`10.TEMP`), mira que desaparece de `G:` y aparece en **Papelera…**, restáurala.

### Problemas típicos

| Síntoma | Causa |
|---|---|
| «Se omite: …» en el plan | Esa cuenta no puede moverse (mismo destino, carpeta repetida, lote en ejecución, sin carpeta). Las demás sí. |
| «El sitio original está ocupado» al restaurar | Hay otra carpeta con ese nombre; muévela o renómbrala y restaura de nuevo. |
| No puedo eliminar una cuenta | Está en un lote en ejecución, tiene datos en el almacén o `G:` no está conectada. |


---

## Feat 13 · Mover con sugerencias, búsqueda y selección múltiple (v3.13.0)

**Para qué sirve:** mover cuentas rápido, sobre todo entre `Modelo`, `Modelo-Deleted` y `Modelo-Inactive`, sin recorrer el árbol a mano, y mover varias a la vez.

### Mover varias cuentas
1. En el catálogo (vista árbol) selecciona varias cuentas con **Ctrl** o **Mayús**.
2. Clic derecho **dentro de la selección** → **Mover las N cuentas a otra carpeta…** (la selección se conserva).
3. Elige la carpeta (abajo) y revisa el plan: un solo plan, un solo grupo en el historial.

### El selector de carpeta
| Qué | Cómo se usa |
|---|---|
| **Sugerencias** | Hasta tres botones con la carpeta lógica de destino. Si la cuenta está en `Ana-Model` → `Ana-Model-Deleted`, `Ana-Model-Inactive` y la carpeta de eliminadas; si está en `Ana-Model-Deleted` → `Ana-Model` y `Ana-Model-Inactive`; si está en `-Inactive` → `Ana-Model` y `Ana-Model-Deleted`. Un clic elige. Si la carpeta sugerida no existe sale **Crear «…»**: confirma y se crea junto a la actual. |
| **Buscar carpeta** | Escribe `ana-model-del…`: el árbol salta a la carpeta. **Enter** pasa a la siguiente coincidencia. |
| **Nueva carpeta aquí…** | Selecciona la carpeta padre en el árbol, pulsa el botón, escribe el nombre: se crea y queda seleccionada. |
| **Elegir** / doble clic | Confirma la carpeta seleccionada en el árbol. |

### Cómo probarlo
1. Selecciona dos cuentas de `X-Model` → clic derecho → «Mover las 2 cuentas…» → clic en la sugerencia `X-Model-Deleted` → *Ejecutar*. Deshaz desde *Operaciones de disco*.
2. Abre el selector de una cuenta y escribe parte de un nombre de carpeta: el árbol debe saltar a ella.
3. Pulsa «Nueva carpeta aquí…» sobre una categoría y comprueba que aparece en `G:` y en el árbol.

### Problemas típicos
| Síntoma | Causa |
|---|---|
| No hay sugerencias | Las cuentas seleccionadas no tienen carpeta o están en carpetas distintas sin relación de nombre. Usa búsqueda o el árbol. |
| «Crear …» pide confirmación | La carpeta hermana (`-Deleted`/`-Inactive`) no existe todavía. |


---

## Feat 14 · Estado según carpeta, color único y ventanas centradas (v3.14.0)

### 1) El estado sigue a la carpeta
Al **mover** cuentas (clic derecho → *Mover…*, arrastrar y soltar, o mover una carpeta con cuentas):

| Situación | Resultado |
|---|---|
| Destino = carpeta `Nombre-Model-Deleted` (o la carpeta de eliminadas de Ajustes) y la cuenta no está eliminada | Pasa a **Eliminada** |
| La cuenta estaba **Eliminada** y se saca de una carpeta `-Deleted` | Se **reactiva** con el estado que tenía antes (Inactiva, Activa…); si no se sabe, Activa |
| Cualquier otro movimiento | Sin cambios de estado |

En la **vista previa del plan** verás las líneas «Estado: @cuenta → Eliminada / Reactivada» antes de pulsar *Ejecutar*. **Deshacer** (Catálogo → Operaciones de disco) devuelve también el estado. Renombrar una carpeta no cambia estados.

### 2) Color único
Las cuentas eliminadas (las antiguas y las nuevas) se ven del mismo rojo suave que *Disabled*. El color se cambia en Configuración → Interfaz (*Disabled*).

### 3) Ventanas centradas
Todas las ventanas se abren con su centro en el centro del monitor donde está la ventana principal, sea cual sea la resolución. Si tienes dos monitores, se centran en el de la ventana principal.

### Cómo probarlo
1. Mueve una cuenta de `X-Model` a `X-Model-Deleted` (usa la sugerencia): el plan avisa «Estado → Eliminada»; tras ejecutar, la fila queda roja.
2. Muévela de vuelta: «Reactivada»; vuelve a su color anterior.
3. Abre varias ventanas (Ajustes, Papelera, Operaciones de disco…): todas aparecen en el centro.

### Problemas típicos
| Síntoma | Causa |
|---|---|
| Moví fuera de la app (Explorador) y el estado no cambió | Solo los movimientos hechos desde la app cambian el estado; la sincronización no los toca. |
| La carpeta se llama `-Inactive` y la cuenta sigue activa | Desde v3.15 también cambia (ver Feat 15). Si usas una versión anterior, solo `-Deleted` lo hacía. |


---

## Feat 15 · El estado también sigue a las carpetas -Inactive (v3.15.0)

Completa el Feat 14: ahora **`-Inactive`** funciona igual que `-Deleted`.

| Al mover… | Resultado |
|---|---|
| …a `Nombre-Model-Deleted` o a la carpeta de eliminadas | **Eliminada** (rojo) |
| …a `Nombre-Model-Inactive` | **Inactiva** (amarillo). Si estaba Eliminada, deja de estarlo |
| …desde `-Deleted` o `-Inactive` a una carpeta normal | Vuelve al estado que tenía **antes** (o Activa si no se conoce) |
| …entre carpetas normales | Sin cambios (una cuenta Inactiva puesta a mano sigue Inactiva) |

La **vista previa del plan** lista «Estado: @cuenta → Inactiva / Eliminada / Reactivada» y **Deshacer** devuelve el estado.

### Cómo probarlo
1. Mueve una cuenta Activa de `X-Model` a `X-Model-Inactive` (sugerencia del selector): el plan avisa «→ Inactiva»; tras ejecutar, la fila queda amarilla.
2. Muévela de vuelta a `X-Model`: «Reactivada», vuelve a Activa.
3. Muévela de `X-Model-Deleted` a `X-Model-Inactive`: pasa de Eliminada a Inactiva.
4. Deshaz el último movimiento en *Operaciones de disco*: recupera su estado anterior.


---

## Feat 16 · Cierre de pendientes (v3.16.0)

### 1) Eliminar carpeta vacía
Clic derecho sobre una carpeta (vista árbol) → **Eliminar carpeta vacía…** → vista previa → *Ejecutar*.
* Solo funciona si **no hay ficheros** ni **cuentas** dentro (ni en sus subcarpetas). Si no, el plan se bloquea y te dice qué lo impide («Contiene 3 ficheros…», «Contiene 1 cuenta del catálogo: @ana»).
* Se borra en disco y del catálogo. **Deshacer** (Catálogo → Operaciones de disco) la vuelve a crear.

### 2) Papelera con caducidad y «quitar del catálogo»
* **Ajustes → Catálogo → «Papelera: días antes de ofrecer el borrado definitivo»**: con 30, lo que entra hoy caduca en 30 días (0 = nunca).
* **Catálogo → Papelera…**: columna *Caduca*, contador «N caducadas» y botón **Vaciar caducadas…** (pide escribir `ELIMINAR`). Al arrancar la app avisa en la consola si hay caducadas. **No borra nada sola.**
* Al borrar definitivamente pregunta **«¿Quitar también estas cuentas del catálogo?»**: *Sí* borra sus filas (se conservan las que están en algún lote); *No* las deja como «Eliminada» sin carpeta.

### 3) Auditoría del índice
**Catálogo → Auditar biblioteca…** muestra además `INDEX_MISSING` (hay ficheros según los contadores pero el índice está vacío: sincroniza esa cuenta) e `INDEX_STALE` (un contador no coincide con el índice, p. ej. «posts 120 vs índice 118»).

### 4) Almacén visible
Si hay cuentas esperando en el almacén, la barra de estado muestra `Almacén: N cuenta(s) · tamaño pendientes` y `· G: desconectada` si no está la biblioteca. Al arrancar con `G:` conectada, la consola recuerda que puedes volcar (*Lote → Pendiente de volcar a G:…*).

### Cómo probarlo
1. Crea una carpeta vacía en `10.TEMP` desde el menú y elimínala; deshaz la operación.
2. Pon retención 1 día, elimina una cuenta de prueba, abre la Papelera y comprueba la columna *Caduca*.
3. Renombra una descarga con destino *Almacén* y mira la barra de estado.


## Feat 17 · Pausa y reanudación de lotes (v3.17.0)

1. Lanza un lote con **Ejecutar**. 2. Pulsa **Pausar**: el proceso se detiene, el lote queda `PARTIAL` y el icono cambia a *Reanudar*. 3. Pulsa **Reanudar** (o **Ejecutar**): el mismo lote continúa desde SQLite. Lo mismo tras **Detener**: ya no sale «No hay cola en ejecución» ni «Batch name … already exists»; no hace falta reiniciar la app.


## Feat 18 · Pausar cuentas de un lote (v3.18.0)

Caso: lote de 20 cuentas y una tiene tantas URLs que tardaría horas. Quieres terminar el resto y dejar esa para después.

1. Con el lote cargado (ejecutándose o no), selecciona la cuenta (Ctrl/Shift+clic para varias) en **Cuentas del lote actual**.
2. Clic derecho → **Pausar (mover a lote guardado)…** y confirma. Solo se permite si la cuenta está **sin empezar** (pendiente, sin URLs enviadas); si no, la opción sale deshabilitada.
3. Las cuentas pasan al lote **GUARDADO** `<lote>_PAUSA` (consola: «lote GUARDADO … nuevo/ampliado»). Pausar más cuentas después las añade al mismo lote.
4. El lote original acaba sin ellas (queda listo para renombrar). Para descargar las pausadas, abre *Lotes guardados* y ejecuta `<lote>_PAUSA` cuando quieras.

Probar: crea un lote de 3 cuentas, pulsa Ejecutar y, mientras procesa la primera, pausa la tercera; el lote termina con 2 cuentas y aparece `<lote>_PAUSA` en *Lotes guardados*.


## Feat 19 · Mover cuentas a un nuevo lote guardado (v3.19.0)

Igual que el Feat 18 pero eligiendo tú el nombre del lote destino.

1. Selecciona una o varias cuentas **sin empezar** (el lote puede estar ejecutándose).
2. Clic derecho → **Mover a nuevo lote guardado…**.
3. Aparece el nombre sugerido (`<lote>_PARTE2`); acéptalo o cámbialo. Si pones el nombre de un borrador existente, se añaden a ese lote.
4. Las cuentas salen del lote actual y quedan en el lote GUARDADO; el lote actual termina sin ellas. Ejecútalo después desde *Lotes guardados*.

Errores esperables: nombre vacío, el del propio lote o el de un lote que ya no es borrador («elige otro nombre»); cuentas que ya empezaron (opción deshabilitada).


## Feat 20 · Buscar por Owner ID (v3.20.0)

1. En el **Catálogo**, pega (botón de pegar o Ctrl+V) o escribe en el cuadro de filtro el Owner ID de Instagram, p. ej. `1234567890`.
2. Si algún registro del catálogo tiene ese Owner ID —**incluidos archivados y eliminados**, aunque no estén visibles—, el catálogo muestra solo esa cuenta: en árbol, su carpeta se abre y queda seleccionada. La barra de estado dice `Owner ID …: @usuario (ESTADO)`.
3. Si pegaste el ID y hay una única coincidencia, el editor de cuentas se carga con ese username.
4. Para volver, vacía el filtro (❌). Los textos que no son solo dígitos (o con menos de 5) se siguen buscando como username.

Probar: toma el Owner ID de una cuenta archivada (ficha de la cuenta), pégalo y comprueba que aparece aunque *Mostrar biblioteca completa* esté desactivado.


## Feat 21 · Gestión de lotes en la modal, sin colas (v3.21.0)

`Lote → Lotes guardados y ejecuciones…`. Las colas de la GUI desaparecen; ahora organizas los lotes directamente.

1. **Ver cuentas:** en *Activos*, selecciona un lote: abajo salen sus cuentas (username, prio, URLs, stories, start date).
2. **Nuevo lote vacío:** *Nuevo lote* → nombre → aparece como GUARDADO.
3. **Mover cuentas:** selecciona cuentas en la tabla de abajo → *Mover cuentas a…* → elige un lote GUARDADO o *Nuevo lote…* (nombre sugerido `<lote>_PARTE2`). Las tablas se actualizan. Un borrador puede quedarse vacío; de un lote en ejecución solo se mueven cuentas sin empezar.
4. **Cambiar nombre / Borrar lote:** con el lote seleccionado; borrar funciona con lotes vacíos o con cuentas (GUARDADOS o nunca iniciados).
5. **Recuperar del histórico:** pestaña *Históricos* → seleccionar → *Recuperar* (solo si el lote nunca se inició; vuelve a GUARDADO).
6. Botones renombrados: **Editar** (antes Recuperar / Modificar) y **Ejecutar** (antes Reanudar / Ejecutar). «Traer descargas» ya no está en esta modal (sigue en el menú Lote).

Probar: crea dos lotes con *Nuevo lote*, pasa cuentas de uno a otro con *Mover cuentas a…* y comprueba que las dos tablas cambian; abre el lote en la ventana principal con *Editar*.


## Feat 22 · Informe de Stories Inbox (v3.22.0)

`Lote → Organizar stories…` (o el icono de stories). Tras **Ejecutar** ya no hay un log:

1. **Banner de resumen:** verde «Todo movido (N ficheros) y la carpeta ha quedado vacía» o ámbar «N movidos · X con problema · Y siguen en la carpeta».
2. **Ficheros con problema:** tabla solo con los fallos (duplicado, carpeta inexistente, cuenta no encontrada, nombre sin usuario, error al mover) y su detalle. Los movidos solo se cuentan.
3. **Ficheros que siguen en la carpeta Stories:** «N fichero(s) han quedado sin mover» con sus nombres, o «Carpeta vacía».
4. **Forzar mover (sobrescribir):** activo si hay duplicados; tras confirmar reemplaza el fichero existente de la carpeta `story` de la cuenta con el del inbox.

Probar: deja en el inbox un fichero cuyo nombre ya exista en `story` de su cuenta y otro de una cuenta inexistente; Ejecutar → 2 problemas y 2 sobrantes; Forzar mover → el duplicado desaparece del inbox.

## Feat 23 · Ocultar carpetas -Deleted / -Inactive en el árbol (v3.23.0)

> Desde v4.34.0 las casillas se sustituyeron por el menú «Carpetas»: ver Feat 31.

En la vista **árbol** del catálogo, justo encima del buscador hay dos casillas: **Ver -Deleted** y **Ver -Inactive** (desmarcadas por defecto).

1. Desmarca **Ver -Deleted** → desaparecen del árbol las carpetas cuyo nombre acaba en `-Deleted` (o `-Delete`) y las cuentas que contienen. Igual con **Ver -Inactive** (`-Inactive`, `-Inactiva`, `-Inactivo`).
2. Clic derecho sobre cualquier carpeta del árbol (p. ej. la raíz `G:\4K Stogram`) → las mismas dos opciones, sincronizadas con las casillas.
3. Solo afecta al árbol: los diálogos de elegir carpeta (mover, copiar, crear, destino de eliminadas) siguen mostrando todas.
4. Si escribes en el buscador (texto u Owner ID), la búsqueda ignora el filtro y encuentra también las cuentas ocultas.
5. La elección se recuerda entre sesiones (`ui.catalog_show_deleted` / `ui.catalog_show_inactive`).

Probar: desmarca ambas; las carpetas `…-Deleted`/`…-Inactive` desaparecen; abre `Mover a…` y compruébalas en el selector; busca una cuenta oculta y aparece.

## Feat 24 · El árbol conserva lo expandido al refrescarse (v3.24.0)

Al refrescar el árbol del catálogo (marcar/desmarcar **Ver -Deleted**/**Ver -Inactive**, mover o crear carpetas, sincronizar, etc.) se mantienen las carpetas que estaban expandidas y la posición de scroll. Si hay una cuenta seleccionada, el árbol se sitúa en ella. Una carpeta renombrada o movida pierde su estado abierto (su identificador cambia). Además, **Ver -Deleted** y **Ver -Inactive** pasan a estar **desmarcadas por defecto** (quien ya las cambió conserva su elección).

Probar: expande varias carpetas, marca/desmarca **Ver -Deleted**: el árbol sigue abierto donde estaba.

## Feat 25 · Cuentas privadas, OwnerId, aviso sin G:, ficha copiable y mejoras de la GUI (v3.25.0)

1. **URLs de cuentas privadas.** Pega en el editor una URL como `https://www.instagram.com/p/Deh0qN5ttVEyvPscCYJ-17mfc4agkbIQxnNcOM0/` (id largo) y pulsa Agregar: sale el aviso, la cuenta **no se agrega** y, si existe en el catálogo, pregunta si la marcas como privada. Las privadas se ven con **texto morado** en el catálogo (también: clic derecho → *Marcar como privada* / *Quitar privada*, o la casilla de la ficha).
2. **OwnerId** junto a la ❌ del username: selecciona una cuenta del catálogo y aparece su id (copiable).
3. **Renombrar sin G:** desconecta la unidad (o prueba con la ruta de biblioteca inexistente) → *Renombrar* → modal «no se moverá a G:». Cancelar no renombra.
4. **Modal de lotes:** selecciona un lote activo y haz clic en los títulos de la tabla *Cuentas del lote* para ordenar.
5. **Clic derecho en una cuenta:** seis grupos con separadores (ver, marcas, estado, carpeta, mantenimiento, papelera).
6. **Ficha:** cada dato tiene **Copiar**; el username es editable (lanza el cambio de username con vista previa); **Ruta completa en disco**; **Copiar todo**.
7. **Ruta de cuenta nueva:** marca *New account*, escribe `models-d` en *Ruta* y elige con ↑↓ + Enter; vacío o con ▾ salen primero las contenedoras.
8. Nombre de lote más ancho (48). 9. Barra de scroll del catálogo. 10. Clic derecho en una carpeta → **Copiar ruta**. 11. **Normalizar** oculto (la función sigue en el código).

Probar: `python -m pytest tests/gui/test_feat_uc2_25.py`; después abrir la GUI y repasar los puntos 1–11.

## Feat 26 · Iconos nuevos, botón único Ejecutar/Pausar, Pull y Copiar (v4.0.0, primer feat de v4)

1. **Ejecutar/Pausar:** el botón ▶ de la barra pasa a ⏸ al ejecutar un lote; al pausar vuelve a ▶ (reanudar). Prueba: carga un lote, ▶, observa el cambio; ⏸ y de nuevo ▶.
2. **Renombrar** (campo con cursor), **Stories** (anillo degradado) y **Pull** (flecha a bandeja, abre *Traer carpetas*). *Renombrar manual* solo en el menú *Lote*.
3. **Copiar:** junto a cada *Pegar* del editor (username, Owner Id, fecha, ruta).
4. **Volver a los iconos anteriores:** copia los PNG de `src/ig_orchestrator/gui/shared/static/icons/_old/` sobre la carpeta `icons/`. Para regenerar o retocar los nuevos: `python tools/gen_icons.py src/ig_orchestrator/gui/shared/static/icons`.

Probar: `python -m pytest tests/gui/test_feat_gui_26.py`.

## Feat 27 · Ajustes de tamaño y textos de la GUI (v4.1.0)

* Casillas del catálogo: **Deleted** / **Inactive** (antes «Ver -Deleted» / «Ver -Inactive»); mismo comportamiento.
* Editor: sin etiqueta «URLs» junto al cuadro de URLs.
* Cuadro del nombre del lote más corto (38) y cuadro de OwnerId junto al username algo más estrecho (16).

Probar: abrir la GUI y comprobar los cuatro puntos; `python -m pytest`.

## Feat 28 · Orden de ejecución del lote (v4.2.0)

Con *Priorizar stories (dos barridas)* activo (por defecto):

1. **Primero las stories** de todas las cuentas con el check de stories: las que tienen *prioridad* (1, 2…) y después las demás por orden de alta en el lote. Cada story admite como máximo **2 reintentos** (antes usaba el máximo global, 5).
2. **Después posts, reels y highlights**, de la cuenta con menos URLs pendientes a la que más. Desempates: más reels → menos posts → cuenta ya existente (no nueva) → orden del lote.

Así una cuenta con 100 posts que también tenía stories ya no se adelanta a cuentas pequeñas.

Probar: `python -m pytest tests/orchestration/test_processing_policy.py tests/orchestration/test_retry_policy.py`. Con un lote real, revisa en `logs/app.log` el orden de las líneas «Processing batch account … scope=».

## Feat 37 · Stories de 1-2 items y Reiniciar lote (v4.11.0)

* **Stories:** el bot contesta con un mensaje de miniaturas y, si la story tiene 1 o 2 items, con un segundo mensaje con los adjuntos reales; con 3 o más solo miniaturas. La app ahora espera esos adjuntos (hasta *Espera de adjuntos de story*, 20 s de silencio) y descarta las miniaturas, así lo descargado ya no se cruza con la URL siguiente. Con 3+ items se guardan las miniaturas como antes.
* **Reiniciar desde cero:** *Lote > Reiniciar desde cero…* (con el lote parado o pausado). Pide confirmación, deja todas las URLs y cuentas en pendiente con reintentos y errores a cero y ejecuta el lote otra vez. Los archivos ya descargados no se borran: si se bajan de nuevo se guardan con sufijo `_1`, `_2`…
* **Desde el modal de lotes (v4.12.0):** *Lotes / ejecuciones…* → selecciona el lote (p. ej. uno PARTIAL tras cerrar la app) → **Reiniciar…** (o clic derecho). Muestra una advertencia y, al aceptar, reinicia y ejecuta.
* **Probar:** `python -m pytest tests/telegram/test_completion.py tests/gui/test_restart_batch.py`. Con bot real: lanza una story de 1 item y otra de 2 y mira en la telemetría `SELECT exit_reason, expected_items, files_count FROM url_job_attempts ORDER BY id DESC LIMIT 5;` (debe ser `COUNT_REACHED` con `files_count` = items).

## Feat 36 · Informe de ejecución (v4.10.0)

Convierte la telemetría en un informe legible del lote.

* **Abrirlo:** *Lote > Informe de ejecución…* (lote actual, o el último medido), o *Lotes / ejecuciones…* → clic derecho en un lote → *Informe de ejecución…*.
* **Pestañas:** *Resumen* (duración, URLs/h, % por fase: bot, descarga, fin de espera, FloodWait, espera de reintento, movimiento, otros); *Más lentos* (top 20 con el motivo: fase dominante + motivo de salida); *Por tipo y tamaño* (p50/p90/máx de primera respuesta y total, para calibrar plazos); *Errores*; *Reintentos* (éxito por nº de intento); *Recomendaciones* (reglas fijas: instalar `cryptg`, subir un plazo si la primera respuesta llega al 80 % del límite, FloodWait > 5 %, fin de espera > 15 %, esperas de reintento > 15 %, bot sin responder > 10 %, silencio breve que corta álbumes).
* **Exportar:** botones *Exportar Markdown* y *Exportar CSV* (un intento por fila).
* **Purgar:** *Configuración > Ejecución > Purgar telemetría…*. Además se purga sola a los 90 días.
* **Tests:** `python -m pytest tests/telemetry/test_report.py`.

## Feat 35 · Cola global de reintentos (v4.9.0)

Antes, una URL con error temporal se reintentaba dentro de su cuenta, con esperas de 90 a 900 s que bloqueaban al resto del lote. Ahora:

* **Cola global:** cada cuenta procesa sus URLs una vez; las que fallan quedan en `RETRY_PENDING` con su hora de reintento (`next_retry_at`). Al terminar todas las cuentas, se reintentan juntas, la más antigua primero. Solo se espera lo que falte hasta que venza el primer reintento.
* **Sin respuesta del bot:** `NO_BOT_RESPONSE` se reintenta como máximo 3 veces (ajustable), y nunca más que el máximo general.
* **Ajustes:** *Configuración > Ejecución > Reintentos*: *Cola global de reintentos* (desmarcar vuelve al modo anterior) y *Máximo sin respuesta del bot*.
* **Probar:** lanza un lote con un par de cuentas y alguna URL que falle (por ejemplo, un reel eliminado o con el bot parado un momento). En el log verás `URL job scheduled for retry` durante el lote y `Retry round:` al final. En la base: `SELECT id, status, retries, next_retry_at, last_error_type FROM url_jobs WHERE status IN ('RETRY_PENDING','FAILED_FINAL');`.
* **Tests:** `python -m pytest tests/orchestration/test_global_retry_queue.py`.

## Feat 34 · Fin de la espera por conteo y plazos por tipo (v4.8.0)

Antes la app esperaba 10 s de silencio tras el último fichero de cada URL. Ahora cierra la URL en cuanto sabe que ya está todo:

* **Conteo:** el primer mensaje del bot anuncia cuántos items hay (álbum de N o un único mensaje). Cuando se han bajado N ficheros distintos, termina (`COUNT_REACHED`).
* **Descripción:** si llega la descripción del post tras algún fichero, termina (`DESCRIPTION`).
* **Silencio breve:** si no llega nada más durante 2,5 s, termina (`GRACE`); por ejemplo, stories con fotos sin nombre.
* **Primera respuesta por tipo:** reel/post/error 30 s, story 30 s, carrusel o enlace `/p/` 75 s, highlights 75 s. Si el bot no contesta en ese tiempo, la URL va a reintento (`NO_BOT_RESPONSE`). Una vez que contesta, cada mensaje nuevo renueva un plazo de 120 s.
* **Ajustes:** *Configuración > Ejecución > Bot y descargas*: los cuatro plazos, *Cómo dar por terminada una URL* (`EXPECTED_COUNT` o `STABLE`, el modo antiguo) y *Silencio breve (ms)*.
* **Probar:** lanza un lote con un reel, un carrusel, una story y un highlight. En la telemetría: `SELECT publication_type, exit_reason, expected_items, files_count, t_end_wait_ms, t_total_ms FROM url_job_attempts ORDER BY id DESC LIMIT 20;`. Debe verse `files_count = expected_items` y `t_end_wait_ms` de pocos cientos de ms. Si falta algún fichero de un álbum, sube *Silencio breve* o pasa a `STABLE`.
* **Tests:** `python -m pytest tests/telegram/test_completion.py`.

## Feat 33 · Pestaña «Ejecución» y ajustes `run.*` (v4.7.0)

*Configuración > Ejecución* reúne todos los ajustes de la descarga. Antes estaban en `.env` (hay que reiniciar y editar un fichero) o fijos en el código.

* **Dónde:** menú *Configuración* > pestaña **Ejecución**. Pasa el ratón sobre un ajuste para ver su ayuda.
* **Cuándo se aplica:** a la próxima ejecución (el proceso hijo lee los valores al arrancar).
* **Prioridad:** pestaña > `.env` > valor por defecto. Solo se guardan los valores que cambias; *Restablecer valores* vuelve a `.env`.
* **Ejemplo:** pon *Descargas simultáneas* a 2 y *Nivel* de telemetría a `ATTEMPTS`, guarda, ejecuta un lote y comprueba en el log «parallel_downloads» (en `url_job_attempts.settings_json`) o en la telemetría.
* **Validación:** un valor fuera de rango (p. ej. 0 descargas simultáneas) se rechaza con un mensaje y no se guarda nada.
* **Base v1 (rollback):** sin pestaña; sigue usando solo `.env`.
* **Tests:** `python -m pytest tests/orchestration/test_run_settings.py tests/gui/test_run_tab.py`.
* Los plazos por tipo de URL, el fin por conteo, la cola global de reintentos y sus ajustes llegan con los feats siguientes; los valores por defecto de plazos y silencio siguen siendo los de siempre (300 s / 10 s) hasta entonces.

## Feat 45 · Completar por http y Ver URLs pendientes (v4.21.0)

1. **Cuentas del lote actual > clic derecho en una cuenta incompleta > Completar por http…** (con el lote parado). Elige *Descargar todas* o *Solo las primeras N* y la espera en segundos; **Descargar**.
2. Mira la barra de estado inferior: `HTTP @cuenta: 3/40 · …`. Al terminar sale el resumen (descargadas / con problemas / omitidas) y la tabla de cuentas se actualiza.
3. **Ver URLs pendientes…** lista las que faltan (no completadas) con las mismas opciones que las otras modales.
4. Si cierras la app, los valores de la modal se pierden; el ajuste de Ejecución no cambia.
5. **Tests:** `python -m pytest tests/http_fallback/test_manual.py tests/gui/test_resume.py -q`.

## Feat 44 · Descarga de respaldo por HTTP y bot caído (v4.20.0)

1. **Sesión:** *Configuración > Ejecución > Sesión HTTP*: pega `sessionid` (Chrome, F12 > Application > Cookies) y pulsa **Probar sesión** (descarga la info del post de prueba; un 401/403 explica qué hacer).
2. **Probar con un lote real:** ejecuta un lote con URLs que el bot no contesta. En el log y en la barra de estado verás: 2.º intento al bot → *«Descargado por HTTP…»* → siguiente petición en ~30 s → tras 3 seguidas *«el bot no responde en esta cuenta; se pasa a la siguiente…»*. Al final: *«Modo final…»*. Los archivos quedan en la carpeta de la cuenta con el id del elemento (`<pk>.jpg`).
3. **Manual:** *Cuentas del lote actual > clic derecho > Ver URLs en reintento…*, selecciona filas (Ctrl/Mayús), **Descargar por HTTP**. Una URL cada 30 s; las completadas salen de la tabla.
4. **Franja nocturna:** cambia *Inicio/Fin* para que incluyan la hora actual y la pausa pasa a 300 s (baja *Pausa entre peticiones HTTP en la franja* para probar).
5. **Bot caído:** silencia el chat del bot o pon una URL de prueba que no exista; con 2 URLs mudas seguidas verás *«El bot no responde ni a la URL de prueba»* y descargas cada 2 min. Baja *Duración de cada bloque* y *Bloques máximos* para ver el paso a FAILED.
6. **Tests:** `python -m pytest tests/http_fallback tests/orchestration -q`.

## Feat 41 · Pausa entre URLs y modo espera con el bot sin respuesta (v4.16.0)

1. **Pausa entre URLs:** *Configuración > Ejecución > Bot y descargas > Pausa entre URLs (s)* (2 s por defecto). Ejecuta una cuenta con varias URLs y mira el chat de Telegram: cada URL se envía ~2 s después de terminar la anterior. Sube el valor si el bot sigue saturándose.
2. **Bot sin respuesta (escenario):** el bot se congela. La URL A no recibe respuesta (30 s) → va a reintentos. La app espera 10 s y envía la URL B. Si B tampoco recibe respuesta (30 s) → **modo espera**: la barra de estado dice *«Bot sin respuesta: en espera…»* y no se envía nada más. Cuando el bot despierta y contesta (en el orden que sea), la app descarga A y B, mueve los archivos, marca ambas `COMPLETED` y sigue.
3. Si B sí recibe respuesta: no hay modo espera; A se reintentará al final del lote como siempre.
4. Si no quedan más URLs: en la ronda de reintentos se vuelve a enviar la misma URL a los 10 s (no tras el *backoff* de 90 s+).
5. **Ajustes:** *Pausa entre URLs (s)*, *Detectar bot sin respuesta* (activa/inactiva) y *Espera antes de probar de nuevo (s)*. Valores por defecto 2 / sí / 10.
6. **Probar sin esperar horas:** `python -m pytest tests/telegram/test_stall_guard.py tests/orchestration/test_stall_guard_flow.py`. En real: baja los plazos de primera respuesta a 5-10 s y silencia el chat del bot (o desconecta la red unos segundos durante una cuenta con 3-4 URLs); en `logs/app.log` aparecen «Bot did not answer; the next URL will probe it», «Bot stalled…» y «Late bot answer collected».

## Feat 42 · Renew: volver a empezar el renombrado de una cuenta (v4.17.0)

Para una cuenta que **ya está en el catálogo y en `G:`** pero cuyos ficheros no tienen el formato de renombrado (solo `<media_id>.jpg|jpeg|mp4`).

1. En el editor del lote escribe la cuenta, añade sus URLs y marca **Renew** (entre *Update* y *Priority*). Aparece solo **Fecha del primer post**; rellénala (`YYYY-MM-DD`) y pulsa Agregar. Owner Id y ruta no se piden: se usan los del catálogo. La cuenta sale como *Renew* en la tabla.
2. Ejecuta el lote. Al renombrar (con `G:` conectado), la vista previa marca la cuenta como **Renew**. Por cada carpeta (raíz, `reels`, `story`…) se juntan los ficheros solo-id de `G:` con los descargados y se reparten las fechas entre la fecha del primer post y la fecha del lote, como en una cuenta nueva.
3. Al ejecutar: los de `G:` se renombran **donde están**, los descargados se renombran y la carpeta se mueve a `G:`. Un descargado cuyo id ya existe en `G:` queda `<id>_duplicated.ext`.
4. **Se ignora** todo nombre que no sea solo el media id (también lo ya renombrado: la vista previa avisa con `!`). La cuenta guarda la fecha del primer post; ruta y Owner Id no cambian.
5. **Omitida** si: la cuenta no tiene carpeta registrada, la carpeta de `G:` no está accesible o falta su Owner Id en el catálogo.
6. **Probar:** `python -m pytest tests/renaming/test_renew_rename.py tests/gui/test_renew_batch.py`. En real, **primero con una copia** de una cuenta (renombrar en `G:` no se puede deshacer): `SELECT username, start_init_date, rel_path FROM catalog_accounts WHERE username='cuenta';` antes y después.

## Feat 40 · Biblioteca completa recordada y carpetas existentes (v4.15.0)

1. **Ver > Mostrar biblioteca completa (archivadas)** arranca marcada y se recuerda al cambiarla.
2. Para que una carpeta vacía de `G:` (p. ej. `01.ACTIVE`) aparezca en el catálogo: clic derecho en su carpeta padre > *Nueva carpeta aquí…* > escribe su nombre. La app dice que ya existe y pregunta si agregarla; al aceptar aparece en el árbol sin tocar el disco. No hay opción de reemplazar (borraría la carpeta).
3. **Probar:** `SELECT value FROM app_settings WHERE key='ui.catalog_show_archived';` y `SELECT rel_path FROM catalog_folders WHERE rel_path LIKE '%01.ACTIVE';`.

## Feat 39 · No repetir cuentas analizadas recientemente (v4.14.0)

1. Analizas `Inactive`, mueves 54 cuentas ✘ a `Deleted`.
2. Clic derecho en `Deleted` > *Comprobar estado de las cuentas…* (o *Nuevo análisis*): las 54 salen con su resultado anterior y su fecha en *Analizada* con `(#n)`; el aviso dice cuántas se reutilizaron. *Iniciar* solo consulta las demás.
3. **Ajuste:** *Configuración > Catálogo > Estado de cuentas: reutilizar análisis de las últimas N horas* (48 por defecto; 0 desactiva). Una respuesta más antigua que la ventana se vuelve a pedir.
4. **Forzar:** marca *Re-analizar las ya analizadas en otros análisis* y pulsa *Iniciar/Reanudar*.
5. **Probar:** `SELECT username, status, checked_at, source_run_id FROM account_check_results WHERE run_id = (SELECT MAX(id) FROM account_check_runs);` (`source_run_id` no nulo = respuesta reutilizada).

## Feat 38 · Estado de las cuentas de una carpeta (v4.13.0)

1. En el catálogo (vista árbol) haz clic derecho en una carpeta contenedora, p. ej. `09.DELETED` > **Comprobar estado de las cuentas…**. Se crea un análisis con todas las cuentas de la carpeta.
2. **Iniciar**: cada cuenta se consulta con `GET https://www.instagram.com/<cuenta>/`; si el HTML contiene `profile_id` → ✔, si no → ✘. Entre cuentas se espera `run.accountcheck.interval_seconds` (30 s por defecto; en *Configuración > Ejecución*).
3. Con un 429 se detiene solo; con **Detener** se para a mano. **Reanudar** continúa donde se quedó.
4. Selecciona filas (filtra por ✘ y *Seleccionar todas*) > **Mover seleccionadas…** > elige `01.ACTIVE` u otra carpeta (o crea una) > confirma la vista previa.
5. **Clic derecho** en una fila: *Abrir en el navegador* abre `instagram.com/<cuenta>/` y *Abrir en el explorador* abre su carpeta (v4.13.1). **Doble clic** en una fila abre directamente el perfil en el navegador (v4.14.1).
6. **Mover rápido (v4.13.2):** *Mover no existentes* mueve todas las ✘ de golpe. Las movidas pasan a `MOVED` (rojo) con su *Ruta destino* y quedan fuera de cualquier selección. El contador *Seleccionadas: N* muestra cuántas llevas. **Catálogo > Revisar análisis de estado…** reabre cualquier análisis guardado.
7. **Probar:** `SELECT state, total FROM account_check_runs;` y `SELECT username, status, http_status FROM account_check_results WHERE run_id = 1;` en `data/orchestrator_gui.sqlite`. Para no esperar, baja la espera a 5 s y prueba con una carpeta de pocas cuentas.

## Feat 32 · Telemetría de ejecución (v4.6.0)

Cada intento de descarga deja una fila en `url_job_attempts` (base `data/orchestrator_gui.sqlite`) con cuánto tardó cada fase, y un registro por mensaje del bot en `bot_message_events`. No cambia ninguna regla de descarga.

* **Ajustes (`.env`):** `TELEMETRY_LEVEL=FULL|ATTEMPTS|OFF` y `TELEMETRY_RETENTION_DAYS=90`.
* **Privacidad:** de las descripciones solo se guarda su clase y longitud.
* **Probar:** lanza un lote pequeño y consulta, por ejemplo:
  * `SELECT publication_type, COUNT(*), AVG(t_total_ms) FROM url_job_attempts GROUP BY 1;`
  * `SELECT url_job_id, t_total_ms, t_first_response_ms, t_end_wait_ms, t_download_ms, flood_wait_ms, exit_reason, aes_backend FROM url_job_attempts ORDER BY t_total_ms DESC LIMIT 20;`
* Con esta tabla se puede pedir a la IA que analice dónde están los cuellos de botella (el informe en la GUI llega en un feat posterior).

## Feat 31 · Reels grandes por enlace (v4.5.0)

Cuando un reel pesa más de ~50 MB el bot no lo envía: responde `error_file_too_large_link` y un enlace. La app lo detecta y descarga ese enlace directamente (unos 3 s), con nombre `<media_id>.mp4` (el `media_id` se calcula del shortcode de la URL), y sigue el flujo normal (`reels\`).

* Si el enlace falla (caducado, cortado), la URL queda `RETRY_PENDING` con error `FILE_TOO_LARGE_DOWNLOAD_FAILED` y se reintenta pidiendo un enlace nuevo.
* Solo posts y reels. Límites actuales fijos: 10 s de conexión, 120 s de lectura, 500 MB.
* **Probar:** `python -m pytest tests/telegram/test_large_file.py`; en un lote real con un reel grande, busca en `logs/app.log` «Downloading large file from bot link».

## Feat 29 · Posts eliminados: no reintentar (v4.3.0)

Cuando el bot responde «Media not found or unavailable» para un post o reel, el orquestador pide la página pública del post a Instagram (sin login):

* **Página de error** (`PolarisErrorRoot` + `httpErrorPage`): el post ya no existe → la URL queda `FAILED_FINAL` con error `MEDIA_REMOVED`, sin reintentos.
* **Página normal** o **no concluyente** (muro de login, 429, sin red): se reintenta, ahora **3 veces como máximo** (antes 1).

Solo aplica a posts y reels; las stories y highlights no se comprueban. Una petición por URL fallida, con 2 s mínimo entre peticiones.

Probar: `python -m pytest tests/orchestration/test_post_availability.py tests/orchestration/test_url_job_processor.py`. En un lote real, busca en `logs/app.log` «Post availability: … result=».

## Feat 30 · `cryptg` y eventos de Telegram (v4.4.0)

* **Qué cambia:** las descargas de Telegram usan cifrado nativo (`cryptg`) y las respuestas del bot llegan por eventos en vez de preguntar cada 0,5 s. Resultado esperado: reels ~4× más rápidos de bajar y sin las paradas ocultas de 11 s.
* **Instalar:** `pip install -r requirements.txt` (en cada instancia, Windows 10 y 11).
* **Probar:** lanza un lote pequeño y abre `logs/app.log`: debe aparecer «Telegram download acceleration (cryptg): yes» y no «cryptg module not installed». Compara la duración de un reel con la de antes (~38 s de mediana).
* **Tests:** `python -m pytest tests/telegram`.

### v4.4.1 · Descargas únicas, en paralelo y carpeta propia

* **Una descarga por fichero:** el adjunto repetido de un reel se baja una vez, y las miniaturas sin nombre no se bajan si ya llegan los originales con nombre. Los nombres (`media_id`) no cambian.
* **En paralelo:** hasta `TELEGRAM_PARALLEL_DOWNLOADS` (4) a la vez; útil en carruseles y highlights.
* **Carpeta propia (opcional):** pon `TELEGRAM_DOWNLOAD_TEMP_FOLDER=<carpeta>` en `.env` para no mezclar con la de Telegram Desktop (vacío = la de siempre). Reinicia la app tras cambiarlo.
* **Vigilante off:** con `TELEGRAM_WATCHER_FALLBACK=false` (por defecto) no se mira la carpeta de Telegram Desktop; si la descarga directa falla, la URL se reintenta.
* **Probar:** lote pequeño con un reel, un carrusel y un highlight; en `logs/app.log` busca «Duplicate bot attachment skipped» y «previews not downloaded»; comprueba tiempos y que los nombres de fichero no cambian.

## Feat 43 · inst_sync: replicar el código en otra instancia (v4.18.0; dos partes en v4.18.1)

**Parte 1, en el PC principal** (no hace falta compartir la carpeta del código):

1. Una vez, escribe en `inst_sync\destino.txt` la ruta de la carpeta del proyecto de la instancia vista desde este PC (p. ej. `\\DESKTOP-OM856P7\ig_orchestrator`). La instancia solo necesita tener ya la carpeta `inst_sync` la primera vez; después el empuje la actualiza.
2. Detén el batch de la instancia.
3. Doble clic en `inst_sync\empujar.bat` (o `--simular` desde una consola para ver qué copiaría).
4. Lee el aviso final: «PARTE 2 NECESARIA…» o «No hace falta ejecutar nada en la instancia». Si no hay nada que copiar dice «Instancia sincronizada con el PC».

**Parte 2, en la instancia (solo si la parte 1 lo pide):** doble clic en `inst_sync\sincronizar.bat`: instala `requirements.txt`, aplica los `sql/*.sql` pendientes y abre la base para migrarla. Comprobación: `cryptg ... OK` y `Migraciones de la base: OK`.

Cuando un feat necesite un paso manual, se añade una entrada a `inst_sync\CAMBIOS.md` (la parte 1 imprime las posteriores a la versión de la instancia); un cambio de datos puntual va en `inst_sync\sql\NNN_nombre.sql` (se aplica una vez, en la parte 2).

## Feat gui-29/30 y run-33 · Cargar, botonera y Sacar completadas (v4.22.0)

1. *Lote > Lotes guardados y ejecuciones…*: selecciona un lote PARTIAL y pulsa **Cargar**: se abre en la ventana principal sin ejecutarse.
2. Ejecuta un lote y pulsa Stop (queda PARTIAL). Abre el modal, selecciona el lote y pulsa **Sacar completadas…**; acepta o cambia el nombre `<lote>_LISTAS`.
3. Aparece un lote POR RENOMBRAR con las cuentas terminadas (con su Nueva/Update/Renew) y el original conserva las incompletas. Renómbralo o publícalo para otra instancia.
4. **Importar / Exportar / Ejecutado en otra instancia** están ahora en la fila de *Nuevo lote*.

## Feat run-34 · Tiempo estimado en Completar por http (v4.23.0)

Clic derecho en una cuenta → **Completar por http…**. Cambia la espera (p. ej. 30) y, con *Solo las primeras N*, el número de URLs: la línea en negrita muestra al instante la duración y la hora de fin (235 URLs × 30 s = 1 h 57 min 30 s).

## Feat gui-32 · Cuenta en descarga resaltada (v4.27.0)

1. Ejecuta un lote o varias cuentas con clic derecho.
2. La fila de la cuenta en curso se pinta del color de la barra de progreso y cambia con ella; al pasar a la siguiente cuenta, el resaltado se mueve.
3. Puedes seguir seleccionando otras filas: el resaltado es solo visual.

## Feat uc2-30 · Preview del último post / reel de una cuenta (v4.32.0, navegación v4.33.0)

**Dónde:** catálogo > clic derecho en una cuenta > **Preview** > *Preview last post* / *Preview last reel*.

**Cómo probarlo:** elige una cuenta con archivos en `G:` (o una copia). *Last post* busca en la carpeta de la cuenta; *last reel* en su subcarpeta `reels`. Debe mostrarse el archivo con la fecha del nombre más reciente, y la caja **Fecha** copiable. Cuenta sin nombres con fecha: usa la fecha de modificación y lo indica. Vídeo: fotograma + ▶ Play. *Abrir carpeta contenedora* abre el Explorador con el archivo seleccionado.

**Navegar (v4.33.0):** botones **<** / **>** junto a la imagen o teclas ←/→. Abre en el último; **<** retrocede por orden de filename (más antiguo), **>** avanza. Prueba con una cuenta con varios archivos: el contador (`n / total`) y la caja **Fecha** (solo `YYYY-MM-DD`) cambian con cada paso; al llegar al último, **>** se desactiva.

**Requisitos:** `pillow` y `opencv-python-headless` (`pip install -r requirements.txt`); si faltan, la modal muestra el aviso y los datos siguen visibles.

## Feat run-41 · Barra de estado con progreso y log depurado (v4.26.0)

1. Ejecuta un lote o, con clic derecho, una cuenta: la barra inferior pasa a `cuenta - N restantes - Bot[x] Http[y] | Tiempo restante batch: … - Porcentaje descargado: …%` y una línea fina encima se va pintando.
2. Verde mientras todo va bien; amarillo cuando hay URLs que se reintentan; rojo cuando alguna queda fallida en esta pasada.
3. *Configuración > Ejecución > Barra de progreso*: cambia los tres colores (valen para la siguiente ejecución); *Restablecer valores* los devuelve.
4. *Ver > Estado de ejecución…*: primera línea (batch o cuenta), línea de configuración y tiempo estimado (orientativo; se actualiza cuando el bot se para o hay esperas), y al final el resumen.

Probar: ejecuta una cuenta con 10 URLs y comprueba que la línea llega a la mitad en la URL 5; la línea y la cuenta en curso son siempre verde claro (v4.29.1), también si hay fallos.

## Feat run-40 · Ejecutar, Parar y Renombrar cuentas desde el clic derecho (v4.25.0)

Requisito: instancia local con rol MAIN (Intercambio > Instancias) y un lote guardado cargado.

1. Selecciona una o más cuentas > clic derecho > **Ejecutar**. Confirma: se descargan solo las no completadas.
2. **Parar** detiene esa ejecución; vuelve a **Ejecutar** (o ejecuta el lote) y continúan.
3. Con cuentas completadas > **Renombrar** > vista previa > ejecutar. La cuenta pasa a *Renombrada x/y*.
4. Al terminar el lote y pulsar Renombrar, las ya renombradas se saltan.

Probar: en WORKER las tres entradas están desactivadas; con una selección mixta (completada + pendiente) Renombrar avisa y no hace nada.

## Feat gui-31 · Avisos por bot de Telegram (v4.24.0)

Por qué: un mensaje que envías tú a «me» o a tu @usuario nunca suena. Con un bot propio, el remitente es el bot y el móvil notifica.

1. En Telegram, @BotFather → `/newbot` → copia el token.
2. Abre tu bot y pulsa Start.
3. Abre `https://api.telegram.org/bot<TOKEN>/getUpdates` y copia `message.chat.id`.
4. Configuración > Notificaciones: pega *Token del bot* y *Chat ID*, activa los avisos y pulsa *Enviar prueba* (debe sonar). Guardar.

Para volver al comportamiento anterior, vacía los dos campos.

## Feat gui-38 · Agregar lo completado a un package ya publicado (v4.41.0)

Caso: en INST1 un lote ya se publicó (pull automático o manual) y una cuenta quedó con URLs fallidas. Después las completas y quieres que MAIN reciba esos ficheros **sin crear otro package**.

1. En INST1 carga el lote > clic derecho en la cuenta > **Completar por bot…** o **Completar por http…**.
2. Al terminar con descargas nuevas aparece «¿Agregar lo descargado ahora de @X al package Y?». Responde **Sí**.
3. INST1 copia a ese package solo los ficheros que aún no tenía (`data/<cuenta>/…`), reescribe `manifest.json` al final con `revision` + 1 y confirma «La cuenta @X ha sido agregada al package Y». Con *MOVE* los ficheros salen de la carpeta de trabajo; con *COPY* se quedan.
4. En MAIN abre **Traer descargas…**: el package sale como **Actualizado (rev 2)** aunque ya lo importaste (y aunque hayas activado *Solo nuevos*). **Importar paquetes** trae solo esa cuenta, actualiza sus URLs en el lote importado, la deja en *Por renombrar* y muestra «Actualizado el package Y (rev 2): cuenta(s) @X agregada(s)…».
5. Si respondes **No**, no se publica nada y los ficheros siguen en la carpeta de trabajo de INST1.

Probar: publica un lote con `COPY`, importa en MAIN, completa una cuenta en INST1 y responde Sí; en MAIN comprueba «Actualizado (rev 2)», que se importan solo los ficheros nuevos y que una segunda importación dice que ya estaba importado. Con una copia de `exchange_imports` sin `revision` (BD antigua) se asume revisión 1. **MAIN e INST1 deben tener v4.41.0**: un MAIN anterior ignora la actualización. No se probó con la carpeta compartida ni con Telegram reales.

## Feat uc2-33 · Cuarentena de cuentas (v4.46.0)

Detalle de cada opción: manual de usuario §5.7. Ajustes: *Configuración > Ejecución > Cuarentena de cuentas*.

**Ejemplo (lote 320, `diafromnyc`, cuenta nueva sin descargas y 309 fallidas):**
1. *Lote → Lotes guardados* → **Cargar** el lote 320 (*Por renombrar*).
2. Clic derecho sobre `diafromnyc` → **Poner en cuarentena…**. Verifica y pregunta; al aceptar, la cuenta queda *En cuarentena* y el catálogo (vista árbol) muestra **07.QUARANTINE (1)**.
3. **Renombrar**: la confirmación dice que se moverá sin renombrar. Al aceptar se crea `G:\4K Stogram\07.QUARANTINE\diafromnyc` (vacía) y las demás cuentas se renombran como siempre.
4. Más tarde, clic derecho en la cuenta → **Verificar existencia**. Cuando esté disponible: **Continuar descarga…** → lote nuevo → ejecutarlo → **Renombrar** (la cuenta sale de cuarentena).

**Para probar sin esperar a una cuenta caída:** pon en una copia de la base una cuenta de prueba con un username inexistente en un lote y ejecútalo: con más de 30 URLs se comprueba antes de la primera; con menos, tras el tercer «Media not found».

## Feat gui-41 · Cuentas repetidas en el lote y campo username (v4.47.0)

Antes se podían tener dos filas de la misma cuenta y el error solo salía al guardar el lote. Ahora, al **Agregar** una cuenta que ya está en *Accounts in current batch*, la app pregunta si unir sus URLs / stories con la fila existente.

1. Agrega `alpha` con una URL. Agrega otra vez `Alpha` con la misma URL y otra distinta, con *Stories* marcado.
2. La modal indica 1 URL nueva, 1 repetida y que se activan las stories. **Sí**: una sola fila con 2 URLs. **No**: la tabla no cambia y el editor conserva lo escrito.

Los campos **Username** del Editor y de búsqueda del **Catálogo** solo admiten letras, números, `.`, `_` (máx. 30, `@` inicial opcional). Probar: pega `https://www.instagram.com/alpha/` en ambos (con Ctrl+V, clic derecho y el botón pegar): no entra y sale *Username no válido*; pega `  alpha ` y entra como `alpha`. El Owner Id se sigue pudiendo pegar en el Catálogo.

## Feat gui-40 · Tiempo estimado del lote (v4.45.0)

En la cabecera de *Accounts in current batch*, a la izquierda de *URLs*. Por cada URL suma la duración media reciente de su tipo (reel, post, story…; sin historial, un valor según *Configuración → Ejecución*) y la pausa entre URLs; añade la espera entre cuentas. El filtro de la tabla no lo cambia. En un lote cargado solo cuenta lo que falta (las fallidas definitivas y las cuentas renombradas no cuentan). No prevé reintentos ni esperas del bot.

Probar: con el lote vacío muestra `--`; agrega una cuenta y luego otra y comprueba que sube; elimina una y baja; cambia la pausa entre URLs en la Configuración y guarda.

## Feat gui-39 · Modo fácil (v4.42.0; restringido y configurable en v4.43.0)

Casilla «Modo fácil» arriba a la derecha (apagada al abrir la app). Prueba: márcala; en el catálogo en árbol haz un clic en una carpeta (se despliega, otro clic la pliega) y un clic en una cuenta (abre su perfil); pasa el cursor sobre *Pegar/Agregar*, *Agregar/Actualizar* o la casilla *Stories* y reaccionan (los demás botones/casillas no, salvo los que actives en *Configuración → Modo fácil*, guardado en `ui.easy_mode_items`); los campos de texto solo toman foco al hacer clic. Código: `gui/shared/easy_mode.py` y `gui/catalog/panel.py`.

## Escaneo automático desde Chrome: cómo funciona de principio a fin (feats gui-42 a gui-45)

Antes, crear un batch era manual: abrir cada perfil en Instagram, buscar por dónde te quedaste, copiar las URLs nuevas y pegarlas en la app. Ahora la app y Chrome se reparten ese trabajo y el batch se crea solo. Este apartado explica el reparto; las secciones «Feat gui-42/43/44/45» de debajo tienen el detalle de cada pieza.

### Quién hace qué

| | **GUI (esta app)** | **Chrome (script de Tampermonkey)** |
|---|---|---|
| Sabe | Qué tienes en disco: para cada cuenta, el **media id más reciente** que ya descargaste (`media_index`). | Qué hay publicado ahora en Instagram (con tu sesión abierta). |
| No sabe | Qué hay nuevo en Instagram. | Qué tienes en disco. Solo conoce el «corte» que le manda la app. |
| Hace | Elige las cuentas, calcula el corte, genera el job, recibe el resultado, descarta lo que ya tienes y **crea y guarda el batch**. | Recorre las cuentas, baja las stories, hace scroll por posts y reels hasta pasar el corte y devuelve las URLs nuevas. |

La idea clave es el **corte**: cada post tiene un media id que crece con el tiempo. Si el id más reciente que tienes de una cuenta es X, todo lo que en Instagram tenga un id mayor que X es nuevo. Chrome solo tiene que bajar por el perfil hasta ver un post (no fijado) con id ≤ X y parar.

### El recorrido completo

```
 GUI                                                     Chrome (instagram.com)
 ───                                                     ──────────────────────
 1. Clic derecho en carpeta/cuenta/favoritos
    > Preparar escaneo en Chrome…
 2. Elige cuentas ACTIVAS con ficheros en disco,
    calcula el corte de cada una y guarda el job
    en data/chrome_jobs/<job_id>.json
 3. «Start and wait for Chrome»  ──código puerto:token──►  4. 🔌 Conectar (pegas el código)    
    abre el puente (solo 127.0.0.1)  ◄────── GET /job ───────  pide el job
                                                           5. Por cada cuenta, en esta misma pestaña:
                                                              a. carga el perfil y comprueba el owner id
                                                              b. baja las stories (si está activado)
                                                              c. scroll por posts hasta pasar el corte
                                                              d. lo mismo en Reels
                                                              e. (opcional) verifica los N últimos
                                                              f. (opcional) da like a las URLs nuevas
                                                              g. espera 20–60 s y pasa a la siguiente
    ventana «Esperando a Chrome»  ◄── POST /progress ───────  (tras cada cuenta)
    cuenta N/M, URLs, stories
 6. Al terminar:                  ◄── POST /result ─────────  6. envía el resultado (ig-scan-result/1)
    - descarta lo que ya está en media_index
    - pliega carruseles (?img_index)
    - separa las cuentas con problemas
    - crea un batch NUEVO «Chrome_<fecha>_<carpeta>»
      con stories desactivadas y lo GUARDA
 7. Tú abres el batch y pulsas RUN (el flujo de siempre)
```

Con **Generate and copy job** el recorrido es el mismo, pero los pasos 3, 4 y 6 son copiar y pegar a mano (job al portapapeles y ▶ Escanear job en Chrome; resultado desde el modal «Copiar» a *Archivo > Importar resultado de Chrome…*). Sirve de plan B.

### Qué hace Chrome con cada cuenta (paso 5)

1. **Perfil y owner id.** Carga `instagram.com/<usuario>/`. Si el job traía el owner id y el de la página es distinto, la cuenta cambió de nombre o es otra: queda como `OWNER_MISMATCH` y no entra al batch. Si el catálogo no tenía owner id, Chrome lo devuelve y el GUI te ofrece guardarlo.
2. **Stories primero**, nada más abrir la cuenta (caducan). Usa los tiempos de «⚙ Story» que ya existían.
3. **Posts y reels.** Hace scroll con pausas aleatorias hasta ver un post no fijado con id ≤ corte. Los **fijados** se ignoran para decidir cuándo parar (son antiguos y están arriba) pero se devuelven; el GUI descarta los que ya tienes. Si llega al tope de páginas (`max_pages`, 8) sin alcanzar el corte, la cuenta queda como `CUTOFF_NOT_REACHED` y **no** se asume que todo sea nuevo.
4. **Verificar recientes (opcional, 24/48).** Además de lo nuevo, revisa los N últimos posts no fijados y devuelve en `gaps` los que Instagram muestra y tú no tienes en disco (posts archivados y desarchivados después).
5. **Like (opcional, desmarcado por defecto).** Abre cada URL nueva de **esa** cuenta y da like (máximo 30 por cuenta).
6. **Espera larga** (20–60 s, aleatoria) y siguiente cuenta. El job puede tardar horas a propósito: la prioridad es no levantar sospechas, no la rapidez.

### Cómo se mantiene fiable

* **Una sola pestaña**, con carga completa de cada perfil. El estado del job vive en Tampermonkey (`GM_setValue`), no en la página: si pulsas F5, se cuelga la pestaña o cierras Chrome, **Reanudar job** continúa por la cuenta en curso.
* **Parada**: 🛑 (o mantener Escape 1,5 s) detiene limpiamente y **no** envía nada al GUI; el puente sigue abierto y al reanudar y terminar se envía el resultado.
* **Aborto**: ante 429, 401, 403, checkpoint o petición de login, el job se **detiene entero** sin reintentos y entrega lo recogido hasta ese momento (el GUI importa lo recibido y te avisa de las cuentas sin escanear).
* **Si el GUI no responde** al final, el resultado no se pierde: Chrome lo deja en el modal «Copiar» y lo importas a mano.
* **Ventana visible**: Chrome frena los timers de las pestañas ocultas. El script pide a Windows que no apague la pantalla mientras corre y avisa si la ventana se oculta.

### Qué hace el GUI con el resultado (paso 6)

* Compara cada URL contra `media_index` en SQLite (**no** contra `G:`), por media id, no por texto de URL. Un **carrusel** se reconoce aunque el id del post no coincida: sus ficheros llevan el id de cada diapositiva, que está unos segundos por debajo del del post, así que se considera descargado si hay un post/reel de la cuenta hasta 3 minutos por debajo (v4.51.1).
* Cuentas con estado distinto de OK (`OWNER_MISMATCH`, `NOT_FOUND`, `PRIVATE_NO_ACCESS`, `CUTOFF_NOT_REACHED`, `ERROR`) **no entran** al batch; se listan para que decidas.
* El batch nuevo se llama `Chrome_<fecha>_<carpeta>`, lleva `download_stories` **siempre desactivado** (Chrome ya las bajó), y las cuentas repetidas se unen. Queda guardado y listo para RUN.
* Por defecto te pregunta antes de guardar, con la vista previa por cuenta (*Configuración > General*).
* Una cuenta sin nada nuevo no genera fila. Si no hay URLs nuevas en todo el job, no se crea batch.

### Seguridad del puente

* Escucha **solo en 127.0.0.1** (nunca visible en la red), en un puerto aleatorio, y cada job tiene su propio **token** (el código `puerto:token`). Sin token, 401.
* Es solo de datos: el GUI valida el tamaño (≤ 5 MB) y el formato y **nunca ejecuta** nada de lo que recibe. Se apaga con el resultado final, con Cancelar o a las 12 h.
* Chrome **no llama a la API de Instagram** salvo para las stories (que ya lo hacían). Todo lo demás lee la propia página. No se envían cookies ni tokens de Instagram al GUI: el job y el resultado solo llevan usernames, ids y URLs.
* Instagram bloquea `fetch` desde su página hacia `127.0.0.1`, por eso el script usa `GM_xmlhttpRequest`, que Tampermonkey ejecuta fuera de la página (y por eso pide permiso la primera vez).

### Límites actuales

* Máximo 50 cuentas por job (salvo *Preparar escaneo en Chrome (favoritos)…*, que desde v5.1.0 admite todas las favoritas: ver `tutorial-v5.md`); las cuentas sin ficheros en disco no entran (no hay corte desde el que partir).
* Si el índice de disco de una cuenta está desfasado (más de 7 días), el corte es antiguo y saldrán URLs que ya tienes (se descartan al importar, pero el escaneo es más largo). El diálogo avisa y ofrece «Sincronizar con disco» (desde v5.2.0 relee solo esas cuentas sin cerrar el diálogo: ver `tutorial-v5.md`).
* Un job a la vez. El DOM de Instagram cambia: si deja de detectar el grid de un perfil, la cuenta sale como error, no como «sin novedades».

## Feat gui-42 · Escaneo de cuentas desde Chrome, fase 1 (v4.48.0)

**Dónde:** clic derecho en una cuenta o carpeta del catálogo → *Preparar escaneo en Chrome…*; menú Catálogo (también «favoritos»); Archivo → *Importar resultado de Chrome…*.

**Flujo:** 1) elige carpeta/cuentas y pulsa *Preparar escaneo*; ajusta tope, like, stories y «verificar últimos N»; *Generar y copiar job*. 2) En Chrome, el script de Tampermonkey (fase 2) recibe el job y devuelve un `ig-scan-result/1`. 3) *Importar resultado de Chrome…*: pega, *Vista previa*, *Crear lote*.

**Corte:** `max(max_media_id kind 0, kind 1)` de la cuenta; ids siempre como string. Con un resultado a mano (fixture) se crea un lote guardado sin duplicados contra disco y con stories desactivadas. Prueba: `python -m pytest tests/chrome_scan -q`.

## Feat gui-43 · Runner de job en el userscript (v4.49.0)

**Dónde:** `userscript/tampermonkey-save-url.js` (Tampermonkey), botonera A: «▶ Escanear job» y «Reanudar job».
**Qué hace por cuenta:** carga `/<user>/`; espera el grid (`NOT_FOUND`/`PRIVATE_NO_ACCESS` según el texto); compara `profile_id` con `owner_id` del job (`OWNER_MISMATCH`); descarga stories si `options.stories` (con los tiempos de «⚙ Story» y sembrando el user_id para no llamar a la API); hace scroll hasta ver un post **no fijado** con id <= `cutoff_media_id` (tope `max_pages` → `CUTOFF_NOT_REACHED`); repite en `/reels/`; une y ordena por id; like opcional a las URLs nuevas (máx. 30); espera aleatoria `delay_between_accounts_s`.
**Notas:** se para al primer post **no fijado** con id <= corte (no hace falta que exista el post del corte: una cuenta que borró lo anterior no impide el corte). **Todos los fijados entran en las URLs** (nuevos o antiguos); el GUI descarta al importar los que ya están en `media_index` (consulta SQLite, sin tocar `G:`). Un fijado sin icono detectado en las 3 primeras posiciones se infiere por estar fuera de orden. Si el grid se acaba (3 scrolls sin novedades y sin spinner) sin llegar al corte, la cuenta es `OK` con la nota `FIN_DEL_GRID`. `gaps` va vacío (fase 4).
**Probar sin Chrome:** `node userscript/tests/test_pure_core.js`. **Prueba manual:** job de 1 cuenta con corte = su último id (debe dar `urls: []`, `OK`); luego con un corte antiguo; luego F5 a mitad.

## Feat gui-47 · Modos de velocidad (v4.53.0)

* **Dónde:** *Configuración > Chrome* (tiempos de los tres modos y modo por defecto) y selector **Velocidad** en *Preparar escaneo en Chrome…*.
* **Cómo funciona:** el GUI copia en el job los dos rangos del modo elegido (`delay_between_accounts_s`, `delay_between_steps_ms`) y su nombre (`speed_mode`). El script ya sorteaba cada espera dentro de esos rangos y mantiene sus suelos de seguridad (10 s entre cuentas, 1 s entre pasos). Los likes usan la pausa entre pasos.
* **Stories:** en un job se ignora el «Cooldown entre cuentas» de ⚙ Story; el resto de tiempos de stories sigue viniendo de ⚙ Story.
* **Probar:** cambia el mínimo de Intenso en *Configuración > Chrome*, guarda, lanza un job de 2 cuentas con Intenso y comprueba en el texto bajo los botones de Chrome que la cuenta atrás entre cuentas cae en ese rango. Con un valor inválido (p. ej. 5 s entre cuentas) Guardar debe avisar y no cerrar el diálogo.

## Feat gui-46 · Interruptor «Automatic» del script (v4.52.0)

* **Qué es:** el panel de la esquina superior derecha mezclaba los botones manuales (URLs, stories) con los del escáner de jobs. Ahora el interruptor **Automatic** elige uno u otro grupo; el elegido se coloca bajo el interruptor y, en automático, la botonera de iconos inferior se oculta.
* **Botones del grupo automático:** ▶ Escanear (job pegado), 🔌 Conectar (código `puerto:token`), ↻ Reanudar, 🛑 Parar. En los pasos de este tutorial, «🔌 Conectar» es ahora **🔌 Conectar** (con Automatic activado).
* **Probar:** actualiza el script a v3.3.0 (pega el contenido de `userscript/tampermonkey-save-url.js`), recarga instagram.com y alterna el interruptor: con él activado deben verse solo los 4 botones y desaparecer los iconos de abajo; desactivado, al revés. Recarga la página: debe recordar el modo. Comprueba que todos los textos se leen (fondos oscuros).

## Feat gui-45 · Verificar recientes (v4.51.0)

* **Dónde:** casilla «Verificar los últimos N…» del diálogo de escaneo, o menú de cuenta > *Verificar últimos 48 en Chrome…*.
* **Qué hace:** el job lleva `known_recent_ids` (ids de disco más recientes, strings); el script devuelve `gaps` = URLs de los N primeros no fijados (posts y Reels) con id `<=` corte y fuera de esa lista.
* **Probar a mano:** borra de disco un post reciente de una cuenta (copia, no `G:` real), reindexa, lanza el escaneo con 24: debe volver en `gaps` y aparecer «recuperada» en la vista previa. Automático: `node userscript/tests/test_pure_core.js`.

## Feat gui-44 · Puente HTTP local con Chrome (v4.50.0)

* **Dónde:** *Preparar escaneo en Chrome…* > **Iniciar y esperar a Chrome**; en Chrome (con **Automatic** activado), **🔌 Conectar**.
* **Cómo funciona:** `ScanBridge` escucha en `127.0.0.1:<puerto aleatorio>`; el script (con `GM_xmlhttpRequest`, porque la CSP de Instagram bloquea `fetch`) envía `X-Token`. `GET /job` entrega el `ig-scan-job/1`; `POST /progress` tras cada cuenta; `POST /result` con el `ig-scan-result/1` final, que dispara la importación de la fase 1.
* **Probarlo (a mano):** 1) completa antes la prueba del POC (`tasks/spikes/poc_bridge/`, debe dar `GET 200 / POST 200`). 2) Job de 1 cuenta con corte reciente: debe terminar con `urls: []` y el GUI avisar «No hay URLs nuevas». 3) Job con corte antiguo: lote guardado. 4) Cierra el GUI a mitad: al terminar, el resultado sale en el modal Copiar.
* **Pruebas automáticas:** `python -m pytest tests/chrome_scan/test_bridge.py` (401, 413, 400, resultado a la cola, TTL).

## Feat gui-37 · Completar por bot y Parar ejecución cuenta (v4.40.0)

Cuando una cuenta termina con URLs fallidas (p. ej. 35 por «Media not found») y quieres volver a intentarlo con el bot:

1. Carga el lote (no finalizado) > clic derecho en la cuenta > **Completar por bot…** (funciona en MAIN y en WORKER).
2. Elige *Descargar todas* o *Solo las primeras N* y **Parar tras N fallos seguidos** (3; pon 0 para no parar solo). Pulsa **Iniciar**.
3. Mira la barra de estado: `Bot @cuenta: URL 7/35 · ok 4 · media not found 3 · otros 0 · último: media not found`. Si el bot sigue dando «media not found», pulsa **clic derecho > Parar ejecución cuenta** (o espera al límite de fallos).
4. Al terminar o parar, lo no alcanzado vuelve a quedar fallido. Para esas URLs usa **Completar por http…** (que ahora también se puede parar con **Parar ejecución cuenta**).
5. Si la cuenta estaba renombrada y se descargó algo, vuelve a *Por renombrar* (la consola lo avisa).

Probar: con una cuenta con URLs fallidas, lanza *Completar por bot…* con *Parar tras 2*; comprueba que el CLI imprime `[GUI_URL_RESULT]` y que la ejecución se corta tras dos fallos seguidos (`[GUI_RUN_STOP] 2`). Prueba también *Parar ejecución cuenta* durante un *Completar por http…* y comprueba que termina la URL en curso y no sigue. No se probó contra Telegram ni Instagram reales.

## Feat gui-33 · Tabla de lotes ordenable con tiempo estimado (v4.36.0)

En *Lote > Lotes guardados y ejecuciones…*: columnas Batch ID, Nombre, Estado, URLs, Tiempo Estimado, Fecha, Cuentas.

1. Pulsa el título **Nombre**: ordena A→Z (▲); otro clic, Z→A (▼). Igual en las demás; *Tiempo Estimado* ordena por duración real, no por texto.
2. La fecha sale como `2026-11-15 10:20.30`.
3. *Tiempo Estimado* usa la media de tus últimos intentos completados (telemetría) más *Pausa entre URLs* (*Configuración > Ejecución*). Cambia esa pausa y reabre la modal: el estimado cambia. Sin telemetría o sin URLs pendientes muestra `—`.

Probar: crea dos lotes guardados con nombres distintos, ordena por Nombre y comprueba el cambio de orden y la flecha.

## Feat 31 · Modos de carpetas -Deleted / -Inactive (v4.34.0)

Las dos casillas del catálogo (Feat 23) se sustituyen por un botón de menú **Carpetas: Normal ▾**, encima del buscador (vista árbol).

| Modo | Qué se ve |
|---|---|
| Normal | Sin carpetas `-Deleted` ni `-Inactive` (por defecto) |
| + Deleted / + Inactive / + Ambas | Lo normal más esas carpetas |
| Solo Deleted / Solo Inactive / Solo Deleted + Inactive | **Únicamente** esas carpetas, con sus cuentas (para repasarlas) |

1. Pulsa el botón y elige *Solo Deleted*: el árbol enseña solo las carpetas `-Deleted`. El botón se pone rojo y en negrita mientras el modo no sea Normal.
2. El mismo menú está en el clic derecho de cualquier carpeta, submenú **Carpetas**.
3. Escribir en el buscador ignora el modo y busca en todo.
4. El modo se guarda (`ui.catalog_suffix_mode`); quien tenía las casillas antiguas conserva su elección.

Probar: elige *Solo Deleted + Inactive*, comprueba que solo quedan esas carpetas; vuelve a *Normal*.
