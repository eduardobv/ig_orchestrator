# Contexto de la carpeta `userscript/`

## Alcance
- Todo el trabajo es sobre **`tampermonkey-save-url.js`** (una IIFE única, ~3000 líneas); no lo leas entero: usa el **mapa** de abajo y `Grep` por nombre de función.
- Carpeta del repo del orquestador (antes en `ManualRenameFiles/script`, abandonado). Se instala **copiando el contenido** en Tampermonkey; no se empaqueta con la app.
- Contratos con la GUI (`ig-scan-job/1` entrada, `ig-scan-result/1` salida): `src/ig_orchestrator/chrome_scan/CLAUDE.md`. Si cambias un campo, cambias **los dos lados** y sus tests.
- Plan de fases (puente HTTP = fase 3, hecho en v3.1.0; verificar recientes = fase 4): `tasks/spikes/prompts_chrome_batch_automation.md`.

## Qué es el script
Userscript (`@match` instagram.com y sssinstagram.com; `@grant` `GM_download`, `unsafeWindow`, `GM_setValue/GetValue/DeleteValue`; `@connect` cdninstagram.com/fbcdn.net). Hace:
- Captura/almacenamiento de URLs de reels/posts (localStorage `instagram_urls`, sesión por pestaña, posición del popup).
- Tres botoneras flotantes (`crearBoton` / `crearFila`), escaneo de posts del perfil («Get URLs»), flujo Story vía sssinstagram (`#tm-story=`), username capturado al cargar (`usernameGuardado`).
- **Download story** con la API web de Instagram (graphql) + `GM_download`.
- **Runner de job** (fase 2): recorre un job pegado y devuelve un resultado pegable.

## Mapa del código (buscar por nombre)
| Sección | Funciones / constantes clave | Para qué tocarla |
|---|---|---|
| Cabecera | `@version`, `@grant`, `@connect` | subir versión, permisos |
| **Núcleo puro** (marcadores `// <<PURE-CORE-INICIO>>` … `FIN`) | `jobNormalizar`, `jobClasificarGrid`, `jobMediaIdDeCode`, `jobClasificarTexto`, `jobCuentaAResultado`, `jobConstruirResultado`, `jobUrlDeItem`, `JOB_*_MIN` | validación del job, reglas de corte/fijados/duplicados, textos de página, forma del resultado. **Sin DOM ni `GM_*`**; probado con Node |
| URLs / localStorage | `guardarURL`, `obtenerURLs`, `leerEstadoMeGusta` | captura de posts sin like |
| Perfil | `extraerOwnerId`, `extraerUsername`, `escanearPostsDelPerfil`, `profilePinnedCodes` | «Get URLs», username, owner id |
| Fecha / media code | `fechaDesdeMediaCode`, `buscarPorFecha` | 📆 |
| Modales y toast | `mostrarModalCopiar(texto, titulo, extras)`, `pedirTexto`, `mostrarToast`, `copiarTexto` | UI auxiliar |
| `detenerAutomatizaciones` | 🛑; también llama a `jobSolicitarParada` | parada global |
| **Download story** | `descargarStories(forzar, opciones)` (devuelve resumen), `pedirIG`, `errorStory(msg, fatal, abortar)`, `STORY_DEFAULTS`, `alternarPanelAjustesStory` | stories, tiempos «⚙ Story», códigos de aborto |
| **Runner del feed** (`const FEED_STATE_KEY`…, antes de `jobReanudar`) | lectura DOM: `feedLeerBandeja`, `feedAvanzarBandeja` (perezosa), `feedBotonSiguienteBandeja`, `feedLeerArticulos`, `feedNuevosVisibles`; fases: `feedFaseStories`, `feedFasePosts`, `feedProcesarNuevos`; control: `feedContinuar`, `feedArrancar`, `feedTerminar`, `feedConectar`; estado `tm_feed_job_state` | escaneo del feed «Para ti» (`ig-feed-job/1`); la lógica sin DOM está en el núcleo puro (`feed*`) |
| **Runner de cuentas nuevas** (`const NEWSCAN_STATE_KEY`…, tras `feedConectar`) | DOM: `newscanEscanear`, `newscanLeerHighlights`, `newscanBotonSiguienteHighlights`; fases: `newscanFasePerfil`, `newscanFaseReels`, `newscanFaseEspera`; control: `newscanContinuar`, `newscanArrancar`, `newscanTerminar`, `newscanConectar`; estado `tm_newscan_job_state`; núcleo puro `newscan*` | escaneo de cuentas nuevas (`ig-newscan-job/1`, solo lectura) |
| **Runner de job** (`const JOB_STATE_KEY`…) | estado: `jobLeerEstado/jobGuardarEstado`; esperas: `jobEsperar/jobPausa`; grid: `jobLeerGrid/jobEscanear/jobEsperarPagina`; fases: `jobFasePerfil/jobFaseReels/jobFaseLike/jobFaseEspera`; control: `jobContinuar`, `jobIniciar`, `jobReanudar`, `jobTerminar`; UI: `jobPedirModal`, `jobMostrarResultado` | todo el escaneo de cuentas |
| UI | `crearBoton`, bloque `<style>`, `topRightControls.append(...)` | añadir/mover botones (actualiza la tabla de abajo) |
| Final de la IIFE | `jobContinuar()` | arranque: continúa el job activo en cada carga |

## Runner de job: cómo funciona (leer antes de tocarlo)
- **Estado** en `GM_setValue('tm_scan_job_state')` (JSON): `{tab, job, indice, resultados[], fase, cuenta, iniciadoEn, siguienteEn, navs, faseParada}`; último resultado en `tm_scan_job_last_result`. `tab` = id en `sessionStorage` (`tm_scan_job_tab`): **solo la pestaña dueña continúa** el job; «Reanudar job» en otra pestaña la adopta.
- **Fases** (`est.fase`): `perfil` → `reels` → (`like`) → `espera` → siguiente cuenta en `perfil`… → `fin`; `parado` si 🛑 (se reanuda en `faseParada`). Cada cambio de fase **navega con carga completa** (`jobIr`) y el script, al reiniciarse, vuelve a `jobContinuar()` y sigue por el estado. F5 repite la fase en curso (las stories ya hechas no se repiten: `cuenta.storiesHecho`).
- **Por cuenta**: carga perfil → `jobEsperarPagina` (`GRID`/`NOT_FOUND`/`PRIVATE`/`RATE`/`EMPTY`) → owner id (`OWNER_MISMATCH`) → stories (siembra la caché de user_id; respeta el cooldown de «⚙ Story») → `jobEscanear` posts → reels → `jobClasificarGrid` → like opcional → `jobCerrarCuenta` (espera aleatoria `delay_between_accounts_s`).
- **Corte** `cutoff_media_id` (string; BigInt dentro): se para al **primer post no fijado con id <= corte** (no hace falta que exista el del corte); tope `max_pages` → `CUTOFF_NOT_REACHED`; fin real del grid (3 scrolls sin novedades y sin spinner) → `OK` + nota `FIN_DEL_GRID`. **Todos los fijados entran en `urls`** (nuevos o antiguos): el GUI descarta al importar los que ya están en `media_index`. Un fijado no detectado en las 3 primeras posiciones se infiere por estar fuera de orden.
- **Abortos** (todo el job): 429/401/403/checkpoint/login (`error.abortarJob`, creado en `errorStory`/`jobErrorAbortar`). **Parada** 🛑 o Escape 1,5 s: `jobSolicitarParada` → `jobErrorParada` → resultado parcial `user_stop`. Con puente (v3.6.0) el parcial va por `POST /result`; si el GUI responde, `est.fase = 'fin'` (se continúa desde el GUI); si no, queda `parado` y sale el modal Copiar. `bridgeProgreso` incluye `account` (entrada completa de la última cuenta).
- **Cero llamadas API** salvo las de stories y, en cuentas privadas, una `media/<id>/info/` por post/reel nuevo (v3.7.0). Esperas con suelos de seguridad (`JOB_PASO_MIN_MS`, `JOB_CUENTA_MIN_S`).
- Todos los media id son **string** en JSON y `BigInt` en cálculo.

## Pruebas
- `node --check userscript/tampermonkey-save-url.js` y `node userscript/tests/test_pure_core.js` (también desde pytest: `tests/userscript/test_userscript_node.py`, se omite sin Node).
- El DOM de Instagram, la navegación y las stories **solo se prueban a mano** (prueba guiada en `docs/tutorial-v3.md`, «Feat gui-43»).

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
Siempre empieza por el interruptor **Automatic** (`#tm-auto-switch`, estado en localStorage `tm_modo_automatico`; un job en curso en la pestaña lo fuerza a activado). Debajo va **solo un grupo** (el otro se oculta con `hidden`, así el visible queda pegado al interruptor). Con Automatic activado también se oculta la **botonera B** entera.

| # | Grupo | Botón | Etiqueta | Acción |
|---|---|---|---|---|
| 0 | (siempre) | `toggleAuto` | Automatic | Interruptor: activado = grupo automático; desactivado = grupo manual + botonera B |
| 1 | manual (`#tm-group-manual`) | `btnCloseClear` | Cerrar ❌ | Limpia URLs + portapapeles y cierra la pestaña |
| 2 | manual | `btnUsername` | Username | Copia el username (URL actual; si no hay, el guardado al cargar) |
| 3 | manual | `btnCopyUrl` | URL | Copia la URL actual |
| 4 | manual | `btnStory` | Story | Abre el descargador de stories con el username (mismo respaldo) |
| 5 | manual | `btnDownloadStory` | Download story | Descarga todas las stories activas de la cuenta (perfil o `/stories/<u>/`) a `<username>/story/<pk>.<ext>`; Shift+clic = forzar |
| 6 | manual | `btnStoryForce` | Forzar | Igual que Download story ignorando los pk ya descargados |
| 7 | manual | `btnStorySettings` | ⚙ Story | Formulario de tiempos (persisten en localStorage) y restaurar valores por defecto |
| 8 | manual | `btnBack` | Atrás | `history.back()` |
| 9 | automático (`#tm-group-auto`) | `btnJob` | ▶ Escanear | Modal para pegar un `ig-scan-job/1` y recorrer sus cuentas en esta pestaña (estado en `GM_setValue`) |
| 10 | automático | `btnBridge` | 🔌 Conectar | Pide el código de enlace `puerto:token`, descarga el job del puente local (`GM_xmlhttpRequest`) y lo corre; progreso/resultado van al GUI |
| 10b | automático | `btnFeed` | ▶ Feed | Pide el código de enlace, descarga el `ig-feed-job/1` del puente, recarga instagram.com y escanea el feed «Para ti» (stories por API sin abrirlas, posts con `POST /check`); 🛑 Parar lo detiene con resultado parcial |
| 10c | automático | `btnNewscan` | ▶ Cuentas nuevas | Pide el código de enlace, descarga el `ig-newscan-job/1` del puente y por cuenta lee owner id, primer post y URLs de posts/reels/highlights (solo lectura); 🛑 Parar lo detiene con resultado parcial |
| 11 | automático | `btnJobResume` | ↻ Reanudar | Continúa el job parado/interrumpido por la cuenta en curso, o muestra el último resultado si ya terminó |
| 12 | automático | `btnJobStop` | 🛑 Parar | Parada limpia del job (igual que 🛑 de B y Escape 1,5 s); existe porque B está oculta en modo Automatic |
| — | (siempre) | `#tm-story-status` | (texto) | Progreso/cuenta atrás/errores de Download story y del job (debajo de los botones) |

**Colores:** texto blanco → fondos **oscuros** (nada de amarillo/blanco/azul claro). Los botones de A se colorean por regla CSS de su `id` (un botón sin regla queda ilegible: añade siempre la suya).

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
- v3.13.0 (feat-uc4-16, v5.54.0):
  - El job trae `accounts[].known_story_ids`; `storyPendientes` (núcleo puro) las salta en el job (no en el feed ni en el botón manual). Sin probar en Chrome real.
- v3.12.0 (feat-gui-76, v5.51.0):
  - El GUI puede abrir `https://www.instagram.com/robots.txt#tm-bridge=puerto:token`: el script quita el fragmento y conecta solo (`bridgeCodigoDeHash` en el núcleo puro, `bridgeConectar({codigo})`), sin preguntar por jobs sin terminar. Sin probar en Chrome real.
- v3.11.0 (feat-gui-67, v5.20.0):
  - Runner de cuentas nuevas y botón **▶ Cuentas nuevas**. Una cuenta por vez, solo lectura, fases con carga completa (`perfil` → `reels` → `espera`): owner id (`extraerOwnerId`), `NOT_FOUND`/`PRIVATE_NO_ACCESS`/`RATE`/`USERNAME_CHANGED`, highlights (bandeja con «Siguiente» hasta que no salgan nuevos), scroll acumulando enlaces hasta el fin real (3 scrolls sin novedades y sin spinner; `max_pages` → `CUTOFF_NOT_REACHED`, sin fecha). Tipado por media code (el reel gana), fecha del **id mínimo** (`newscanPrimerPost`). Comparte con el runner de job `jobBucleActivo`, `jobLeerGrid`, `jobEsperarPagina`, parada y abortos. DOM sin probar en Instagram real (highlights con ≥ 8 burbujas pendiente).
- v3.10.1 (fix, v5.18.1):
  - «Get URLs» reinicia `profilePostUrls`/`profilePinnedCodes` al cambiar de pestaña del perfil (`perfilCambioDePestana` en el núcleo puro; antes solo al cambiar de cuenta).
- v3.10.0 (feat-gui-64, v5.17.0):
  - Feed: el resultado lleva `seen[]` (todo lo visto, con veredicto `story_*`/`post_*`: `feedAnotarBandeja`, `feedRegistro`, `feedRegistrarStory/Post`) para el informe del feed de la GUI. La bandeja de stories ya no se recorre entera; solo se pulsa «Siguiente» (`feedAvanzarBandeja`) si no queda ninguna cuenta controlada sin tratar entre las montadas. El límite de posts manda (`feedPostsLlenos`: con posts > 0 corta al llegar; con 0 manda el de cuentas nuevas). El resultado lleva `already_downloaded` (posts de cuentas controladas ya descargados). En `/robots.txt` de instagram.com (página ligera, «pestaña en blanco») el modo Automatic va siempre activo: se ven los botones, «▶ Feed» navega a instagram.com. Medido en Chrome real: el feed monta 3 posts al cargar y ~7 tras un PageDown; la bandeja monta ~12 historias.
- v3.9.0 (feat-gui-61, v5.14.0):
  - Runner del feed «Para ti» y botón **▶ Feed** (botonera A, grupo automático). Una sola recarga de instagram.com; stories de las cuentas controladas por `descargarStories(false, {job:true, username})` (nuevo `opciones.username`, sin navegar ni abrir la story); posts con `feedLeerArticulos` + `POST /check`, una pulsación de `simularPageDown` por paso. `bridgeConectar({soloFeed})` también reconoce un job de feed. Estado en `tm_feed_job_state`; sin «Reanudar» propio. DOM sin probar en Instagram real.
- Sin subir `@version` (feat-gui-60, v5.13.0; el runner llegó en 3.9.0):
  - Puente del feed: `feedCuerposCheck`, `feedRespuestasCheck`, `feedProgreso` (núcleo puro) y `feedConsultarPosts`/`feedEnviarProgreso` sobre `bridgeLlamar` (`POST /check`, lotes de 100). Sin runner todavía (fase 3).
- Sin subir `@version` (feat-gui-59, v5.12.0):
  - Núcleo puro del feed «Para ti» (`feedNormalizar`, `feedPostDeDatos`, `feedHistoriaDeAria`, `feedElegirStories`, contadores `feedRegistrar*`, `feedMotivoFin`, `feedConstruirResultado`, `FEED_SEL`). Aún sin runner ni botón (fase 3 de `tasks/spikes/spike_foryou_scan.md`).
- v3.8.0:
  - Feed «Para ti» (feat-gui-53): botón minimalista «Copiar username» (icono de copiar, `inyectarBotonesCopiarFeed`) al final de la botonera de cada post/reel, junto a Compartir. Username desde el aria-label «Compartir publicación de X»; respaldo: primer enlace de perfil del `article`. Se reinyecta con un MutationObserver con debounce.
- v3.7.0:
  - Cuentas privadas (feat-gui-51): job con `private`; si la cuenta está marcada o sus códigos son largos (`jobPrivadaActiva`), al cerrar la fase reels baja los nuevos de id > corte (`jobPrivadasPendientes`) con `media/<id>/info/` + `descargarArchivoStory` (`jobPrivadaArchivos`: mejor resolución, `<user>/<pk>.<ext>` y `<user>/reels/<pk>.mp4` para reel con vídeo) en `jobDescargarPrivadas` (estado por URL en `cuenta.privadas`, F5 continúa). Resultado con `private_downloads`. 429/401/403 abortan el job; otro fallo → `failed`.
- v3.6.0:
  - Puente: `bridgeProgreso` añade `account` (resultado completo de la última cuenta) para que el GUI la guarde al momento; 🛑 Parar con puente envía el resultado parcial `user_stop` por `POST /result` y, si llega, deja el job en `fin` (las restantes se continúan desde el GUI, feat-gui-50). Sin puente, igual que antes.
- v3.5.0:
  - `jobNormalizar`: un job con `source.kind = 'favorites'` (*Preparar escaneo en Chrome (favoritos)…*) no se recorta a 50 cuentas (`JOB_ORIGEN_FAVORITAS`); su máximo es el número de cuentas del job (feat-gui-48). Los demás jobs siguen con `JOB_MAX_CUENTAS = 50`.
- v3.4.0:
  - En un job no se aplica el enfriamiento de stories de «⚙ Story» (ni la espera previa del runner ni el chequeo `COOLDOWN` de `descargarStories` con `opciones.job`): entre cuentas manda la espera del modo de velocidad que trae el job (feat-gui-47). El resto de tiempos de stories se hereda.
- v3.3.0:
  - Interruptor **Automatic** en la botonera A (arriba): activado = solo los botones del escáner de jobs (▶ Escanear, 🔌 Conectar, ↻ Reanudar, 🛑 Parar); desactivado = los botones de descarga manual + botonera B. El grupo visible queda siempre bajo el interruptor. Etiquetas cortas. Colores oscuros (el botón Conectar no tenía regla de fondo y no se leía). `uiModoAutomatico` en el núcleo puro.
- v3.2.0:
  - Fase 4 (`recent_check` 24/48): `jobEscanear` exige N no fijados por grid antes de parar; `jobCalcularGaps` (núcleo puro) devuelve en `gaps` los N primeros no fijados con id <= corte fuera de `known_recent_ids`.
- v3.1.0:
  - Puente HTTP con el GUI (fase 3): `@grant GM_xmlhttpRequest`, `@connect 127.0.0.1`; `bridgeConectar`/`bridgeLlamar` (timeout, `anonymous`, `X-Token`), `bridgeParsearCodigo`/`bridgeProgreso` en el núcleo puro; estado `est.puente`; progreso tras cada cuenta y resultado final por `POST /result` (si falla, modal Copiar). Botón 🔌 Conectar con el GUI en A.
- v3.0.1:
  - Fijados: todos entran en `urls` (el GUI filtra contra `media_index`); un fijado antiguo sin icono en las 3 primeras posiciones se infiere por estar fuera de orden y no corta el escaneo.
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
