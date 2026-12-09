# Contexto de la carpeta `userscript/`

## Alcance
- El único archivo relevante aquí es **`tampermonkey-save-url.js`**. Todo trabajo se hace sobre ese archivo, aunque el prompt no lo mencione.
- Ignorar los demás archivos de la carpeta (`tampermonkey-Instagram-Download-Button.js`, `tampermonkey-alternative.js`, `tampermonkey-carousel.js`, `tampermonkey-reelscover.js`, `tapermonkey.js`, `html_posts.html`): son antiguos/no se usan.
- Esta carpeta pertenece al repo del orquestador (antes vivía en `ManualRenameFiles/script`, ya abandonado). El script se mantiene **aquí**; el job (`ig-scan-job/1`) y el resultado (`ig-scan-result/1`) los define `src/ig_orchestrator/chrome_scan/MODULE.md`.
- Las tareas de runner/escaneo siguen `tasks/spikes/prompts_chrome_batch_automation.md`.

## Qué es el script
Userscript de Tampermonkey (`@match` instagram.com y sssinstagram.com, `@grant GM_download` + `unsafeWindow`; `@connect` a cdninstagram.com/fbcdn.net) para facilitar la captura y copiado de URLs de Instagram. Es una IIFE única con:
- Captura/almacenamiento de URLs de reels/posts (localStorage, claves `instagram_urls`, sesión por pestaña, posición del popup).
- Tres botoneras flotantes (ver abajo), creadas con `crearBoton` / `crearFila`.
- Escaneo de posts del perfil (`profilePostUrls`) para "Get URLs".
- Flujo Story: abre sssinstagram.com y rellena el input vía hash `#tm-story=`.
- Username: se captura al cargar la página (`usernameGuardado`); `obtenerUsername()` usa primero el de la URL actual y, si no hay, el guardado.

## Reglas de trabajo
1. Commits, versión y tag: reglas del `CLAUDE.md` raíz (feat/fix + skill `cerrar-cambio`); nunca push. Al subir `@version` del script, mantenla coherente con el CHANGELOG del repo.
2. Modificar siempre `tampermonkey-save-url.js`; mantener el estilo existente (funciones en español, `const`/arrow functions, UI con `crearBoton`).
3. Al cambiar comportamiento visible, subir `@version` del header y, si aplica, `@description`.
4. Registrar cada cambio en "Historial de cambios" (una línea por mejora).
5. No se puede ejecutar el script en Chrome aquí; valida `node --check userscript/tampermonkey-save-url.js` y `node userscript/tests/test_pure_core.js`. La lógica sin DOM va **dentro de los marcadores `PURE-CORE`** (sin `document`/`GM_*`) y se prueba ahí.
6. Si hay dudas (iconos, ubicación de botones, comportamiento), **preguntar antes de implementar**; no asumir.
7. Al añadir/mover/quitar un botón, actualizar la tabla de ubicación de abajo.

## Botoneras y condiciones

| Botonera | Ubicación | Crece hacia | Contenido | Restricciones |
|---|---|---|---|---|
| **A** (`#tm-top-right-controls`) | Esquina superior derecha | **Solo abajo** (nunca a los lados ni arriba) | Botones con texto (columna) | Los botones nuevos se añaden siempre debajo |
| **B** (`#tm-url-controls`) | Esquina inferior derecha | Filas hacia arriba/abajo del panel | Solo **iconos**, nunca texto | **Máximo 4 botones por fila** |
| **C** (`#tm-floating-controls`) | Flotante sobre el botón "Siguiente" de Instagram al abrir un post | **Solo arriba** (anclada por `bottom`) | Solo **iconos**, nunca texto | Aparece/desaparece junto con el botón "Siguiente" de Instagram |

## Tabla de ubicación de botones
(Para moverlos: modificar esta tabla y pasarla; el orden de izquierda→derecha / arriba→abajo es el de la tabla.)

### Botonera A — columna, de arriba hacia abajo
| # | Botón | Etiqueta | Acción |
|---|---|---|---|
| 1 | `btnCloseClear` | Cerrar ❌ | Limpia URLs + portapapeles y cierra la pestaña |
| 2 | `btnUsername` | Username | Copia el username (URL actual; si no hay, el guardado al cargar) |
| 3 | `btnCopyUrl` | URL | Copia la URL actual |
| 4 | `btnStory` | Story | Abre el descargador de stories con el username (mismo respaldo) |
| 5 | `btnDownloadStory` | Download story | Descarga todas las stories activas de la cuenta (perfil o `/stories/<u>/`) a `<username>/story/<pk>.<ext>`; Shift+clic = forzar |
| 6 | `btnStoryForce` | Forzar | Igual que Download story ignorando los pk ya descargados |
| 7 | `btnStorySettings` | ⚙ Story | Formulario de tiempos (persisten en localStorage) y restaurar valores por defecto |
| 8 | `btnBack` | Atrás | `history.back()` |
| 9 | `btnJob` | ▶ Escanear job | Modal para pegar un `ig-scan-job/1` y recorrer sus cuentas en esta pestaña (estado en `GM_setValue`); 🛑 / Escape 1,5 s = parada limpia |
| 10 | `btnJobResume` | Reanudar job | Continúa el job parado/interrumpido por la cuenta en curso, o muestra el último resultado si ya terminó |
| — | `#tm-story-status` | (texto) | Progreso/cuenta atrás/errores de Download story (debajo de los botones) |

### Botonera B — filas (máx. 4 iconos por fila)
| Fila | Pos. | Botón | Icono | Acción |
|---|---|---|---|---|
| 1 | 1 | `btnLeft` | ◀️ | Auto izquierda (cada 1 s) |
| 1 | 2 | `btnNext` | ▶️ | Auto siguiente (cada 2 s) |
| 1 | 3 | `btnPageDown` | 🔽 | Page down automático (cada 1 s) |
| 1 | 4 | `btnHome` | ⏫ | Sube de golpe al inicio de la página (detiene automatizaciones) |
| 2 | 1 | `btnClear` | 🧹 | Clear URLs (badge con contador) |
| 2 | 2 | `btnView` | 🗒️ | Ver URLs |
| 2 | 3 | `btnOwnerId` | 🆔 | Copia ownerId |
| 2 | 4 | `btnGetDate` | 📅 | Copia fecha |
| 3 | 1 | `btnGetUrls` | 🔗 | Get URLs del perfil (badge con contador) |
| 3 | 2 | `btnCopy` | 📝 | Copy URLs |
| 3 | 3 | `btnCopyMinusOne` | ✂️ | Copy URLs-1 (probablemente desaparezca; se mantiene por ahora) |
| 3 | 4 | `btnGetUrlsUntil` | 🎯 | Contador igual que 🔗. Pide un media code (modal con botón 📋 Pegar) y filtra el listado ya guardado por Get URLs (sin re-escanear); copia al portapapeles las URLs anteriores a él |
| 4 | 1 | `btnStop` | 🛑 | Detiene automatizaciones |
| 4 | 2 | `btnDateSearch` | 📆 | Pide fecha AAAA-MM-DD, baja el perfil hasta el primer post con fecha <= ella (fecha calculada del media code, sin abrir posts) y copia las URLs más nuevas; 🛑 la detiene |

### Botonera C — columna, de abajo hacia arriba
| Pos. (desde abajo) | Botón | Icono | Acción / atajo |
|---|---|---|---|
| 1 (anclado sobre "Siguiente") | `floatingNextButton` | ▶️ | Me gusta y siguiente — atajo **Mayús+Z** (solo con la botonera visible) |
| 2 | `floatingCopyMinusOneButton` | ✂️ | Copy URLs-1 — atajo **Mayús+X** (global) |
| 3 | `floatingMediaCodeButton` | 🏷️ | Copia el media code de la URL del post/reel (alert si falla) |

## Historial de cambios (contexto)
- v3.0:
  - Runner de job (`jobContinuar`, fases perfil/reels/like/espera): `ig-scan-job/1` pegado → `ig-scan-result/1` en el modal Copiar (+ «Descargar .json»). Nuevos `@grant GM_setValue/GM_getValue/GM_deleteValue`. `descargarStories` devuelve resumen; `errorStory` admite código de aborto. Botones ▶ Escanear job y Reanudar job en A.

Previo a este archivo: botón Get URLs movido; contador de URLs en scroll; obtener URLs desde scroll de perfil; botón Story; botón copiar URL.

- v2.6:
  - Download story (botonera A): usa `/api/graphql` (PolarisStoriesV3ReelPageStandaloneQuery, con consulta alternativa Gallery) con la sesión del navegador y `GM_download`. Requiere Tampermonkey > Modo de descarga = "Browser API" para las subcarpetas. Tiempos configurables, set de pk descargados, parada ante 429/401/403/checkpoint, sin reintentos. 🛑 Stop también lo cancela.
  - Cambio de `@grant none` a `GM_download`+`unsafeWindow`: el parcheo de `history` y `require` de Instagram pasan por `paginaWindow` (unsafeWindow).
- v2.5:
  - Solo se guardan posts/reels SIN Me gusta: `guardarURL` (async) espera (hasta 4 s) a leer el corazón de 24 px (`svg[aria-label="Me gusta"]` = sin like, `"Ya no me gusta"` = con like). Con like no se agrega; si no se puede determinar, se agrega y se avisa (toast + `console.warn`).
  - Copy URLs-1 (✂️, botonera B y C, Mayús+X) ahora hace lo mismo que Copy URLs (ya no resta la última URL); se decidirá cuál eliminar.
  - El listado se limpia también al cambiar de categoría del perfil (`/user/`, `/reels/`, `/reposts/`, `/tagged/`), aunque no se recargue (`obtenerCategoriaPerfil`, `revisarCambioCategoria`); abrir un post no cuenta como cambio.
- v2.4:
  - Atajos cambiados: Me gusta y siguiente → Mayús+Z (antes Shift+→); Copy URLs-1 → Mayús+X (antes Ctrl+Ñ). Usan `event.code` (independiente del idioma del teclado).
- v2.3:
  - 📆 Búsqueda por fecha: la fecha de cada post se obtiene decodificando el media code (id >> 23 + época de Instagram 1314220021721 ms; verificado contra el `<time>` del post: diferencia de minutos). Se ignoran los posts fijados (`profilePinnedCodes`). Condición de parada: primer post no fijado con fecha <= límite; también para si 5 intentos seguidos no cargan posts nuevos. Copia las URLs anteriores a ese post y guarda su media code como "último" para el botón Pegar.
  - Si la copia final de 📆 falla (el navegador invalida el gesto del usuario tras la tarea larga), se abre `mostrarModalCopiar` con las URLs y un botón Copiar; se registran trazas `[Fecha]` en consola.
  - 📆 si llega al final del perfil sin encontrar la fecha: todas las URLs se consideran nuevas; confirma y copia todas (con el mismo respaldo del modal Copiar).
  - Modal genérico `pedirTexto(etiqueta, conPegar)`; `mostrarToast(mensaje, duracion)`.
- v2.2:
  - Username capturado al cargar (y refrescado en navegación SPA); Username/Story usan URL actual y, si no hay username, el guardado.
  - Botón "Escape" de A → "Atrás" (`history.back()`). `copiarURLs` sigue usando Escape internamente.
  - B: nuevo ⏫ (inicio de página) y 🎯 (Get URLs hasta media code); flechas en una fila y 🛑 Stop en la última.
  - C: ahora es una botonera vertical con ▶️ / ✂️ Copy URLs-1 / 🏷️ media code.
  - Atajos: Shift+→ (Me gusta y siguiente), Ctrl+Ñ (Copy URLs-1); se ignoran al escribir en inputs.
  - 🎯: contador como 🔗, usa el listado ya guardado (no escanea al pulsar) y el modal de media code tiene botón Pegar (lee el portapapeles).
  - Botón Pegar del modal: Instagram bloquea `clipboard-read` (Permissions-Policy), así que `readText` no puede funcionar; Pegar usa el último media code copiado con 🏷️ (localStorage `instagram_urls_last_media_code`) y, si no hay, avisa de usar Ctrl+V.
  - Toast "Copiado a portapapeles" (2 s, sin bloquear) en toda copia vía `copiarTexto` (no al vaciar el portapapeles).
  - Botonera C: reintentos tras cada click/cambio de URL y chequeo periódico (700 ms) porque el botón "Siguiente" de Instagram tarda en ser visible la primera vez.
  - `extraerMediaCode(url)` para URLs `/p/CODE/` y `/reel/CODE/`.

## Mejoras pendientes / ideas
<!-- El usuario las irá indicando -->
