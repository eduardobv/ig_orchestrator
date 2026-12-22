# Spike visor multimedia · Parte 2: FUNCIONAL

Fecha: 2026-12-20 · Base: v5.22.0 · **Aprobado para implementar (2026-12-20):** visual y orden de fases. El diseño visual de referencia es `spike_media_viewer_visual.md` y el prototipo.

## 1. Contexto de uso

- PC1 tiene la biblioteca `G:` y es donde se revisa. `inst1` (servidor tipo nube, sin `G:`) ejecuta lotes sin supervisión; la meta es que también escanee y descargue, y que PC1 traiga archivos y lotes para verlos y depurarlos **antes** de renombrar o tratar.
- El visor solo se necesita en PC1.
- Uso principal: revisar `Telegram_Desktop` mientras corre el scan/lote y borrar lo que no muestra a la modelo.
- Mover ficheros sueltos entre carpetas no será habitual; si se vuelve frecuente, feat propio. Lo habitual es mover carpetas entre contenedoras.

## 2. Estado y carpeta

Regla pedida: toda cuenta dentro de una carpeta `-Inactive` está marcada Inactiva, además de las marcadas fuera; y toda cuenta dentro de una carpeta `-Deleted` está marcada Eliminada. Situación medida (cuentas con ruta):

| | Marcadas y en carpeta | En carpeta sin marcar | Marcadas fuera de carpeta |
|---|---|---|---|
| Inactivas | 55 | 23 (19 Archivada, 4 Activa) | 1 |
| Eliminadas | 364 | 366 (350 Archivada, 16 Oculta) | 0 |

- La app solo cambia el estado al mover **desde la app** (`account_lifecycle`), por eso hay desfase.
- Solución: corrección inicial con vista previa (y SQL en `inst_sync/sql/` para `inst1`), y que la sincronización con el disco mantenga la regla.
- La agrupación **Inactivas** muestra la unión (hoy 79).
- La agrupación **Deleted** igual: estado Eliminada o carpeta `09.DELETED` / `…-Deleted` (hoy 730). Las 364 con estado Eliminada tienen `deleted_at` y conservan carpeta en disco: **el visor debe cargar también las cuentas con `deleted_at`**.
- Verificar antes: qué efecto tiene pasar 19 cuentas Archivada a Inactiva (visibilidad en el catálogo, escaneo y lotes).

## 3. Borrado sin alterar el escaneo

### 3.1 Qué pasa hoy al borrar a mano
| Caso | Efecto |
|---|---|
| Se borra el último post/reel antes de llegar a la biblioteca | El corte del escaneo (media id máximo del índice) no avanza: se vuelve a descargar |
| Cuenta privada: se borra lo bajado por Chrome antes de crear el lote | `record_chrome_downloads` no encuentra el archivo, deja la URL pendiente y se baja por HTTP |
| Story bajada por Chrome | El script recuerda las descargadas: no vuelve salvo «Forzar» |
| Story pedida al bot en otro lote mientras sigue publicada | Puede volver a llegar |

### 3.2 Memoria de descartados
- Tabla `media_discarded`: **username** (no el id local, para que viaje entre instancias), tipo, media id, nombre original, origen, fecha, instancia.
- Para escaneo e importación un descartado **cuenta como presente** (corte, `known_recent_ids`, «ya en disco», descargas de Chrome).
- Si vuelve a llegar, va directo a la papelera y se anota.
- Restaurar borra la marca. Vaciar la papelera la conserva.
- Solo funciona si el nombre contiene el media id; en los demás, avisar antes de borrar.

### 3.3 Papelera
- `C:\Users\eduba\Downloads\DW\.papelera_visor` (aprobada). Para ficheros de `G:`, una zona en el mismo disco (`.trash\files\`).
- Restaurar uno o varios; **Vaciar** con tamaño visible y una confirmación. Nunca borra sola.

### 3.4 Carpetas vacías
- Tras eliminar o mover: borrar `story`/`reels`/`highlights` vacía y, si la carpeta de la cuenta queda vacía, también. Nunca raíces ni contenedoras.
- **Residuales (confirmado):** `Thumbs.db`, `desktop.ini`, `.DS_Store` y `._*` no son elementos: no se listan y una carpeta que solo los tenga cuenta como vacía. Cualquier otro fichero (incluidas descargas a medias) la mantiene.
- Se borran solo esos residuales y después `rmdir`; nunca borrado recursivo.
- Deshacer y restaurar recrean las carpetas.
- **Ficha del catálogo (confirmado):** si la carpeta de una cuenta se elimina, su ficha se elimina también. Será poco frecuente: lo normal es en Descargas, que **no forma parte del catálogo** (carpeta de paso entre escaneo, lote, renombrado y traslado a `G:`).
  - No confundir con el estado **Eliminada** (`DELETED` + `deleted_at`), que conserva carpeta y ficha. Verificar qué borra hoy el catálogo (historial, `media_index`) antes de implementar.
  - Los descartados (§3.2) van por username: sobreviven a la ficha.
  - Deshacer y restaurar recuperan la ficha.
- La regla vale también al **mover** (confirmado).
- La carpeta contenedora o de persona que se queda sin cuentas **se conserva**; el usuario la borra a mano (confirmado).

### 3.5 No estorbar a la ejecución
- Leer imágenes enteras y cerrar; soltar el vídeo al cambiar.
- No borrar ficheros a medio descargar; la raíz de `Telegram_Desktop` es de solo lectura durante una ejecución.
- Refresco en vivo (`watchdog`) sin perder posición ni selección.
- Verificar: cuenta que se queda sin ficheros antes de renombrar (sobre todo nueva), y vídeo abierto cuando la app quiere moverlo.

## 4. Ficheros

- **Renombrar** y **cambiar extensión** (p. ej. `.webp`, `.jfif` → `.jpeg`; `.mov` → `.mp4`): opción puntual, por fichero o selección.
  - Cambiar la extensión no convierte el contenido. Ofrecer además **Convertir** (imagen con pillow; `.mov` a `.mp4` con ffmpeg, sin recodificar cuando se pueda).
  - El renombrador solo admite `jpg`, `jpeg`, `mp4`: este cambio permite que esos ficheros entren.
  - Avisar si el nombre deja de cumplir `{id}.ext` (descargas) o `AAAA-MM-DD HH.MM.SS id_owner.ext` (biblioteca).
- **Mover ficheros** y **nueva carpeta:** disponibles, sin optimizarlos.
- Nunca sobrescribir: sufijo u omitir.
- En la biblioteca, actualizar `media_index`, contadores y último contenido tras cada operación.
- `fs_operations` solo entiende carpetas de la biblioteca: hay que añadir operaciones de fichero y la raíz, para poder deshacer.

## 5. Carpetas y cuentas

Mover y arrastrar con vista previa y deshacer usando `FsOperationService` (existe). Crear carpeta, marcas, estado, ficha, cuarentena y eliminadas reutilizan sus servicios actuales; el visor no duplica lógica.

## 6. Vistas agregadas y duplicados

Objetivo del usuario: depurar, eliminar y optimizar el contenido de `G:`.

### 6.1 «Mostrar solo…»
Comportamiento en la parte visual, §4.7. En el producto:
- Recorrido en hilo, por tandas y cancelable. Hasta ~400.000 elementos: el modelo no puede rehacerse entero en cada borrado (en el prototipo cuesta 1 s en el caso extremo).
- Valorar listar desde `media_index` en vez de recorrer el disco (verificar antes si cubre story y highlights y si está al día).

### 6.2 Duplicados
| Criterio | Coste | Observaciones |
|---|---|---|
| Mismo media id | Nulo (sale del nombre) | No ve ficheros sin media id en el nombre ni resubidas (id distinto) |
| Mismo tamaño y extensión | Nulo | Da falsos positivos (9 grupos frente a 7 reales en la muestra) |
| Contenido idéntico (SHA) | Alto: 508 s en todas las storys | Fiable. Primero tamaño, luego 64 KB, luego completo. **Guardar los hashes** (ruta, tamaño, mtime, hash) para no repetir |
| Parecido visual (recomprimido, redimensionado) | Alto, sin medir | No prototipado. Hash perceptual de imagen y de fotogramas; puede requerir dependencia. Feat aparte |

- Nunca borrar automáticamente: se propone qué sobra y el usuario confirma. Propuesta de cuál se queda: el mayor; a igualdad, el más antiguo.
- **Grupos entre cuentas distintas (confirmado):** no se marcan solos; los elige el usuario (pueden ser dos cuentas de la misma persona).
- Muchos grupos cruzan cuentas (420 de 1.119): mostrar siempre la cuenta y la ruta de cada uno.
- Relación con los descartados (§3.2): si el que se queda tiene el **mismo** media id, no registrar descarte; si el borrado tiene un id **distinto**, sí, o el escaneo volverá a bajarlo.

## 7. PC1 ↔ inst1

- Hoy: `inst1` publica un paquete y PC1 lo trae e importa antes de renombrar. El visor debe poder revisar ese contenido (confirmar en qué carpeta queda).
- Futuro (feat aparte): escaneo en `inst1`.
- Los descartes hechos en PC1 tienen que **volver a `inst1`**, o sus escaneos descargarán lo borrado. Se puede publicar junto al intercambio existente. No diseñado.
- `inst1` no tiene `G:`: su corte depende de su índice y de los descartados recibidos.

### 7.1 Diseño aprobado de F5 (2026-12-22)

- PC1 deja en la carpeta compartida `discards_<instancia>.json` con la **lista completa** de sus descartes vigentes; quien la lee sustituye lo recibido de esa instancia. Restaurar = desaparece de la lista. Más antigua que la aplicada: se ignora; ausente o corrupta: no se toca nada. Sin cambio de esquema ni SQL.
- Solo PC1 → `inst1`.
- Cada marca lleva username actual, anteriores e id de Instagram; mismo nombre con otro id no se asigna; no se crean cuentas.
- No se envían las de media id que PC1 aún tiene en esa cuenta; una marca recibida solo actúa en la carpeta de esa cuenta.
- **Las marcas recibidas no mueven el corte** del escaneo (sustituye lo dicho arriba): se filtran por id.
- Manual en *Lote ▸ Intercambio y almacén ▸ Descartes entre instancias…*; automático en PC1 (abrir la app, *Traer carpetas*, cerrar el visor) y en `inst1` (abrir la app, antes de ejecutar un lote y de preparar un escaneo).

## 8. Técnica

- PySide6 en proceso propio, lanzado desde la GUI (`gui/`); la lógica sin interfaz en un paquete nuevo (`media_viewer/`) con tests.
- Añade dependencia a `requirements.txt`. El código se espeja a `inst1` aunque allí no se use: decidir si la dependencia es opcional para no obligar a instalarla.
- Menús: *Catálogo* (clic derecho *Carpeta ▸ Abrir visor*), clic derecho de carpeta y de cuentas del lote, **Ver → Visor multimedia…** y botón de barra.

## 9. Fases

| Fase | Contenido |
|---|---|
| F0 | Corrección de estados según carpeta (independiente del visor) |
| F1 | Revisar `Telegram_Desktop`: borrar, papelera, restaurar, carpetas vacías, «Mostrar solo», descartados en el escaneo |
| F2 | Biblioteca: árbol, Favs, Inactivas, Deleted, búsqueda, «Mostrar solo» sobre carpetas seleccionadas, entradas de menú, **borrar en la biblioteca** (papelera en el mismo disco, índice y contadores) |
| F2b | Duplicados: media id, tamaño y contenido (con hashes guardados). Necesita el borrado en la biblioteca |
| F3 | Mover carpetas y cuentas |
| F4 | Renombrar, extensión, convertir, mover ficheros |
| F5 | Descartes entre instancias |
| Más adelante | Modo clasificar, parecido visual, ficheros de otro owner id, comparar cuentas, espacio |

**Orden aprobado (2026-12-20):** F0 → F1 → F2 → F2b → F3 → F4 → F5.

Cómo trabajar cada fase: un feat cada vez (una fase grande como F1 o F2 se parte en varios), con tests, cerrado con la skill `cerrar-cambio`; al terminar se anota aquí en §12 y se espera al usuario antes de seguir.

## 10. Preguntas abiertas (decidir antes de implementar)

Ninguna por ahora.

## 11. Confirmado

1. Las 366 cuentas en carpetas `-Deleted` sin marcar **también se marcan como Eliminadas** (2026-12-20). Entra en F0, con la misma vista previa; antes, verificar qué efecto tiene en las 350 Archivada y 16 Oculta (catálogo, escaneo y lotes). No ejecutado todavía.
2. Carpetas vacías (2026-12-20): se elimina la ficha de la cuenta junto con su carpeta; la regla aplica también al mover; las carpetas contenedoras y de persona se conservan.
3. Los ficheros residuales del sistema cuentan como carpeta vacía; los duplicados entre cuentas distintas no se marcan solos (2026-12-20).
4. Visor aprobado y orden de fases aprobado (2026-12-20).

## 12. Avance

| Fase | Estado |
|---|---|
| F0 | Implementada en v5.23.0 (feat-uc2-34, 2026-12-20). Recuento: 350 Archivada + 16 Oculta → Eliminada; 19 Archivada + 4 Activa → Inactiva. Aplicada en la base real de PC1 (2026-12-20, desde la app). Falta `inst1` |
| F1 | **Completa** (2026-12-20), partida en 4 feats (reparto aprobado el 2026-12-20). **1. `feat-gui-70`** visor de Descargas, solo lectura: hecho (v5.24.0). **2. `feat-uc2-35`** borrar, papelera, restaurar, carpetas vacías y anotar en `media_discarded`: hecho (v5.25.0; la ficha del catálogo no aplica a Descargas). **3. `feat-uc2-36`** descartados en el escaneo, importación y llegadas: hecho (v5.26.0). **4. `feat-gui-71`** «Mostrar solo»: hecho (v5.27.0) |
| F2 | **Completa**, 5 feats (reparto aprobado el 2026-12-20). **1. `feat-gui-72`** biblioteca en el árbol, solo lectura: hecho (v5.28.0). **2. `feat-gui-73`** Favs, Inactivas, Deleted, filtro de carpetas, «Mostrar solo» en la biblioteca y lista que escala: hecho (v5.29.0). **3. `feat-gui-74`** menús y clic derecho para abrir el visor: hecho (v5.30.0). **4. `feat-uc2-37`** borrar ficheros en la biblioteca (papelera `.trash\\files`, índice, contadores, descartes): hecho (v5.31.0). **5. `feat-uc2-38`** carpetas vacías y ficha (la ficha solo se borra si la cuenta no está en lotes, decidido el 2026-12-20): hecho (v5.32.0) |
| F2b | **Completa**, 3 feats (reparto aprobado el 2026-12-20). **1. `feat-uc2-39`** buscar por media id y por tamaño y extensión, solo lectura: hecho (v5.33.0). **2. `feat-uc2-40`** marcar sobrantes y borrar (sin «Marcar sobrantes» en tamaño y extensión): hecho (v5.34.0). **3. `feat-uc2-41`** contenido idéntico, con hashes en `data/media_hashes.sqlite`: hecho (v5.35.0) |
| F3 | **Completa**, 4 feats (reparto aprobado el 2026-12-20). **1. `feat-uc2-42`** base común (vista previa, guardas, deshacer) y «Nueva carpeta…»: hecho (v5.36.0). **2. `feat-uc2-43`** «Mover a…» una cuenta o carpeta: hecho (v5.37.0). **3. `feat-uc2-44`** mover varias: hecho (v5.38.0). **4. `feat-gui-75`** arrastrar y soltar sobre el árbol: hecho (v5.39.0; sin probar con el ratón real) |
| F4 | **Completa**, 4 feats (reparto, orden y diario propio aprobados el 2026-12-22). **1. `feat-uc2-45`** renombrar y cambiar extensión de un fichero: hecho (v5.41.0). **2. `feat-uc2-46`** sobre una selección, con patrón: hecho (v5.42.0). **3. `feat-uc2-47`** convertir (pillow, ffmpeg): hecho (v5.43.0). **4. `feat-uc2-48`** mover ficheros: hecho (v5.44.0) |
| F5 | **Completa**, 3 feats (diseño y reparto aprobados el 2026-12-22). **1. `feat-uc4-9`** filtrar descartados al traer e importar, y no anotar en Descargas si queda copia: hecho (v5.45.0). **2. `feat-uc4-10`** enviar de PC1 y aplicar en `inst1` a mano: hecho (v5.46.0; sin probar con `inst1`). **3. `feat-uc4-11`** automático: hecho (v5.47.0; sin probar con `inst1`) |

### Notas para F2b (2026-12-20, tras cerrar F2 en v5.32.0)

- **Base ya hecha:** borrar en la biblioteca es `media_viewer/library_trash.py` (`LibraryTrash`: `plan` → confirmación → `delete` → `restore`), con índice por `ui/reindex.py` y carpetas vacías y ficha por `library/prune.py`. Los duplicados deben borrar por ahí, sin otra vía.
- **Descartes:** `LibraryTrash._keep_discards` ya no anota si queda otra copia del mismo media id **en la misma cuenta**. Revisar el caso de 6.2 entre cuentas distintas.
- **Escala:** ~551.000 posts y ~157.000 storys; listar toda la biblioteca tarda decenas de segundos y ocupa ~1,1 GB. Trabajar en hilos, por tandas y cancelable. `media_index` está incompleto y no guarda nombre ni tamaño: hay que leer del disco.
- **Probar** sobre copias de cuentas y de la base (`python -m ig_orchestrator.media_viewer` admite `--library`); las rutas de una carpeta temporal larga superan el límite de Windows con nombres largos.
- **Sin probar en real:** borrado de ficheros y carpetas en `G:` (v5.31.0 y v5.32.0).
- **Pendiente de otras fases:** F0 en `inst1`.
