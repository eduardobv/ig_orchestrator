# Plan v3 — Ejecución progresiva de las mejoras

> Resumen del orden de trabajo. El detalle de cada paso está en su propio `feat-*.md`; el análisis que lo justifica, en [`v3-status.md`](v3-status.md).
> Idea de uso: **implementar un feat, probarlo con tus datos y decidir si continúas**. Cada feat es independiente y entrega valor por sí solo.

---

## 1. Cómo leer este plan

- **N** (sufijo del fichero) = dificultad de 1 (más fácil) a 12 (más difícil) y orden recomendado de ejecución.
- **Depende de** distingue *dura* (no se puede hacer sin ella) de *recomendada* (se puede hacer antes, con menos valor).
- Cada feat termina en un estado **desplegable**: si paras ahí, la app queda coherente y el flujo manual restante sigue funcionando.
- **Decisión (2026-10-11): `bdapp` es la única BD y puede reestructurarse;** solo se preservan los datos del catálogo (lotes, colas, URLs, ejecuciones son prescindibles). `feat-uc1-3` elige la estrategia (A aditiva / B catálogo reconstruido, recomendada); el resto de feats migran de forma aditiva sobre ese modelo.
- `sc1`, `sc2`, `accounts_lite` y `accounts_complete` siguen existiendo (solo lectura/respaldo) hasta la fase de retirada (§6). `accounts_complete` se **actualiza una última vez y se importa** en el feat 3.

### Estado final (criterio de «terminado»)
Al completar la serie, la app, solo con `bdapp`: carga el catálogo completo tal cual está en `G:`; mueve, elimina y renombra cuentas **y nodos** reflejándolo en disco; registra **instancias** con sus rutas
y renombra o mueve al workplace principal las carpetas descargadas por otras; renombra sin scripts ni BD externas y **sin G: conectada**; y sincroniza disco ↔ catálogo a demanda.

| Requisito del estado final | Lo cubre |
|---|---|
| Catálogo completo como en G:, BD única | 3 (+8 para mantenerlo) |
| Mover / renombrar nodos y cuentas | 4, 7, 12 |
| Eliminar | 5, 12 |
| Registro de instancias y rutas; renombrar o mover carpetas de otras instancias | 2, 6, 9 |
| Renombrar sin scripts ni BD externas | 3 (índice), 9 |
| Renombrar sin G: | 10, 11 |
| Sincronizar disco ↔ catálogo | 1, 8 |

## 2. Resumen

| N | Feat | Resuelve | Valor inmediato | Riesgo | Depende de | Estimación |
|--:|---|---|---|:-:|---|---|
| 1 ✅ | [`feat-uc3-1`](../tasks/done/v3/feat-uc3-1.md) · Auditoría de discrepancias (solo lectura) — hecho en v3.1.0 | UC3 | Ves exactamente qué está desfasado (rutas muertas, ids repetidos, BD distintas) | ⬤○○○ | — | 1–2 d |
| 2 ✅ | [`feat-uc4-2`](../tasks/done/v3/feat-uc4-2.md) · **Registro de instancias** + traer descargas de otra instancia  — hecho en v3.2.0 | UC4 (pc1) · M1 | Instancias con sus rutas; desaparece la copia manual `tmp → Telegram_Desktop` | ⬤○○○ | — | 3–4 d |
| 3 ✅ | [`feat-uc1-3`](../tasks/done/v3/feat-uc1-3.md) · Unificar catálogo: importar **`accounts_complete`** (catálogo + índice de renombrado) en una BD única | UC1 · base de UC5 | Catálogo con las ~1 231 cuentas y el índice para renombrar ya en `bdapp`; story inbox sin G: | ⬤⬤⬤○ | rec.: 1 y paso 0 (refrescar complete) | 5–6 d |
| 4 ✅ | [`feat-uc2-4`](../tasks/done/v3/feat-uc2-4.md) · Motor de operaciones de disco + mover/renombrar carpetas | UC2 (fase 1) | Mover cuentas/carpetas desde el árbol con BD y disco sincronizados y deshacer | ⬤⬤⬤○ | rec.: 3 | 5–7 d |
| 5 ✅ | [`feat-problem1-5`](../tasks/done/v3/feat-problem1-5.md) · Cuenta eliminada | Problema 1 · M3 | Un gesto: flag + mover a `09.DELETED` + BD | ⬤⬤○○ | **4**; rec.: 3 | 2–3 d |
| 6 ✅ | [`feat-uc4-6`](../tasks/done/v3/feat-uc4-6.md) · Instancia 24/7: publicación + manifiesto | UC4 (inst1) · M1 | `inst1` entrega sola; pc1 recibe resultados reales (adiós «Executed on another instance») | ⬤⬤⬤○ | rec.: 2 | 5–6 d |
| 7 ✅ | [`feat-problem1-7`](../tasks/done/v3/feat-problem1-7.md) · Cuenta renombrada | Problema 1 · M4 | Renombrar/fusionar cuentas con alias, sin reiniciar; lista de 69 candidatos | ⬤⬤⬤⬤ | **4**, **3**; rec.: 1 | 6–8 d |
| 8 ✅ | [`feat-uc3-8`](../tasks/done/v3/feat-uc3-8.md) · Sincronización incremental | UC3 · UC1 (sc1) · M5 | De ~8 min de lectura a segundos–1 min; botón «Verificar cuenta» | ⬤⬤⬤○ | **3**; rec.: 4 | 6–8 d |
| 9 ✅ | [`feat-uc1-9`](../tasks/done/v3/feat-uc1-9.md) · Renombrado integrado | UC1 (sc2) · UC4 | Sin scripts externos; vista previa; renombrar desde cualquier carpeta | ⬤⬤⬤⬤ | **3**; rec.: 4 | 8–10 d |
| 10 ✅ | [`feat-uc5-10`](../tasks/done/v3/feat-uc5-10.md) · Renombrar sin G: (usa el índice cargado en el feat 3) | UC5 | Renombrar con el disco apagado; movimiento pendiente | ⬤⬤⬤○ | **9**, **3**; rec.: 8 | 4–6 d |
| 11 ✅ | [`feat-uc6-11`](../tasks/done/v3/feat-uc6-11.md) · Almacén y volcado a G: | UC6 · M7 | Conectas G: solo para volcar; cola «pendiente de volcar» | ⬤⬤⬤⬤ | **10**, **9**, **4** | 6–8 d |
| 16 ✅ | [`feat-uc2-16`](../tasks/done/v3/feat-uc2-16.md) · Cierre de pendientes: eliminar carpeta vacía, papelera con caducidad, auditoría del índice, almacén en la barra de estado (incremental) | UC2/UC6 | Cierra los pendientes de v3 resolubles sin `G:` real | ⬤⬤⬤○ | 15 | 1 d |
| 22 ✅ | [`feat-uc2-22`](../tasks/done/v3/feat-uc2-22.md) · Stories Inbox: informe de problemas, sobrantes y forzar mover (incremental) | UC2 | Saber qué falló al mover stories sin leer un log | ⬤○○○ | 21 | 0,5 d |
| 23 ✅ | [`feat-uc2-23`](../tasks/done/v3/feat-uc2-23.md) · Ocultar carpetas -Deleted/-Inactive en el árbol del catálogo (incremental) | UC2 | Árbol menos saturado sin perder acceso | ⬤○○○ | 22 | 0,25 d |
| 24 ✅ | [`feat-uc2-24`](../tasks/done/v3/feat-uc2-24.md) · El árbol del catálogo conserva lo expandido al refrescar; -Deleted/-Inactive ocultas por defecto (incremental) | UC2 | Navegar sin reabrir nodos | ⬤○○○ | 23 | 0,25 d |
| 49 ✅ | [`feat-gui-49`](../tasks/done/v5/feat-gui-49.md) · Sincronizar solo las cuentas desfasadas desde el diálogo de escaneo (v5.2.0) | GUI | Índice al día sin perder el diálogo | ⬤⬤○○ | 48 | 0,5 d |
| 51 ✅ | [`feat-gui-51`](../tasks/done/v5/feat-gui-51.md) · Posts y reels de cuentas privadas descargados en Chrome durante el escaneo; lo que falte, por HTTP sin bot (v5.4.0) | GUI + ejecución | Bajar cuentas privadas que sigue la sesión | ⬤⬤⬤○ | 50 | 1 d |
| 53 ✅ | [`feat-gui-53`](../tasks/done/v5/feat-gui-53.md) · Botón «Copiar username» en el feed de Instagram (userscript 3.8.0, v5.6.0) | GUI | Copiar el autor de un post del feed | ⬤○○○ | — | 0,1 d |
| 64 ✅ | [`feat-gui-64`](../tasks/done/v5/feat-gui-64.md) · Informe del feed «Para ti»: todo lo visto, qué se descargó y por qué (v5.17.0) | GUI | Catálogo > Informes del feed… | ⬤⬤⬤○ | — | 1 d |
| 70 ✅ | [`feat-gui-70`](../tasks/done/v5/feat-gui-70.md) · Visor multimedia de la carpeta de descargas, solo lectura (v5.24.0) | GUI | F1 del visor: esqueleto | ⬤⬤⬤○ | 34 | 1 d |
| 71 ✅ | [`feat-uc2-35`](../tasks/done/v5/feat-uc2-35.md) · Borrar, papelera y deshacer en el visor (v5.25.0) | Catálogo/carpetas | F1 del visor | ⬤⬤⬤ |
| 72 ✅ | [`feat-uc2-36`](../tasks/done/v5/feat-uc2-36.md) · Los descartados del visor cuentan como presentes (v5.26.0) | Catálogo/carpetas | F1 del visor | ⬤⬤⬤ |
| 73 ✅ | [`feat-gui-71`](../tasks/done/v5/feat-gui-71.md) · «Mostrar solo» en el visor (v5.27.0) | GUI | F1 del visor | ⬤⬤○○ |
| 74 ✅ | [`feat-gui-72`](../tasks/done/v5/feat-gui-72.md) · La biblioteca en el visor, solo lectura (v5.28.0) | GUI | F2 del visor | ⬤⬤○○ |
| 75 ✅ | [`feat-gui-73`](../tasks/done/v5/feat-gui-73.md) · Favs, Inactivas, Deleted y «Mostrar solo» en la biblioteca del visor (v5.29.0) | GUI | F2 del visor | ⬤⬤○○ |
| 76 ✅ | [`feat-gui-74`](../tasks/done/v5/feat-gui-74.md) · Abrir el visor en una carpeta desde la app (v5.30.0) | GUI | F2 del visor | ⬤⬤○○ |
| 77 ✅ | [`feat-uc2-37`](../tasks/done/v5/feat-uc2-37.md) · Borrar ficheros en la biblioteca desde el visor (v5.31.0) | UC2 | F2 del visor | ⬤⬤⬤○ |
| 78 ✅ | [`feat-uc2-38`](../tasks/done/v5/feat-uc2-38.md) · Carpetas vacías y ficha en la biblioteca (v5.32.0) | UC2 | F2 del visor | ⬤⬤⬤○ |
| 79 ✅ | [`feat-uc2-39`](../tasks/done/v5/feat-uc2-39.md) · Duplicados por media id y tamaño (v5.33.0) | UC2 | F2b del visor | ⬤⬤○○ |
| 80 ✅ | [`feat-uc2-40`](../tasks/done/v5/feat-uc2-40.md) · Marcar sobrantes y borrar duplicados (v5.34.0) | UC2 | F2b del visor | ⬤⬤⬤○ |
| 81 ✅ | [`feat-uc2-41`](../tasks/done/v5/feat-uc2-41.md) · Duplicados por contenido idéntico (v5.35.0) | UC2 | F2b del visor | ⬤⬤⬤⬤ |
| 90 ✅ | [`feat-uc2-48`](../tasks/done/v5/feat-uc2-48.md) · Mover ficheros entre carpetas desde el visor (v5.44.0) | UC2 | F4 del visor | ⬤⬤⬤○ |
| 89 ✅ | [`feat-uc2-47`](../tasks/done/v5/feat-uc2-47.md) · Convertir imágenes a JPEG y vídeos a MP4 desde el visor (v5.43.0) | UC2 | F4 del visor | ⬤⬤⬤⬤ |
| 91 ✅ | [`feat-uc4-9`](../tasks/done/v5/feat-uc4-9.md) · Lo descartado no vuelve al traerlo de otra instancia (v5.45.0) | UC4 | F5 del visor | ⬤⬤○○ |
| 92 ✅ | [`feat-uc4-10`](../tasks/done/v5/feat-uc4-10.md) · Enviar y aplicar descartes entre instancias (v5.46.0) | UC4 | F5 del visor | ⬤⬤⬤○ |
| 93 ✅ | [`feat-uc4-11`](../tasks/done/v5/feat-uc4-11.md) · Envío y aplicación automáticos de descartes (v5.47.0) | UC4 | F5 del visor | ⬤⬤○○ |
| 94 ✅ | [`feat-uc4-12`](../tasks/done/v5/feat-uc4-12.md) · PC1 envía el estado de escaneo por cuenta a `inst1` (v5.48.0) | UC4 | feat-uc4-11 | ⬤⬤○○ |
| 95 ✅ | [`feat-uc4-13`](../tasks/done/v5/feat-uc4-13.md) · `inst1` escanea con el estado recibido (v5.49.0) | UC4 | feat-uc4-12 | ⬤⬤⬤○ |
| 96 ✅ | [`feat-uc4-14`](../tasks/done/v5/feat-uc4-14.md) · Las stories sin lote viajan a PC1 (v5.50.0) | UC4 | feat-uc4-13 | ⬤⬤○○ |
| 97 ✅ | [`feat-gui-76`](../tasks/done/v5/feat-gui-76.md) · Chrome conecta solo y la cadena automática tolera fallos (v5.51.0) | UC4 | feat-uc4-14 | ⬤⬤○○ |
| 98 ✅ | [`feat-gui-77`](../tasks/done/v5/feat-gui-77.md) · Escaneo programado por tandas (v5.52.0) | UC4 | feat-gui-76 | ⬤⬤⬤○ |
| 99 ✅ | [`feat-uc4-15`](../tasks/done/v5/feat-uc4-15.md) · El principal no repite lo que la instancia bajó (v5.53.0) | UC4 | feat-uc4-14 | ⬤⬤○○ |
| 100 ✅ | [`feat-uc4-16`](../tasks/done/v5/feat-uc4-16.md) · La instancia no repite stories del principal (v5.54.0) | UC4 | feat-uc4-13 | ⬤⬤○○ |
| 88 ✅ | [`feat-uc2-46`](../tasks/done/v5/feat-uc2-46.md) · Renombrar una selección de ficheros con patrón desde el visor (v5.42.0) | UC2 | F4 del visor | ⬤⬤⬤○ |
| 87 ✅ | [`feat-uc2-45`](../tasks/done/v5/feat-uc2-45.md) · Renombrar y cambiar extensión de un fichero desde el visor (v5.41.0) | UC2 | F4 del visor | ⬤⬤⬤○ |
| 86 ✅ | [`feat-run-45`](../tasks/done/v5/feat-run-45.md) · Ejecutar por HTTP una cuenta o todo el lote, sin bot (v5.40.0) | RUN | — | ⬤○○○ |
| 85 ✅ | [`feat-gui-75`](../tasks/done/v5/feat-gui-75.md) · Arrastrar y soltar cuentas y carpetas sobre el árbol del visor (v5.39.0) | GUI | F3 del visor | ⬤⬤○○ |
| 84 ✅ | [`feat-uc2-44`](../tasks/done/v5/feat-uc2-44.md) · Mover varias cuentas o carpetas desde el visor (v5.38.0) | UC2 | F3 del visor | ⬤⬤⬤○ |
| 83 ✅ | [`feat-uc2-43`](../tasks/done/v5/feat-uc2-43.md) · Mover a… una cuenta o carpeta desde el visor (v5.37.0) | UC2 | F3 del visor | ⬤⬤⬤○ |
| 82 ✅ | [`feat-uc2-42`](../tasks/done/v5/feat-uc2-42.md) · Nueva carpeta en la biblioteca desde el visor (v5.36.0) | UC2 | F3 del visor | ⬤⬤○○ |
| 34 ✅ | [`feat-uc2-34`](../tasks/done/v5/feat-uc2-34.md) · El estado de la cuenta sigue a la carpeta donde está (v5.23.0) | UC2 | F0 del visor: Eliminadas e Inactivas coherentes con el disco | ⬤⬤○○ | — | 0.5 d |
| 69 ✅ | [`feat-gui-69`](../tasks/done/v5/feat-gui-69.md) · Escaneo de cuentas nuevas, fase 4: crear el lote de cuentas nuevas y marcar las candidatas (v5.22.0) | GUI | Catálogo > Posibles cuentas a seguir… > Escanear cuentas nuevas… | ⬤⬤⬤○ | — |
| 68 ✅ | [`feat-gui-68`](../tasks/done/v5/feat-gui-68.md) · Escaneo de cuentas nuevas, fase 3: ventana de escaneo y verificación (v5.21.0) | GUI | Catálogo > Posibles cuentas a seguir… > Escanear cuentas nuevas… | ⬤⬤⬤○ | — |
| 67 ✅ | [`feat-gui-67`](../tasks/done/v5/feat-gui-67.md) · Escaneo de cuentas nuevas, fase 2: contrato `ig-newscan-result/1`, runner «▶ Cuentas nuevas» (script 3.11.0), verificación y almacén (v5.20.0) | Script/GUI | Botonera A del script | ⬤⬤⬤○ | — |
| 66 ✅ | [`feat-gui-66`](../tasks/done/v5/feat-gui-66.md) · Casillas en «Posibles cuentas a seguir» y plan `ig-newscan-job/1` del escaneo de cuentas nuevas (v5.19.0) | GUI | Catálogo > Posibles cuentas a seguir… | ⬤⬤○○ | — |
| 65 ✅ | [`feat-gui-65`](../tasks/done/v5/feat-gui-65.md) · Posibles cuentas a seguir: estado «Renombrada» y avisos de cuentas borradas/inactivas que reaparecen (v5.18.0) | GUI | Catálogo > Posibles cuentas a seguir… | ⬤⬤○○ | — | 0,5 d |
| 63 ✅ | [`feat-gui-63`](../tasks/done/v5/feat-gui-63.md) · Escaneo del feed «Para ti», fase 5: «Posibles cuentas a seguir» (v5.16.0) | GUI | Catálogo > Posibles cuentas a seguir… | ⬤⬤○○ | — | 0,5 d |
| 62 ✅ | [`feat-gui-62`](../tasks/done/v5/feat-gui-62.md) · Escaneo del feed «Para ti», fase 4: ventana «Escanear Para ti…» y cierre hacia la modal de escaneo (v5.15.0) | GUI | Catálogo > Escanear Para ti… | ⬤⬤⬤○ | — | 1 d |
| 61 ✅ | [`feat-gui-61`](../tasks/done/v5/feat-gui-61.md) · Escaneo del feed «Para ti», fase 3: runner del userscript y botón «▶ Feed» (userscript 3.9.0, v5.14.0) | GUI | Botón «▶ Feed» (Tampermonkey) | ⬤⬤⬤○ | — | 1 d |
| 60 ✅ | [`feat-gui-60`](../tasks/done/v5/feat-gui-60.md) · Escaneo del feed «Para ti», fase 2: puente `/check` (v5.13.0) | GUI | — (sin UI aún) | ⬤⬤○○ | — | 0,3 d |
| 59 ✅ | [`feat-gui-59`](../tasks/done/v5/feat-gui-59.md) · Escaneo del feed «Para ti», fase 1: contrato y núcleo puro (v5.12.0) | GUI | — (sin UI aún) | ⬤⬤○○ | — | 0,5 d |
| 58 ✅ | [`feat-gui-58`](../tasks/done/v5/feat-gui-58.md) · Flujo automático escanear → crear lote → ejecutar (v5.11.0) | GUI | Casilla «Automático» | ⬤⬤○○ | — | 0,3 d |
| 57 ✅ | [`feat-gui-57`](../tasks/done/v5/feat-gui-57.md) · Añadir el escaneo a un lote guardado sin ejecutar; «Abrir lote» cierra la ventana (v5.10.0) | GUI | Recuadro «Lote con lo escaneado» | ⬤○○○ | — | 0,3 d |
| 56 ✅ | [`feat-gui-56`](../tasks/done/v5/feat-gui-56.md) · Motivo del fallo de escaneo y reintento de cuentas fallidas (v5.9.0) | GUI | Columna Motivo, «Reintentar fallidas» | ⬤○○○ | — | 0,2 d |
| 55 ✅ | [`feat-gui-55`](../tasks/done/v5/feat-gui-55.md) · Abrir cuentas del escaneo en Chrome con doble clic y añadir/quitar cuentas del scan (v5.8.0) | GUI | Doble clic, clic derecho «Quitar del scan» | ⬤○○○ | — | 0,2 d |
| 54 ✅ | [`feat-gui-54`](../tasks/done/v5/feat-gui-54.md) · Marcar como eliminadas las cuentas que el escaneo de Chrome no encuentra (v5.7.0) | GUI | Mover a su carpeta las cuentas eliminadas tras escanear | ⬤○○○ | — | 0,1 d |
| 52 ✅ | [`feat-gui-52`](../tasks/done/v5/feat-gui-52.md) · Modo scan: cuentas preparadas con clics en el catálogo para «Preparar escaneo en Chrome» (v5.5.0) | GUI | Preparar escaneos viendo Instagram | ⬤⬤○○ | 50 | 0,5 d |
| 50 ✅ | [`feat-gui-50`](../tasks/done/v5/feat-gui-50.md) · Tabla de cuentas en «Preparar escaneo en Chrome», escaneos guardados para parar y continuar, cuentas escaneadas recientemente (v5.3.0) | GUI | Elegir cuentas, ver el estado por cuenta y retomar escaneos | ⬤⬤⬤○ | 49 | 1,5 d |
| 48 ✅ | [`feat-gui-48`](../tasks/done/v5/feat-gui-48.md) · Escaneo de todas las favoritas sin tope de 50 (v5.1.0) | GUI | Revisar todas las favoritas en un job | ⬤○○○ | 47 | 0,5 d |
| 47 ✅ | [`feat-gui-47`](../tasks/done/v4/feat-gui-47.md) · Modos de velocidad del escaneo y pestaña Chrome en Configuración (v4.53.0) | GUI | Elegir ritmo sin tocar Chrome | ⬤⬤○○ | 46 | 0,5 d |
| 46 ✅ | [`feat-gui-46`](../tasks/done/v4/feat-gui-46.md) · Userscript: interruptor Automatic y panel reorganizado (v4.52.0) | GUI | Separar descarga manual y escáner de jobs | ⬤○○○ | 45 | 0,5 d |
| 45 ✅ | [`feat-gui-45`](../tasks/done/v4/feat-gui-45.md) · Escaneo desde Chrome, fase 4: verificar recientes / `gaps` (v4.51.0) | GUI | Cubrir posts desarchivados | ⬤⬤○○ | 44 | 0,5 d |
| 44 ✅ | [`feat-uc4-8`](../tasks/done/v3/feat-uc4-8.md) · no publicar solo lotes con muchas URLs pendientes (v4.31.0) | UC4 | evitar publicar un lote a medias | ⬤⬤○○ | 3 | 0,5 d |
| 44 ✅ | [`feat-run-44`](../tasks/done/v4/feat-run-44.md) · Stories mixtas conservan sus fotos (v4.44.0) | Ejecución / Telegram | No perder fotos de stories | ⬤⬤○○ | 35 | 1 d |
| 43 ✅ | [`feat-uc4-7`](../tasks/done/v3/feat-uc4-7.md) · inst_sync: replicar el código en otra instancia con doble clic (v4.18.0; dos partes en v4.18.1) | UC4 | copiar cambios, instalar dependencias y migrar la base | ⬤⬤⬤○ | 4 | 0,5 d |
| 44 ✅ | [`feat-gui-44`](../tasks/done/v4/feat-gui-44.md) · Escaneo desde Chrome, fase 3: puente HTTP local GUI↔script (v4.50.0) | GUI | Sin pegar job ni resultado | ⬤⬤⬤○ | 43 | 1 d |
| 43 ✅ | [`feat-gui-43`](../tasks/done/v4/feat-gui-43.md) · Escaneo desde Chrome, fase 2: runner de job en el userscript (v4.49.0) | GUI | Script en el repo + runner | ⬤⬤⬤○ | 42 | 1 d |
| 42 ✅ | [`feat-uc1-10`](../tasks/done/v3/feat-uc1-10.md) · Renew: volver a empezar el renombrado de una cuenta existente (v4.17.0) | UC1 | renombrar ficheros solo-id de G: junto con lo nuevo | ⬤⬤⬤○ | 9 | 1 d |
| 32 ✅ | [`feat-gui-32`](../tasks/done/v4/feat-gui-32.md) · Cuenta en descarga resaltada con el color de la barra (v4.27.0) | GUI | Saber de un vistazo qué cuenta se descarga | ⬤○○○ | 20 | 0,5 d |
| 42 ✅ | [`feat-gui-42`](../tasks/done/v4/feat-gui-42.md) · Escaneo de cuentas desde Chrome, fase 1 (v4.48.0) | GUI | Preparar job e importar resultado | ⬤⬤○○ | 41 | 1 d |
| 41 ✅ | [`feat-run-39`](../tasks/done/v3/feat-run-39.md) · Pausa entre URLs y modo espera con el bot sin respuesta (v4.16.0) | Descarga | no saturar al bot ni seguir enviando si no contesta | ⬤⬤⬤⬤ | 37 | 1 d |
| 41 ✅ | [`feat-run-41`](../tasks/done/v4/feat-run-41.md) · Barra de estado con progreso/colores y log de ejecución depurado con estimación (v4.26.0) | GUI / Ejecución | Ver de un vistazo cuenta, avance, vía y tiempo restante | ⬤⬤○○ | 32 | 1 d |
| 43 ✅ | [`feat-run-43`](../tasks/done/v3/feat-run-43.md) · Carpetas sin referencia piden fecha; nada con media id pasa a G: sin permiso (v4.30.0) | GUI / Ejecución | Evitar carpetas movidas sin renombrar | ⬤⬤⬤○ | 34 | 1 d |
| 42 ✅ | [`feat-run-42`](../tasks/done/v3/feat-run-42.md) · Owner Id numérico, aviso de renombrado fallido, forzar nueva y renombrado selectivo (v4.29.0) | GUI / Ejecución | Evitar carpetas movidas sin renombrar | ⬤⬤○○ | 33 | 1 d |
| 41 ✅ | [`feat-uc2-29`](../tasks/done/v3/feat-uc2-29.md) · Mover varias carpetas a la vez (v4.28.0) | UC2 | `plan_move_folders` + menú contextual múltiple | ⬤○○○ | 40 | 0.2 d |
| 40 ✅ | [`feat-uc2-28`](../tasks/done/v3/feat-uc2-28.md) · Biblioteca completa recordada y carpetas existentes (v4.15.0) | UC2 | agregar carpetas ya existentes al catálogo | ⬤○○○ | 39 | 0.3 d |
| 39 ✅ | [`feat-uc2-27`](../tasks/done/v3/feat-uc2-27.md) · No repetir cuentas analizadas recientemente (v4.14.0) | UC2 | reutilizar análisis de las últimas 48 h | ⬤⬤○○ | 38 | 0.5 d |
| 41 ✅ | [`feat-gui-41`](../tasks/done/v4/feat-gui-41.md) · Unir cuentas repetidas del lote y username sin enlaces (v4.47.0) | GUI | Evitar el error al guardar y enlaces en el username | ⬤○○○ | 40 | 0,25 d |
| 40 ✅ | [`feat-gui-40`](../tasks/done/v4/feat-gui-40.md) · Tiempo estimado del lote en la tabla de cuentas (v4.45.0) | GUI | Saber cuánto tardará el lote al armarlo | ⬤○○○ | 41 | 0,25 d |
| 39 ✅ | [`feat-gui-39`](../tasks/done/v4/feat-gui-39.md) · Modo fácil: hover y un solo clic (v4.42.0) | GUI | Manejar la GUI más rápido | ⬤⬤⬤ | 20 | 0,5 d |
| 38 ✅ | [`feat-uc2-26`](../tasks/done/v3/feat-uc2-26.md) · Estado de las cuentas de una carpeta y mover (v4.13.0) | UC2 | comprobar existencia en Instagram y reorganizar | ⬤⬤⬤ | 13 | 1 d |
| 37 ✅ | [`feat-run-37`](../tasks/done/v3/feat-run-37.md) · Stories de 1-2 items (adjuntos tras las miniaturas) y Reiniciar lote (v4.11.0) | Descarga / Lotes | corrección + reinicio | ⬤⬤⬤ | 34 | 1 d |
| 36 ✅ | [`feat-run-36`](../tasks/feat-run-30.md) · Informe de ejecución, recomendaciones y purga de telemetría (v4.10.0) | Telemetría | calibrar con datos | ⬤⬤⬤ | 32 | 1 d |
| 35 ✅ | [`feat-run-35`](../tasks/feat-run-30.md) · Cola global de reintentos y tope de `NO_BOT_RESPONSE` (v4.9.0) | Orquestación | lotes sin bloqueos por reintentos | ⬤⬤⬤⬤ | 34 | 1 d |
| 34 ✅ | [`feat-run-34`](../tasks/feat-run-30.md) · Fin por conteo/descripción/silencio breve y plazos de primera respuesta por tipo (v4.8.0) | Orquestación | ~8-10 s menos por URL | ⬤⬤⬤⬤ | 33 | 1 d |
| 33 ✅ | [`feat-uc2-33`](../tasks/done/v4/feat-uc2-33.md) · Cuarentena de cuentas (v4.46.0) | UC2 | No perder lo descargado ni lo pendiente de una cuenta bloqueada | ⬤⬤⬤⬤ | 23 | 2 d |
| 32 ✅ | [`feat-uc2-32`](../tasks/done/v3/feat-uc2-32.md) · Alternar post/reel en Preview y «Move to…» más alta | UC2 | Botón de cambio en la modal Preview; picker 860 px | ⬤○○○ | 23 | 0.2 d |
| 31 ✅ | [`feat-gui-31`](../tasks/done/v4/feat-gui-31.md) · Avisos por bot de Telegram (Bot API) que suenan en el móvil (v4.24.0) | Notificaciones / GUI | Enterarte del fin de lote y errores sin mirar la app | ⬤○○○ | — | 0,5 d |
| 40 ✅ | [`feat-run-40`](../tasks/done/v4/feat-run-40.md) · Ejecutar, Parar y Renombrar cuentas desde el clic derecho, solo MAIN (v4.25.0) | Orquestación / GUI | Trabajar cuenta a cuenta sin lanzar el lote entero | ⬤⬤○○ | 34 | 1 d |
| 34 ✅ | [`feat-run-34`](../tasks/done/v4/feat-run-34.md) · Cálculo en vivo de duración y hora de fin en «Completar por http…» (v4.23.0) | Orquestación / GUI | Elegir cuántas URLs y qué espera según cuándo termina | ⬤○○○ | 32 | 0,2 d |
| 33 ✅ | [`feat-run-33`](../tasks/feat-run-30.md) · Pestaña «Ejecución»: ajustes `run.*` (GUI > `.env` > defecto) (v4.7.0) | GUI / Orquestación | Configurar la descarga sin tocar `.env` | ⬤⬤⬤○ | 32 | 1 d |
| 33 ✅ | [`feat-run-33`](../tasks/done/v4/feat-run-33.md) · «Sacar completadas…» de un lote parado a un lote POR RENOMBRAR; botón Cargar y botonera del modal de lotes (feat-gui-29/30, v4.22.0) | Orquestación / GUI | Renombrar o publicar lo ya descargado sin esperar al resto | ⬤⬤○○ | 32 | 0,5 d |
| 32 ✅ | [`feat-run-32`](../tasks/feat-run-30.md) · Telemetría: tablas de intentos/mensajes/esperas, `AttemptTrace` y observador (v4.6.0) | Orquestación | Medir dónde se va el tiempo | ⬤⬤⬤○ | 30 | 1 d |
| 31 ✅ | [`feat-run-31`](../tasks/feat-run-30.md) · Reels grandes (> 50 MB): descarga directa por el enlace del bot, nombre por `media_id` (v4.5.0) | Orquestación | Un fallo de > 30 min pasa a ~3 s | ⬤⬤○○ | 30 | 0,5 d |
| 30 ✅ | [`feat-run-30`](../tasks/feat-run-30.md) · Rendimiento: `cryptg` y eventos de Telegram (v4.4.0); descargas únicas/paralelas, carpeta propia y vigilante off (v4.4.1) ✅ | Orquestación | Reels ~4× más rápidos | ⬤⬤⬤○ | 29 | 1 d |
| 29 ✅ | [`feat-run-29`](../tasks/done/v4/feat-run-29.md) · Posts eliminados: comprobación anónima en Instagram tras «Media not found», sin reintentos si ya no existe; máx. 3 reintentos (v4.3.0) | Orquestación | No gastar reintentos en posts borrados | ⬤⬤○○ | 28 | 0,5 d |
| 28 ✅ | [`feat-run-28`](../tasks/done/v4/feat-run-28.md) · Nuevo orden de ejecución del lote: stories por prioridad, resto de menos a más URLs, stories con 2 reintentos (v4.2.0) | Orquestación | Las stories (que caducan) primero y las cuentas grandes al final | ⬤⬤○○ | 27 | 0,5 d |
| 31 ✅ | [`feat-run-31`](../tasks/done/v4/feat-run-31.md) · Descarga de respaldo por HTTP de posts/reels sin respuesta del bot, franja nocturna, detección de bot caído con URL de prueba y descarga manual desde Ver URLs… (v4.20.0) | Orquestación | El lote no se para cuando el bot no responde | ⬤⬤⬤○ | 29 | 2 d |
| 32 ✅ | [`feat-run-32`](../tasks/done/v4/feat-run-32.md) · «Completar por http…» en Cuentas del lote y modal «Ver URLs pendientes…» (v4.21.0) | Orquestación | Con el bot caído se completa una cuenta entera en un paso | ⬤⬤○○ | 31 | 0,5 d |
| 33 ✅ | [`feat-gui-33`](../tasks/done/v4/feat-gui-33.md) · Tabla de la modal de lotes ordenable, columna Tiempo Estimado y fecha `YYYY-MM-DD HH:MM.SS` (v4.36.0) | GUI | Ver cuánto falta de un lote | ⬤⬤○○ | 32 | 0,5 d |
| 34 ✅ | [`feat-gui-34`](../tasks/done/v4/feat-gui-34.md) · Sin doble clic para ejecutar un lote en la modal de lotes (v4.37.0) | GUI | Evitar ejecuciones accidentales | ⬤○○○ | 33 | 0,1 d |
| 38 ✅ | [`feat-gui-38`](../tasks/done/v4/feat-gui-38.md) · Agregar lo completado a un package ya publicado y «Actualizado» en Traer descargas (v4.41.0) | GUI | Menos packages: actualizar el mismo y que MAIN importe solo la diferencia | ⬤⬤⬤⬤ | 27 | 1,5 d |
| 37 ✅ | [`feat-gui-37`](../tasks/done/v4/feat-gui-37.md) · Completar por bot, Parar ejecución cuenta y estado por URL en la barra (v4.40.0) | GUI | Reintentar por bot las URLs fallidas de una cuenta y poder pararlo | ⬤⬤⬤○ | 26 | 1 d |
| 36 ✅ | [`feat-gui-36`](../tasks/done/v4/feat-gui-36.md) · Traer descargas: botón Renombrar tras importar, «Solo nuevos» y Limpiar importados (v4.39.0) | GUI | Renombrar sin salir del flujo y listado de paquetes sin ruido | ⬤⬤○○ | 26 | 0,5 d |
| 35 ✅ | [`feat-gui-35`](../tasks/done/v4/feat-gui-35.md) · Run status más grande, total de URLs del lote y botón Normalizar (v4.38.0) | GUI | Ver todos los botones y el total de URLs | ⬤○○○ | 34 | 0,2 d |
| 28 ✅ | [`feat-gui-28`](../tasks/done/v4/feat-gui-28.md) · Pegar URLs deja salto de línea; «Abrir en Chrome» (menú y doble clic) en Cuentas del lote (v4.19.0) | GUI | Menos pasos al pegar y abrir perfiles | ⬤○○○ | 27 | 0,2 d |
| 27 ✅ | [`feat-gui-27`](../tasks/done/v4/feat-gui-27.md) · Casillas Deleted/Inactive, sin etiqueta URLs, nombre de lote y OwnerId más estrechos (v4.1.0) | GUI | Interfaz más limpia | ⬤○○○ | 26 | 0,2 d |
| 26 ✅ | [`feat-gui-26`](../tasks/done/v4/feat-gui-26.md) · Iconos nuevos, botón único Ejecutar/Pausar, Pull en la botonera y Copiar junto a Pegar (v4.0.0) | GUI | Botonera más clara | ⬤⬤○○ | 25 | 0,5 d |
| 25 ✅ | [`feat-uc2-25`](../tasks/done/v3/feat-uc2-25.md) · Cuentas privadas, OwnerId en el editor, aviso sin G:, ficha copiable, menú reorganizado y mejoras pequeñas (incremental) | UC2 | Menos fricción diaria en editor y catálogo | ⬤⬤○○ | 24 | 1 d |
| 21 ✅ | [`feat-uc2-21`](../tasks/done/v3/feat-uc2-21.md) · Gestión de lotes en la modal (detalle de cuentas, nuevo, mover, borrar, recuperar) y retirada de las colas de la GUI (incremental) | UC2 | Organizar lotes guardados sin decidir de antemano cuántas cuentas llevan | ⬤⬤○○ | 20 | 1 d |
| 20 ✅ | [`feat-uc2-20`](../tasks/done/v3/feat-uc2-20.md) · Buscar en el catálogo por Owner ID, también archivadas/eliminadas (incremental) | UC2 | Localizar una cuenta a partir del ID de la página de Instagram | ⬤○○○ | 19 | 0,5 d |
| 19 ✅ | [`feat-uc2-19`](../tasks/done/v3/feat-uc2-19.md) · Mover cuentas sin empezar a un nuevo lote GUARDADO con nombre elegido (incremental) | UC2 | Como la pausa, pero con nombre propio / sugerido del padre | ⬤○○○ | 18 | 0,5 d |
| 18 ✅ | [`feat-uc2-18`](../tasks/done/v3/feat-uc2-18.md) · Pausar cuentas sin empezar de un lote (mover a lote GUARDADO `_PAUSA`) (incremental) | UC2 | Terminar el lote sin las cuentas enormes y dejarlas para después | ⬤⬤○○ | 17 | 1 d |
| 17 ✅ | [`feat-uc2-17`](../tasks/done/v3/feat-uc2-17.md) · Pausa/reanudación de lotes sueltos y Ejecutar tras Detener (incremental) | UC2 | Corrige «No hay cola en ejecución» y «Batch name already exists» | ⬤○○○ | 16 | 0,5 d |
| 15 ✅ | [`feat-uc2-15`](../tasks/done/v3/feat-uc2-15.md) · El estado también sigue a las carpetas `-Inactive` (incremental) | UC2 | Mover a `-Inactive` marca Inactiva; salir restaura | ⬤⬤○○ | 14 | 0.5 d |
| 14 ✅ | [`feat-uc2-14`](../tasks/done/v3/feat-uc2-14.md) · Estado según carpeta `-Deleted`, color único de eliminadas y ventanas centradas (incremental) | UC2 | El estado sigue a la carpeta; ventanas en el centro del monitor | ⬤⬤○○ | 13 | 1 d |
| 31 ✅ | [`feat-uc2-31`](../tasks/done/v3/feat-uc2-31.md) · Modos de carpetas -Deleted / -Inactive en el catálogo | UC2 | Menú «Carpetas» con modos Solo Deleted / Solo Inactive / ambas | ⬤○○○ | 23 | 0.5 d |
| 30 ✅ | [`feat-uc2-30`](../tasks/done/v3/feat-uc2-30.md) · Preview del último post/reel de una cuenta | UC2 | Modal con foto/vídeo, fecha copiable y carpeta contenedora | ⬤○○○ | — | 0.5 d |
| 13 ✅ | [`feat-uc2-13`](../tasks/done/v3/feat-uc2-13.md) · Mover con sugerencias, búsqueda, nueva carpeta y multiselección (incremental) | UC2 | Selector de destino con sugerencias inversas; mover varias cuentas | ⬤⬤○○ | 12 | 1 d |
| 12 ✅ | [`feat-uc2-12`](../tasks/done/v3/feat-uc2-12.md) · Catálogo avanzado | UC2 (fase 2) | Eliminar con cuarentena, fusionar, ficha editable, arrastrar y soltar | ⬤⬤⬤⬤ | **4**, **3**; rec.: 7, 8 | 8–10 d |

Total orientativo: **59–76 días de desarrollo** (no incluye las pruebas manuales sobre datos reales, que conviene hacer feat a feat). Es una estimación gruesa para decidir orden, no un compromiso.

## 3. Dependencias

```mermaid
flowchart TD
    F1[1 · Auditoría] -.-> F3
    F2[2 · Traer descargas] -.-> F6
    F3[3 · Unificar catálogo] -.-> F4
    F3 ==> F7
    F3 ==> F8
    F3 ==> F9
    F3 ==> F10
    F3 ==> F12
    F4[4 · Motor disco] ==> F5[5 · Eliminada]
    F4 ==> F7[7 · Renombrada]
    F4 ==> F11
    F4 ==> F12[12 · Catálogo avanzado]
    F4 -.-> F8[8 · Sync incremental]
    F4 -.-> F9[9 · Renombrado integrado]
    F6[6 · Instancia 24/7]
    F9 ==> F10[10 · Renombrar sin G:]
    F8 -.-> F10
    F10 ==> F11[11 · Almacén + volcado]
    F9 ==> F11
    F7 -.-> F12
    F8 -.-> F12
```

Leyenda: flecha gruesa = dependencia dura · flecha punteada = recomendada.

## 4. Fases y puntos de decisión

### Fase A — Ver y simplificar (feats 1–2) · sin riesgo para los datos
Objetivo: medir el problema y quitar el paso manual más tedioso.
- Entregable: informe de discrepancias reales y botón «Traer descargas».
- **Punto de decisión A:** con el informe, confirmar o corregir las suposiciones **Q3, Q1, Q2** de `v3-status.md` (¿los 69 grupos son renombrados?, ¿`DELETED` ≠ `DISABLED`?, ¿destino plano?).

### Fase B — Una sola fuente de verdad y escritura segura (feats 3–5)
Objetivo: `bdapp` conoce toda la biblioteca y la app sabe modificar el disco con garantías.
- Entregable: catálogo completo, mover/renombrar carpetas, «cuenta eliminada» en un gesto.
- **Punto de decisión B:** probar `feat-uc2-4` solo sobre `10.TEMP` y una copia pequeña antes de usarlo en `FAVORITES`. Si el diario/deshacer no convence, **parar aquí**: las fases siguientes dependen de él.

### Fase C — Dos instancias (feat 6)
Objetivo: eliminar el viaje por escritorio remoto.
- Puede adelantarse a la Fase B si el dolor mayor es M1 (solo depende, de forma recomendada, del feat 2).
- **Punto de decisión C:** Q4 (versiones iguales en las dos instancias) y Q5 (¿`inst1` ve G:?).

### Fase D — Problema 1 completo y sincronización barata (feats 7–8)
Objetivo: cuentas renombradas resueltas en la app y fin de `sc1` como proceso manual.
- **Punto de decisión D:** con `feat-uc3-8` funcionando 2–3 semanas, dejar de ejecutar `sc1` (conservar `generatedirmap.py` como respaldo).

### Fase E — Renombrado dentro de la app, con y sin disco (feats 9–11)
Objetivo: `sc2` deja de ser necesario y G: solo se conecta para volcar.
- Orden estricto: 9 → 10 → 11.
- **Punto de decisión E1 (tras 9):** modo `renaming.engine = integrated` en paralelo con `legacy_sc2` durante varios lotes reales; comparar resultados.
- **Punto de decisión E2 (tras 10):** si el índice se mantiene fresco en la práctica (la verificación no muestra deriva) → se autoriza el almacén.

### Fase F — Pulido (feat 12)
Objetivo: catálogo completo (eliminar, fusionar, ficha, DnD). Se puede entregar en tres partes (12a/12b/12c).

## 5. Caminos cortos según prioridad

| Si lo que más te duele es… | Camino mínimo | Qué quedas teniendo |
|---|---|---|
| Copiar a mano entre instancias | 2 → 6 | Entrega automática y resultados reales de `inst1` |
| Cuentas eliminadas/renombradas | 3 → 4 → 5 → 7 (+1 para ver los candidatos) | Problema 1 completo |
| Releer el disco / sincronizar | 3 → 8 | Sincronización incremental |
| Renombrar sin G: | 3 → 9 → 10 (+4 para mover con seguridad) | Renombrado offline con movimiento pendiente |
| Dejar G: desconectada | 3 → 4 → 9 → 10 → 11 | Flujo completo con almacén y volcado |

## 6. Retirada gradual de los scripts (solo cuando se hayan validado)

| Cuándo | Qué se retira / apaga | Condición |
|---|---|---|
| Tras feat 8 + 2–3 semanas de uso | Dejar de ejecutar `sc1` (`--lite`, `--update`, `--complete`) | Auditoría (`feat-uc3-1`) sin discrepancias nuevas tras varios lotes |
| Tras feat 9 + varios lotes reales | `renaming.engine = integrated` por defecto; `legacy_sc2` queda como opción | Paridad validada (E1) |
| Tras feat 3 (importación validada) | Archivar `accounts_complete.sqlite` y `accounts_lite.sqlite` como respaldo; ya no se leen salvo por `sc2`/espejo transitorios | Informe de importación sin incidencias graves; cifras de `bdapp` = cifras de complete |
| Tras feat 10 | Verificar el índice con el disco | «Verificar índice» sin deriva relevante |
| Tras feat 9 + 10 | Apagar `compat.lite.enabled`; archivar `accounts_lite.sqlite`; quitar `stories.accounts_db_path` | Ningún consumidor lee lite (story inbox ya usa `bdapp`) |
| Final | Quitar `MANUAL_RENAME_SCRIPT`, `POST_PROCESS_COMMAND` y `orchestration/post_processing.py` si no se usan; actualizar `CLAUDE.md` | Todo lo anterior hecho |

Los directorios `GenerateDirMap` y `ManualRenameFiles` **no se borran**: se archivan como referencia (están bajo `D:\Archivos\Scripts\IG`).

## 7. Reglas transversales para cada feat

1. **Copia de seguridad antes de migrar:** al arrancar con una migración pendiente, copiar `orchestrator_gui.sqlite` a `data/bkp/orchestrator_gui_<fecha>_<user_version>.sqlite` con la API de backup de SQLite (la BD pesa ~9 MB; con el índice, ~60–90 MB). Se implementa en `feat-uc1-3` (primera migración). Aunque los lotes sean prescindibles, el catálogo (favoritos, estados, ids, fechas) no lo es.
2. **Paso 0 del feat 3:** con G: conectada, `generatedirmap.py --lite` y `--update` (o `--complete`) para dejar `accounts_complete` al día antes de importar. Es la última vez que se usa `sc1`.
2. **Interruptores de reversa** en `app_settings`: `compat.lite.enabled`, `renaming.engine`, `library.scan.*`. Cada feat nuevo tiene un modo «antiguo» hasta ser validado.
3. **Nunca operar sobre datos reales primero:** probar con `10.TEMP` (2 cuentas) o con copias de 1–2 cuentas pequeñas; las operaciones destructivas empiezan siempre en vista previa.
4. **Pruebas:** cada feat añade tests unitarios (SQLite temporal, árboles en `tmp_path`, sin Telegram ni G: reales). Los feats 9–11 añaden pruebas de **paridad** contra `sc2`.
5. **Convenciones del repo (`CLAUDE.md`/`AGENTS.md`):** una tarea cada vez; `CHANGELOG.md` con versión/fecha/ficheros/pruebas; `MODULE.md` por paquete nuevo; **al terminar cada feat, mover su `docs/feat-*.md` a `tasks/done/v3/`** (y actualizar los enlaces de este plan); **añadir su sección a `docs/tutorial-v3.md`** (dónde está la opción, qué hace cada botón/campo, qué rellenar y cómo probarla); commit con prefijo `feat:`/`fix:`.
6. **Versionado:** cada feat = un minor `v3.x.0` en el **orden en que se ejecuten** (el primero que se implemente será `v3.1.0`), con parches `v3.x.y` para arreglos.
7. **Rama:** `v3/integration` es la rama base; una rama corta por feat (`v3/feat-uc3-1`…) que se fusiona al terminar y probar.
8. **Datos de dos instancias:** el esquema de `bdapp` debe ser idéntico en `pc1` e `inst1`; desplegar el mismo código en ambas antes de usar el intercambio (`feat-uc4-6` lo valida con `min_reader_version`).

## 8. Proceso manual que sigues mientras tanto

| Hasta que exista… | Sigue haciendo |
|---|---|
| Feat 2 | Copiar `tmp → Telegram_Desktop` |
| Feat 6 | Usar «Ejecutado en otra instancia» (sabiendo que marca `FAILED_FINAL`) |
| Feat 5 / 7 | Mover/renombrar a mano y editar `lite` + `complete` (la auditoría del feat 1 ayuda a encontrarlo) |
| Feat 8 | `sc1 --lite` + `--update` cuando haga falta |
| Feat 9 | Renombrar con `sc2` y G: conectada |

## 9. Decisiones pendientes que condicionan el orden

| ID | Pregunta | Afecta a | Si no se decide… |
|---|---|---|---|
| Q1 | ¿`DELETED` distinto de `DISABLED`? | feat 5 | Se implementa con ambos (propuesta) |
| Q2 | ¿Destino de eliminadas plano o con grupo? | feat 5 | Plano, como ya está `09.DELETED` |
| Q3 | ¿Qué son los 69 grupos de `ownerId` repetido? | feat 7 | Lo responde el informe del feat 1 |
| Q4 | ¿Misma versión en las dos instancias? | feat 6 | Se exige vía `min_reader_version` |
| Q5 | ¿`inst1` ve G:? | feats 6, 10, 11 | Se asume que no |
| Q6 | Ruta del almacén (UC6) | feat 11 | `D:\Archivos\IG\Procesadas`, editable |
| Q7 | ¿Se puede modificar `sc2` ya? | feat 2 | No es necesario (el feat 2 mueve a la carpeta de trabajo) |
| Q8 | ¿Conservar `compareProcess`? | backlog | Aparcado |
| Q9 | Cambio de `ownerId` y nombres ya escritos | feat 12 | Solo aviso, no renombra ficheros |

## 10. Siguiente paso recomendado

Empezar por **`feat-uc3-1`** (1–2 días, no escribe nada) y **`feat-uc4-2`** (2–3 días). Con el informe del primero se revisa este plan antes de entrar en la Fase B.
