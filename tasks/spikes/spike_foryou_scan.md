# Spike — Escaneo del feed «Para ti» de Instagram

Fecha: 2026-12-18 · Tipo: spike (sin cambios en `src/`, sin versión ni tag) · Estado: **VIABLE, con limitaciones · IMPLEMENTADO en v5.12.0–v5.16.0 (feat-gui-59 a 63)** · Revisión 3 (P1–P7 resueltas por el usuario; ver §3 y §9)

## 1. Pregunta
¿Se puede recorrer `instagram.com` (feed «Para ti», sesión iniciada) para (a) descargar stories de cuentas controladas por la app, (b) detectar posts/reels no descargados, (c) guardar las cuentas nuevas como «posibles cuentas a seguir», y (d) volver a la modal de escaneo para crear el batch, todo con límites?

## 2. Conclusión
**Sí.** Mismo enfoque que el userscript actual: lectura del DOM + stories por la API web ya integrada (`descargarStories`), y el puente HTTP con la GUI para consultar la BBDD. No hace falta API nueva para posts.

## 3. Decisiones tomadas por el usuario
1. **Dos contadores independientes**: posts/reels no descargados **y** cuentas nuevas (cada uno con su límite).
2. **Stories** por la API que ya usa Tampermonkey; **no se abre la story** (no se marca como vista).
3. **Límite de stories** (10/20…): solo cuentan las cuentas **con stories realmente bajadas** (las ya descargadas o sin novedades no suman). Solo de cuentas controladas por la app.
4. **Inicio**: el escaneo **recarga `instagram.com`** (carga completa). El feed de esa pasada queda fijo: **no se vuelve a refrescar**; solo se avanza con **una** pulsación simulada de PageDown por paso (`simularPageDown`, avanza 0,9 de viewport); si no aparecen posts nuevos, otra; etc.
5. **Orden**: primero stories hasta su límite; luego posts. El escaneo termina al llenarse **ambos** contadores de posts (más los topes de seguridad de §5).
6. **Cuenta nueva** (P1) = username que **no está en la app** (BBDD). «Seguir» solo se guarda como dato extra. Se guarda como «posible cuenta a seguir» para que el usuario la revise y decida.
7. **Post/reel**: se obtiene el media id del shortcode y se mira si está en BBDD o disco; si no, se añade al scan, que después deriva en batch.
8. **P2:** una cuenta ya guardada como posible (pendiente, aprobada o descartada) **no suma** al límite de cuentas nuevas; solo las nunca vistas.
9. **P3:** ningún post de una cuenta que no esté en la BBDD se descarga ni entra al batch; solo se guarda la cuenta.
10. **P4:** el puente conectado es obligatorio (consulta en vivo §6-B).
11. **P5:** un reel que el feed da como `/p/` se guarda como `/p/<code>/`; en la fase 1 se verifica que `url_classifier` y el bot lo tratan igual.
12. **P6:** `K` = 5 pulsaciones seguidas sin posts nuevos y `MAX_STEPS` = 200 (valores por defecto, en ajustes).
13. **P7:** las cuentas con la story ya vista se **saltan por defecto**; la modal de límites lleva una casilla «Saltar stories ya vistas» (marcada por defecto) para procesarlas igualmente.

## 4. Lo comprobado en el navegador (cuenta real, solo lectura)
No se dio like, no se abrió ninguna story y no se siguió a nadie. El feed tenía 9 posts distintos tras 8 pasos de scroll.

| Hallazgo | Detalle | Consecuencia |
|---|---|---|
| Feed | `instagram.com/` con pestañas «Para ti» / «Siguiendo» (`div`); «Para ti» es la de por defecto | Basta cargar `/` |
| Posts | `<article>` con enlace `/p/<shortcode>/` (+ `/liked_by/`) | Shortcode del `href` |
| **Reels como `/p/`** | Un artículo con `<video>` llevaba `/p/<code>/`, no `/reel/` | Aceptar `/p/` y `/reel/`; kind no deducible de la URL del feed (ver P5) |
| Username | `aria-label="Compartir publicación de <user>"` (usado en feat-gui-53); respaldo: primer enlace `/<user>/` | Mismo selector |
| Fecha | `<time datetime>` coincide con la fecha del shortcode (segundos de diferencia) | Decodificación válida |
| shortcode → media id | Base 64 sobre los 11 primeros caracteres (= `jobMediaIdDeCode`) | Reutilizar |
| **Anuncios** | Artículo sin enlace `/p/` (`facebook.com/ads/ig_redirect`) | Descartar: sin shortcode |
| **Sugeridos** | Texto «Sugerencia para ti» + botón «Seguir» en el encabezado | Señal de cuenta no seguida |
| **Virtualización** | DOM con 4–9 `<article>` siempre; los de arriba se desmontan | **Leer tras cada PageDown** y acumular en un Map por shortcode |
| Scroll | Carga más posts al bajar; pausa de carga de ~2 s | Tras cada PageDown, esperar hasta ver artículos nuevos o agotar tiempo |
| Bandeja de stories | `ul > li > div[role=button]` con `canvas` (aro) + username; 12 entradas en DOM; botón «Siguiente» para más | Leer usernames del DOM; paginar con «Siguiente» |
| **Story vista / no vista** | Cada botón lleva `aria-label="Historia de <user>, no vista"` (las 12 probadas decían «no vista»). El estado «vista» no se pudo comprobar porque no hay ninguna vista y no se abre ninguna story | Saltar «vista» (P7) leyendo ese aria-label; hay que **confirmar el texto exacto de «vista»** (probable «Historia de <user>, vista») y no depender del color del aro |
| Red | Sin tráfico `/graphql`/`/api/v1/` visible tras la carga | No interceptar red; DOM |

## 5. Flujo propuesto (de principio a fin)

**A. GUI — preparar.** Menú nuevo «Escanear Para ti…» (junto a «Preparar escaneo en Chrome…»): ventana con
- límite de **stories** (10/20/personalizado),
- límite de **posts no descargados** (10/20/30/personalizado),
- límite de **cuentas nuevas** (personalizado),
- casilla **«Saltar stories ya vistas»** (marcada por defecto),
- velocidad (reutiliza Intenso/Medio/Moderado) y el código de enlace del puente (`puerto:token`, como 🔌 Conectar).
Crea el job `ig-feed-job/1` con los límites, el conjunto de usernames **controlados** (ENABLED, mismas reglas que `plan_job`) y las opciones de velocidad. Se guarda como *run* (igual que feat-gui-50).

**B. Script — arranque.** Botón «▶ Feed» (botonera A, grupo automático) o enlace por puente. Navega a `instagram.com` con carga completa y deja esa carga como el feed del escaneo.

**C. Script — stories (límite S).**
1. Lee los usernames de la bandeja (pagina con «Siguiente» hasta agotar o hasta cubrir lo necesario).
2. Para cada username **controlado**: si su `aria-label` dice «vista» y la casilla «Saltar stories ya vistas» está marcada (por defecto) ⇒ se salta; si no, `descargarStories(false, {job:true})` por API. Si bajó ≥ 1 story nueva ⇒ cuenta 1. Si no, pasa a la siguiente sin contar.
3. Las no controladas se ignoran en este paso (solo se consideran en posts).
4. Para al llegar a S o al agotar la bandeja. Espera entre cuentas con el modo de velocidad.
No se navega ni se abre la story: sin Escape/Atrás.

**D. Script — posts (límites P posts no descargados y N cuentas nuevas).**
Bucle:
1. Leer los `<article>` visibles; por cada shortcode no visto aún: sin enlace ⇒ anuncio ⇒ ignorar; con enlace ⇒ extraer `shortcode`, `media_id`, `username`, `seguir` (botón en el encabezado) y añadir al Map.
2. Enviar a la GUI (`POST /check`) el lote de posts nuevos del paso y recibir por cada uno: `downloaded` | `pending` | `unknown_account` (ver §6, evita que el script cargue con toda la BBDD).
3. Actualizar contadores:
   - cuenta **no controlada** ⇒ se guarda la cuenta (username, post de ejemplo, si lleva «Seguir»); suma **1** a «cuentas nuevas» solo la primera vez en este escaneo; **sus posts no se añaden al batch**;
   - cuenta **controlada** y post `pending` ⇒ se añade a `posts`; suma 1 a «posts no descargados»;
   - cuenta controlada y post `downloaded` ⇒ no cuenta ni se añade.
4. Si P y N están llenos ⇒ fin (`stopped_by = limits`). Si no: **una** pulsación de PageDown, esperar artículos nuevos (máx. `T` s); si no aparecen, **otra pulsación**; tras `K` pulsaciones seguidas sin novedades ⇒ fin (`FIN_DEL_FEED`, valores por defecto propuestos: T = 4 s, K = 5).
5. Tope duro de seguridad `MAX_STEPS` (p. ej. 200 PageDown) para no ser infinito si un límite nunca se llena.

**E. Cierre.** El script envía `ig-feed-result/1` por `POST /result` del puente. La GUI:
1. guarda las cuentas nuevas en `feed_candidate_accounts`,
2. convierte `posts` + stories a un resultado de escaneo (`ig-scan-result/1`, cuentas controladas con sus `urls`) y abre la **modal de escaneo** con esas cuentas marcadas (reutiliza `plan_import`, `build_draft`, `store`, y el flujo automático de feat-gui-58),
3. muestra «N cuentas nuevas guardadas como posibles cuentas a seguir».

**F. Revisión de posibles cuentas (feat aparte de UI).** Ventana «Posibles cuentas a seguir»: lista (username, veces vistas, post de ejemplo), abrir en Chrome (doble clic, como feat-gui-55), **Guardar** (estado `APPROVED`, queda para el futuro «escáner de nuevas cuentas», que NO es este spike) o **Descartar**.

## 6. Cómo saber si un post/reel ya está descargado (sugerencia)
Hay tres formas; recomiendo la **B**.

| | Cómo | Ventajas | Inconvenientes |
|---|---|---|---|
| A | Precargar en el job los ids recientes de todas las cuentas (`known_media_ids`) y comparar en el script | Sin viaje al GUI | Job enorme; no cubre posts antiguos que reaparecen en el feed; hay que repetir la regla de carruseles en JS |
| **B (recomendada)** | **Consulta en vivo al puente**: el script envía los posts nuevos de cada paso (`shortcode`, `media_id`, `username`) y la GUI responde con el estado | Exacta y única (la misma lógica de `plan_import`: `media_index` + `batch_urls COMPLETED` + carruseles 180 s); sin duplicar reglas en JS; job pequeño | Requiere el puente conectado (ya es obligatorio) y un endpoint nuevo; añade ~ms por paso |
| C | Comparar solo con el corte (`cutoff_media_id`) de la cuenta | Trivial | **Incorrecto**: un id por debajo del corte no implica descargado (huecos, borrados) y uno por encima puede estar ya bajado |

«Visto» en Instagram no es lo mismo que «descargado»: el feed no expone qué has visto, y no hace falta; solo importa el estado en BBDD/disco (la GUI nunca consulta `G:`; usa `media_index`, como dice `chrome_scan/CLAUDE.md`). Sin puente conectado el modo no funcionaría (propuesto: exigirlo y avisar; ver P4).

## 7. Limitaciones y riesgos
1. **Virtualización**: leer tras cada PageDown; el paso de scroll (0,9 viewport) evita perder posts entre lecturas.
2. **Una pulsación puede no cargar nada nuevo** (carga lenta); de ahí el bucle de espera + repetición y el límite K.
3. **Sugeridos/anuncios dependen del idioma** («Seguir», «Compartir publicación de»): probado en español. Aislar selectores/textos en una constante `FEED_SEL`.
4. **Selectores de Instagram cambian**: solo se prueban a mano (igual que el resto del script).
5. **Cuentas controladas renombradas**: el feed da el username, no el `owner_id`; una cuenta renombrada se vería como nueva (ver P1).
6. **Cuentas privadas** controladas: siguen el flujo de feat-gui-51 si aparecen.
7. **Rate limit**: stories por API + scroll; reutilizar suelos `JOB_PASO_MIN_MS`/`JOB_CUENTA_MIN_S` y abortar ante 429/401/403/checkpoint como el runner actual; 🛑/Escape = parada limpia con resultado parcial.
8. **Los límites pueden no llenarse** (poco contenido nuevo): por eso K y `MAX_STEPS`.
9. **Autoplay de vídeos** consume datos (se puede pausar los `<video>`).
10. **URL de un reel que sale como `/p/`**: comprobar que `url_classifier` y el bot lo tratan igual que `/reel/` (P5).

## 8. Qué NO se probó
- Descargar stories desde la bandeja (se confía en `descargarStories` existente).
- Paginar toda la bandeja con «Siguiente».
- El runner real, `/check` y la conversión a la modal de escaneo (no existen).
- La pestaña «Siguiendo» (fuera de alcance).
- Hacer clic en una story y volver con Escape (descartado a propósito).

## 9. Preguntas abiertas (resolver antes de implementar)
**Resueltas (P1–P7): ver §3 decisiones 6–13.** Pendiente de confirmar en la fase 3 con el navegador: el texto exacto del aria-label de una historia ya vista, y la paginación de la bandeja con «Siguiente».

Texto original de las preguntas (histórico):
- **P1.** ¿«Cuenta nueva» = *no está en la app* (por username) o = *aparece «Seguir»*? Pueden diferir: una cuenta que la app controla pero tú no sigues en Instagram saldría con «Seguir». Propuesta: nueva = **no está en la app**; «Seguir» solo se guarda como dato extra.
- **P2.** Si una cuenta nueva ya está guardada como posible (pendiente / aprobada / descartada), ¿suma al límite de cuentas nuevas? (propuesta: solo las nunca vistas, para que las descartadas no vuelvan).
- **P3.** ¿Los posts de una cuenta nueva se descartan del batch (solo se guarda la cuenta)? (propuesta: sí).
- **P4.** ¿Se exige el puente conectado (consulta en vivo §6-B) o debe haber modo sin puente (job con ids precargados §6-A)? (propuesta: exigir puente).
- **P5.** ¿Cómo debe quedar la URL de un reel que el feed da como `/p/`? (propuesta: guardar `/p/<code>/` y dejar que el clasificador lo trate; verificar en fase 1).
- **P6.** Valores por defecto de `K` (pulsaciones sin novedades) y `MAX_STEPS`.
- **P7.** Stories: ¿las cuentas controladas **sin aro** (ya vistas) se saltan o se procesan igualmente (el API devuelve solo no descargadas)?

## 10. Fases (cada una = un feat; sin implementar en este spike)
1. **Contrato + núcleo puro.** `ig-feed-job/1` / `ig-feed-result/1`, `chrome_scan/feed.py` (plan, parse, conversión a `ig-scan-result/1`), consulta de estado de posts (reutiliza la lógica de `plan_import`) y tabla `feed_candidate_accounts` (SQLite v2). Núcleo puro del script con tests Node.
2. **Puente.** Endpoint `POST /check` (+ ampliar `/progress` y `/result` para el feed) y su cliente `bridgeLlamar`.
3. **Userscript: runner del feed.** Recolector con PageDown + contadores + stories por API + botón «▶ Feed».
4. **GUI: ventana «Escanear Para ti…»** (límites, enlace, progreso) y cierre hacia la modal de escaneo (+ `auto_continue`).
5. **GUI: «Posibles cuentas a seguir»** (lista, abrir en Chrome, Guardar/Descartar).

## 11. Prompt para implementarlo (copiar y pegar; pasar UNA fase por sesión)

```
Eres un ingeniero del proyecto ig_orchestrator (Python 3.11 + userscript de Tampermonkey). Antes de nada lee, por secciones: CLAUDE.md (raíz), src/ig_orchestrator/chrome_scan/CLAUDE.md, userscript/CLAUDE.md, src/ig_orchestrator/gui/CLAUDE.md y tasks/spikes/spike_foryou_scan.md (este es el diseño; §3 recoge las decisiones del usuario, que mandan; si algo no está resuelto, PREGUNTA al usuario antes de asumir). Implementa SOLO la fase que te indique el usuario (de las 5 de §10), como feat con tests, siguiendo la skill cerrar-cambio (CHANGELOG, manual, tutorial-v5, arquitectura, MODULE.md/CLAUDE.md, commit y tag; nunca push; nada destructivo sobre G:; nunca Telegram real en tests). La GUI solo escribe SQLite v2.

Objetivo global: escanear el feed «Para ti» de instagram.com (sesión iniciada) con límites:
- stories: máximo S; solo cuentas controladas por la app; descarga por la API web existente `descargarStories` (NO abrir la story); una cuenta suma solo si bajó ≥1 story nueva; se saltan las cuentas cuyo botón de la bandeja dice «Historia de <user>, vista» (aria-label; confirmar el texto exacto de «vista») salvo que la casilla «Saltar stories ya vistas» (por defecto marcada) esté desmarcada. Cuenta nueva = username que no está en la app; las ya guardadas como posibles (cualquier estado) no suman; K=5 y MAX_STEPS=200 por defecto.
- posts/reels: máximo P posts NO descargados de cuentas controladas (los ya descargados no cuentan ni se añaden) Y, con contador independiente, máximo N cuentas nuevas (una cuenta nueva suma 1 aunque aparezcan varios posts; sus posts no entran al batch). Termina cuando se llenan ambos, o por FIN_DEL_FEED (K pulsaciones de PageDown sin posts nuevos) o MAX_STEPS.
- cuentas nuevas se guardan en `feed_candidate_accounts` (NEW/APPROVED/DISMISSED) para «Posibles cuentas a seguir»; el «escáner de nuevas cuentas» NO es parte de este trabajo.
- al terminar, el resultado se convierte a `ig-scan-result/1` y se reutiliza `plan_import` / `build_draft` / modal de escaneo.

Flujo: (A) GUI crea `ig-feed-job/1` {limits{stories,posts,new_accounts}, known_accounts (usernames ENABLED, reglas de `plan_job`), velocidad}; (B) el script navega a instagram.com con carga completa (feed fijo; no vuelve a recargar); (C) stories: bandeja `ul>li>div[role=button]` (+ «Siguiente»), solo controladas, por API; (D) posts: leer `<article>` visibles tras cada paso, acumular por shortcode en un Map (el DOM está virtualizado, 4–9 artículos), UNA pulsación simulada de PageDown (`simularPageDown`) por paso, esperar artículos nuevos, repetir si no aparecen; para cada post nuevo el script llama al puente `POST /check` con {shortcode, media_id, username} y la GUI responde downloaded|pending|unknown_account usando la MISMA lógica que `plan_import` (`media_index` + `batch_urls COMPLETED` + regla de carruseles de 180 s; ids de 39 caracteres se decodifican con los 11 primeros); (E) `POST /result` con `ig-feed-result/1`.

Hechos verificados en el DOM (español): cada post es <article> con enlace /p/<shortcode>/ (los reels también salen como /p/); username en aria-label «Compartir publicación de <user>» (respaldo: primer enlace /<user>/); anuncios = artículo sin enlace /p/; sugeridos = botón «Seguir» en el encabezado; shortcode→media id = base 64 sobre los 11 primeros caracteres (`jobMediaIdDeCode`); todos los media id son string/BigInt; los selectores/textos viven en una constante `FEED_SEL`.

Fases: 1 contrato + núcleo puro (feed.py, tabla, núcleo puro Node con tests); 2 puente (`/check`, feed en `/progress` y `/result`); 3 runner del userscript + botón «▶ Feed» (actualiza la tabla de botones de userscript/CLAUDE.md); 4 ventana GUI «Escanear Para ti…» y cierre a la modal de escaneo; 5 ventana «Posibles cuentas a seguir» (abrir en Chrome, Guardar, Descartar). Valida con `python -m pytest -q`, `node --check userscript/tampermonkey-save-url.js` y `node userscript/tests/test_pure_core.js`; el DOM de Instagram se prueba a mano y debes decir qué no pudiste probar.
```
