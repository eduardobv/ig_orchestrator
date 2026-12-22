// ==UserScript==
// @name         Guardar URLs Instagram reels + navegación automática
// @namespace    http://tampermonkey.net/
// @version      3.13.0
// @description  Guarda URLs de reels/posts sin Me gusta (se reinicia al cambiar de categoría del perfil), controles compactos de navegación y portapapeles, descarga de stories, runner de jobs de escaneo (GUI del orquestador, por pegado o por puente HTTP local) y escaneo del feed «Para ti»
// @match        https://www.instagram.com/*
// @match        https://sssinstagram.com/*
// @grant        GM_download
// @grant        GM_setValue
// @grant        GM_getValue
// @grant        GM_deleteValue
// @grant        GM_xmlhttpRequest
// @grant        unsafeWindow
// @connect      cdninstagram.com
// @connect      127.0.0.1
// @connect      fbcdn.net
// ==/UserScript==

(function () {
    'use strict';

    // Con @grant GM_download el script corre en sandbox: la página real es unsafeWindow
    // (history y los módulos internos de Instagram viven ahí).
    const paginaWindow = typeof unsafeWindow !== 'undefined' ? unsafeWindow : window;

    // =====================================================================
    // Núcleo puro del runner de job (sin DOM, sin GM_*, sin red). Se prueba
    // con `node userscript/tests/test_pure_core.js`, que extrae este bloque
    // entre los marcadores. No uses aquí nada del navegador.
    // =====================================================================
    // <<PURE-CORE-INICIO>>
    const JOB_SCHEMA = 'ig-scan-job/1';
    const RESULT_SCHEMA = 'ig-scan-result/1';
    const JOB_CODE_ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
    const JOB_MAX_CUENTAS = 50;
    const JOB_ORIGEN_FAVORITAS = 'favorites';
    const JOB_USERNAME_RE = /^[A-Za-z0-9._]{1,30}$/;
    const JOB_PASO_MIN_MS = 1000; // suelo de seguridad para las esperas entre pasos
    const JOB_CUENTA_MIN_S = 10; // suelo de seguridad para la espera entre cuentas

    // Media code -> media id (BigInt). Los códigos largos (posts privados) llevan
    // el id en los 11 primeros caracteres.
    function jobMediaIdDeCode(code) {
        if (typeof code !== 'string' || !code) return null;
        let id = 0n;
        for (const char of code.slice(0, 11)) {
            const value = JOB_CODE_ALPHABET.indexOf(char);
            if (value === -1) return null;
            id = id * 64n + BigInt(value);
        }
        return id;
    }

    function jobRango(valor, porDefecto, min, max) {
        const par = Array.isArray(valor) && valor.length === 2 ? valor : porDefecto;
        const limitar = (n, base) => {
            const num = Number(n);
            return Math.min(max, Math.max(min, Number.isFinite(num) ? Math.round(num) : base));
        };
        const lo = limitar(par[0], porDefecto[0]);
        const hi = limitar(par[1], porDefecto[1]);
        return [lo, Math.max(lo, hi)];
    }

    // Valida y normaliza un job `ig-scan-job/1`. Devuelve {ok, job} o {ok:false, error}.
    function jobNormalizar(raw) {
        if (!raw || typeof raw !== 'object') return { ok: false, error: 'El job no es un objeto JSON' };
        if (raw.schema !== JOB_SCHEMA) return { ok: false, error: `Esquema no soportado (se espera ${JOB_SCHEMA})` };
        if (typeof raw.job_id !== 'string' || !raw.job_id.trim()) return { ok: false, error: 'Falta job_id' };
        if (!Array.isArray(raw.accounts) || !raw.accounts.length) return { ok: false, error: 'El job no trae cuentas' };

        const op = raw.options && typeof raw.options === 'object' ? raw.options : {};
        // Un job de favoritas (source.kind 'favorites') no tiene el tope de 50: el máximo es su
        // número de cuentas (feat-gui-48). El resto de jobs sigue limitado a JOB_MAX_CUENTAS.
        const esFavoritas = !!(raw.source && raw.source.kind === JOB_ORIGEN_FAVORITAS);
        const tope = esFavoritas ? Math.max(1, raw.accounts.length) : JOB_MAX_CUENTAS;
        const maxCuentas = Math.min(tope, Math.max(1, Math.round(Number(op.max_accounts)) || tope));
        const options = {
            stories: op.stories === undefined ? true : !!op.stories,
            mark_like: !!op.mark_like,
            recent_check: [0, 24, 48].includes(Number(op.recent_check)) ? Number(op.recent_check) : 0,
            max_accounts: maxCuentas,
            max_pages: Math.min(50, Math.max(1, Math.round(Number(op.max_pages)) || 8)),
            delay_between_accounts_s: jobRango(op.delay_between_accounts_s, [20, 60], JOB_CUENTA_MIN_S, 3600),
            delay_between_steps_ms: jobRango(op.delay_between_steps_ms, [2500, 6000], JOB_PASO_MIN_MS, 600000),
        };

        const vistos = new Set();
        const accounts = [];
        for (const cuenta of raw.accounts) {
            if (!cuenta || typeof cuenta.username !== 'string' || !JOB_USERNAME_RE.test(cuenta.username)) {
                return { ok: false, error: `Username inválido: ${JSON.stringify(cuenta && cuenta.username)}` };
            }
            const clave = cuenta.username.toLowerCase();
            if (vistos.has(clave)) continue;
            const ownerId = cuenta.owner_id === undefined || cuenta.owner_id === null ? '' : cuenta.owner_id;
            const corte = cuenta.cutoff_media_id === undefined || cuenta.cutoff_media_id === null || cuenta.cutoff_media_id === ''
                ? '0' : cuenta.cutoff_media_id;
            if (typeof ownerId !== 'string' || (ownerId !== '' && !/^\d+$/.test(ownerId))) {
                return { ok: false, error: `owner_id de ${cuenta.username} debe ser un string numérico` };
            }
            if (typeof corte !== 'string' || !/^\d+$/.test(corte)) {
                return { ok: false, error: `cutoff_media_id de ${cuenta.username} debe ser un string numérico` };
            }
            vistos.add(clave);
            accounts.push({
                username: cuenta.username,
                owner_id: ownerId,
                path: typeof cuenta.path === 'string' ? cuenta.path : '',
                cutoff_media_id: corte,
                known_recent_ids: Array.isArray(cuenta.known_recent_ids)
                    ? cuenta.known_recent_ids.filter((x) => typeof x === 'string' && /^\d+$/.test(x)) : [],
                known_story_ids: Array.isArray(cuenta.known_story_ids)
                    ? cuenta.known_story_ids.filter((x) => typeof x === 'string' && /^\d+$/.test(x)) : [],
                private: cuenta.private === true,
            });
        }
        return {
            ok: true,
            job: {
                schema: JOB_SCHEMA,
                job_id: raw.job_id.trim(),
                created_at: typeof raw.created_at === 'string' ? raw.created_at : '',
                options,
                accounts: accounts.slice(0, maxCuentas),
                omitidas_por_tope: Math.max(0, accounts.length - maxCuentas),
            },
        };
    }

    // items = [{code, tipo, fijado}] en orden de página (más nuevo primero, salvo los fijados).
    // - `alcanzado`: hay un item NO fijado con id <= corte. No se busca el post del corte: basta
    //   uno más antiguo (los ids crecen con el tiempo), así que da igual que la cuenta haya
    //   borrado el post exacto o todo lo anterior.
    // - `nuevos`: los no fijados con id > corte, más TODOS los fijados (nuevos o antiguos; el GUI
    //   descarta al importar los que ya están en media_index). Sin repetidos (un reel sale en el
    //   grid y en /reels/), del más nuevo al más antiguo.
    // - Fijados no detectados: en las 3 primeras posiciones, un item con algún id mayor detrás está
    //   fuera de orden, así que se trata como fijado (evita cortar el escaneo por un fijado antiguo).
    function jobListaConFijados(items) {
        const lista = [];
        for (const item of items) {
            const id = jobMediaIdDeCode(item.code);
            if (id !== null) lista.push({ item, id, fijado: !!item.fijado });
        }
        lista.forEach((entrada, i) => {
            if (!entrada.fijado && i < 3 && lista.slice(i + 1).some((otra) => otra.id > entrada.id)) {
                entrada.fijado = true;
            }
        });
        return lista;
    }

    // Fase 4 (recent_check): los `n` primeros items NO fijados de UN grid, en orden de página.
    function jobRecientesNoFijados(items, n) {
        return jobListaConFijados(items).filter((e) => !e.fijado).slice(0, Math.max(0, n)).map((e) => e.item);
    }

    // Fase 4: de los `n` primeros no fijados de un grid, los que NO están en `conocidos` (ids de
    // disco, strings) y son <= corte (los > corte ya van en `urls`). Un post desarchivado reaparece
    // en su posición original por fecha, así que cae dentro de esos `n`.
    function jobCalcularGaps(items, corte, conocidos, n) {
        if (!(n > 0)) return [];
        const limite = BigInt(corte || '0');
        const sabidos = new Set(conocidos || []);
        const vistos = new Set();
        const huecos = [];
        for (const item of jobRecientesNoFijados(items, n)) {
            const id = jobMediaIdDeCode(item.code);
            if (id === null || id > limite || sabidos.has(id.toString()) || vistos.has(item.code)) continue;
            vistos.add(item.code);
            huecos.push({ code: item.code, tipo: item.tipo });
        }
        return huecos;
    }

    function jobClasificarGrid(items, corte) {
        const limite = BigInt(corte || '0');
        const lista = jobListaConFijados(items);
        const porCodigo = new Map();
        let alcanzado = false;
        let newest = null;
        for (const { item, id, fijado } of lista) {
            if (newest === null || id > newest) newest = id;
            if (!fijado && id <= limite) {
                alcanzado = true;
                continue;
            }
            if (!porCodigo.has(item.code)) porCodigo.set(item.code, { tipo: item.tipo, code: item.code, fijado, id });
        }
        const nuevos = Array.from(porCodigo.values())
            .sort((x, y) => (x.id > y.id ? -1 : x.id < y.id ? 1 : 0))
            .map(({ code, tipo, fijado }) => ({ code, tipo, fijado }));
        return { alcanzado, nuevos, newest: newest === null ? null : newest.toString() };
    }

    function jobUrlDeItem(item) {
        return `https://www.instagram.com/${item.tipo === 'reel' ? 'reel' : 'p'}/${item.code}/`;
    }

    // ---- Cuentas privadas (feat-gui-51) ----------------------------------------------
    // El bot no puede con los posts de una cuenta privada; si la sesión la sigue, Chrome los baja.
    // Los posts de una privada llevan un código largo (~39 caracteres; los públicos, 11).
    const JOB_CODIGO_PUBLICO_MAX = 14;

    // ¿Se bajan en Chrome los posts/reels nuevos de la cuenta? Marca del catálogo o códigos largos.
    function jobPrivadaActiva(cuentaJob, items) {
        if (cuentaJob && cuentaJob.private === true) return true;
        return (items || []).some((it) => typeof it.code === 'string' && it.code.length > JOB_CODIGO_PUBLICO_MAX);
    }

    // De los `nuevos` de jobClasificarGrid, los de id > corte (los fijados antiguos y los huecos van
    // al lote: el GUI los filtra contra el disco y la ejecución los baja por HTTP).
    function jobPrivadasPendientes(nuevos, corte) {
        const limite = BigInt(corte || '0');
        return (nuevos || []).filter((it) => {
            const id = jobMediaIdDeCode(it.code);
            return id !== null && id > limite;
        }).map((it) => ({ code: it.code, tipo: it.tipo }));
    }

    // Item de /api/v1/media/<id>/info/ -> [{pk, url, ext, ruta}] (mejor resolución de cada elemento).
    // Rutas como el GUI: reel con vídeo -> <user>/reels/<pk>.mp4; lo demás -> <user>/<pk>.<ext>.
    function jobPrivadaArchivos(username, tipo, item) {
        if (!item || typeof item !== 'object') return [];
        const elementos = Array.isArray(item.carousel_media) && item.carousel_media.length ? item.carousel_media : [item];
        const mayor = (lista) => (Array.isArray(lista) ? lista : [])
            .filter((c) => c && typeof c.url === 'string')
            .reduce((a, b) => (!a || (b.width || 0) * (b.height || 0) > (a.width || 0) * (a.height || 0) ? b : a), null);
        const archivos = [];
        for (const el of elementos) {
            const pk = typeof el.pk === 'string' && /^\d+$/.test(el.pk) ? el.pk : String(el.id || '').split('_')[0];
            if (!/^\d+$/.test(pk)) return [];
            const video = mayor(el.video_versions);
            const imagen = video ? null : mayor(el.image_versions2 && el.image_versions2.candidates);
            const medio = video || imagen;
            if (!medio) return [];
            let ext = 'mp4';
            if (!video) {
                const m = /\.(jpe?g|png|webp)(?:$|[?#])/i.exec(medio.url.split('?')[0] + '?');
                ext = m ? m[1].toLowerCase() : 'jpg';
            }
            const carpeta = video && tipo === 'reel' ? `${username}/reels` : username;
            archivos.push({ pk, url: medio.url, ext, ruta: `${carpeta}/${pk}.${ext}` });
        }
        return archivos;
    }

    // Texto visible de la página -> 'GRID' | 'NOT_FOUND' | 'PRIVATE' | 'RATE' | 'EMPTY' | null (aún cargando).
    function jobClasificarTexto(texto, tieneGrid) {
        if (tieneGrid) return 'GRID';
        const t = String(texto || '');
        if (/esta p[aá]gina no est[aá] disponible|page isn.t available|couldn.t find this page|no se pudo encontrar esta p[aá]gina/i.test(t)) return 'NOT_FOUND';
        if (/esta cuenta es privada|this account is private/i.test(t)) return 'PRIVATE';
        if (/espera unos minutos|wait a few minutes|try again later|vuelve a intentarlo m[aá]s tarde|demasiadas solicitudes/i.test(t)) return 'RATE';
        if (/a[uú]n no hay publicaciones|todav[ií]a no hay publicaciones|no posts yet/i.test(t)) return 'EMPTY';
        return null;
    }

    function jobFechaLocalISO(fecha) {
        const dos = (n) => String(n).padStart(2, '0');
        return `${fecha.getFullYear()}-${dos(fecha.getMonth() + 1)}-${dos(fecha.getDate())}`
            + `T${dos(fecha.getHours())}:${dos(fecha.getMinutes())}:${dos(fecha.getSeconds())}`;
    }

    // Cuenta en curso -> entrada del `ig-scan-result/1` (solo campos del contrato).
    function jobCuentaAResultado(cuenta) {
        return {
            username: cuenta.username,
            status: cuenta.status || 'ERROR',
            owner_id_seen: cuenta.owner_id_seen || '',
            current_username: cuenta.current_username || null,
            urls: Array.isArray(cuenta.urls) ? cuenta.urls : [],
            newest_media_id: cuenta.newest_media_id || null,
            pages_scanned: cuenta.pages_scanned || 0,
            stories: cuenta.stories || { downloaded: 0, skipped: 0, dir: null },
            liked: !!cuenta.liked,
            gaps: Array.isArray(cuenta.gaps) ? cuenta.gaps : [],
            notes: Array.isArray(cuenta.notes) ? cuenta.notes : [],
            private_downloads: cuenta.privadas && typeof cuenta.privadas === 'object'
                ? { downloaded: cuenta.privadas.downloaded || [], failed: cuenta.privadas.failed || [] }
                : { downloaded: [], failed: [] },
        };
    }

    function jobConstruirResultado(job, resultados, abortado, iniciadoEn, finalizadoEn) {
        return {
            schema: RESULT_SCHEMA,
            job_id: job.job_id,
            aborted: abortado || null,
            started_at: iniciadoEn,
            finished_at: finalizadoEn,
            accounts: resultados,
        };
    }

    // «Código de enlace» del puente del GUI: `puerto:token`. Devuelve {puerto, token} o null.
    function bridgeParsearCodigo(texto) {
        const m = /^\s*(\d{2,5}):([A-Za-z0-9_-]{8,128})\s*$/.exec(String(texto || ''));
        if (!m) return null;
        const puerto = Number(m[1]);
        return puerto >= 1024 && puerto <= 65535 ? { puerto, token: m[2] } : null;
    }

    // Stories por bajar: fuera las ya bajadas aquí y las que ya tiene la instancia principal (feat-uc4-16).
    function storyPendientes(items, bajadas, conocidas, forzar) {
        if (forzar) return items;
        const tenidas = new Set([...(bajadas || []), ...(conocidas || [])].map(String));
        return items.filter((it) => !tenidas.has(String(it.pk)));
    }

    // `#tm-bridge=puerto:token` en la URL: el GUI abre Chrome así para conectar solo (feat-gui-76).
    function bridgeCodigoDeHash(hash) {
        const m = /^#tm-bridge=(.+)$/.exec(String(hash || ''));
        if (!m) return null;
        return bridgeParsearCodigo(m[1]) ? m[1].trim() : null;
    }

    // Cuerpo de POST /progress tras cerrar una cuenta (resultados = entradas ya del contrato).
    function bridgeProgreso(job, resultados) {
        const ultima = resultados.length ? resultados[resultados.length - 1] : null;
        const urls = resultados.reduce((n, r) => n + (r.urls ? r.urls.length : 0), 0);
        const stories = resultados.reduce((n, r) => n + ((r.stories && r.stories.downloaded) || 0), 0);
        return {
            job_id: job.job_id,
            index: resultados.length,
            total: job.accounts.length,
            username: ultima ? ultima.username : '',
            status: ultima ? ultima.status : '',
            urls_total: urls,
            stories_total: stories,
            last_url: ultima && ultima.urls && ultima.urls.length ? ultima.urls[0] : '',
            // Resultado completo de la última cuenta: el GUI lo guarda al momento (feat-gui-50), así lo
            // escaneado no se pierde aunque el job no termine.
            account: ultima,
        };
    }

    // Modo del panel («Automatic»): un job en curso en esta pestaña fuerza el modo automático; si no,
    // manda lo guardado ('1' = automático; por defecto manual).
    function uiModoAutomatico(guardado, hayJobActivo) {
        return !!hayJobActivo || guardado === '1';
    }

    // ---- Escaneo del feed «Para ti» (feat-gui-59, fase 1: solo lógica pura; el runner es la fase 3) ----
    const FEED_JOB_SCHEMA = 'ig-feed-job/1';
    const FEED_RESULT_SCHEMA = 'ig-feed-result/1';
    const FEED_MAX_LIMITE = 500;
    // Selectores y textos de Instagram (español) en un solo sitio: cambian con el idioma y con la web.
    const FEED_SEL = {
        compartir: /^Compartir publicación de (.+)$/, // aria-label del botón Compartir de cada post
        historia: /^Historia de (.+), (no vista|vista)$/, // aria-label del botón de la bandeja (texto de «vista» sin confirmar)
        enlacePost: /\/(?:p|reel)\/([A-Za-z0-9_-]{11,64})\//, // los reels también salen como /p/
        enlacePerfil: /^\/([A-Za-z0-9._]{1,30})\/$/,
        rutasReservadas: ['p', 'reel', 'reels', 'explore', 'stories', 'accounts', 'direct', 'tv'],
    };

    function feedLimitar(valor, porDefecto, min, max) {
        const num = Math.round(Number(valor));
        return Math.min(max, Math.max(min, Number.isFinite(num) ? num : porDefecto));
    }

    // Valida y normaliza un job `ig-feed-job/1` (mismos topes que `chrome_scan/feed.py`).
    function feedNormalizar(raw) {
        if (!raw || typeof raw !== 'object') return { ok: false, error: 'El job no es un objeto JSON' };
        if (raw.schema !== FEED_JOB_SCHEMA) return { ok: false, error: `Esquema no soportado (se espera ${FEED_JOB_SCHEMA})` };
        if (typeof raw.job_id !== 'string' || !raw.job_id.trim()) return { ok: false, error: 'Falta job_id' };
        const lim = raw.limits && typeof raw.limits === 'object' ? raw.limits : {};
        const op = raw.options && typeof raw.options === 'object' ? raw.options : {};
        const conocidas = [];
        const vistas = new Set();
        for (const nombre of Array.isArray(raw.known_accounts) ? raw.known_accounts : []) {
            if (typeof nombre !== 'string' || !JOB_USERNAME_RE.test(nombre)) continue;
            const clave = nombre.toLowerCase();
            if (vistas.has(clave)) continue;
            vistas.add(clave);
            conocidas.push(nombre);
        }
        return {
            ok: true,
            job: {
                schema: FEED_JOB_SCHEMA,
                job_id: raw.job_id,
                limits: {
                    stories: feedLimitar(lim.stories, 10, 0, FEED_MAX_LIMITE),
                    posts: feedLimitar(lim.posts, 20, 0, FEED_MAX_LIMITE),
                    new_accounts: feedLimitar(lim.new_accounts, 10, 0, FEED_MAX_LIMITE),
                },
                options: {
                    skip_seen_stories: op.skip_seen_stories === undefined ? true : !!op.skip_seen_stories,
                    no_news_presses: feedLimitar(op.no_news_presses, 5, 1, 50),
                    max_steps: feedLimitar(op.max_steps, 200, 1, 2000),
                    wait_new_s: feedLimitar(op.wait_new_s, 4, 1, 30),
                    delay_between_accounts_s: jobRango(op.delay_between_accounts_s, [20, 60], JOB_CUENTA_MIN_S, 3600),
                    delay_between_steps_ms: jobRango(op.delay_between_steps_ms, [2500, 6000], JOB_PASO_MIN_MS, 600000),
                    speed_mode: typeof op.speed_mode === 'string' ? op.speed_mode : 'medium',
                },
                known_accounts: conocidas,
            },
        };
    }

    // Datos ya leídos del DOM de un <article> -> post del feed, o null (anuncio: sin enlace /p/ ni /reel/).
    // datos = { enlaces: [href], ariaCompartir: string, enlacesPerfil: [href], botonSeguir: bool }
    function feedPostDeDatos(datos) {
        if (!datos || typeof datos !== 'object') return null;
        let shortcode = null;
        for (const href of Array.isArray(datos.enlaces) ? datos.enlaces : []) {
            const m = FEED_SEL.enlacePost.exec(String(href || ''));
            if (m) { shortcode = m[1]; break; }
        }
        if (!shortcode) return null;
        const id = jobMediaIdDeCode(shortcode);
        if (id === null) return null;
        let username = null;
        const compartir = FEED_SEL.compartir.exec(String(datos.ariaCompartir || '').trim());
        if (compartir && JOB_USERNAME_RE.test(compartir[1])) username = compartir[1];
        if (!username) {
            for (const href of Array.isArray(datos.enlacesPerfil) ? datos.enlacesPerfil : []) {
                const m = FEED_SEL.enlacePerfil.exec(String(href || ''));
                if (m && !FEED_SEL.rutasReservadas.includes(m[1].toLowerCase())) { username = m[1]; break; }
            }
        }
        if (!username) return null;
        return { shortcode, media_id: id.toString(), username, follow: !!datos.botonSeguir };
    }

    // aria-label de un botón de la bandeja -> { username, vista } (vista = null si el texto no se reconoce).
    function feedHistoriaDeAria(aria) {
        const m = FEED_SEL.historia.exec(String(aria || '').trim());
        if (!m || !JOB_USERNAME_RE.test(m[1])) return null;
        return { username: m[1], vista: m[2] === 'vista' };
    }

    // Bandeja [{username, vista}] -> usernames a procesar en orden: solo controladas (job.known_accounts)
    // y, con skip_seen_stories, sin las de historia ya vista.
    function feedElegirStories(entradas, job) {
        const controladas = new Set(job.known_accounts.map((n) => n.toLowerCase()));
        const hechas = new Set();
        const elegidas = [];
        for (const e of Array.isArray(entradas) ? entradas : []) {
            if (!e || typeof e.username !== 'string') continue;
            const clave = e.username.toLowerCase();
            if (hechas.has(clave) || !controladas.has(clave)) continue;
            hechas.add(clave);
            if (job.options.skip_seen_stories && e.vista === true) continue;
            elegidas.push(e.username);
        }
        return elegidas;
    }

    // Estado del escaneo (objetos planos: se guarda tal cual en GM_setValue).
    function feedCrearContexto(job) {
        return {
            job,
            contadores: { stories: 0, posts: 0, nuevas: 0 },
            stories: [],
            posts: [],
            nuevas: [], // toda cuenta desconocida vista; `contada` = suma al límite (no estaba guardada, P2)
            vistos: {}, // shortcode -> true
            existentes: [], // posts de cuentas controladas que ya estaban descargados (se informan, no suman)
            registro: [], // TODO lo visto, en orden, con su veredicto (informe del feed, feat-gui-64)
            bandeja: {}, // username en minúsculas -> true: historias de la bandeja ya anotadas
            pasos: 0,
            sinNovedades: 0,
        };
    }

    function feedRegistro(ctx) {
        if (!Array.isArray(ctx.registro)) ctx.registro = [];
        if (!ctx.bandeja || typeof ctx.bandeja !== 'object') ctx.bandeja = {};
        return ctx.registro;
    }

    // Anota las historias de la bandeja que aún no se habían visto (una fila por cuenta, en orden).
    // Veredicto inicial: no controlada / vista (se omite) / pendiente (se resuelve al tratarla o, al final, es «fuera de límite»).
    function feedAnotarBandeja(ctx, entradas) {
        const registro = feedRegistro(ctx);
        const controladas = new Set(ctx.job.known_accounts.map((n) => n.toLowerCase()));
        let nuevas = 0;
        for (const e of Array.isArray(entradas) ? entradas : []) {
            if (!e || typeof e.username !== 'string') continue;
            const clave = e.username.toLowerCase();
            if (ctx.bandeja[clave]) continue;
            ctx.bandeja[clave] = true;
            nuevas += 1;
            let veredicto = 'story_pending';
            if (!controladas.has(clave)) veredicto = 'story_uncontrolled';
            else if (ctx.job.options.skip_seen_stories && e.vista === true) veredicto = 'story_seen';
            registro.push({ kind: 'story', username: e.username, verdict: veredicto });
        }
        return nuevas;
    }

    // Una cuenta suma al límite de stories solo si bajó >= 1 story nueva (decisión 3).
    function feedRegistrarStory(ctx, username, resumen) {
        const bajadas = Number(resumen && resumen.downloaded) || 0;
        const registro = feedRegistro(ctx);
        const fila = registro.find((r) => r.kind === 'story' && r.username.toLowerCase() === String(username).toLowerCase());
        const veredicto = bajadas >= 1 ? 'story_downloaded' : 'story_no_new';
        if (fila) {
            fila.verdict = veredicto;
            fila.count = bajadas;
        } else {
            registro.push({ kind: 'story', username, verdict: veredicto, count: bajadas });
        }
        if (bajadas < 1) return false;
        ctx.contadores.stories += 1;
        ctx.stories.push({
            username,
            downloaded: bajadas,
            skipped: Number(resumen.skipped) || 0,
            dir: (resumen && resumen.dir) || '',
        });
        return true;
    }

    function feedStoriesLlenas(ctx) {
        return ctx.contadores.stories >= ctx.job.limits.stories;
    }

    // Aplica la respuesta de `POST /check` {state, candidate_known} a un post. Devuelve qué pasó:
    // 'duplicate' | 'downloaded' | 'ignored' | 'added' | 'full' | 'new_account' | 'known_account' | 'seen_again'.
    function feedRegistrarPost(ctx, post, respuesta) {
        if (ctx.vistos[post.shortcode]) return 'duplicate';
        ctx.vistos[post.shortcode] = true;
        const estado = respuesta && respuesta.state;
        const nota = (veredicto) => {
            feedRegistro(ctx).push({ kind: 'post', username: post.username, shortcode: post.shortcode, verdict: veredicto });
        };
        if (estado === 'downloaded') {
            nota('post_downloaded');
            if (!Array.isArray(ctx.existentes)) ctx.existentes = [];
            ctx.existentes.push({ shortcode: post.shortcode, username: post.username });
            return 'downloaded';
        }
        if (estado === 'pending') {
            if (ctx.contadores.posts >= ctx.job.limits.posts) {
                nota('post_over_limit');
                return 'full';
            }
            nota('post_added');
            ctx.contadores.posts += 1;
            ctx.posts.push({ shortcode: post.shortcode, media_id: post.media_id, username: post.username });
            return 'added';
        }
        if (estado !== 'unknown_account') { // uncontrolled / invalid
            nota(estado === 'uncontrolled' ? 'post_uncontrolled' : 'post_invalid');
            return 'ignored';
        }
        // Sus posts nunca entran al batch (P3): solo se guarda la cuenta.
        const clave = post.username.toLowerCase();
        const previa = ctx.nuevas.find((n) => n.username.toLowerCase() === clave);
        if (previa) {
            previa.posts_seen += 1;
            previa.follow = previa.follow || !!post.follow;
            nota(previa.contada ? 'post_unknown_saved' : 'post_unknown_known');
            return 'seen_again';
        }
        const guardada = !!(respuesta && respuesta.candidate_known);
        if (!guardada && ctx.contadores.nuevas >= ctx.job.limits.new_accounts) {
            nota('post_unknown_over_limit');
            return 'full';
        }
        nota(guardada ? 'post_unknown_known' : 'post_unknown_saved');
        if (!guardada) ctx.contadores.nuevas += 1;
        ctx.nuevas.push({
            username: post.username,
            example_shortcode: post.shortcode,
            follow: !!post.follow,
            posts_seen: 1,
            contada: !guardada,
        });
        return guardada ? 'known_account' : 'new_account';
    }

    // El límite de posts manda: con posts > 0 el escaneo se corta al llegar a él (las cuentas nuevas solo
    // se recogen por el camino). Con posts = 0 manda el de cuentas nuevas; con ambos a 0 no hay bucle.
    function feedPostsLlenos(ctx) {
        const lim = ctx.job.limits;
        if (lim.posts > 0) return ctx.contadores.posts >= lim.posts;
        return ctx.contadores.nuevas >= lim.new_accounts;
    }

    // Tras UNA pulsación de PageDown: ¿aparecieron posts nuevos?
    function feedRegistrarPaso(ctx, huboNovedades) {
        ctx.pasos += 1;
        ctx.sinNovedades = huboNovedades ? 0 : ctx.sinNovedades + 1;
    }

    // Motivo de fin del bucle de posts, o null para seguir.
    function feedMotivoFin(ctx) {
        if (feedPostsLlenos(ctx)) return 'limits';
        if (ctx.sinNovedades >= ctx.job.options.no_news_presses) return 'FIN_DEL_FEED';
        if (ctx.pasos >= ctx.job.options.max_steps) return 'MAX_STEPS';
        return null;
    }

    function feedConstruirResultado(ctx, abortado, motivo, iniciadoEn, finalizadoEn) {
        return {
            schema: FEED_RESULT_SCHEMA,
            job_id: ctx.job.job_id,
            aborted: abortado || null,
            stopped_by: abortado || motivo || '',
            started_at: iniciadoEn,
            finished_at: finalizadoEn,
            steps: ctx.pasos,
            stories: ctx.stories,
            posts: ctx.posts,
            already_downloaded: Array.isArray(ctx.existentes) ? ctx.existentes : [],
            seen: feedRegistro(ctx).map((r) => (r.verdict === 'story_pending' ? { ...r, verdict: 'story_over_limit' } : r)),
            new_accounts: ctx.nuevas.map((n) => ({
                username: n.username,
                example_shortcode: n.example_shortcode,
                follow: n.follow,
                posts_seen: n.posts_seen,
            })),
        };
    }

    // ---- Puente del feed (feat-gui-60): cuerpos de POST /check y /progress ----
    const FEED_CHECK_MAX = 100; // posts por POST /check (tope del GUI: MAX_CHECK_POSTS)

    // Posts [{shortcode, username, ...}] -> cuerpos de /check de hasta FEED_CHECK_MAX (solo los campos que el GUI lee).
    function feedCuerposCheck(job, posts) {
        const cuerpos = [];
        for (let i = 0; i < posts.length; i += FEED_CHECK_MAX) {
            cuerpos.push({
                job_id: job.job_id,
                posts: posts.slice(i, i + FEED_CHECK_MAX).map((p) => ({ shortcode: p.shortcode, username: p.username })),
            });
        }
        return cuerpos;
    }

    // Texto de la respuesta de /check -> { shortcode: {state, candidate_known?} }, o null si no es válida.
    function feedRespuestasCheck(texto) {
        let datos;
        try { datos = JSON.parse(texto); } catch (error) { return null; }
        if (!datos || !Array.isArray(datos.results)) return null;
        const mapa = {};
        for (const r of datos.results) {
            if (r && typeof r.shortcode === 'string' && typeof r.state === 'string') mapa[r.shortcode] = r;
        }
        return mapa;
    }

    // Cuerpo de POST /progress del feed: fase ('stories' | 'posts'), contadores y último usuario tratado.
    function feedProgreso(ctx, fase, ultimoUsuario) {
        return {
            job_id: ctx.job.job_id,
            phase: fase,
            counters: { stories: ctx.contadores.stories, posts: ctx.contadores.posts, new_accounts: ctx.contadores.nuevas },
            limits: ctx.job.limits,
            steps: ctx.pasos,
            username: ultimoUsuario || '',
        };
    }
    // ¿Cambió la pestaña del perfil (Publicaciones <-> Reels...)? Solo cuenta si ambas
    // son categorías conocidas: abrir un post (sin categoría) no es un cambio.
    function perfilCambioDePestana(anterior, nueva) {
        return Boolean(anterior && nueva && anterior !== nueva);
    }

    // ---- Escaneo de cuentas nuevas (feat-gui-67; contrato `ig-newscan-job/1` -> `ig-newscan-result/1`) ----
    // Solo lectura: owner id, fecha del primer post, URLs de posts/reels/highlights. El tipado (reel o
    // post) lo decide la clave común = media code (11 primeros caracteres): si el código sale en la pestaña
    // Reels, o su enlace del grid es /reel/…, es reel; un código nunca está en las dos listas.
    const NEWSCAN_JOB_SCHEMA = 'ig-newscan-job/1';
    const NEWSCAN_RESULT_SCHEMA = 'ig-newscan-result/1';
    const NEWSCAN_MAX_CUENTAS = 50;
    const NEWSCAN_MAX_PAGES = 5000;
    const NEWSCAN_EPOCH_MS = 1314220021721n; // época de los ids de Instagram
    const NEWSCAN_CODE_RE = /^[A-Za-z0-9_-]{11,64}$/;

    // Valida y normaliza un job `ig-newscan-job/1`. Devuelve {ok, job} o {ok:false, error}.
    function newscanNormalizar(raw) {
        if (!raw || typeof raw !== 'object') return { ok: false, error: 'El job no es un objeto JSON' };
        if (raw.schema !== NEWSCAN_JOB_SCHEMA) return { ok: false, error: `Esquema no soportado (se espera ${NEWSCAN_JOB_SCHEMA})` };
        if (typeof raw.job_id !== 'string' || !raw.job_id.trim()) return { ok: false, error: 'Falta job_id' };
        if (!Array.isArray(raw.accounts) || !raw.accounts.length) return { ok: false, error: 'El job no trae cuentas' };
        const op = raw.options && typeof raw.options === 'object' ? raw.options : {};
        const options = {
            max_pages: Math.min(NEWSCAN_MAX_PAGES, Math.max(1, Math.round(Number(op.max_pages)) || 400)),
            delay_between_accounts_s: jobRango(op.delay_between_accounts_s, [20, 60], JOB_CUENTA_MIN_S, 3600),
            delay_between_steps_ms: jobRango(op.delay_between_steps_ms, [2500, 6000], JOB_PASO_MIN_MS, 600000),
            speed_mode: typeof op.speed_mode === 'string' ? op.speed_mode : 'medium',
        };
        const vistos = new Set();
        const accounts = [];
        for (const cuenta of raw.accounts) {
            if (!cuenta || typeof cuenta.username !== 'string' || !JOB_USERNAME_RE.test(cuenta.username)) {
                return { ok: false, error: `Username inválido: ${JSON.stringify(cuenta && cuenta.username)}` };
            }
            const clave = cuenta.username.toLowerCase();
            if (vistos.has(clave)) continue;
            vistos.add(clave);
            accounts.push({ username: cuenta.username, path: typeof cuenta.path === 'string' ? cuenta.path : '' });
        }
        return {
            ok: true,
            job: {
                schema: NEWSCAN_JOB_SCHEMA,
                job_id: raw.job_id.trim(),
                created_at: typeof raw.created_at === 'string' ? raw.created_at : '',
                options,
                accounts: accounts.slice(0, NEWSCAN_MAX_CUENTAS),
                omitidas_por_tope: Math.max(0, accounts.length - NEWSCAN_MAX_CUENTAS),
            },
        };
    }

    // Fecha local AAAA-MM-DD de un media id (string) = (id >> 23) + época de Instagram.
    function newscanFechaDeId(id) {
        if (typeof id !== 'string' || !/^\d+$/.test(id)) return '';
        const f = new Date(Number((BigInt(id) >> 23n) + NEWSCAN_EPOCH_MS));
        const dos = (n) => String(n).padStart(2, '0');
        return `${f.getFullYear()}-${dos(f.getMonth() + 1)}-${dos(f.getDate())}`;
    }

    // Post más antiguo = id mínimo de TODO lo recogido (los fijados salen arriba: ni el primero ni el último
    // de la lista sirven). Devuelve {code, id (string), date} o null.
    function newscanPrimerPost(codigos) {
        let mejor = null;
        for (const code of codigos || []) {
            const id = jobMediaIdDeCode(code);
            if (id !== null && (mejor === null || id < mejor.id)) mejor = { code, id };
        }
        return mejor ? { code: mejor.code, id: mejor.id.toString(), date: newscanFechaDeId(mejor.id.toString()) } : null;
    }

    // items = [{code, tipo: 'p'|'reel', fijado}] de la pestaña Publicaciones y de la pestaña Reels.
    // Devuelve URLs canónicas sin duplicados (clave = 11 primeros caracteres; el reel gana), del más
    // nuevo al más antiguo, y todos los códigos vistos.
    function newscanClasificarUrls(postsItems, reelsItems) {
        const porClave = new Map();
        const anotar = (item, deLaPestanaReels) => {
            if (!item || !NEWSCAN_CODE_RE.test(String(item.code || ''))) return;
            const clave = item.code.slice(0, 11);
            const id = jobMediaIdDeCode(item.code);
            if (id === null) return;
            const reel = deLaPestanaReels || item.tipo === 'reel';
            const previo = porClave.get(clave);
            if (previo) {
                if (reel) previo.reel = true;
                if (item.code.length > previo.code.length) previo.code = item.code;
            } else {
                porClave.set(clave, { code: item.code, id, reel });
            }
        };
        (postsItems || []).forEach((i) => anotar(i, false));
        (reelsItems || []).forEach((i) => anotar(i, true));
        const lista = Array.from(porClave.values()).sort((a, b) => (a.id < b.id ? 1 : a.id > b.id ? -1 : 0));
        const url = (e) => `https://www.instagram.com/${e.reel ? 'reel' : 'p'}/${e.code}/`;
        return {
            posts: lista.filter((e) => !e.reel).map(url),
            reels: lista.filter((e) => e.reel).map(url),
            codigos: lista.map((e) => e.code),
        };
    }

    // hrefs de la bandeja del perfil -> URLs de highlights, sin duplicados (por id), en orden de aparición.
    function newscanHighlights(hrefs) {
        const vistos = new Set();
        const urls = [];
        for (const href of hrefs || []) {
            const m = /\/stories\/highlights\/(\d{8,25})\//.exec(String(href || ''));
            if (m && !vistos.has(m[1])) {
                vistos.add(m[1]);
                urls.push(`https://www.instagram.com/stories/highlights/${m[1]}/`);
            }
        }
        return urls;
    }

    // Cuenta en curso -> entrada de `ig-newscan-result/1`. La fecha del primer post solo se da con status OK
    // (grid recorrido hasta su fin real): con el tope de páginas no se puede inventar.
    function newscanCuentaAResultado(cuenta) {
        const clas = newscanClasificarUrls(cuenta.postsItems, cuenta.reelsItems);
        const status = cuenta.status || 'ERROR';
        const primero = status === 'OK' ? newscanPrimerPost(clas.codigos) : null;
        return {
            username: cuenta.username,
            status,
            owner_id: cuenta.owner_id || '',
            current_username: cuenta.current_username || null,
            first_post_date: primero ? primero.date : '',
            first_post_media_id: primero ? primero.id : '',
            path: cuenta.path || '',
            posts: clas.posts,
            reels: clas.reels,
            highlights: Array.isArray(cuenta.highlights) ? cuenta.highlights : [],
            private: clas.codigos.some((c) => c.length > 11),
            pages_scanned: cuenta.pages_scanned || 0,
            notes: Array.isArray(cuenta.notes) ? cuenta.notes : [],
        };
    }

    function newscanConstruirResultado(job, resultados, abortado, iniciadoEn, finalizadoEn) {
        return {
            schema: NEWSCAN_RESULT_SCHEMA,
            job_id: job.job_id,
            aborted: abortado || null,
            started_at: iniciadoEn,
            finished_at: finalizadoEn,
            accounts: resultados,
        };
    }

    // Cuerpo de POST /progress tras cerrar una cuenta (`account` = entrada completa; el GUI la guarda al llegar).
    function newscanProgreso(job, resultados) {
        const ultima = resultados.length ? resultados[resultados.length - 1] : null;
        const urls = resultados.reduce((n, r) => n + r.posts.length + r.reels.length + r.highlights.length, 0);
        return {
            job_id: job.job_id,
            index: resultados.length,
            total: job.accounts.length,
            username: ultima ? ultima.username : '',
            status: ultima ? ultima.status : '',
            urls_total: urls,
            account: ultima,
        };
    }

    // <<PURE-CORE-FIN>>

    const DELAY_MS = 1000;
    const NEXT_DELAY_MS = 2000;
    const URLS_STORAGE_KEY = 'instagram_urls';
    const TAB_SESSION_KEY = 'instagram_urls_tab_session';
    const POPUP_POSITION_KEY = 'instagram_urls_popup_position';
    const LAST_MEDIA_CODE_KEY = 'instagram_urls_last_media_code';
    const URL_COUNT_MAX = 9999;
    const POPUP_WIDTH = 500;
    const POPUP_HEIGHT = 600;
    const STORY_DOWNLOADER_URL = 'https://sssinstagram.com/es';
    const STORY_HASH_PREFIX = 'tm-story=';

    function esPaginaDescargadorStory() {
        return /(?:^|\.)sssinstagram\.com$/i.test(window.location.hostname);
    }

    function extraerUsernameDesdeHashStory() {
        const hash = window.location.hash.replace(/^#/, '');
        if (!hash.startsWith(STORY_HASH_PREFIX)) return null;

        try {
            const username = decodeURIComponent(hash.slice(STORY_HASH_PREFIX.length)).trim();
            return /^[A-Za-z0-9._]+$/.test(username) ? username : null;
        } catch (error) {
            console.warn('No se pudo leer el username de story del hash:', error);
            return null;
        }
    }

    function asignarValorInput(input, value) {
        const descriptor = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value');
        if (descriptor?.set) {
            descriptor.set.call(input, value);
        } else {
            input.value = value;
        }

        input.dispatchEvent(new Event('input', { bubbles: true }));
        input.dispatchEvent(new InputEvent('input', {
            bubbles: true,
            data: value,
            inputType: 'insertFromPaste',
        }));
        input.dispatchEvent(new Event('change', { bubbles: true }));
    }

    function rellenarInputDescargadorStory(storyUrl) {
        const intentar = () => {
            const input = document.querySelector('#input.form__input, input#input, input.form__input[type="text"]');
            if (!input) return false;

            asignarValorInput(input, storyUrl);
            input.focus();
            return input.value === storyUrl;
        };

        if (intentar()) return;

        const observer = new MutationObserver(() => {
            if (intentar()) observer.disconnect();
        });
        observer.observe(document.documentElement, { childList: true, subtree: true });
        window.setTimeout(() => observer.disconnect(), 15000);
    }

    if (esPaginaDescargadorStory()) {
        const username = extraerUsernameDesdeHashStory();
        if (username) {
            const storyUrl = `https://www.instagram.com/stories/${username}/`;
            const iniciarRelleno = () => rellenarInputDescargadorStory(storyUrl);

            if (document.readyState === 'loading') {
                document.addEventListener('DOMContentLoaded', iniciarRelleno, { once: true });
            } else {
                iniciarRelleno();
            }
        }
        return;
    }

    function obtenerURLs() {
        try {
            const urls = JSON.parse(localStorage.getItem(URLS_STORAGE_KEY) || '[]');
            return Array.isArray(urls) ? urls : [];
        } catch (error) {
            console.error('No se pudo leer el listado de URLs:', error);
            return [];
        }
    }

    function estaPestanaNueva() {
        try {
            return sessionStorage.getItem(TAB_SESSION_KEY) !== '1';
        } catch (error) {
            return false;
        }
    }

    function marcarPestanaInicializada() {
        try {
            sessionStorage.setItem(TAB_SESSION_KEY, '1');
        } catch (error) {
            console.warn('No se pudo marcar la pestaña como inicializada:', error);
        }
    }

    function actualizarContadorClear() {
        const button = document.querySelector('#tm-url-controls .tm-clear-button');
        const badge = button?.querySelector('.tm-url-count-badge');
        if (!button || !badge) return;

        const count = Math.min(obtenerURLs().length, URL_COUNT_MAX);
        const hasUrls = count > 0;

        button.classList.toggle('tm-has-urls', hasUrls);
        button.title = hasUrls ? `Clear URLs (${count})` : 'Clear URLs';
        button.setAttribute('aria-label', button.title);

        if (hasUrls) {
            badge.hidden = false;
            badge.textContent = String(count);
        } else {
            badge.hidden = true;
            badge.textContent = '';
        }
    }

    // Estado del Me gusta del post visible: true (ya tiene), false (no tiene)
    // o null (no se pudo determinar). Solo se consideran los corazones de 24 px
    // (los de los comentarios son más pequeños).
    function leerEstadoMeGusta() {
        const visibleDialog = Array.from(document.querySelectorAll('[role="dialog"]'))
            .filter(esElementoVisible)
            .pop();
        const scope = visibleDialog || document;
        const visibles = (label) => Array.from(scope.querySelectorAll(`svg[aria-label="${label}"]`))
            .filter((svg) => svg.getAttribute('height') === '24' && esElementoVisible(svg));

        const sinLike = visibles('Me gusta').length;
        const conLike = visibles('Ya no me gusta').length;
        if (conLike > 0 && sinLike === 0) return true;
        if (sinLike > 0 && conLike === 0) return false;
        return null;
    }

    async function esperarEstadoMeGusta(baseUrl, timeoutMs = 4000) {
        const limite = Date.now() + timeoutMs;
        while (Date.now() < limite) {
            // Si el usuario ya navegó a otro post, el estado leído no sería de este.
            if (window.location.href.split('?')[0] !== baseUrl) return null;
            const estado = leerEstadoMeGusta();
            if (estado !== null) return estado;
            await new Promise((resolve) => window.setTimeout(resolve, 150));
        }
        return null;
    }

    async function guardarURL(url) {
        // Una pestaña nueva en segundo plano no debe mezclar URLs con la sesión activa.
        if (estaPestanaNueva()) return;

        const baseUrl = url.split('?')[0];
        const esPost = baseUrl.startsWith('https://www.instagram.com/p/') ||
            baseUrl.startsWith('https://www.instagram.com/reel/');
        if (!esPost) return;

        const estadoLike = await esperarEstadoMeGusta(baseUrl);
        if (estadoLike === true) {
            console.log('Post con Me gusta: no se agrega al listado', baseUrl);
            return;
        }
        if (estadoLike === null) {
            console.warn('No se pudo determinar si el post tiene Me gusta; se agrega igualmente', baseUrl);
            mostrarToast('⚠️ No se pudo saber si tiene Me gusta; URL agregada', 3000);
        }

        const urls = obtenerURLs();
        const baseIndex = urls.findIndex((savedUrl) => savedUrl.split('?')[0] === baseUrl);

        if (
            baseUrl.startsWith('https://www.instagram.com/p/') ||
            baseUrl.startsWith('https://www.instagram.com/reel/')
        ) {
            if (url.includes('?img_index=')) {
                if (baseIndex !== -1) {
                    urls[baseIndex] = url;
                } else {
                    urls.push(url);
                }
            } else if (baseIndex === -1) {
                urls.push(baseUrl);
            }

            localStorage.setItem(URLS_STORAGE_KEY, JSON.stringify(urls));
            actualizarContadorClear();
        }
    }

    function iniciarSesionDePestana() {
        const activarPestanaNueva = () => {
            if (!estaPestanaNueva()) return;

            limpiarURLs();
            marcarPestanaInicializada();
            guardarURL(window.location.href);
            console.log('Nueva pestaña enfocada: listado de URLs reiniciado');
        };

        if (!estaPestanaNueva()) {
            guardarURL(window.location.href);
            return;
        }

        if (document.visibilityState === 'visible') {
            activarPestanaNueva();
            return;
        }

        const onTabFocused = () => {
            if (document.visibilityState !== 'visible') return;
            document.removeEventListener('visibilitychange', onTabFocused);
            window.removeEventListener('focus', onTabFocused);
            activarPestanaNueva();
        };

        document.addEventListener('visibilitychange', onTabFocused);
        window.addEventListener('focus', onTabFocused);
    }

    let lastUrl = window.location.href;
    let actualizarFlotanteListo = null;

    // Categoría del perfil según la URL: /user/ (Publicaciones), /user/reels/,
    // /user/reposts/, /user/tagged/. Devuelve null si no es una URL de categoría.
    const RUTAS_RESERVADAS = new Set([
        'p', 'reel', 'reels', 'explore', 'stories', 'direct', 'accounts', 'tv', 'about', 'legal',
    ]);

    function obtenerCategoriaPerfil(url) {
        try {
            const { pathname } = new URL(url);
            const match = pathname.match(/^\/([A-Za-z0-9._]+)\/(?:(reels|reposts|tagged)\/?)?$/);
            if (!match || RUTAS_RESERVADAS.has(match[1].toLowerCase())) return null;
            return `${match[1].toLowerCase()}/${match[2] || 'posts'}`;
        } catch (error) {
            return null;
        }
    }

    let lastCategoria = obtenerCategoriaPerfil(window.location.href);

    function revisarCambioCategoria(newUrl) {
        const categoria = obtenerCategoriaPerfil(newUrl);
        if (!categoria) return; // post/reel u otra página: no cuenta como cambio
        if (lastCategoria && categoria !== lastCategoria) {
            console.log(`Categoría cambiada (${lastCategoria} → ${categoria}): listado de URLs reiniciado`);
            limpiarURLs();
        }
        lastCategoria = categoria;
    }

    function alCambiarUrl(newUrl) {
        revisarCambioCategoria(newUrl);
        actualizarUsernameGuardado();
        guardarURL(newUrl);
    }

    function interceptHistoryMethod(method) {
        const original = paginaWindow.history[method];
        return function () {
            const returnValue = original.apply(this, arguments);
            const newUrl = window.location.href;
            if (newUrl !== lastUrl) {
                lastUrl = newUrl;
                if (actualizarFlotanteListo) actualizarFlotanteListo();
                alCambiarUrl(newUrl);
            }
            return returnValue;
        };
    }

    paginaWindow.history.pushState = interceptHistoryMethod('pushState');
    paginaWindow.history.replaceState = interceptHistoryMethod('replaceState');

    window.addEventListener('popstate', () => {
        const currentUrl = window.location.href;
        if (currentUrl !== lastUrl) {
            lastUrl = currentUrl;
            alCambiarUrl(currentUrl);
        }
    });

    function formatearURLs(urls) {
        return urls
            .map((url, index) => `"${url}"${index < urls.length - 1 ? ',' : ''}`)
            .join('\n');
    }

    function limpiarURLs() {
        localStorage.removeItem(URLS_STORAGE_KEY);
        console.log('Listado de URLs eliminado');
        actualizarContadorClear();
    }

    iniciarSesionDePestana();

    async function cerrarYLimpiar() {
        limpiarURLs();

        try {
            await copiarTexto('');
            console.log('Portapapeles vaciado');
        } catch (error) {
            console.warn('No se pudo vaciar el portapapeles:', error);
        }

        // Solo funciona si la pestaña se abrió por script; en el resto de casos
        // el navegador puede bloquear window.close().
        window.close();
    }

    function obtenerPosicionVentana() {
        try {
            const savedPosition = JSON.parse(localStorage.getItem(POPUP_POSITION_KEY) || 'null');
            if (Number.isFinite(savedPosition?.left) && Number.isFinite(savedPosition?.top)) {
                return savedPosition;
            }
        } catch (error) {
            console.warn('No se pudo recuperar la posición de la ventana:', error);
        }

        const availableLeft = Number.isFinite(window.screen.availLeft) ? window.screen.availLeft : 0;
        const availableTop = Number.isFinite(window.screen.availTop) ? window.screen.availTop : 0;
        return {
            left: Math.round(availableLeft + (window.screen.availWidth - POPUP_WIDTH) / 2),
            top: Math.round(availableTop + (window.screen.availHeight - POPUP_HEIGHT) / 2),
        };
    }

    function guardarPosicionVentana(ventana) {
        if (!ventana || ventana.closed) return;

        try {
            localStorage.setItem(POPUP_POSITION_KEY, JSON.stringify({
                left: ventana.screenX,
                top: ventana.screenY,
            }));
        } catch (error) {
            console.warn('No se pudo guardar la posición de la ventana:', error);
        }
    }

    function mostrarURLs() {
        const position = obtenerPosicionVentana();
        const features = [
            `width=${POPUP_WIDTH}`,
            `height=${POPUP_HEIGHT}`,
            `left=${position.left}`,
            `top=${position.top}`,
            'resizable=yes',
            'scrollbars=yes',
        ].join(',');
        const ventana = window.open('', 'instagram_urls_list', features);

        if (!ventana) {
            console.warn('El navegador ha bloqueado la ventana de URLs.');
            return;
        }

        ventana.document.title = 'URLs guardadas de Instagram';
        ventana.document.body.replaceChildren();
        ventana.document.body.style.cssText = 'margin: 8px; overflow: hidden;';

        const textarea = ventana.document.createElement('textarea');
        textarea.value = formatearURLs(obtenerURLs());
        textarea.readOnly = true;
        textarea.style.cssText = [
            'box-sizing: border-box',
            'width: 100%',
            'height: calc(100vh - 16px)',
            'resize: none',
            'font-family: monospace',
        ].join(';');
        ventana.document.body.appendChild(textarea);
        textarea.focus();
        textarea.select();

        // La mayoría de navegadores no recuerdan la posición de un popup. Se
        // registra mientras está abierto para restaurarla la próxima vez.
        const positionWatcher = window.setInterval(() => {
            if (ventana.closed) {
                window.clearInterval(positionWatcher);
                return;
            }
            guardarPosicionVentana(ventana);
        }, 500);
    }

    function irAtras() {
        history.back();
    }

    function irAlInicio() {
        detenerAutomatizaciones();
        window.scrollTo({ top: 0, behavior: 'auto' });
        const scroller = document.scrollingElement;
        if (scroller) scroller.scrollTop = 0;
    }

    function simularEscape() {
        const eventOptions = {
            key: 'Escape',
            code: 'Escape',
            keyCode: 27,
            which: 27,
            bubbles: true,
            cancelable: true,
        };

        ['keydown', 'keyup'].forEach((eventName) => {
            const target = document.activeElement || document.body || document;
            target.dispatchEvent(new KeyboardEvent(eventName, eventOptions));
            document.dispatchEvent(new KeyboardEvent(eventName, eventOptions));
            window.dispatchEvent(new KeyboardEvent(eventName, eventOptions));
        });
    }

    // Solo se guardan posts sin Me gusta, así que ya no se omite la última URL
    // (Copy URLs y Copy URLs-1 hacen lo mismo por ahora).
    async function copiarURLs() {
        const urlsToCopy = obtenerURLs();
        let copySucceeded = false;

        try {
            await copiarTexto(formatearURLs(urlsToCopy));
            copySucceeded = true;
            console.log(`${urlsToCopy.length} URL(s) copiadas al portapapeles`);
        } catch (error) {
            console.error('No se pudieron copiar las URLs:', error);
        } finally {
            simularEscape();
            if (copySucceeded) {
                // Escape puede cambiar la URL al cerrar el visor. Se espera a
                // que termine ese cambio antes de vaciar definitivamente la lista.
                await new Promise((resolve) => window.setTimeout(resolve, 250));
                limpiarURLs();
            }
        }
    }

    function extraerOwnerId(html) {
        const patterns = [
            /"profile_id"\s*:\s*"(\d+)"/g,
            /\\"profile_id\\"\s*:\s*\\"(\d+)\\"/g,
            /&quot;profile_id&quot;\s*:\s*&quot;(\d+)&quot;/g,
        ];

        for (const pattern of patterns) {
            const match = pattern.exec(html);
            if (match) return match[1];
        }

        return null;
    }

    const INSTAGRAM_RESERVED_PATHS = new Set([
        'p',
        'reel',
        'reels',
        'stories',
        'explore',
        'accounts',
        'direct',
        'tv',
        'igtv',
        'about',
        'legal',
        'developer',
        'directory',
        'graphql',
        'api',
        'challenge',
        'emailsignup',
        'nametag',
        'privacy',
        'terms',
        'lite',
        'web',
        'share',
        'create',
        's',
        'locations',
    ]);

    function extraerUsername(url = window.location.href) {
        const match = url.match(/^https?:\/\/(?:www\.)?instagram\.com\/([A-Za-z0-9._]+)(?:\/|\?|#|$)/i);
        const username = match?.[1];
        if (!username || INSTAGRAM_RESERVED_PATHS.has(username.toLowerCase())) {
            return null;
        }
        return username;
    }

    // Username capturado al cargar la página. Se usa como respaldo cuando la URL
    // actual (p. ej. /p/CODE/) no contiene el username.
    let usernameGuardado = extraerUsername();

    function actualizarUsernameGuardado() {
        const username = extraerUsername();
        if (username) usernameGuardado = username;
    }

    // Prioridad: username de la URL actual; si no hay, el guardado.
    function obtenerUsername() {
        return extraerUsername() || usernameGuardado;
    }

    // Media code (no es el media id) de una URL de post o reel.
    function extraerMediaCode(url = window.location.href) {
        const match = url.match(
            /^https?:\/\/(?:www\.)?instagram\.com\/(?:[A-Za-z0-9._]+\/)?(?:p|reel)\/([A-Za-z0-9_-]+)/i
        );
        return match ? match[1] : null;
    }

    // URLs de la cuenta deducidas del DOM del perfil (no dependen del visor de posts).
    const profilePostUrls = new Set();
    let profilePostUsername = null;
    // Pestaña del perfil (`usuario/posts`, `usuario/reels`...) a la que pertenece el listado.
    let profilePostCategoria = null;
    // Media codes de posts fijados (aparecen arriba del grid aunque sean antiguos).
    const profilePinnedCodes = new Set();
    let profileScanTimer = null;

    function actualizarBotonGetUrls() {
        if (typeof btnGetUrls === 'undefined') return;
        const count = Math.min(profilePostUrls.size, URL_COUNT_MAX);

        [
            [btnGetUrls, 'Get URLs'],
            [btnGetUrlsUntil, GET_URLS_UNTIL_LABEL],
        ].forEach(([button, label]) => {
            const badge = button.querySelector('.tm-url-count-badge');
            button.title = count ? `${label} (${count})` : label;
            button.setAttribute('aria-label', button.title);

            if (count) {
                badge.hidden = false;
                badge.textContent = String(count);
            } else {
                badge.hidden = true;
                badge.textContent = '';
            }
        });
    }

    const GET_URLS_UNTIL_LABEL = 'Copiar URLs de Get URLs hasta un media code (sin incluirlo)';

    function pedirMediaCode() {
        return pedirTexto('Media code del último post ya descargado:', true);
    }

    // Modal propio (window.prompt no admite botones) para pedir un texto, con un
    // botón opcional que pega el último media code. Resuelve con el texto o null.
    function pedirTexto(etiqueta, conPegar) {
        return new Promise((resolve) => {
            const overlay = document.createElement('div');
            overlay.style.cssText = [
                'position:fixed', 'inset:0', 'z-index:2147483647', 'display:flex',
                'align-items:center', 'justify-content:center', 'background:rgba(0,0,0,.55)',
            ].join(';');

            const box = document.createElement('div');
            box.style.cssText = [
                'box-sizing:border-box', 'width:360px', 'max-width:90vw', 'padding:16px',
                'border-radius:10px', 'background:#262626', 'color:#fff',
                'font:14px "Segoe UI",sans-serif', 'box-shadow:0 4px 20px rgba(0,0,0,.5)',
            ].join(';');

            const label = document.createElement('div');
            label.textContent = etiqueta;
            label.style.marginBottom = '8px';

            const input = document.createElement('input');
            input.type = 'text';
            input.style.cssText = [
                'box-sizing:border-box', 'width:100%', 'padding:7px', 'border-radius:6px',
                'border:1px solid #555', 'background:#121212', 'color:#fff', 'font:14px monospace',
            ].join(';');

            const buttons = document.createElement('div');
            buttons.style.cssText = 'display:flex;gap:8px;justify-content:flex-end;margin-top:12px';

            const crear = (text, background) => {
                const button = document.createElement('button');
                button.type = 'button';
                button.textContent = text;
                button.style.cssText = `padding:6px 12px;border:0;border-radius:6px;background:${background};color:#fff;font:14px "Segoe UI",sans-serif;cursor:pointer`;
                return button;
            };
            const pasteButton = crear('📋 Pegar', '#546e7a');
            const cancelButton = crear('Cancelar', '#616161');
            const acceptButton = crear('Aceptar', '#1565c0');
            pasteButton.style.marginRight = 'auto';

            const cerrar = (value) => {
                overlay.remove();
                resolve(value);
            };

            pasteButton.addEventListener('click', async () => {
                // Instagram bloquea clipboard-read con su Permissions-Policy, así que
                // readText normalmente falla; se usa el último media code copiado con 🏷️.
                let pegado = '';
                try {
                    pegado = (await navigator.clipboard.readText()).trim();
                } catch (error) {
                    console.warn('Instagram no permite leer el portapapeles:', error);
                }
                if (!pegado) {
                    try {
                        pegado = localStorage.getItem(LAST_MEDIA_CODE_KEY) || '';
                    } catch (error) {
                        pegado = '';
                    }
                }

                if (pegado) {
                    input.value = pegado;
                } else {
                    mostrarToast('Sin media code guardado: usa Ctrl+V');
                }
                input.focus();
                input.select();
            });
            cancelButton.addEventListener('click', () => cerrar(null));
            acceptButton.addEventListener('click', () => cerrar(input.value));
            overlay.addEventListener('click', (event) => {
                if (event.target === overlay) cerrar(null);
            });
            overlay.addEventListener('keydown', (event) => {
                event.stopPropagation();
                if (event.key === 'Enter') cerrar(input.value);
                else if (event.key === 'Escape') cerrar(null);
            });

            if (conPegar) buttons.append(pasteButton);
            buttons.append(cancelButton, acceptButton);
            box.append(label, input, buttons);
            overlay.appendChild(box);
            document.body.appendChild(overlay);
            input.focus();
        });
    }

    function escanearPostsDelPerfil() {
        const username = extraerUsername();
        if (!username) return;

        // Al cambiar de cuenta (navegación SPA) no se mezclan los posts.
        if (profilePostUsername !== username.toLowerCase()) {
            profilePostUsername = username.toLowerCase();
            profilePostCategoria = null;
            profilePostUrls.clear();
            profilePinnedCodes.clear();
        }

        // Al cambiar de pestaña del perfil (Publicaciones <-> Reels...) el contador
        // vuelve a cero (bug: antes seguía acumulando). Abrir un post no es cambio.
        const categoria = obtenerCategoriaPerfil(window.location.href);
        if (categoria) {
            if (perfilCambioDePestana(profilePostCategoria, categoria)) {
                profilePostUrls.clear();
                profilePinnedCodes.clear();
                actualizarBotonGetUrls();
            }
            profilePostCategoria = categoria;
        }

        const before = profilePostUrls.size;
        document.querySelectorAll('a[href*="/p/"], a[href*="/reel/"]').forEach((anchor) => {
            const match = (anchor.getAttribute('href') || '')
                .match(/^(?:\/[A-Za-z0-9._]+)?\/(?:p|reel)\/([A-Za-z0-9_-]+)/);
            if (!match) return;
            profilePostUrls.add(`https://www.instagram.com/p/${match[1]}/`);

            const esFijado = Array.from(anchor.querySelectorAll('svg[aria-label]'))
                .some((svg) => /pinned|fijad|anclad/i.test(svg.getAttribute('aria-label') || ''));
            if (esFijado) profilePinnedCodes.add(match[1]);
        });

        if (profilePostUrls.size !== before) {
            actualizarBotonGetUrls();
            console.log(`Posts del perfil detectados: ${profilePostUrls.size}`);
        }
    }

    function programarEscaneoPerfil() {
        if (profileScanTimer) return;
        profileScanTimer = window.setTimeout(() => {
            profileScanTimer = null;
            escanearPostsDelPerfil();
        }, 300);
    }

    async function copiarUrlsPerfil() {
        escanearPostsDelPerfil();
        const urls = Array.from(profilePostUrls);
        if (!urls.length) {
            alert('No se han detectado URLs de posts en esta página');
            return;
        }

        try {
            await copiarTexto(formatearURLs(urls));
            console.log(`${urls.length} URL(s) del perfil copiadas al portapapeles`);
        } catch (error) {
            console.error('No se pudieron copiar las URLs del perfil:', error);
            alert('No se han podido copiar las URLs');
        }
    }

    async function copiarUrlsHastaMediaCode() {
        // Filtra el listado ya guardado por Get URLs; no vuelve a escanear la página.
        const urls = Array.from(profilePostUrls);
        if (!urls.length) {
            alert('No se han detectado URLs de posts en esta página');
            return;
        }

        const input = await pedirMediaCode();
        if (input === null) return;

        const trimmed = input.trim();
        const mediaCode = extraerMediaCode(trimmed) || trimmed;
        if (!mediaCode) {
            alert('Debes ingresar un media code');
            return;
        }

        const index = urls.findIndex((url) => extraerMediaCode(url) === mediaCode);
        if (index === -1) {
            alert(`El media code ${mediaCode} no está en el listado de Get URLs`);
            return;
        }
        if (index === 0) {
            alert('El media code es el primer post del listado: no hay URLs anteriores que copiar');
            return;
        }

        const urlsToCopy = urls.slice(0, index);
        try {
            await copiarTexto(formatearURLs(urlsToCopy));
            console.log(`${urlsToCopy.length} URL(s) anteriores a ${mediaCode} copiadas al portapapeles`);
        } catch (error) {
            console.error('No se pudieron copiar las URLs:', error);
            alert('No se han podido copiar las URLs');
        }
    }

    async function obtenerYCopiarMediaCode() {
        try {
            const mediaCode = extraerMediaCode();
            if (!mediaCode) {
                throw new Error('No se encontró el media code en la URL');
            }

            await copiarTexto(mediaCode);
            try {
                localStorage.setItem(LAST_MEDIA_CODE_KEY, mediaCode);
            } catch (error) {
                console.warn('No se pudo recordar el media code:', error);
            }
            console.log(`Media code ${mediaCode} copiado al portapapeles`);
        } catch (error) {
            console.error('No se pudo obtener el media code:', error);
            alert('No se ha podido obtener el media code');
        }
    }

    async function obtenerYCopiarUsername() {
        try {
            const username = obtenerUsername();
            if (!username) {
                throw new Error('No se encontró el username en la URL');
            }

            await copiarTexto(username);
            console.log(`Username ${username} copiado al portapapeles`);
        } catch (error) {
            console.error('No se pudo obtener el username:', error);
            alert('No se ha podido obtener el username');
        }
    }

    async function copiarUrlActual() {
        try {
            const url = window.location.href;
            await copiarTexto(url);
            console.log(`URL ${url} copiada al portapapeles`);
        } catch (error) {
            console.error('No se pudo copiar la URL actual:', error);
            alert('No se ha podido copiar la URL actual');
        }
    }

    function abrirDescargadorStory() {
        const username = obtenerUsername();
        if (!username) {
            alert('No se ha podido obtener el username');
            return;
        }

        const downloaderUrl = `${STORY_DOWNLOADER_URL}#${STORY_HASH_PREFIX}${encodeURIComponent(username)}`;
        const pestana = window.open(downloaderUrl, '_blank');

        if (!pestana) {
            console.warn('El navegador ha bloqueado la pestaña de Story.');
            alert('No se ha podido abrir la pestaña de Story');
            return;
        }

        console.log(`Story abierta para ${username}`);
    }

    let toastTimer = null;

    // Aviso discreto que se desvanece solo; no bloquea ni intercepta clics.
    function mostrarToast(mensaje, duracion = 2000) {
        let toast = document.getElementById('tm-toast');
        if (!toast) {
            toast = document.createElement('div');
            toast.id = 'tm-toast';
            toast.style.cssText = [
                'position:fixed', 'left:50%', 'bottom:28px', 'transform:translateX(-50%)',
                'z-index:2147483647', 'padding:8px 16px', 'border-radius:8px',
                'background:rgba(30,30,30,.92)', 'color:#fff', 'pointer-events:none',
                'font:14px "Segoe UI",sans-serif', 'box-shadow:0 2px 10px rgba(0,0,0,.4)',
                'opacity:0', 'transition:opacity .3s ease',
            ].join(';');
            document.body.appendChild(toast);
        }

        toast.textContent = mensaje;
        toast.style.opacity = '1';
        window.clearTimeout(toastTimer);
        toastTimer = window.setTimeout(() => {
            toast.style.opacity = '0';
        }, duracion);
    }

    async function copiarTexto(texto) {
        await copiarTextoSinAviso(texto);
        if (texto) mostrarToast('Copiado a portapapeles');
    }

    async function copiarTextoSinAviso(texto) {
        if (navigator.clipboard?.writeText) {
            try {
                await navigator.clipboard.writeText(texto);
                return;
            } catch (error) {
                console.warn('Se usará el método alternativo de copiado:', error);
            }
        }

        const textarea = document.createElement('textarea');
        textarea.value = texto;
        textarea.readOnly = true;
        textarea.style.cssText = 'position:fixed;left:-9999px;top:-9999px';
        document.body.appendChild(textarea);
        textarea.select();

        try {
            if (!document.execCommand('copy')) {
                throw new Error('El navegador rechazó la copia al portapapeles');
            }
        } finally {
            textarea.remove();
        }
    }

    async function obtenerYCopiarOwnerId() {
        try {
            let sourceHtml = '';

            try {
                const response = await fetch(window.location.href, {
                    credentials: 'same-origin',
                    cache: 'no-store',
                });

                if (!response.ok) {
                    throw new Error(`Instagram respondió con HTTP ${response.status}`);
                }

                sourceHtml = await response.text();
            } catch (error) {
                console.warn('No se pudo descargar el código fuente; se revisará el DOM:', error);
            }

            const ownerId = extraerOwnerId(sourceHtml)
                || extraerOwnerId(document.documentElement.innerHTML);

            if (!ownerId) {
                throw new Error('No se encontró profile_id en la página');
            }

            await copiarTexto(ownerId);
            console.log(`ownerId ${ownerId} copiado al portapapeles`);
        } catch (error) {
            console.error('No se pudo obtener el ownerId:', error);
            alert('No se ha podido obtener el ownerId');
        }
    }

    function esElementoVisible(element) {
        if (!element || !element.isConnected) return false;

        const style = window.getComputedStyle(element);
        const rect = element.getBoundingClientRect();
        return (
            style.display !== 'none'
            && style.visibility !== 'hidden'
            && Number.parseFloat(style.opacity || '1') > 0
            && rect.width > 0
            && rect.height > 0
        );
    }

    function encontrarFechaPublicacion() {
        const visibleDialog = Array.from(document.querySelectorAll('[role="dialog"]'))
            .filter(esElementoVisible)
            .pop();
        const scope = visibleDialog || document;
        const timeElements = Array.from(scope.querySelectorAll('time[datetime]'))
            .filter(esElementoVisible)
            .filter((time) => (
                /^\d{4}-\d{2}-\d{2}(?:T|$)/.test(time.getAttribute('datetime') || '')
            ));

        // La fecha principal se muestra completa (texto y title coinciden);
        // las fechas de comentarios suelen mostrarse como "2 sem", "3 d", etc.
        return timeElements.find((time) => {
            const title = time.getAttribute('title')?.trim();
            return title && title === time.textContent.trim();
        })
            || timeElements.find((time) => time.classList.contains('x1p4m5qa'))
            || timeElements[timeElements.length - 1]
            || null;
    }

    async function obtenerYCopiarFecha() {
        try {
            const timeElement = encontrarFechaPublicacion();
            const datetime = timeElement?.getAttribute('datetime') || '';
            const date = datetime.match(/^(\d{4}-\d{2}-\d{2})/)?.[1];

            if (!date) {
                throw new Error('No se encontró la fecha de la publicación abierta');
            }

            await copiarTexto(date);
            console.log(`Fecha ${date} copiada al portapapeles`);
        } catch (error) {
            console.error('No se pudo obtener la fecha de publicación:', error);
            alert('No se ha podido obtener la fecha de la publicación');
        }
    }

    let leftInterval = null;
    let nextInterval = null;
    let pageDownInterval = null;
    let busquedaFechaActiva = false;

    function simularLeftArrow() {
        const leftEvent = new KeyboardEvent('keydown', {
            key: 'ArrowLeft',
            code: 'ArrowLeft',
            keyCode: 37,
            which: 37,
            bubbles: true,
        });
        document.dispatchEvent(leftEvent);
        if (document.activeElement) document.activeElement.dispatchEvent(leftEvent);
    }

    function simularPageDown() {
        const target = document.activeElement || document.body || document.documentElement;
        const eventOptions = {
            key: 'PageDown',
            code: 'PageDown',
            keyCode: 34,
            which: 34,
            bubbles: true,
            cancelable: true,
        };
        const keyDownEvent = new KeyboardEvent('keydown', eventOptions);
        const shouldScroll = target.dispatchEvent(keyDownEvent);
        target.dispatchEvent(new KeyboardEvent('keyup', eventOptions));

        // Los eventos sintéticos no ejecutan el desplazamiento nativo en todos
        // los navegadores, por lo que se aplica el avance si nadie lo canceló.
        if (shouldScroll) {
            window.scrollBy({
                top: Math.round(window.innerHeight * 0.9),
                behavior: 'smooth',
            });
        }
    }

    function encontrarBotonSiguiente() {
        const candidates = Array.from(document.querySelectorAll(
            'button, div[role="button"], a[role="button"]'
        ));
        return candidates.find((candidate) => {
            const labeledSvg = candidate.querySelector('svg[aria-label="Siguiente"]');
            const title = candidate.querySelector('svg title');
            return (
                labeledSvg || (title && title.textContent.trim() === 'Siguiente')
            ) && esElementoVisible(candidate);
        });
    }

    function encontrarBotonMeGusta() {
        const visibleDialog = Array.from(document.querySelectorAll('[role="dialog"]'))
            .filter(esElementoVisible)
            .pop();
        const scopes = visibleDialog ? [visibleDialog, document] : [document];

        for (const scope of scopes) {
            const likeSvgs = Array.from(scope.querySelectorAll('svg[aria-label="Me gusta"]'));
            for (const svg of likeSvgs) {
                const button = svg.closest('button, div[role="button"]');
                if (button && esElementoVisible(button)) return button;
            }
        }

        return null;
    }

    function irASiguiente() {
        const nextButton = encontrarBotonSiguiente();
        if (nextButton) {
            nextButton.click();
            return;
        }

        const rightEvent = new KeyboardEvent('keydown', {
            key: 'ArrowRight',
            code: 'ArrowRight',
            keyCode: 39,
            which: 39,
            bubbles: true,
        });
        document.dispatchEvent(rightEvent);
        if (document.activeElement) document.activeElement.dispatchEvent(rightEvent);
    }

    function esperar(ms) {
        return new Promise((resolve) => window.setTimeout(resolve, ms));
    }

    async function darMeGustaEIrASiguiente() {
        floatingNextButton.disabled = true;

        try {
            // Se espera a que se evalúe el Me gusta ANTES de darlo.
            await guardarURL(window.location.href);

            const likeButton = encontrarBotonMeGusta();
            if (likeButton) {
                likeButton.click();
                await esperar(300);
            } else {
                console.log('La publicación ya tiene Me gusta o no se encontró el botón');
            }

            irASiguiente();
            await esperar(300);
            guardarURL(window.location.href);
        } finally {
            floatingNextButton.disabled = false;
            actualizarBotonSiguienteFlotante();
        }
    }

    // Fecha de publicación a partir del media code: el media id de Instagram
    // guarda en sus bits altos los ms desde su época (2011-08-24), y el
    // código es ese id en base64 URL. Coincide con la fecha mostrada salvo por
    // unos minutos (momento de subida vs. publicación), válido a nivel de día.
    const MEDIA_CODE_ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
    const INSTAGRAM_EPOCH_MS = 1314220021721n;

    function fechaDesdeMediaCode(mediaCode) {
        let id = 0n;
        for (const char of mediaCode) {
            const value = MEDIA_CODE_ALPHABET.indexOf(char);
            if (value === -1) return null;
            id = id * 64n + BigInt(value);
        }
        return new Date(Number((id >> 23n) + INSTAGRAM_EPOCH_MS));
    }

    function formatearFecha(date) {
        const dos = (n) => String(n).padStart(2, '0');
        return `${date.getFullYear()}-${dos(date.getMonth() + 1)}-${dos(date.getDate())}`;
    }

    function parsearFechaLimite(texto) {
        const match = texto.trim().match(/^(\d{4})-(\d{2})-(\d{2})$/);
        if (!match) return null;
        const [year, month, day] = match.slice(1).map(Number);
        const date = new Date(year, month - 1, day, 23, 59, 59);
        return date.getMonth() === month - 1 ? date : null;
    }

    // Baja el perfil (cargando más posts) hasta encontrar el primer post con fecha
    // <= la fecha límite, sin abrir ningún post, y copia las URLs más nuevas que él.
    async function buscarPorFecha() {
        if (busquedaFechaActiva) return;
        if (!extraerUsername()) {
            alert('Abre primero la página del perfil (no un post) para buscar por fecha');
            return;
        }

        const input = await pedirTexto('Fecha del último post descargado (AAAA-MM-DD):', false);
        if (input === null) return;

        const limite = parsearFechaLimite(input);
        if (!limite) {
            alert('Fecha no válida. Usa el formato AAAA-MM-DD, por ejemplo 2024-01-10');
            return;
        }

        detenerAutomatizaciones();
        busquedaFechaActiva = true;
        btnDateSearch.classList.add('tm-running');

        const codigo = (url) => extraerMediaCode(url);
        const fecha = (url) => fechaDesdeMediaCode(codigo(url));
        const esLimite = (url) => !profilePinnedCodes.has(codigo(url)) && fecha(url) <= limite;

        let urls = [];
        let indice = -1;
        let sinCambios = 0;

        while (busquedaFechaActiva) {
            escanearPostsDelPerfil();
            urls = Array.from(profilePostUrls);
            indice = urls.findIndex(esLimite);
            if (indice !== -1) break;

            const antes = profilePostUrls.size;
            const ultimo = urls.filter((url) => !profilePinnedCodes.has(codigo(url))).pop();
            mostrarToast(
                `Buscando ${formatearFecha(limite)}… último cargado: ${ultimo ? formatearFecha(fecha(ultimo)) : '-'} (${antes} posts)`,
                1500
            );

            window.scrollTo(0, document.documentElement.scrollHeight);
            await esperar(900);
            escanearPostsDelPerfil();

            sinCambios = profilePostUrls.size === antes ? sinCambios + 1 : 0;
            if (sinCambios >= 5) break;
        }

        const detenida = !busquedaFechaActiva;
        busquedaFechaActiva = false;
        btnDateSearch.classList.remove('tm-running');

        if (detenida) {
            mostrarToast('Búsqueda por fecha detenida');
            return;
        }
        let urlsToCopy;
        let resumen;

        if (indice === -1) {
            // Ningún post alcanzó la fecha: todos son más nuevos y por tanto válidos.
            if (!urls.length) {
                alert('No se detectó ningún post en el perfil');
                return;
            }
            const copiarTodas = confirm(
                `Se llegó al final del perfil sin encontrar un post del ${formatearFecha(limite)} o anterior.

` +
                `¿Copiar las ${urls.length} URL(s) detectadas (todas se consideran nuevas)?`
            );
            if (!copiarTodas) return;

            urlsToCopy = urls;
            resumen = `${urls.length} URL(s) · fin del perfil sin llegar a ${formatearFecha(limite)}`;
        } else {
            // Los fijados anteriores al límite se descartan: ya se tienen en disco.
            urlsToCopy = urls.slice(0, indice).filter((url) => !esLimite(url));
            const codigoLimite = codigo(urls[indice]);
            if (!urlsToCopy.length) {
                alert(`El post más reciente (${codigoLimite}) ya es del ${formatearFecha(fecha(urls[indice]))} o anterior: no hay URLs nuevas`);
                return;
            }

            try {
                localStorage.setItem(LAST_MEDIA_CODE_KEY, codigoLimite);
            } catch (error) {
                console.warn('No se pudo recordar el media code:', error);
            }

            resumen = `${urlsToCopy.length} URL(s) · último descargado: ${codigoLimite} (${formatearFecha(fecha(urls[indice]))})`;
        }

        const textoUrls = formatearURLs(urlsToCopy);
        console.log(`[Fecha] Resultado: ${resumen}. Texto: ${textoUrls.length} caracteres. document.hasFocus()=${document.hasFocus()}, userActivation.isActive=${navigator.userActivation?.isActive}`);

        try {
            await copiarTexto(textoUrls);
            mostrarToast(`Copiadas ${resumen}`, 5000);
        } catch (error) {
            console.error(`[Fecha] Falló la copia (${error?.name}: ${error?.message})`, error);
            mostrarModalCopiar(textoUrls, `No se pudo copiar automáticamente (${resumen}). Pulsa Copiar:`);
        }
    }

    // Tras una tarea larga el navegador ya no considera vigente el clic del usuario
    // (o la pestaña pierde el foco) y rechaza la escritura en el portapapeles.
    // Este modal ofrece las URLs con un botón cuyo clic sí cuenta como gesto.
    function mostrarModalCopiar(texto, titulo, extras = []) {
        const overlay = document.createElement('div');
        overlay.style.cssText = [
            'position:fixed', 'inset:0', 'z-index:2147483647', 'display:flex',
            'align-items:center', 'justify-content:center', 'background:rgba(0,0,0,.55)',
        ].join(';');

        const box = document.createElement('div');
        box.style.cssText = [
            'box-sizing:border-box', 'width:520px', 'max-width:92vw', 'padding:16px',
            'border-radius:10px', 'background:#262626', 'color:#fff',
            'font:14px "Segoe UI",sans-serif', 'box-shadow:0 4px 20px rgba(0,0,0,.5)',
        ].join(';');

        const label = document.createElement('div');
        label.textContent = titulo;
        label.style.marginBottom = '8px';

        const textarea = document.createElement('textarea');
        textarea.value = texto;
        textarea.readOnly = true;
        textarea.style.cssText = [
            'box-sizing:border-box', 'width:100%', 'height:240px', 'resize:none',
            'padding:7px', 'border-radius:6px', 'border:1px solid #555',
            'background:#121212', 'color:#fff', 'font:12px monospace',
        ].join(';');

        const buttons = document.createElement('div');
        buttons.style.cssText = 'display:flex;gap:8px;justify-content:flex-end;margin-top:12px';

        const crear = (text, background) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = text;
            button.style.cssText = `padding:6px 12px;border:0;border-radius:6px;background:${background};color:#fff;font:14px "Segoe UI",sans-serif;cursor:pointer`;
            return button;
        };
        const closeButton = crear('Cerrar', '#616161');
        const copyButton = crear('📋 Copiar', '#1565c0');

        const cerrar = () => overlay.remove();
        closeButton.addEventListener('click', cerrar);
        copyButton.addEventListener('click', async () => {
            textarea.focus();
            textarea.select();
            try {
                await copiarTexto(texto);
                cerrar();
            } catch (error) {
                console.error('Tampoco se pudo copiar desde el modal:', error);
                alert('No se ha podido copiar. Selecciona el texto y usa Ctrl+C');
            }
        });
        overlay.addEventListener('keydown', (event) => {
            event.stopPropagation();
            if (event.key === 'Escape') cerrar();
        });

        const extraButtons = extras.map((extra) => {
            const button = crear(extra.texto, extra.color || '#616161');
            button.addEventListener('click', extra.accion);
            return button;
        });
        buttons.append(...extraButtons, closeButton, copyButton);
        box.append(label, textarea, buttons);
        overlay.appendChild(box);
        document.body.appendChild(overlay);
        textarea.focus();
        textarea.select();
    }

    function detenerAutomatizaciones() {
        if (leftInterval) {
            clearInterval(leftInterval);
            leftInterval = null;
        }
        if (nextInterval) {
            clearInterval(nextInterval);
            nextInterval = null;
        }
        if (pageDownInterval) {
            clearInterval(pageDownInterval);
            pageDownInterval = null;
        }

        btnLeft.classList.remove('tm-running');
        btnNext.classList.remove('tm-running');
        btnPageDown.classList.remove('tm-running');
        busquedaFechaActiva = false;
        storyCancelado = true; // también corta Download story
        jobSolicitarParada(); // y el runner de job (parada limpia + resultado parcial)
        btnDateSearch.classList.remove('tm-running');
        console.log('Navegación automática detenida');
    }

    // =====================================================================
    // Download story: descarga todos los items de las stories activas de la
    // cuenta que se está viendo, usando la propia API web de Instagram
    // (same-origin, con la sesión del navegador) y GM_download.
    //
    // AJUSTE DE TAMPERMONKEY (obligatorio para subcarpetas): Ajustes ->
    // "Modo de descarga" (Download Mode) = "Browser API". Con el modo por
    // defecto GM_download NO admite rutas con subcarpetas (<usuario>/story/...).
    // Además, si Tampermonkey bloquea la extensión, añadir jpg y mp4 a
    // "Lista blanca de extensiones de descarga".
    //
    // Estrategias (se anota en consola cuál funcionó, sin tokens):
    //  - user_id: caché localStorage -> web_profile_info -> HTML del perfil.
    //  - media_id: pk de la URL /stories/<u>/<pk>/ si existe; si no, null.
    //    Si la respuesta no es reconocible se prueba la consulta alternativa
    //    PolarisStoriesV3ReelPageGalleryQuery (variables first/last SIN verificar).
    // =====================================================================
    const STORY_SETTINGS_KEY = 'tm_story_settings';
    const STORY_DOWNLOADED_KEY = 'tm_story_downloaded_pks';
    const STORY_USER_IDS_KEY = 'tm_story_user_ids';
    const STORY_LAST_ACCOUNT_KEY = 'tm_story_last_account';
    const STORY_DOWNLOADED_MAX = 5000;
    const IG_APP_ID = '936619743392459';
    const STORY_DOC_ID_STANDALONE = '39989351314045574'; // último recurso (cambia con los despliegues)
    const STORY_DOC_ID_GALLERY = '30276333305287704';
    const STORY_RELAY_FLAG = '__relay_internal__pv__PolarisCommunityNoteStoriesLabelEnabledrelayprovider';

    const STORY_DEFAULTS = {
        waitBeforeApiMinMs: 1500,
        waitBeforeApiMaxMs: 3500,
        waitBetweenItemsMinMs: 2500,
        waitBetweenItemsMaxMs: 6000,
        waitAfterVideoExtraMs: 1000,
        maxItemsPerClick: 30,
        cooldownBetweenAccountsMs: 30000,
        stopOnError: true,
    };

    const STORY_CAMPOS = [
        ['waitBeforeApiMinMs', 'Antes de la API: mín (ms)'],
        ['waitBeforeApiMaxMs', 'Antes de la API: máx (ms)'],
        ['waitBetweenItemsMinMs', 'Entre items: mín (ms)'],
        ['waitBetweenItemsMaxMs', 'Entre items: máx (ms)'],
        ['waitAfterVideoExtraMs', 'Extra tras vídeo (ms)'],
        ['maxItemsPerClick', 'Máx. items por pulsación'],
        ['cooldownBetweenAccountsMs', 'Cooldown entre cuentas (ms)'],
        ['stopOnError', 'Parar ante error'],
    ];

    let storyEnCurso = false;
    let storyCancelado = false;

    function leerJSONLocal(clave, porDefecto) {
        try {
            const valor = JSON.parse(localStorage.getItem(clave));
            return valor ?? porDefecto;
        } catch (error) {
            return porDefecto;
        }
    }

    function escribirJSONLocal(clave, valor) {
        try {
            localStorage.setItem(clave, JSON.stringify(valor));
        } catch (error) {
            console.warn('[Story] No se pudo guardar en localStorage:', clave);
        }
    }

    // Valida/corrige los ajustes: mín >= 500 ms, máx >= mín, límites sanos.
    function normalizarAjustesStory(raw) {
        const r = raw && typeof raw === 'object' ? raw : {};
        const num = (clave, min, max) => {
            const valor = r[clave] === '' || r[clave] === null || r[clave] === undefined
                ? NaN
                : Math.round(Number(r[clave]));
            const base = Number.isFinite(valor) ? valor : STORY_DEFAULTS[clave];
            return Math.min(max, Math.max(min, base));
        };
        const ajustes = {
            waitBeforeApiMinMs: num('waitBeforeApiMinMs', 500, 600000),
            waitBeforeApiMaxMs: num('waitBeforeApiMaxMs', 500, 600000),
            waitBetweenItemsMinMs: num('waitBetweenItemsMinMs', 500, 600000),
            waitBetweenItemsMaxMs: num('waitBetweenItemsMaxMs', 500, 600000),
            waitAfterVideoExtraMs: num('waitAfterVideoExtraMs', 0, 600000),
            maxItemsPerClick: num('maxItemsPerClick', 1, 200),
            cooldownBetweenAccountsMs: num('cooldownBetweenAccountsMs', 0, 3600000),
            stopOnError: r.stopOnError === undefined ? STORY_DEFAULTS.stopOnError : !!r.stopOnError,
        };
        ajustes.waitBeforeApiMaxMs = Math.max(ajustes.waitBeforeApiMinMs, ajustes.waitBeforeApiMaxMs);
        ajustes.waitBetweenItemsMaxMs = Math.max(ajustes.waitBetweenItemsMinMs, ajustes.waitBetweenItemsMaxMs);
        return ajustes;
    }

    function leerAjustesStory() {
        return normalizarAjustesStory(leerJSONLocal(STORY_SETTINGS_KEY, {}));
    }

    const aleatorioEntre = (min, max) => Math.round(min + Math.random() * (max - min));

    // Estado visible en el panel A (progreso, cuenta atrás, errores).
    function estadoStory(mensaje) {
        const caja = document.getElementById('tm-story-status');
        if (caja) {
            caja.textContent = mensaje;
            caja.style.display = mensaje ? 'block' : 'none';
        }
    }

    // `abortar` (429/401/403/checkpoint/login_required) hace que el runner de job pare TODO el job.
    function errorStory(mensaje, fatal = true, abortar = null) {
        const error = new Error(mensaje);
        error.fatal = fatal;
        if (abortar) error.abortarJob = abortar;
        return error;
    }

    // Espera con cuenta atrás en el panel; se corta si se pulsa 🛑 Stop.
    async function esperarStory(ms, etiqueta) {
        const fin = Date.now() + ms;
        while (Date.now() < fin) {
            if (storyCancelado) throw Object.assign(new Error('Cancelado'), { cancelado: true });
            estadoStory(`${etiqueta}: ${Math.ceil((fin - Date.now()) / 1000)} s`);
            await esperar(Math.min(250, Math.max(0, fin - Date.now())));
        }
        if (storyCancelado) throw Object.assign(new Error('Cancelado'), { cancelado: true });
    }

    // Username de la cuenta: perfil o /stories/<usuario>/...; si no, el guardado.
    function usernameParaStory() {
        const story = window.location.pathname.match(/^\/stories\/([A-Za-z0-9._]+)\/(\d+)?/);
        if (story) return story[1].toLowerCase() === 'highlights' ? null : story[1];
        return obtenerUsername();
    }

    function mediaIdDeLaUrl() {
        return window.location.pathname.match(/^\/stories\/[A-Za-z0-9._]+\/(\d+)/)?.[1] || null;
    }

    // Módulos internos de Instagram (contexto de la página); null si no están.
    function leerModuloIG(nombre) {
        try {
            const req = paginaWindow.require;
            return typeof req === 'function' ? req(nombre) : null;
        } catch (error) {
            return null;
        }
    }

    // Tokens solo en memoria: nunca se imprimen ni se guardan.
    function obtenerTokensIG() {
        let dtsg = leerModuloIG('DTSGInitialData')?.token;
        let lsd = leerModuloIG('LSD')?.token;
        let av = leerModuloIG('CurrentUserInitialData')?.ACCOUNT_ID;
        let via = 'require';
        if (!dtsg || !lsd || !av) {
            const html = document.documentElement.innerHTML;
            dtsg = dtsg || html.match(/"DTSGInitialData",\[\],\{"token":"([^"]+)"/)?.[1];
            lsd = lsd || html.match(/"LSD",\[\],\{"token":"([^"]+)"/)?.[1];
            av = av || html.match(/"CurrentUserInitialData",\[\],\{[^}]*?"ACCOUNT_ID":"(\d+)"/)?.[1];
            via = 'html';
        }
        if (!dtsg || !lsd || !av) {
            throw errorStory('No se pudieron obtener los datos de sesión (¿sesión iniciada?)', true, 'login_required');
        }
        return { dtsg, lsd, av, via };
    }

    // fetch same-origin con la sesión. 429/401/403/checkpoint/login_required => fatal.
    async function pedirIG(url, init = {}, esJSON = true) {
        const respuesta = await fetch(url, { credentials: 'include', ...init });
        if (respuesta.status === 429) {
            throw errorStory('Instagram pide esperar, reintenta en unos minutos', true, '429');
        }
        if (respuesta.status === 401 || respuesta.status === 403) {
            throw errorStory(`Instagram rechazó la petición (HTTP ${respuesta.status})`, true, String(respuesta.status));
        }
        if (!respuesta.ok) throw errorStory(`HTTP ${respuesta.status}`, false);

        const texto = await respuesta.text();
        if (!esJSON) return texto;
        if (/checkpoint_required|login_required|"require_login"\s*:\s*true/.test(texto)) {
            throw errorStory('Instagram pide verificación o inicio de sesión (checkpoint/login_required)', true, 'checkpoint');
        }
        try {
            return JSON.parse(texto.replace(/^for \(;;\);/, ''));
        } catch (error) {
            throw errorStory('Respuesta no JSON de Instagram', false);
        }
    }

    // user_id numérico: caché -> web_profile_info -> HTML del perfil.
    async function obtenerUserIdStory(username) {
        const clave = username.toLowerCase();
        const cache = leerJSONLocal(STORY_USER_IDS_KEY, {});
        if (/^\d+$/.test(cache[clave] || '')) return { id: cache[clave], via: 'caché' };

        let id = null;
        let via = '';
        try {
            const datos = await pedirIG(
                `/api/v1/users/web_profile_info/?username=${encodeURIComponent(username)}`,
                { headers: { 'x-ig-app-id': IG_APP_ID } }
            );
            id = datos?.data?.user?.id || null;
            via = 'web_profile_info';
        } catch (error) {
            if (error.fatal) throw error;
        }

        if (!id) {
            const html = await pedirIG(`/${encodeURIComponent(username)}/`, {}, false);
            const escapado = username.replace(/\./g, '\\.');
            id = html.match(/"profile_id":"(\d+)"/)?.[1]
                || html.match(new RegExp(`"id":"(\\d+)"[^{}]{0,300}"username":"${escapado}"`, 'i'))?.[1]
                || null;
            via = 'html del perfil';
        }

        if (!id) throw errorStory('No se pudo obtener el id numérico de la cuenta');
        cache[clave] = id;
        escribirJSONLocal(STORY_USER_IDS_KEY, cache);
        return { id, via };
    }

    function mejorVersion(lista) {
        if (!Array.isArray(lista) || !lista.length) return null;
        return lista
            .filter((v) => v && typeof v.url === 'string')
            .sort((a, b) => (b.width || 0) * (b.height || 0) - (a.width || 0) * (a.height || 0))[0] || null;
    }

    // Recorre el JSON sin depender de la ruta: objetos con pk y (video_versions|image_versions2).
    function extraerItemsStory(json) {
        const items = new Map();
        let hayReels = false;
        const visitar = (nodo) => {
            if (Array.isArray(nodo)) {
                nodo.forEach(visitar);
                return;
            }
            if (!nodo || typeof nodo !== 'object') return;
            if ('xdt_api__v1__feed__reels_media' in nodo || 'reels_media' in nodo) hayReels = true;

            const esMedia = (Array.isArray(nodo.video_versions) && nodo.video_versions.length)
                || nodo.image_versions2?.candidates?.length;
            if (esMedia) {
                const pk = typeof nodo.pk === 'string' ? nodo.pk : String(nodo.id || '').split('_')[0];
                const video = mejorVersion(nodo.video_versions);
                const imagen = mejorVersion(nodo.image_versions2?.candidates);
                const version = video || imagen;
                if (/^\d{10,}$/.test(pk) && version && !items.has(pk)) {
                    items.set(pk, {
                        pk,
                        url: version.url,
                        ext: video ? 'mp4' : 'jpg',
                        taken: Number(nodo.taken_at) || 0,
                        owner: nodo.user?.username || nodo.owner?.username || null,
                    });
                }
                return;
            }
            Object.values(nodo).forEach(visitar);
        };
        visitar(json);
        return { items: Array.from(items.values()).sort((a, b) => a.taken - b.taken), hayReels };
    }

    // Una llamada graphql; devuelve los items y si la respuesta es reconocible.
    async function llamarGraphqlStory(intento, tokens) {
        const cuerpo = new URLSearchParams({
            av: tokens.av,
            __a: '1',
            __comet_req: '7',
            fb_dtsg: tokens.dtsg,
            lsd: tokens.lsd,
            fb_api_caller_class: 'RelayModern',
            fb_api_req_friendly_name: intento.friendly,
            doc_id: intento.docId,
            variables: JSON.stringify(intento.variables),
        });
        const json = await pedirIG('/api/graphql', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
                'x-fb-lsd': tokens.lsd,
                'x-ig-app-id': IG_APP_ID,
                'x-fb-friendly-name': intento.friendly,
            },
            body: cuerpo,
        });
        const { items, hayReels } = extraerItemsStory(json);
        return { items, reconocido: items.length > 0 || hayReels };
    }

    function descargarArchivoStory(url, name) {
        return new Promise((resolve, reject) => {
            if (typeof GM_download !== 'function') {
                reject(new Error('GM_download no disponible (falta @grant GM_download)'));
                return;
            }
            let terminado = false;
            const fin = (accion, valor) => {
                if (terminado) return;
                terminado = true;
                window.clearTimeout(temporizador);
                accion(valor);
            };
            const temporizador = window.setTimeout(() => fin(reject, new Error('Tiempo agotado al descargar')), 120000);
            GM_download({
                url,
                name,
                saveAs: false,
                conflictAction: 'overwrite', // evita sufijos " (1)" que romperían el nombre
                onload: () => fin(resolve),
                onerror: (e) => fin(reject, new Error(`Fallo de descarga${e?.error ? ` (${e.error})` : ''}`)),
                ontimeout: () => fin(reject, new Error('Tiempo agotado al descargar')),
            });
        });
    }

    // Devuelve un resumen {bajadas, omitidas, fallos, sinStories, cancelado, abortar, error} (lo usa el runner de job).
    async function descargarStories(forzar = false, opciones = {}) {
        const res = { bajadas: 0, omitidas: 0, fallos: 0, sinStories: false, cancelado: false, abortar: null, error: null };
        if (storyEnCurso) {
            mostrarToast('Ya hay una descarga de stories en curso');
            res.error = 'EN_CURSO';
            return res;
        }
        const username = opciones.username || usernameParaStory(); // el feed pasa el username (no navega)
        if (!username) {
            estadoStory('Abre un perfil o /stories/<usuario>/');
            res.error = 'SIN_USERNAME';
            return res;
        }

        const ajustes = leerAjustesStory();
        const ultima = leerJSONLocal(STORY_LAST_ACCOUNT_KEY, null);
        if (
            !opciones.job // el runner de jobs no usa este enfriamiento (lo cubre la espera entre cuentas del modo)
            && ultima && ultima.username !== username.toLowerCase()
            && Date.now() - ultima.ts < ajustes.cooldownBetweenAccountsMs
        ) {
            const restan = Math.ceil((ajustes.cooldownBetweenAccountsMs - (Date.now() - ultima.ts)) / 1000);
            estadoStory(`Cooldown entre cuentas: espera ${restan} s`);
            res.error = 'COOLDOWN';
            return res;
        }

        storyEnCurso = true;
        storyCancelado = false;
        btnDownloadStory.disabled = true;
        try {
            await esperarStory(
                aleatorioEntre(ajustes.waitBeforeApiMinMs, ajustes.waitBeforeApiMaxMs),
                'Llamando a Instagram en'
            );
            estadoStory('Obteniendo stories…');
            escribirJSONLocal(STORY_LAST_ACCOUNT_KEY, { username: username.toLowerCase(), ts: Date.now() });

            const tokens = obtenerTokensIG();
            const usuario = await obtenerUserIdStory(username);
            const mediaId = mediaIdDeLaUrl();
            const idEnVivo = leerModuloIG('PolarisStoriesV3ReelPageStandaloneQuery.graphql')?.params?.id;
            const idGalleryEnVivo = leerModuloIG('PolarisStoriesV3ReelPageGalleryQuery.graphql')?.params?.id;

            const intentos = Array.from(new Set([idEnVivo, STORY_DOC_ID_STANDALONE].filter(Boolean))).map((docId) => ({
                nombre: 'Standalone',
                friendly: 'PolarisStoriesV3ReelPageStandaloneQuery',
                docId,
                variables: {
                    reel_ids_arr: [usuario.id],
                    media_id: mediaId,
                    is_highlight: false,
                    [STORY_RELAY_FLAG]: false,
                },
            }));
            intentos.push({
                nombre: 'Gallery',
                friendly: 'PolarisStoriesV3ReelPageGalleryQuery',
                docId: idGalleryEnVivo || STORY_DOC_ID_GALLERY,
                variables: {
                    initial_reel_id: usuario.id,
                    reel_ids: [usuario.id],
                    first: 10,
                    last: null,
                    after: null,
                    before: null,
                    is_highlight: false,
                    [STORY_RELAY_FLAG]: false,
                },
            });

            // Normalmente 1 sola llamada; solo se pasa al siguiente intento si la respuesta no es reconocible.
            let items = null;
            for (let i = 0; i < intentos.length && !items; i += 1) {
                if (i > 0) {
                    await esperarStory(
                        aleatorioEntre(ajustes.waitBetweenItemsMinMs, ajustes.waitBetweenItemsMaxMs),
                        'Respuesta no reconocida, consulta alternativa en'
                    );
                }
                const resultado = await llamarGraphqlStory(intentos[i], tokens);
                if (resultado.reconocido) {
                    items = resultado.items;
                    console.log(`[Story] ${intentos[i].nombre} OK | tokens vía ${tokens.via} | user_id vía ${usuario.via} | media_id ${mediaId ? 'de la URL' : 'null'}`);
                }
            }
            if (!items) throw errorStory('Respuesta inesperada de Instagram (JSON)');
            if (!items.length) {
                estadoStory('Sin stories');
                res.sinStories = true;
                return res;
            }
            if (items.some((it) => it.owner && it.owner.toLowerCase() !== username.toLowerCase())) {
                throw errorStory('La respuesta contiene stories de otra cuenta; se cancela');
            }

            const bajadas = new Set(leerJSONLocal(STORY_DOWNLOADED_KEY, []));
            let pendientes = storyPendientes(items, bajadas, opciones.conocidas, forzar);
            const omitidas = items.length - pendientes.length;
            res.omitidas = omitidas;
            if (!pendientes.length) {
                estadoStory(`Todas ya descargadas (${omitidas}). Usa Forzar para repetir`);
                return res;
            }
            const restantes = Math.max(0, pendientes.length - ajustes.maxItemsPerClick);
            pendientes = pendientes.slice(0, ajustes.maxItemsPerClick);

            let fotos = 0;
            let videos = 0;
            let fallos = 0;
            for (let i = 0; i < pendientes.length; i += 1) {
                const item = pendientes[i];
                if (storyCancelado) throw Object.assign(new Error('Cancelado'), { cancelado: true });
                estadoStory(`Descargando ${i + 1}/${pendientes.length}…`);
                try {
                    // URL firmada con caducidad: se usa justo ahora, sin guardarla.
                    await descargarArchivoStory(item.url, `${username}/story/${item.pk}.${item.ext}`);
                } catch (error) {
                    fallos += 1;
                    console.warn(`[Story] Falló ${item.pk}: ${error.message}`);
                    if (ajustes.stopOnError) throw errorStory(`${error.message} (${item.pk}); parado`);
                    continue;
                }
                if (item.ext === 'mp4') videos += 1; else fotos += 1;
                bajadas.add(item.pk);
                res.bajadas += 1;
                escribirJSONLocal(STORY_DOWNLOADED_KEY, Array.from(bajadas).slice(-STORY_DOWNLOADED_MAX));
                estadoStory(`${i + 1}/${pendientes.length} descargada`);

                if (i < pendientes.length - 1) {
                    const espera = aleatorioEntre(ajustes.waitBetweenItemsMinMs, ajustes.waitBetweenItemsMaxMs)
                        + (item.ext === 'mp4' ? ajustes.waitAfterVideoExtraMs : 0);
                    await esperarStory(espera, `${i + 1}/${pendientes.length} descargada · siguiente en`);
                }
            }

            const total = fotos + videos;
            let resumen = `${total} items (${fotos} foto${fotos === 1 ? '' : 's'}, ${videos} vídeo${videos === 1 ? '' : 's'})`;
            if (omitidas) resumen += ` · ${omitidas} ya descargadas, omitidas`;
            if (restantes) resumen += ` · ${restantes} pendientes (tope por pulsación)`;
            if (fallos) resumen += ` · ${fallos} fallidas`;
            res.fallos = fallos;
            estadoStory(resumen);
            mostrarToast(`Story: ${resumen}`, 5000);
        } catch (error) {
            estadoStory(error.cancelado ? 'Descarga cancelada' : `⛔ ${error.message}`);
            if (!error.cancelado) console.warn(`[Story] ${error.message}`);
            res.cancelado = !!error.cancelado;
            res.abortar = error.abortarJob || null;
            res.error = error.cancelado ? null : error.message;
        } finally {
            storyEnCurso = false;
            btnDownloadStory.disabled = false;
        }
        return res;
    }

    // Mini formulario de tiempos (persisten en localStorage).
    function alternarPanelAjustesStory() {
        const existente = document.getElementById('tm-story-settings');
        if (existente) {
            existente.remove();
            return;
        }

        const panel = document.createElement('div');
        panel.id = 'tm-story-settings';
        panel.style.cssText = [
            'position:fixed', 'top:12px', 'right:150px', 'z-index:2147483646', 'width:290px',
            'box-sizing:border-box', 'padding:12px', 'border-radius:10px', 'background:#262626',
            'color:#fff', 'font:13px "Segoe UI",sans-serif', 'box-shadow:0 4px 20px rgba(0,0,0,.5)',
        ].join(';');

        const titulo = document.createElement('div');
        titulo.textContent = '⚙ Ajustes de Download story';
        titulo.style.cssText = 'font-weight:600;margin-bottom:8px';
        panel.appendChild(titulo);

        const inputs = {};
        STORY_CAMPOS.forEach(([clave, texto]) => {
            const fila = document.createElement('label');
            fila.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:8px;margin:4px 0';
            const etiqueta = document.createElement('span');
            etiqueta.textContent = texto;
            const input = document.createElement('input');
            if (typeof STORY_DEFAULTS[clave] === 'boolean') {
                input.type = 'checkbox';
            } else {
                input.type = 'number';
                input.min = '0';
                input.style.cssText = 'width:90px;padding:3px;border-radius:4px;border:1px solid #555;background:#121212;color:#fff';
            }
            inputs[clave] = input;
            fila.append(etiqueta, input);
            panel.appendChild(fila);
        });

        const refrescar = () => {
            const ajustes = leerAjustesStory();
            Object.entries(inputs).forEach(([clave, input]) => {
                if (input.type === 'checkbox') input.checked = ajustes[clave];
                else input.value = ajustes[clave];
            });
        };
        const guardar = () => {
            const raw = {};
            Object.entries(inputs).forEach(([clave, input]) => {
                raw[clave] = input.type === 'checkbox' ? input.checked : input.value;
            });
            escribirJSONLocal(STORY_SETTINGS_KEY, normalizarAjustesStory(raw));
            refrescar(); // muestra los valores ya corregidos (mín ≥ 500 ms, mín ≤ máx)
            mostrarToast('Ajustes de story guardados');
        };
        panel.addEventListener('change', guardar);
        panel.addEventListener('keydown', (event) => event.stopPropagation());

        const botones = document.createElement('div');
        botones.style.cssText = 'display:flex;gap:8px;justify-content:space-between;margin-top:10px';
        const crear = (texto, fondo, accion) => {
            const boton = document.createElement('button');
            boton.type = 'button';
            boton.textContent = texto;
            boton.style.cssText = `padding:6px 10px;border:0;border-radius:6px;background:${fondo};color:#fff;font:13px "Segoe UI",sans-serif;cursor:pointer`;
            boton.addEventListener('click', accion);
            return boton;
        };
        botones.append(
            crear('Restaurar valores por defecto', '#546e7a', () => {
                escribirJSONLocal(STORY_SETTINGS_KEY, { ...STORY_DEFAULTS });
                refrescar();
                mostrarToast('Valores por defecto restaurados');
            }),
            crear('Cerrar', '#616161', () => panel.remove())
        );
        panel.appendChild(botones);

        refrescar();
        document.body.appendChild(panel);
    }

    function crearBoton(icon, label, color, handler) {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = icon;
        button.title = label;
        button.setAttribute('aria-label', label);
        button.style.setProperty('--tm-button-color', color);
        button.addEventListener('click', handler);
        return button;
    }

    function crearFila(...buttons) {
        const row = document.createElement('div');
        row.className = 'tm-url-controls-row';
        row.append(...buttons);
        return row;
    }

    function crearSeparador() {
        const separator = document.createElement('div');
        separator.className = 'tm-url-controls-separator';
        return separator;
    }


    // =====================================================================
    // Runner de job: recorre las cuentas de un job `ig-scan-job/1` en ESTA
    // pestaña (carga completa de cada perfil) y produce un `ig-scan-result/1`.
    // Estado persistente en GM_setValue: sobrevive a la navegación, a F5 y a
    // cerrar Chrome (botón «Reanudar job»). Cero llamadas a la API salvo las
    // de stories de descargarStories(). Eficiencia, no velocidad: esperas
    // largas y aleatorias; ante 429/401/403/checkpoint se aborta TODO el job.
    // =====================================================================
    const JOB_STATE_KEY = 'tm_scan_job_state';
    const JOB_RESULT_KEY = 'tm_scan_job_last_result';
    const JOB_TAB_KEY = 'tm_scan_job_tab'; // sessionStorage: dueña del job (una sola pestaña)
    const JOB_LIKES_MAX = 30;
    const JOB_ESPERA_PAGINA_MS = 25000;
    const JOB_STALLS_FIN = 3; // scrolls sin posts nuevos (y sin spinner) = fin real del grid
    const JOB_STALLS_TOPE = 6;
    const JOB_FASES_ACTIVAS = ['perfil', 'reels', 'like', 'espera', 'parado'];

    let jobBucleActivo = false;
    let jobParadaSolicitada = false;
    let jobWakeLockSentinel = null;
    let jobContexto = null;

    function jobTabId() {
        let id = sessionStorage.getItem(JOB_TAB_KEY);
        if (!id) {
            id = `${Math.random().toString(36).slice(2)}${Date.now().toString(36)}`;
            sessionStorage.setItem(JOB_TAB_KEY, id);
        }
        return id;
    }

    function jobLeerEstado() {
        try {
            const raw = GM_getValue(JOB_STATE_KEY, '');
            return raw ? JSON.parse(raw) : null;
        } catch (error) {
            return null;
        }
    }

    function jobGuardarEstado(estado) {
        GM_setValue(JOB_STATE_KEY, JSON.stringify(estado));
    }

    function jobEstado(mensaje) {
        const ctx = jobContexto;
        const prefijo = ctx ? `Job ${ctx.indice + 1}/${ctx.total} · ${ctx.username}: ` : 'Job: ';
        const aviso = document.hidden ? ' ⚠ ventana oculta, déjala visible' : '';
        estadoStory(`${prefijo}${mensaje}${aviso}`);
    }

    // Parada limpia (🛑 o Escape largo): solo si hay un job corriendo en esta pestaña.
    function jobSolicitarParada() {
        if (!jobBucleActivo) return;
        jobParadaSolicitada = true;
        estadoStory('Job: deteniendo…');
    }

    const jobErrorParada = () => Object.assign(new Error('Job detenido'), { parada: true });
    const jobErrorAbortar = (codigo, mensaje) => Object.assign(new Error(mensaje), { abortarJob: codigo });

    function jobComprobarParada() {
        if (jobParadaSolicitada) throw jobErrorParada();
    }

    async function jobEsperar(ms, etiqueta) {
        const fin = Date.now() + ms;
        while (Date.now() < fin) {
            jobComprobarParada();
            jobEstado(`${etiqueta}: ${Math.ceil((fin - Date.now()) / 1000)} s`);
            await esperar(Math.min(250, Math.max(0, fin - Date.now())));
        }
        jobComprobarParada();
    }

    function jobPausa(est, etiqueta) {
        const [lo, hi] = est.job.options.delay_between_steps_ms;
        return jobEsperar(aleatorioEntre(lo, hi), etiqueta);
    }

    async function jobPedirWakeLock() {
        jobSoltarWakeLock();
        try {
            if (!navigator.wakeLock) throw new Error('no disponible');
            jobWakeLockSentinel = await navigator.wakeLock.request('screen');
        } catch (error) {
            console.warn('[Job] Wake Lock no disponible: Windows podría apagar la pantalla.', error.message);
            mostrarToast('⚠ No se pudo evitar que se apague la pantalla (wakeLock)', 4000);
        }
    }

    function jobSoltarWakeLock() {
        try {
            if (jobWakeLockSentinel) jobWakeLockSentinel.release();
        } catch (error) {
            // nada que hacer
        }
        jobWakeLockSentinel = null;
    }

    // Posts/reels visibles del grid, en orden de página. Solo los de la cuenta del job.
    function jobLeerGrid(username) {
        const items = [];
        const vistos = new Set();
        document.querySelectorAll('a[href*="/p/"], a[href*="/reel/"]').forEach((anchor) => {
            const m = (anchor.getAttribute('href') || '').match(/^(?:\/([A-Za-z0-9._]+))?\/(p|reel)\/([A-Za-z0-9_-]+)/);
            if (!m) return;
            if (m[1] && m[1].toLowerCase() !== username.toLowerCase()) return;
            if (vistos.has(m[3])) return;
            vistos.add(m[3]);
            const fijado = Array.from(anchor.querySelectorAll('svg[aria-label]'))
                .some((svg) => /pinned|fijad|anclad/i.test(svg.getAttribute('aria-label') || ''));
            items.push({ code: m[3], tipo: m[2], fijado });
        });
        return items;
    }

    function jobHayCargando() {
        return !!document.querySelector('[role="progressbar"], svg[aria-label="Cargando..."], svg[aria-label="Loading..."]');
    }

    // Espera a que aparezca el grid (o un estado terminal de la página).
    async function jobEsperarPagina(username, tope = JOB_ESPERA_PAGINA_MS) {
        const fin = Date.now() + tope;
        let ultimo = null;
        while (Date.now() < fin) {
            jobComprobarParada();
            const estado = jobClasificarTexto(document.body.innerText, jobLeerGrid(username).length > 0);
            if (estado) {
                // Un NOT_FOUND/PRIVATE/RATE se confirma con dos lecturas seguidas.
                if (estado === 'GRID' || estado === ultimo) return estado;
                ultimo = estado;
            } else {
                ultimo = null;
            }
            await esperar(1000);
        }
        return 'TIMEOUT';
    }

    // Scroll hasta ver un post NO fijado con id <= corte, el tope de páginas o el fin del grid.
    async function jobEscanear(est, cuenta) {
        const acumulado = new Map();
        const maxPasos = est.job.options.max_pages;
        let pasos = 0;
        let stalls = 0;
        let estado = null;
        let corto = false;
        const minimo = est.job.options.recent_check; // fase 4: hay que ver al menos N no fijados
        for (;;) {
            jobComprobarParada();
            const antes = acumulado.size;
            jobLeerGrid(cuenta.username).forEach((item) => {
                const previo = acumulado.get(item.code);
                if (!previo) acumulado.set(item.code, item);
                else if (item.fijado) previo.fijado = true;
            });
            pasos += 1;
            stalls = pasos > 1 && acumulado.size === antes ? stalls + 1 : 0;

            const lista = Array.from(acumulado.values());
            const alcanzado = jobClasificarGrid(lista, cuenta.cutoff).alcanzado;
            const suficiente = minimo === 0 || jobRecientesNoFijados(lista, minimo).length >= minimo;
            if (alcanzado && suficiente) {
                estado = 'alcanzado';
                break;
            }
            if (pasos >= maxPasos) {
                // Corte alcanzado pero sin los N recientes: no es CUTOFF_NOT_REACHED.
                corto = alcanzado;
                estado = alcanzado ? 'alcanzado' : 'tope';
                break;
            }
            if (stalls >= JOB_STALLS_FIN && !jobHayCargando()) {
                estado = 'fin';
                break;
            }
            if (stalls >= JOB_STALLS_TOPE) {
                corto = alcanzado;
                estado = alcanzado ? 'alcanzado' : 'tope';
                break;
            }
            window.scrollTo(0, document.documentElement.scrollHeight);
            await jobPausa(est, `Página ${pasos}/${maxPasos}, cargando más en`);
        }
        return { estado, items: Array.from(acumulado.values()), pasos, corto };
    }

    function jobNuevaCuenta(cj) {
        return {
            username: cj.username,
            cutoff: cj.cutoff_media_id,
            owner_job: cj.owner_id,
            conocidos: cj.known_recent_ids || [],
            storiesConocidas: cj.known_story_ids || [],
            owner_id_seen: '',
            current_username: null,
            status: null,
            urls: [],
            newest_media_id: null,
            pages_scanned: 0,
            stories: { downloaded: 0, skipped: 0, dir: null },
            liked: false,
            gaps: [],
            notes: [],
            privada: cj.private === true,
            privadas: null,
            privadasPendientes: null,
            storiesHecho: false,
            postsItems: null,
            postsEstado: null,
            reelsItems: null,
            reelsEstado: null,
            likeIdx: 0,
        };
    }

    const jobUrlPerfil = (username) => `https://www.instagram.com/${username}/`;
    const jobUrlReels = (username) => `https://www.instagram.com/${username}/reels/`;

    function jobUrlDeFase(est) {
        const cuenta = est.cuenta;
        const username = est.job.accounts[est.indice].username;
        if (est.fase === 'reels') return jobUrlReels(username);
        if (est.fase === 'like' && cuenta && cuenta.urls[cuenta.likeIdx]) return cuenta.urls[cuenta.likeIdx];
        return jobUrlPerfil(username);
    }

    // Cambia de fase y navega (carga completa); el script se reinicia y continúa por el estado.
    function jobIr(est, fase, url) {
        est.fase = fase;
        est.navs = 0;
        jobGuardarEstado(est);
        window.location.href = url;
    }

    // ¿La página actual es la esperada para la fase? true = sí; false = navegando; null = rendirse.
    function jobAsegurarRuta(est, esperada) {
        const actual = window.location.pathname.replace(/\/+$/, '').toLowerCase();
        const destino = new URL(esperada).pathname.replace(/\/+$/, '').toLowerCase();
        if (actual === destino) return true;
        est.navs = (est.navs || 0) + 1;
        jobGuardarEstado(est);
        if (est.navs > 2) {
            est.cuenta.notes.push(`NAVEGACION: no se pudo cargar ${esperada}`);
            return null;
        }
        window.location.href = esperada;
        return false;
    }

    function jobCerrarCuenta(est, estado) {
        const cuenta = est.cuenta;
        if (estado) cuenta.status = estado;
        est.resultados.push(jobCuentaAResultado(cuenta));
        est.cuenta = null;
        const ultima = est.indice + 1 >= est.job.accounts.length;
        if (ultima) {
            jobTerminar(est, null);
            return;
        }
        const [lo, hi] = est.job.options.delay_between_accounts_s;
        est.fase = 'espera';
        est.siguienteEn = Date.now() + aleatorioEntre(lo, hi) * 1000;
        est.navs = 0;
        jobGuardarEstado(est);
        jobEnviarProgreso(est);
    }

    // Resultados hasta ahora + la cuenta en curso (si la hay) como ERROR/pendiente.
    function jobResultadosConPendiente(est, nota) {
        const lista = est.resultados.slice();
        if (est.cuenta) {
            const copia = { ...est.cuenta, notes: est.cuenta.notes.concat(nota), status: 'ERROR' };
            lista.push(jobCuentaAResultado(copia));
        }
        return lista;
    }

    // ---- Puente HTTP con el GUI (fase 3). Solo GM_xmlhttpRequest a 127.0.0.1 (la CSP de
    // Instagram bloquea fetch). Nunca rechaza: devuelve {ok, status}. Sin cookies, con timeout.
    function bridgeLlamar(puente, metodo, ruta, datos) {
        return new Promise((resolve) => {
            try {
                GM_xmlhttpRequest({
                    method: metodo,
                    url: `http://127.0.0.1:${puente.puerto}${ruta}`,
                    timeout: 10000,
                    anonymous: true,
                    headers: { 'X-Token': puente.token, 'Content-Type': 'application/json' },
                    data: datos === undefined ? undefined : JSON.stringify(datos),
                    onload: (r) => resolve({ ok: r.status >= 200 && r.status < 300, status: r.status, texto: r.responseText }),
                    onerror: () => resolve({ ok: false, status: 0, texto: '' }),
                    ontimeout: () => resolve({ ok: false, status: 0, texto: '' }),
                });
            } catch (error) {
                resolve({ ok: false, status: 0, texto: '' });
            }
        });
    }

    // Feed «Para ti» (feat-gui-60): consulta de posts al GUI. Con el puente caído devuelve {ok:false}: el
    // runner (fase 3) debe parar, porque sin la base no se puede saber qué está descargado.
    async function feedConsultarPosts(puente, job, posts) {
        const respuestas = {};
        for (const cuerpo of feedCuerposCheck(job, posts)) {
            const r = await bridgeLlamar(puente, 'POST', '/check', cuerpo);
            const mapa = r.ok ? feedRespuestasCheck(r.texto) : null;
            if (!mapa) return { ok: false, status: r.status, respuestas };
            Object.assign(respuestas, mapa);
        }
        return { ok: true, status: 200, respuestas };
    }

    function feedEnviarProgreso(puente, ctx, fase, ultimoUsuario) {
        return bridgeLlamar(puente, 'POST', '/progress', feedProgreso(ctx, fase, ultimoUsuario));
    }

    function jobEnviarProgreso(est) {
        if (!est.puente) return;
        bridgeLlamar(est.puente, 'POST', '/progress', bridgeProgreso(est.job, est.resultados))
            .then((r) => { if (!r.ok) console.warn('[Job] El puente no aceptó el progreso:', r.status); });
    }

    function jobTerminar(est, abortado, mensaje) {
        const resultados = abortado ? jobResultadosConPendiente(est, `Job abortado: ${abortado}`) : est.resultados;
        const resultado = jobConstruirResultado(est.job, resultados, abortado, est.iniciadoEn, jobFechaLocalISO(new Date()));
        GM_setValue(JOB_RESULT_KEY, JSON.stringify(resultado));
        est.fase = 'fin';
        est.abortado = abortado || null;
        est.cuenta = null;
        jobGuardarEstado(est);
        jobSoltarWakeLock();
        const total = resultados.length;
        estadoStory(abortado
            ? `⛔ Job abortado (${abortado}): ${mensaje || ''} · ${total} cuenta(s) en el resultado`
            : `✅ Job terminado: ${total} cuenta(s)`);
        if (!est.puente) {
            jobMostrarResultado(resultado);
            return;
        }
        // Con puente: se entrega al GUI; si no responde, no se pierde nada (modal Copiar).
        bridgeLlamar(est.puente, 'POST', '/result', resultado).then((r) => {
            if (r.ok) {
                mostrarToast('Resultado enviado al GUI. Revisa la ventana del orquestador.', 6000);
                estadoStory(`✅ Resultado enviado al GUI (${total} cuenta(s))`);
            } else {
                mostrarToast('El GUI no respondió: copia el resultado a mano', 6000);
                jobMostrarResultado(resultado);
            }
        });
    }

    function jobMostrarResultado(resultado) {
        const texto = JSON.stringify(resultado, null, 2);
        const titulo = `Resultado ${resultado.schema} (${resultado.accounts.length} cuenta(s)`
            + `${resultado.aborted ? `, parcial: ${resultado.aborted}` : ''}). `
            + 'Cópialo y pégalo en «Importar resultado de Chrome» del GUI.';
        mostrarModalCopiar(texto, titulo, [{
            texto: '💾 Descargar .json',
            color: '#00695c',
            accion: () => jobDescargarJSON(texto, `ig-scan-result-${resultado.job_id}.json`),
        }]);
    }

    function jobDescargarJSON(texto, nombre) {
        const url = URL.createObjectURL(new Blob([texto], { type: 'application/json' }));
        const respaldo = () => {
            const enlace = document.createElement('a');
            enlace.href = url;
            enlace.download = nombre;
            document.body.appendChild(enlace);
            enlace.click();
            enlace.remove();
        };
        try {
            GM_download({ url, name: nombre, saveAs: true, onerror: respaldo });
        } catch (error) {
            respaldo();
        }
        window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    }

    // ---- Fase «perfil»: owner id, stories y posts ----------------------------------
    async function jobFasePerfil(est) {
        const cuenta = est.cuenta;
        const username = cuenta.username;
        const opciones = est.job.options;
        const ruta = jobAsegurarRuta(est, jobUrlPerfil(username));
        if (ruta === false) return;
        if (ruta === null) {
            jobCerrarCuenta(est, 'ERROR');
            return;
        }

        await jobPausa(est, 'Perfil cargado, esperando');
        const pagina = await jobEsperarPagina(username);
        if (pagina === 'RATE') throw jobErrorAbortar('429', 'Instagram pide esperar (página de límite)');
        if (pagina === 'NOT_FOUND') return jobCerrarCuenta(est, 'NOT_FOUND');
        if (pagina === 'PRIVATE') return jobCerrarCuenta(est, 'PRIVATE_NO_ACCESS');
        if (pagina === 'TIMEOUT') {
            cuenta.notes.push('PAGINA_NO_CARGO: el grid no apareció');
            return jobCerrarCuenta(est, 'ERROR');
        }

        const ownerVisto = pagina === 'EMPTY' ? '' : (extraerOwnerId(document.documentElement.innerHTML) || '');
        cuenta.owner_id_seen = ownerVisto;
        if (cuenta.owner_job && ownerVisto && cuenta.owner_job !== ownerVisto) {
            cuenta.notes.push(`OWNER_MISMATCH: el job esperaba ${cuenta.owner_job} y la página tiene ${ownerVisto}`);
            return jobCerrarCuenta(est, 'OWNER_MISMATCH');
        }
        if (pagina === 'EMPTY') {
            cuenta.notes.push('Perfil sin publicaciones');
            return jobCerrarCuenta(est, 'OK');
        }

        // Stories primero (caducan). Se siembra la caché de user_id para no llamar a la API.
        if (opciones.stories && !cuenta.storiesHecho) {
            const id = ownerVisto || cuenta.owner_job;
            if (id) {
                const cache = leerJSONLocal(STORY_USER_IDS_KEY, {});
                cache[username.toLowerCase()] = id;
                escribirJSONLocal(STORY_USER_IDS_KEY, cache);
            }
            // En un job NO se aplica el enfriamiento de «⚙ Story» (es solo del uso manual): entre cuentas
            // manda la espera del modo de velocidad del job. El resto de tiempos de stories se hereda.
            const r = await descargarStories(false, { job: true, conocidas: cuenta.storiesConocidas });
            jobComprobarParada();
            if (r && r.abortar) throw jobErrorAbortar(r.abortar, r.error || 'Instagram rechazó la petición de stories');
            cuenta.stories = { downloaded: r ? r.bajadas : 0, skipped: r ? r.omitidas : 0, dir: `${username}/story` };
            if (r && r.error) cuenta.notes.push(`Stories: ${r.error}`);
            if (r && r.fallos) cuenta.notes.push(`Stories: ${r.fallos} fallida(s)`);
            cuenta.storiesHecho = true;
            jobGuardarEstado(est);
            await jobPausa(est, 'Stories hechas, siguiente paso en');
        }

        const posts = await jobEscanear(est, cuenta);
        cuenta.postsItems = posts.items;
        cuenta.postsEstado = posts.estado;
        cuenta.postsCorto = posts.corto;
        cuenta.pages_scanned += posts.pasos;
        jobGuardarEstado(est);
        await jobPausa(est, 'Posts escaneados, abriendo Reels en');
        jobIr(est, 'reels', jobUrlReels(username));
    }

    // ---- Fase «reels»: se unen con los posts y se resuelve la cuenta ------------------
    async function jobFaseReels(est) {
        const cuenta = est.cuenta;
        const username = cuenta.username;
        const ruta = jobAsegurarRuta(est, jobUrlReels(username));
        if (ruta === false) return;
        if (ruta === null) {
            cuenta.notes.push('REELS_NO_DISPONIBLES');
        } else {
            await jobPausa(est, 'Reels cargados, esperando');
            const pagina = await jobEsperarPagina(username, 15000);
            if (pagina === 'RATE') throw jobErrorAbortar('429', 'Instagram pide esperar (página de límite)');
            if (pagina === 'GRID') {
                const reels = await jobEscanear(est, cuenta);
                cuenta.reelsItems = reels.items;
                cuenta.reelsEstado = reels.estado;
                cuenta.reelsCorto = reels.corto;
                cuenta.pages_scanned += reels.pasos;
            } else {
                cuenta.notes.push(`REELS_SIN_GRID (${pagina})`);
            }
        }

        const clas = jobClasificarGrid((cuenta.postsItems || []).concat(cuenta.reelsItems || []), cuenta.cutoff);
        cuenta.urls = clas.nuevos.map(jobUrlDeItem);
        cuenta.newest_media_id = clas.newest;
        const tope = [cuenta.postsEstado, cuenta.reelsEstado].includes('tope');
        if (cuenta.postsEstado === 'fin') cuenta.notes.push('FIN_DEL_GRID de posts sin alcanzar el corte (todo lo visible es nuevo)');
        if (cuenta.reelsEstado === 'fin') cuenta.notes.push('FIN_DEL_GRID de reels sin alcanzar el corte');
        if (tope) cuenta.notes.push(`Tope de ${est.job.options.max_pages} páginas sin llegar al corte ${cuenta.cutoff}`);
        const n = est.job.options.recent_check;
        if (n > 0) {
            const huecos = jobCalcularGaps(cuenta.postsItems || [], cuenta.cutoff, cuenta.conocidos, n)
                .concat(jobCalcularGaps(cuenta.reelsItems || [], cuenta.cutoff, cuenta.conocidos, n));
            const unicos = new Map();
            huecos.forEach((h) => { if (!unicos.has(h.code)) unicos.set(h.code, h); });
            cuenta.gaps = Array.from(unicos.values()).map(jobUrlDeItem);
            cuenta.notes.push(`recent_check ${n}: ${cuenta.gaps.length} hueco(s) respecto al disco`);
            if (cuenta.postsCorto || cuenta.reelsCorto) cuenta.notes.push(`recent_check ${n}: no se llegaron a ver ${n} no fijados (tope de páginas)`);
        }
        cuenta.status = tope ? 'CUTOFF_NOT_REACHED' : 'OK';
        if (cuenta.privadasPendientes === null
            && jobPrivadaActiva({ private: cuenta.privada }, (cuenta.postsItems || []).concat(cuenta.reelsItems || []))) {
            cuenta.privadasPendientes = jobPrivadasPendientes(clas.nuevos, cuenta.cutoff);
        }
        jobGuardarEstado(est);
        if (cuenta.privadasPendientes && cuenta.privadasPendientes.length) await jobDescargarPrivadas(est);

        if (est.job.options.mark_like && cuenta.urls.length) {
            cuenta.likeIdx = 0;
            await jobPausa(est, 'Reels escaneados, empezando likes en');
            jobIr(est, 'like', cuenta.urls[0]);
            return;
        }
        jobCerrarCuenta(est, null);
    }

    // ---- Cuenta privada (feat-gui-51): baja en Chrome los posts/reels nuevos ---------------
    // Misma API y descarga que las stories (sesión del navegador). Un F5 continúa por la siguiente URL
    // no resuelta. 429/401/403/checkpoint abortan el job (como en stories); otro fallo deja la URL en
    // `failed` y el lote la descargará por HTTP.
    async function jobDescargarPrivadas(est) {
        const cuenta = est.cuenta;
        if (!cuenta.privadas) cuenta.privadas = { downloaded: [], failed: [] };
        const resueltas = new Set(cuenta.privadas.downloaded.map((d) => d.url)
            .concat(cuenta.privadas.failed.map((f) => f.url)));
        const pendientes = cuenta.privadasPendientes.filter((p) => !resueltas.has(jobUrlDeItem(p)));
        let n = cuenta.privadasPendientes.length - pendientes.length;
        for (const p of pendientes) {
            jobComprobarParada();
            n += 1;
            const url = jobUrlDeItem(p);
            jobEstado(`Cuenta privada: descargando ${n}/${cuenta.privadasPendientes.length}`);
            try {
                const id = jobMediaIdDeCode(p.code);
                const datos = await pedirIG(`/api/v1/media/${id.toString()}/info/`, { headers: { 'x-ig-app-id': IG_APP_ID } });
                const archivos = jobPrivadaArchivos(cuenta.username, p.tipo, datos && datos.items && datos.items[0]);
                if (!archivos.length) throw new Error('Respuesta sin medios descargables');
                for (const a of archivos) await descargarArchivoStory(a.url, a.ruta);
                cuenta.privadas.downloaded.push({ url, files: archivos.map((a) => a.ruta) });
            } catch (error) {
                if (error && (error.abortarJob || error.parada)) throw error;
                cuenta.privadas.failed.push({ url, error: String((error && error.message) || error) });
            }
            jobGuardarEstado(est);
            if (n < cuenta.privadasPendientes.length) await jobPausa(est, 'Siguiente descarga privada en');
        }
        const { downloaded, failed } = cuenta.privadas;
        cuenta.notes.push(`Cuenta privada: ${downloaded.length} bajada(s) en Chrome, ${failed.length} para HTTP`);
        jobGuardarEstado(est);
    }

    // ---- Fase «like»: solo con options.mark_like ----------------------------------
    async function jobFaseLike(est) {
        const cuenta = est.cuenta;
        const total = Math.min(cuenta.urls.length, JOB_LIKES_MAX);
        const url = cuenta.urls[cuenta.likeIdx];
        const ruta = jobAsegurarRuta(est, url);
        if (ruta === false) return;
        if (ruta === null) {
            cuenta.likeIdx = total; // no se insiste
        } else {
            await jobPausa(est, `Post ${cuenta.likeIdx + 1}/${total}, like en`);
            let boton = null;
            for (let i = 0; i < 6 && !boton; i += 1) {
                boton = encontrarBotonMeGusta();
                if (!boton) await esperar(1000);
            }
            if (boton) boton.click(); // sin botón = ya tenía like
            await esperar(800);
            cuenta.likeIdx += 1;
        }
        if (cuenta.likeIdx < total) {
            jobGuardarEstado(est);
            await jobPausa(est, 'Siguiente like en');
            jobIr(est, 'like', cuenta.urls[cuenta.likeIdx]);
            return;
        }
        cuenta.liked = true;
        if (cuenta.urls.length > JOB_LIKES_MAX) cuenta.notes.push(`Likes limitados a ${JOB_LIKES_MAX} de ${cuenta.urls.length}`);
        jobCerrarCuenta(est, null);
    }

    // ---- Fase «espera» entre cuentas (la cuenta atrás sobrevive a un F5) ----------------
    async function jobFaseEspera(est) {
        const restante = Math.max(0, (est.siguienteEn || 0) - Date.now());
        await jobEsperar(restante, 'Siguiente cuenta en');
        est.indice += 1;
        const cj = est.job.accounts[est.indice];
        est.cuenta = jobNuevaCuenta(cj);
        est.siguienteEn = null;
        jobContexto = { indice: est.indice, total: est.job.accounts.length, username: cj.username };
        jobIr(est, 'perfil', jobUrlPerfil(cj.username));
    }

    // ---- Bucle principal: se llama en cada carga de página ----------------------------
    async function jobContinuar() {
        if (jobBucleActivo || !/(^|\.)instagram\.com$/i.test(window.location.hostname)) return;
        const est = jobLeerEstado();
        if (!est || !JOB_FASES_ACTIVAS.includes(est.fase) || est.fase === 'parado') return;
        if (est.tab !== jobTabId()) return; // el job pertenece a otra pestaña

        jobBucleActivo = true;
        jobParadaSolicitada = false;
        const cj = est.job.accounts[est.indice];
        jobContexto = { indice: est.indice, total: est.job.accounts.length, username: cj.username };
        try {
            await jobPedirWakeLock();
            const ruta = window.location.pathname;
            if (/^\/accounts\/login/.test(ruta)) throw jobErrorAbortar('login_required', 'Instagram pidió iniciar sesión');
            if (/^\/challenge/.test(ruta)) throw jobErrorAbortar('checkpoint', 'Instagram pidió verificación (checkpoint)');

            if (est.fase !== 'espera' && !est.cuenta) est.cuenta = jobNuevaCuenta(cj);
            if (est.fase === 'perfil') await jobFasePerfil(est);
            else if (est.fase === 'reels') await jobFaseReels(est);
            else if (est.fase === 'like') await jobFaseLike(est);
            else if (est.fase === 'espera') await jobFaseEspera(est);
        } catch (error) {
            if (error.parada) {
                est.faseParada = est.fase;
                est.fase = 'parado';
                jobGuardarEstado(est);
                jobSoltarWakeLock();
                const parcial = jobConstruirResultado(
                    est.job,
                    jobResultadosConPendiente(est, 'Job detenido antes de terminar esta cuenta'),
                    'user_stop', est.iniciadoEn, jobFechaLocalISO(new Date())
                );
                GM_setValue(JOB_RESULT_KEY, JSON.stringify(parcial));
                if (est.puente) {
                    // Con puente: el resultado parcial va al GUI (tabla y lote con lo escaneado); las
                    // cuentas restantes se continúan desde el GUI con un job nuevo (feat-gui-50).
                    estadoStory('🛑 Job detenido. Enviando lo escaneado al GUI…');
                    bridgeLlamar(est.puente, 'POST', '/result', parcial).then((r) => {
                        if (r.ok) {
                            est.fase = 'fin';
                            est.abortado = 'user_stop';
                            jobGuardarEstado(est);
                            estadoStory('🛑 Job detenido: lo escaneado está en el GUI. Continúa las restantes desde el GUI');
                            mostrarToast('Parada enviada al GUI. Continúa desde la ventana del orquestador.', 6000);
                        } else {
                            estadoStory('🛑 Job detenido. El GUI no respondió: «Reanudar job» continúa por la cuenta actual');
                            jobMostrarResultado(parcial);
                        }
                    });
                } else {
                    estadoStory('🛑 Job detenido. «Reanudar job» continúa por la cuenta actual');
                    jobMostrarResultado(parcial);
                }
            } else if (error.abortarJob) {
                jobTerminar(est, error.abortarJob, error.message);
            } else {
                console.error('[Job] Error inesperado:', error);
                if (est.cuenta) {
                    est.cuenta.notes.push(`ERROR: ${error.message}`);
                    jobCerrarCuenta(est, 'ERROR');
                } else {
                    jobTerminar(est, 'error', error.message);
                }
            }
        } finally {
            jobBucleActivo = false;
        }
        // Tras cerrar una cuenta sin navegar (fase 'espera') se sigue en esta misma página.
        const siguiente = jobLeerEstado();
        if (siguiente && siguiente.tab === jobTabId() && siguiente.fase === 'espera') jobContinuar();
    }

    function jobPedirModal() {
        return new Promise((resolve) => {
            const overlay = document.createElement('div');
            overlay.style.cssText = [
                'position:fixed', 'inset:0', 'z-index:2147483647', 'display:flex',
                'align-items:center', 'justify-content:center', 'background:rgba(0,0,0,.55)',
            ].join(';');
            const box = document.createElement('div');
            box.style.cssText = [
                'box-sizing:border-box', 'width:560px', 'max-width:92vw', 'padding:16px',
                'border-radius:10px', 'background:#262626', 'color:#fff',
                'font:14px "Segoe UI",sans-serif', 'box-shadow:0 4px 20px rgba(0,0,0,.5)',
            ].join(';');
            const label = document.createElement('div');
            label.textContent = 'Pega el job (ig-scan-job/1) con Ctrl+V. Mantén esta ventana visible mientras corre.';
            label.style.marginBottom = '8px';
            const textarea = document.createElement('textarea');
            textarea.style.cssText = [
                'box-sizing:border-box', 'width:100%', 'height:260px', 'resize:none', 'padding:7px',
                'border-radius:6px', 'border:1px solid #555', 'background:#121212', 'color:#fff', 'font:12px monospace',
            ].join(';');
            const error = document.createElement('div');
            error.style.cssText = 'margin-top:6px;min-height:16px;color:#ff8a80;font-size:12px';
            const botones = document.createElement('div');
            botones.style.cssText = 'display:flex;gap:8px;justify-content:flex-end;margin-top:10px';
            const crear = (texto, fondo) => {
                const b = document.createElement('button');
                b.type = 'button';
                b.textContent = texto;
                b.style.cssText = `padding:6px 12px;border:0;border-radius:6px;background:${fondo};color:#fff;font:14px "Segoe UI",sans-serif;cursor:pointer`;
                return b;
            };
            const cancelar = crear('Cancelar', '#616161');
            const iniciar = crear('▶ Iniciar', '#6a1b9a');
            const cerrar = (valor) => {
                overlay.remove();
                resolve(valor);
            };
            cancelar.addEventListener('click', () => cerrar(null));
            iniciar.addEventListener('click', () => {
                let datos;
                try {
                    datos = JSON.parse(textarea.value);
                } catch (e) {
                    error.textContent = `JSON inválido: ${e.message}`;
                    return;
                }
                const v = jobNormalizar(datos);
                if (!v.ok) {
                    error.textContent = v.error;
                    return;
                }
                cerrar(v.job);
            });
            overlay.addEventListener('keydown', (event) => {
                event.stopPropagation();
                if (event.key === 'Escape') cerrar(null);
            });
            botones.append(cancelar, iniciar);
            box.append(label, textarea, error, botones);
            overlay.appendChild(box);
            document.body.appendChild(overlay);
            textarea.focus();
        });
    }

    async function jobIniciar() {
        if (jobBucleActivo) {
            mostrarToast('Ya hay un job en curso');
            return;
        }
        const previo = jobLeerEstado();
        if (previo && JOB_FASES_ACTIVAS.includes(previo.fase)
            && !window.confirm(`Hay un job sin terminar (${previo.job.job_id}). ¿Descartarlo y empezar otro?`)) {
            return;
        }
        const job = await jobPedirModal();
        if (!job) return;
        jobArrancar(job, null);
    }

    function jobArrancar(job, puente) {
        const est = {
            tab: jobTabId(),
            puente,
            job,
            indice: 0,
            resultados: [],
            fase: 'perfil',
            cuenta: jobNuevaCuenta(job.accounts[0]),
            iniciadoEn: jobFechaLocalISO(new Date()),
            siguienteEn: null,
            navs: 0,
            abortado: null,
            faseParada: null,
        };
        GM_deleteValue(JOB_RESULT_KEY);
        if (job.omitidas_por_tope) mostrarToast(`${job.omitidas_por_tope} cuenta(s) fuera por el tope`, 4000);
        jobIr(est, 'perfil', jobUrlPerfil(job.accounts[0].username));
    }

    // «🔌 Conectar con el GUI»: pide el código de enlace (puerto:token), descarga el job del
    // puente y arranca el runner con el puente activo (progreso y resultado al GUI).
    async function bridgeConectar(opciones) {
        const soloFeed = !!(opciones && opciones.soloFeed);
        const soloNewscan = !!(opciones && opciones.soloNewscan);
        // Con el código ya en la URL no hay nadie mirando: sin preguntas, el job nuevo sustituye al anterior.
        const enlace = (opciones && opciones.codigo) || null;
        if (jobBucleActivo) {
            mostrarToast('Ya hay un job en curso');
            return;
        }
        const previo = jobLeerEstado();
        if (!enlace && previo && JOB_FASES_ACTIVAS.includes(previo.fase)
            && !window.confirm(`Hay un job sin terminar (${previo.job.job_id}). ¿Descartarlo y conectar con el GUI?`)) {
            return;
        }
        if (!enlace && feedHayJobActivo() && !window.confirm('Hay un escaneo del feed sin terminar. ¿Descartarlo y conectar con el GUI?')) {
            return;
        }
        if (!enlace && newscanHayJobActivo() && !window.confirm('Hay un escaneo de cuentas nuevas sin terminar. ¿Descartarlo y conectar con el GUI?')) {
            return;
        }
        const texto = enlace || await pedirTexto('Código de enlace del GUI (puerto:token). Pégalo con Ctrl+V:', false);
        if (!texto) return;
        const puente = bridgeParsearCodigo(texto);
        if (!puente) {
            mostrarToast('Código de enlace no válido (formato puerto:token)', 5000);
            return;
        }
        estadoStory('Conectando con el GUI…');
        const r = await bridgeLlamar(puente, 'GET', '/job');
        if (!r.ok) {
            const motivo = r.status === 401 ? 'token rechazado' : r.status ? `HTTP ${r.status}` : 'sin respuesta (¿GUI abierto, puerto correcto, permiso de Tampermonkey?)';
            estadoStory(`No se pudo conectar con el GUI: ${motivo}`);
            mostrarToast(`No se pudo conectar con el GUI: ${motivo}`, 6000);
            return;
        }
        let datos;
        try {
            datos = JSON.parse(r.texto);
        } catch (error) {
            mostrarToast('El GUI devolvió un job ilegible', 5000);
            return;
        }
        if (datos && datos.schema === NEWSCAN_JOB_SCHEMA && !soloFeed) { // escaneo de cuentas nuevas
            const n = newscanNormalizar(datos);
            if (!n.ok) {
                mostrarToast(`Job de cuentas nuevas no válido: ${n.error}`, 6000);
                return;
            }
            newscanArrancar(n.job, puente);
            return;
        }
        if (soloNewscan) {
            mostrarToast('El GUI no ofrece un escaneo de cuentas nuevas (job distinto). Usa 🔌 Conectar.', 6000);
            return;
        }
        if (datos && datos.schema === FEED_JOB_SCHEMA) { // escaneo del feed «Para ti»
            const f = feedNormalizar(datos);
            if (!f.ok) {
                mostrarToast(`Job del feed no válido: ${f.error}`, 6000);
                return;
            }
            feedArrancar(f.job, puente);
            return;
        }
        if (soloFeed) {
            mostrarToast('El GUI no ofrece un escaneo del feed (job distinto). Usa 🔌 Conectar.', 6000);
            return;
        }
        const v = jobNormalizar(datos);
        if (!v.ok) {
            mostrarToast(`Job no válido: ${v.error}`, 6000);
            return;
        }
        jobArrancar(v.job, puente);
    }

    // =====================================================================
    // Runner del feed «Para ti» (feat-gui-61, fase 3 de tasks/spikes/spike_foryou_scan.md).
    // Se arranca con «▶ Feed» (código de enlace del GUI; el puente es obligatorio). Recarga
    // instagram.com UNA vez (ese feed queda fijo), baja las stories por la API (sin abrirlas),
    // y recorre el feed con UNA pulsación de PageDown por paso. Estado en GM_setValue; el DOM
    // de Instagram solo se prueba a mano. Lógica sin DOM: núcleo puro (`feed*`).
    // =====================================================================
    const FEED_STATE_KEY = 'tm_feed_job_state';
    const FEED_RESULT_KEY = 'tm_feed_job_last_result';
    const FEED_FASES_ACTIVAS = ['stories', 'posts'];
    const FEED_ESPERA_CARGA_MS = 25000;
    const FEED_BANDEJA_PAGINAS_MAX = 15;

    function feedLeerEstado() {
        try {
            const raw = GM_getValue(FEED_STATE_KEY, '');
            return raw ? JSON.parse(raw) : null;
        } catch (error) {
            return null;
        }
    }

    function feedGuardarEstado(est) {
        GM_setValue(FEED_STATE_KEY, JSON.stringify(est));
    }

    function feedHayJobActivo() {
        const est = feedLeerEstado();
        return !!(est && FEED_FASES_ACTIVAS.includes(est.fase));
    }

    // ---- Lectura del DOM (selectores y textos: FEED_SEL) ----
    function feedLeerBandeja() {
        const botones = document.querySelectorAll('[aria-label^="Historia de "]');
        return Array.from(botones).map((b) => feedHistoriaDeAria(b.getAttribute('aria-label'))).filter(Boolean);
    }

    // «Siguiente» de la bandeja (no el de un carrusel de post): sube desde el primer botón de historia.
    function feedBotonSiguienteBandeja() {
        const primero = document.querySelector('[aria-label^="Historia de "]');
        let nodo = primero ? (primero.closest('ul') || primero) : null;
        for (let i = 0; nodo && i < 5; i += 1) {
            nodo = nodo.parentElement;
            const boton = nodo && nodo.querySelector('[aria-label="Siguiente"]');
            if (boton && !boton.closest('article')) return boton;
        }
        return null;
    }

    // Bandeja perezosa: solo se pulsa «Siguiente» cuando no queda ninguna cuenta controlada sin tratar
    // en las que ya están montadas (con 2 stories y 6 visibles no se navega). Devuelve false si no hay más.
    async function feedAvanzarBandeja(ctx) {
        const boton = feedBotonSiguienteBandeja();
        if (!boton) return false;
        boton.click();
        await jobEsperar(aleatorioEntre(700, 1300), 'Leyendo la bandeja de stories');
        return feedAnotarBandeja(ctx, feedLeerBandeja()) > 0;
    }

    function feedTieneSeguir(articulo) {
        const cabecera = articulo.querySelector('header') || articulo;
        return Array.from(cabecera.querySelectorAll('button, [role="button"]'))
            .some((b) => (b.textContent || '').trim() === 'Seguir');
    }

    // Posts de los <article> montados ahora (el DOM está virtualizado: 4–9). Anuncios = sin enlace → no salen.
    function feedLeerArticulos() {
        const posts = [];
        for (const articulo of document.querySelectorAll('article')) {
            const enlaces = Array.from(articulo.querySelectorAll('a[href]')).map((a) => a.getAttribute('href'));
            const compartir = articulo.querySelector('[aria-label^="Compartir publicación de"]');
            const post = feedPostDeDatos({
                enlaces,
                ariaCompartir: compartir ? compartir.getAttribute('aria-label') : '',
                enlacesPerfil: enlaces,
                botonSeguir: feedTieneSeguir(articulo),
            });
            if (post) posts.push(post);
            articulo.querySelectorAll('video').forEach((v) => { try { v.pause(); } catch (error) { /* nada */ } });
        }
        return posts;
    }

    function feedNuevosVisibles(ctx) {
        const vistos = new Set();
        return feedLeerArticulos().filter((p) => {
            if (ctx.vistos[p.shortcode] || vistos.has(p.shortcode)) return false;
            vistos.add(p.shortcode);
            return true;
        });
    }

    async function feedEsperarCarga() {
        const fin = Date.now() + FEED_ESPERA_CARGA_MS;
        while (Date.now() < fin) {
            jobComprobarParada();
            if (document.querySelector('article') || document.querySelector('[aria-label^="Historia de "]')) break;
            estadoStory('Feed: esperando a que cargue instagram.com…');
            await esperar(500);
        }
        await esperar(1500);
    }

    // ---- Fases ----
    async function feedFaseStories(est) {
        const ctx = est.ctx;
        const job = ctx.job;
        if (job.limits.stories <= 0) return;
        estadoStory('Feed: leyendo la bandeja de stories…');
        const hechas = new Set(est.procesadas);
        let paginas = 0;
        let hubo = false;
        feedAnotarBandeja(ctx, feedLeerBandeja());
        console.log(`[Feed] Bandeja montada: ${Object.keys(ctx.bandeja).length} cuenta(s)`);
        while (!feedStoriesLlenas(ctx)) {
            jobComprobarParada();
            const lista = feedElegirStories(feedLeerBandeja(), job).filter((u) => !hechas.has(u.toLowerCase()));
            if (!lista.length) {
                if (paginas >= FEED_BANDEJA_PAGINAS_MAX || !(await feedAvanzarBandeja(ctx))) break;
                paginas += 1;
                continue;
            }
            const username = lista[0];
            if (hubo) {
                const [lo, hi] = job.options.delay_between_accounts_s;
                await jobEsperar(aleatorioEntre(lo, hi) * 1000, 'Feed · siguiente cuenta de stories en');
            }
            jobComprobarParada();
            estadoStory(`Feed · stories ${ctx.contadores.stories}/${job.limits.stories} · ${username}`);
            // Por API, sin navegar ni abrir la story (no se marca como vista).
            const r = await descargarStories(false, { job: true, username });
            jobComprobarParada();
            if (r.abortar) throw jobErrorAbortar(r.abortar, r.error || 'Instagram rechazó la petición de stories');
            if (r.cancelado) throw jobErrorParada();
            hubo = true;
            hechas.add(username.toLowerCase());
            est.procesadas.push(username.toLowerCase());
            feedRegistrarStory(ctx, username, { downloaded: r.bajadas, skipped: r.omitidas, dir: `${username}/story` });
            feedGuardarEstado(est);
            feedEnviarProgreso(est.puente, ctx, 'stories', username);
        }
    }

    // Consulta al GUI (P4: sin puente no hay forma de saber qué está descargado) y aplica los contadores.
    async function feedProcesarNuevos(est, posts) {
        if (!posts.length) return;
        const ctx = est.ctx;
        const r = await feedConsultarPosts(est.puente, ctx.job, posts);
        if (!r.ok) throw jobErrorAbortar('bridge', 'El GUI no respondió a la consulta de posts (/check)');
        for (const post of posts) feedRegistrarPost(ctx, post, r.respuestas[post.shortcode] || { state: 'invalid' });
    }

    async function feedFasePosts(est) {
        const ctx = est.ctx;
        const op = ctx.job.options;
        if (!feedMotivoFin(ctx)) await feedProcesarNuevos(est, feedNuevosVisibles(ctx));
        while (!feedMotivoFin(ctx)) {
            jobComprobarParada();
            const c = ctx.contadores;
            estadoStory(`Feed · posts ${c.posts}/${ctx.job.limits.posts} · cuentas nuevas ${c.nuevas}/${ctx.job.limits.new_accounts} · paso ${ctx.pasos + 1}`);
            simularPageDown(); // UNA pulsación por paso; el feed de esta carga no se refresca
            const limite = Date.now() + op.wait_new_s * 1000;
            let nuevos = [];
            while (Date.now() < limite) {
                await esperar(500);
                jobComprobarParada();
                nuevos = feedNuevosVisibles(ctx);
                if (nuevos.length) break;
            }
            feedRegistrarPaso(ctx, nuevos.length > 0);
            await feedProcesarNuevos(est, nuevos);
            feedGuardarEstado(est);
            feedEnviarProgreso(est.puente, ctx, 'posts', '');
            if (feedMotivoFin(ctx)) break;
            await jobPausa({ job: ctx.job }, 'Feed · siguiente paso en');
        }
        return feedMotivoFin(ctx);
    }

    function feedTerminar(est, abortado, motivo, mensaje) {
        const resultado = feedConstruirResultado(est.ctx, abortado, motivo, est.iniciadoEn, jobFechaLocalISO(new Date()));
        GM_setValue(FEED_RESULT_KEY, JSON.stringify(resultado));
        est.fase = 'fin';
        feedGuardarEstado(est);
        jobSoltarWakeLock();
        const c = est.ctx.contadores;
        const resumen = `stories ${c.stories} · posts ${c.posts} · cuentas nuevas ${c.nuevas} · ${est.ctx.pasos} paso(s)`;
        estadoStory(abortado ? `⛔ Feed detenido (${abortado}): ${mensaje || ''} · ${resumen}` : `✅ Feed terminado (${motivo}): ${resumen}`);
        bridgeLlamar(est.puente, 'POST', '/result', resultado).then((r) => {
            if (r.ok) {
                mostrarToast('Resultado del feed enviado al GUI. Revisa la ventana del orquestador.', 6000);
            } else {
                mostrarToast('El GUI no respondió: copia el resultado a mano', 6000);
                feedMostrarResultado(resultado);
            }
        });
    }

    function feedMostrarResultado(resultado) {
        const texto = JSON.stringify(resultado, null, 2);
        mostrarModalCopiar(texto, `Resultado ${resultado.schema} (${resultado.stopped_by}). El GUI no lo recibió por el puente.`, [{
            texto: '💾 Descargar .json',
            color: '#00695c',
            accion: () => jobDescargarJSON(texto, `ig-feed-result-${resultado.job_id}.json`),
        }]);
    }

    async function feedContinuar() {
        if (jobBucleActivo || !/(^|\.)instagram\.com$/i.test(window.location.hostname)) return;
        const est = feedLeerEstado();
        if (!est || !FEED_FASES_ACTIVAS.includes(est.fase) || est.tab !== jobTabId()) return;
        const ruta = window.location.pathname;
        const login = /^\/accounts\/login/.test(ruta);
        const reto = /^\/challenge/.test(ruta);
        if (ruta !== '/' && !login && !reto) return; // una carga fuera del feed no continúa el escaneo

        jobBucleActivo = true;
        jobParadaSolicitada = false;
        jobContexto = null;
        try {
            if (login) throw jobErrorAbortar('login_required', 'Instagram pidió iniciar sesión');
            if (reto) throw jobErrorAbortar('checkpoint', 'Instagram pidió verificación (checkpoint)');
            await jobPedirWakeLock();
            await feedEsperarCarga();
            if (est.fase === 'stories') {
                await feedFaseStories(est);
                est.fase = 'posts';
                feedGuardarEstado(est);
            }
            const motivo = await feedFasePosts(est);
            feedTerminar(est, null, motivo);
        } catch (error) {
            if (error.parada) feedTerminar(est, 'user_stop', null, 'parada del usuario');
            else if (error.abortarJob) feedTerminar(est, error.abortarJob, null, error.message);
            else {
                console.error('[Feed] Error inesperado:', error);
                feedTerminar(est, 'error', null, error.message);
            }
        } finally {
            jobBucleActivo = false;
        }
    }

    function feedArrancar(job, puente) {
        const est = {
            tab: jobTabId(),
            puente,
            ctx: feedCrearContexto(job),
            fase: 'stories',
            iniciadoEn: jobFechaLocalISO(new Date()),
            procesadas: [],
        };
        GM_deleteValue(FEED_RESULT_KEY);
        feedGuardarEstado(est);
        estadoStory('Feed: recargando instagram.com…');
        // Carga completa: ese feed es el del escaneo y no se vuelve a refrescar.
        if (window.location.pathname === '/') window.location.reload();
        else window.location.href = 'https://www.instagram.com/';
    }

    const feedConectar = () => bridgeConectar({ soloFeed: true });

    // =====================================================================
    // Runner del escaneo de cuentas nuevas (feat-gui-67, `ig-newscan-job/1`). Solo lectura: por cada
    // cuenta, carga el perfil (owner id, highlights), baja el grid de Publicaciones hasta su fin real
    // acumulando enlaces (el DOM está virtualizado), abre /usuario/reels/ y hace lo mismo. Fases con carga
    // completa (`newscanIr`): perfil -> reels -> espera -> siguiente cuenta. Estado en GM_setValue. El
    // puente es obligatorio (progreso por cuenta y resultado). Lógica sin DOM: núcleo puro (`newscan*`).
    // =====================================================================
    const NEWSCAN_STATE_KEY = 'tm_newscan_job_state';
    const NEWSCAN_RESULT_KEY = 'tm_newscan_job_last_result';
    const NEWSCAN_FASES_ACTIVAS = ['perfil', 'reels', 'espera'];
    const NEWSCAN_HIGHLIGHTS_PASOS_MAX = 25;

    function newscanLeerEstado() {
        try {
            const raw = GM_getValue(NEWSCAN_STATE_KEY, '');
            return raw ? JSON.parse(raw) : null;
        } catch (error) {
            return null;
        }
    }

    function newscanGuardarEstado(est) {
        GM_setValue(NEWSCAN_STATE_KEY, JSON.stringify(est));
    }

    function newscanHayJobActivo() {
        const est = newscanLeerEstado();
        return !!(est && NEWSCAN_FASES_ACTIVAS.includes(est.fase));
    }

    function newscanNuevaCuenta(cj) {
        return {
            username: cj.username,
            path: cj.path,
            owner_id: '',
            current_username: null,
            status: null,
            postsItems: null,
            postsEstado: null,
            reelsItems: null,
            reelsEstado: null,
            highlights: [],
            pages_scanned: 0,
            notes: [],
        };
    }

    const newscanUrlPerfil = (username) => `https://www.instagram.com/${username}/`;
    const newscanUrlReels = (username) => `https://www.instagram.com/${username}/reels/`;

    function newscanIr(est, fase, url) {
        est.fase = fase;
        est.navs = 0;
        newscanGuardarEstado(est);
        window.location.href = url;
    }

    // ¿La página actual es la esperada? true = sí; false = navegando; null = rendirse (2 intentos).
    function newscanAsegurarRuta(est, esperada) {
        const actual = window.location.pathname.replace(/\/+$/, '').toLowerCase();
        const destino = new URL(esperada).pathname.replace(/\/+$/, '').toLowerCase();
        if (actual === destino) return true;
        est.navs = (est.navs || 0) + 1;
        newscanGuardarEstado(est);
        if (est.navs > 2) {
            est.cuenta.notes.push(`NAVEGACION: no se pudo cargar ${esperada}`);
            return null;
        }
        window.location.href = esperada;
        return false;
    }

    // Baja el grid hasta su fin real (3 scrolls sin novedades y sin spinner) acumulando enlaces. Estados:
    // 'fin' (grid completo), 'tope' (max_pages o spinner eterno: NO es fiable para la fecha del primer post).
    async function newscanEscanear(est, cuenta) {
        const acumulado = new Map();
        const maxPasos = est.job.options.max_pages;
        let pasos = 0;
        let stalls = 0;
        let estado = null;
        for (;;) {
            jobComprobarParada();
            const antes = acumulado.size;
            jobLeerGrid(cuenta.username).forEach((item) => {
                if (!acumulado.has(item.code)) acumulado.set(item.code, item);
            });
            pasos += 1;
            stalls = pasos > 1 && acumulado.size === antes ? stalls + 1 : 0;
            if (stalls >= JOB_STALLS_FIN && !jobHayCargando()) {
                estado = 'fin';
                break;
            }
            if (pasos >= maxPasos || stalls >= JOB_STALLS_TOPE) {
                estado = 'tope';
                break;
            }
            window.scrollTo(0, document.documentElement.scrollHeight);
            await jobPausa(est, `${acumulado.size} enlaces · página ${pasos}/${maxPasos}, cargando más en`);
        }
        return { estado, items: Array.from(acumulado.values()), pasos };
    }

    const newscanHrefsHighlights = () => Array.from(document.querySelectorAll('a[href*="/stories/highlights/"]'))
        .map((a) => a.getAttribute('href'));

    // «Siguiente» del carrusel de highlights del perfil (no el de un post): sube desde el primer enlace.
    function newscanBotonSiguienteHighlights() {
        let nodo = document.querySelector('a[href*="/stories/highlights/"]');
        for (let i = 0; nodo && i < 6; i += 1) {
            nodo = nodo.parentElement;
            const boton = nodo && nodo.querySelector('[aria-label="Siguiente"], [aria-label="Next"]');
            if (boton && !boton.closest('article')) return boton.closest('button, [role="button"]') || boton;
        }
        return null;
    }

    // La bandeja es un carrusel que monta pocas burbujas: se pulsa «Siguiente» hasta que no aparezcan nuevas.
    async function newscanLeerHighlights() {
        const hrefs = new Set(newscanHrefsHighlights());
        let sinNovedades = 0;
        for (let i = 0; i < NEWSCAN_HIGHLIGHTS_PASOS_MAX && sinNovedades < 2; i += 1) {
            jobComprobarParada();
            const boton = newscanBotonSiguienteHighlights();
            if (!boton) break;
            const antes = hrefs.size;
            boton.click();
            await esperar(700);
            newscanHrefsHighlights().forEach((h) => hrefs.add(h));
            sinNovedades = hrefs.size === antes ? sinNovedades + 1 : 0;
        }
        return newscanHighlights(Array.from(hrefs));
    }

    function newscanCerrarCuenta(est, estado) {
        const cuenta = est.cuenta;
        if (estado) cuenta.status = estado;
        est.resultados.push(newscanCuentaAResultado(cuenta));
        est.cuenta = null;
        if (est.indice + 1 >= est.job.accounts.length) {
            newscanTerminar(est, null);
            return;
        }
        const [lo, hi] = est.job.options.delay_between_accounts_s;
        est.fase = 'espera';
        est.siguienteEn = Date.now() + aleatorioEntre(lo, hi) * 1000;
        est.navs = 0;
        newscanGuardarEstado(est);
        if (est.puente) {
            bridgeLlamar(est.puente, 'POST', '/progress', newscanProgreso(est.job, est.resultados))
                .then((r) => { if (!r.ok) console.warn('[Cuentas nuevas] El puente no aceptó el progreso:', r.status); });
        }
    }

    function newscanResultadosConPendiente(est, nota) {
        const lista = est.resultados.slice();
        if (est.cuenta) lista.push(newscanCuentaAResultado({ ...est.cuenta, notes: est.cuenta.notes.concat(nota), status: 'ERROR' }));
        return lista;
    }

    function newscanMostrarResultado(resultado) {
        const texto = JSON.stringify(resultado, null, 2);
        mostrarModalCopiar(texto, `Resultado ${resultado.schema} (${resultado.accounts.length} cuenta(s)`
            + `${resultado.aborted ? `, parcial: ${resultado.aborted}` : ''}). El GUI no lo recibió por el puente.`, [{
            texto: '💾 Descargar .json',
            color: '#00695c',
            accion: () => jobDescargarJSON(texto, `ig-newscan-result-${resultado.job_id}.json`),
        }]);
    }

    function newscanTerminar(est, abortado, mensaje) {
        const resultados = abortado ? newscanResultadosConPendiente(est, `Job abortado: ${abortado}`) : est.resultados;
        const resultado = newscanConstruirResultado(est.job, resultados, abortado, est.iniciadoEn, jobFechaLocalISO(new Date()));
        GM_setValue(NEWSCAN_RESULT_KEY, JSON.stringify(resultado));
        est.fase = 'fin';
        est.cuenta = null;
        newscanGuardarEstado(est);
        jobSoltarWakeLock();
        const total = resultados.length;
        estadoStory(abortado
            ? `⛔ Cuentas nuevas detenido (${abortado}): ${mensaje || ''} · ${total} cuenta(s) en el resultado`
            : `✅ Cuentas nuevas terminado: ${total} cuenta(s)`);
        bridgeLlamar(est.puente, 'POST', '/result', resultado).then((r) => {
            if (r.ok) {
                mostrarToast('Resultado enviado al GUI. Revisa la ventana del orquestador.', 6000);
            } else {
                mostrarToast('El GUI no respondió: copia el resultado a mano', 6000);
                newscanMostrarResultado(resultado);
            }
        });
    }

    async function newscanFasePerfil(est) {
        const cuenta = est.cuenta;
        const username = cuenta.username;
        const ruta = newscanAsegurarRuta(est, newscanUrlPerfil(username));
        if (ruta === false) return;
        if (ruta === null) return newscanCerrarCuenta(est, 'ERROR');

        await jobPausa(est, 'Perfil cargado, esperando');
        const pagina = await jobEsperarPagina(username);
        if (pagina === 'RATE') throw jobErrorAbortar('429', 'Instagram pide esperar (página de límite)');
        if (pagina === 'NOT_FOUND') return newscanCerrarCuenta(est, 'NOT_FOUND');
        if (pagina === 'PRIVATE') return newscanCerrarCuenta(est, 'PRIVATE_NO_ACCESS');
        if (pagina === 'TIMEOUT') {
            cuenta.notes.push('PAGINA_NO_CARGO: el grid no apareció');
            return newscanCerrarCuenta(est, 'ERROR');
        }

        const actual = (window.location.pathname.split('/')[1] || '').toLowerCase();
        if (actual && actual !== username.toLowerCase() && JOB_USERNAME_RE.test(actual)) {
            cuenta.current_username = actual;
            cuenta.notes.push(`USERNAME_CHANGED: ${username} ahora es ${actual}`);
            return newscanCerrarCuenta(est, 'USERNAME_CHANGED');
        }
        cuenta.owner_id = pagina === 'EMPTY' ? '' : (extraerOwnerId(document.documentElement.innerHTML) || '');
        if (!cuenta.owner_id) cuenta.notes.push('OWNER_ID_NO_ENCONTRADO');
        if (pagina === 'EMPTY') {
            cuenta.notes.push('Perfil sin publicaciones');
            cuenta.postsItems = [];
            cuenta.reelsItems = [];
            return newscanCerrarCuenta(est, 'OK');
        }

        // La bandeja de highlights está arriba del perfil: se lee antes de bajar el grid.
        cuenta.highlights = await newscanLeerHighlights();
        window.scrollTo(0, 0);
        newscanGuardarEstado(est);

        const posts = await newscanEscanear(est, cuenta);
        cuenta.postsItems = posts.items;
        cuenta.postsEstado = posts.estado;
        cuenta.pages_scanned += posts.pasos;
        newscanGuardarEstado(est);
        await jobPausa(est, 'Publicaciones escaneadas, abriendo Reels en');
        newscanIr(est, 'reels', newscanUrlReels(username));
    }

    async function newscanFaseReels(est) {
        const cuenta = est.cuenta;
        const username = cuenta.username;
        const ruta = newscanAsegurarRuta(est, newscanUrlReels(username));
        if (ruta === false) return;
        if (ruta === null) {
            cuenta.notes.push('REELS_NO_DISPONIBLES');
        } else {
            await jobPausa(est, 'Reels cargados, esperando');
            const pagina = await jobEsperarPagina(username, 15000);
            if (pagina === 'RATE') throw jobErrorAbortar('429', 'Instagram pide esperar (página de límite)');
            if (pagina === 'GRID') {
                const reels = await newscanEscanear(est, cuenta);
                cuenta.reelsItems = reels.items;
                cuenta.reelsEstado = reels.estado;
                cuenta.pages_scanned += reels.pasos;
            } else {
                cuenta.notes.push(`REELS_SIN_GRID (${pagina})`);
            }
        }
        const tope = [cuenta.postsEstado, cuenta.reelsEstado].includes('tope');
        if (tope) cuenta.notes.push(`Tope de ${est.job.options.max_pages} páginas (o carga atascada) sin llegar al fin del grid: la fecha del primer post no es fiable`);
        newscanCerrarCuenta(est, tope ? 'CUTOFF_NOT_REACHED' : 'OK');
    }

    async function newscanFaseEspera(est) {
        const restante = Math.max(0, (est.siguienteEn || 0) - Date.now());
        await jobEsperar(restante, 'Siguiente cuenta en');
        est.indice += 1;
        const cj = est.job.accounts[est.indice];
        est.cuenta = newscanNuevaCuenta(cj);
        est.siguienteEn = null;
        jobContexto = { indice: est.indice, total: est.job.accounts.length, username: cj.username };
        newscanIr(est, 'perfil', newscanUrlPerfil(cj.username));
    }

    async function newscanContinuar() {
        if (jobBucleActivo || !/(^|\.)instagram\.com$/i.test(window.location.hostname)) return;
        const est = newscanLeerEstado();
        if (!est || !NEWSCAN_FASES_ACTIVAS.includes(est.fase) || est.tab !== jobTabId()) return;

        jobBucleActivo = true;
        jobParadaSolicitada = false;
        const cj = est.job.accounts[est.indice];
        jobContexto = { indice: est.indice, total: est.job.accounts.length, username: cj.username };
        try {
            await jobPedirWakeLock();
            const ruta = window.location.pathname;
            if (/^\/accounts\/login/.test(ruta)) throw jobErrorAbortar('login_required', 'Instagram pidió iniciar sesión');
            if (/^\/challenge/.test(ruta)) throw jobErrorAbortar('checkpoint', 'Instagram pidió verificación (checkpoint)');
            if (est.fase !== 'espera' && !est.cuenta) est.cuenta = newscanNuevaCuenta(cj);
            if (est.fase === 'perfil') await newscanFasePerfil(est);
            else if (est.fase === 'reels') await newscanFaseReels(est);
            else if (est.fase === 'espera') await newscanFaseEspera(est);
        } catch (error) {
            if (error.parada) {
                // Parada: resultado parcial por el puente (lo escaneado + la cuenta en curso como ERROR).
                const parcial = newscanConstruirResultado(
                    est.job, newscanResultadosConPendiente(est, 'Job detenido antes de terminar esta cuenta'),
                    'user_stop', est.iniciadoEn, jobFechaLocalISO(new Date())
                );
                GM_setValue(NEWSCAN_RESULT_KEY, JSON.stringify(parcial));
                est.fase = 'fin';
                est.cuenta = null;
                newscanGuardarEstado(est);
                jobSoltarWakeLock();
                estadoStory('🛑 Cuentas nuevas detenido. Enviando lo escaneado al GUI…');
                bridgeLlamar(est.puente, 'POST', '/result', parcial).then((r) => {
                    if (r.ok) {
                        estadoStory('🛑 Detenido: lo escaneado está en el GUI');
                    } else {
                        estadoStory('🛑 Detenido. El GUI no respondió: copia el resultado');
                        newscanMostrarResultado(parcial);
                    }
                });
            } else if (error.abortarJob) {
                newscanTerminar(est, error.abortarJob, error.message);
            } else {
                console.error('[Cuentas nuevas] Error inesperado:', error);
                if (est.cuenta) {
                    est.cuenta.notes.push(`ERROR: ${error.message}`);
                    newscanCerrarCuenta(est, 'ERROR');
                } else {
                    newscanTerminar(est, 'error', error.message);
                }
            }
        } finally {
            jobBucleActivo = false;
        }
        // Tras cerrar una cuenta sin navegar (fase 'espera') se sigue en esta misma página.
        const siguiente = newscanLeerEstado();
        if (siguiente && siguiente.tab === jobTabId() && siguiente.fase === 'espera') newscanContinuar();
    }

    function newscanArrancar(job, puente) {
        const est = {
            tab: jobTabId(),
            puente,
            job,
            indice: 0,
            resultados: [],
            fase: 'perfil',
            cuenta: newscanNuevaCuenta(job.accounts[0]),
            iniciadoEn: jobFechaLocalISO(new Date()),
            siguienteEn: null,
            navs: 0,
        };
        GM_deleteValue(NEWSCAN_RESULT_KEY);
        if (job.omitidas_por_tope) mostrarToast(`${job.omitidas_por_tope} cuenta(s) fuera por el tope`, 4000);
        newscanIr(est, 'perfil', newscanUrlPerfil(job.accounts[0].username));
    }

    const newscanConectar = () => bridgeConectar({ soloNewscan: true });

    function jobReanudar() {
        if (jobBucleActivo) {
            mostrarToast('El job ya está corriendo en esta pestaña');
            return;
        }
        const est = jobLeerEstado();
        if (!est) {
            mostrarToast('No hay ningún job guardado');
            return;
        }
        if (est.fase === 'fin') {
            try {
                jobMostrarResultado(JSON.parse(GM_getValue(JOB_RESULT_KEY, '')));
            } catch (error) {
                mostrarToast('No hay resultado guardado');
            }
            return;
        }
        est.tab = jobTabId();
        if (est.fase === 'parado') est.fase = est.faseParada || 'perfil';
        est.navs = 0;
        jobGuardarEstado(est);
        if (est.fase === 'espera') {
            jobContinuar();
        } else {
            window.location.href = jobUrlDeFase(est);
        }
    }

    // Escape mantenido 1,5 s = parada global del job (además de 🛑).
    let jobEscapeTimer = null;
    window.addEventListener('keydown', (event) => {
        if (event.key !== 'Escape' || event.repeat || !jobBucleActivo || jobEscapeTimer) return;
        jobEscapeTimer = window.setTimeout(() => {
            jobEscapeTimer = null;
            jobSolicitarParada();
        }, 1500);
    }, true);
    window.addEventListener('keyup', (event) => {
        if (event.key === 'Escape' && jobEscapeTimer) {
            window.clearTimeout(jobEscapeTimer);
            jobEscapeTimer = null;
        }
    }, true);

    const style = document.createElement('style');
    style.textContent = `
        #tm-url-controls {
            position: fixed;
            right: 20px;
            bottom: 60px;
            z-index: 99999;
            display: flex;
            flex-direction: column;
            gap: 6px;
            padding: 7px;
            border: 1px solid rgba(255, 255, 255, .25);
            border-radius: 9px;
            background: rgba(25, 25, 25, .78);
            box-shadow: 0 2px 10px rgba(0, 0, 0, .3);
            backdrop-filter: blur(4px);
        }
        #tm-url-controls .tm-url-controls-row {
            display: flex;
            justify-content: center;
            gap: 5px;
        }
        #tm-url-controls button {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 34px;
            height: 34px;
            padding: 0;
            border: 0;
            border-radius: 6px;
            background: var(--tm-button-color);
            color: #fff;
            box-shadow: 0 1px 4px rgba(0, 0, 0, .25);
            font: 20px/1 "Segoe UI Emoji", "Apple Color Emoji", sans-serif;
            cursor: pointer;
        }
        #tm-url-controls button:hover { filter: brightness(1.12); }
        #tm-url-controls button:active { transform: translateY(1px); }
        #tm-url-controls .tm-clear-button,
        #tm-url-controls .tm-get-urls-button {
            position: relative;
            overflow: visible;
        }
        #tm-url-controls .tm-clear-button.tm-has-urls {
            background: #d32f2f;
        }
        #tm-url-controls .tm-get-urls-button .tm-url-count-badge {
            background: #4527a0;
        }
        #tm-url-controls .tm-url-count-badge {
            position: absolute;
            top: -6px;
            right: -6px;
            z-index: 1;
            box-sizing: border-box;
            min-width: 16px;
            height: 16px;
            padding: 0 4px;
            border: 1px solid #fff;
            border-radius: 999px;
            background: #b71c1c;
            color: #fff;
            font: 700 9px/14px "Segoe UI", sans-serif;
            text-align: center;
            pointer-events: none;
        }
        #tm-url-controls .tm-url-count-badge[hidden] {
            display: none !important;
        }
        #tm-url-controls button.tm-running {
            background: #2e7d32;
            box-shadow: 0 0 0 2px rgba(76, 175, 80, .35);
        }
        #tm-url-controls .tm-url-controls-separator {
            height: 1px;
            background: rgba(255, 255, 255, .45);
        }
        #tm-floating-controls {
            position: fixed;
            z-index: 100000;
            display: none;
            flex-direction: column;
            align-items: center;
            gap: 6px;
        }
        #tm-floating-controls button {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 38px;
            height: 38px;
            padding: 0;
            border: 2px solid rgba(255, 255, 255, .9);
            border-radius: 50%;
            background: var(--tm-button-color);
            color: #fff;
            box-shadow: 0 2px 9px rgba(0, 0, 0, .45);
            font: 21px/1 "Segoe UI Emoji", "Apple Color Emoji", sans-serif;
            cursor: pointer;
        }
        #tm-floating-controls button:hover { filter: brightness(1.15); }
        #tm-floating-controls button:active { transform: translateY(1px); }
        #tm-floating-controls button:disabled {
            cursor: wait;
            opacity: .65;
        }
        #tm-top-right-controls {
            position: fixed;
            top: 12px;
            right: 12px;
            z-index: 100000;
            display: flex;
            flex-direction: column;
            align-items: stretch;
            gap: 6px;
        }
        #tm-top-right-controls button {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: auto;
            min-width: 34px;
            height: 34px;
            padding: 0 10px;
            border: 0;
            border-radius: 6px;
            color: #fff;
            box-shadow: 0 2px 9px rgba(0, 0, 0, .45);
            font: 14px/1 "Segoe UI", "Segoe UI Emoji", "Apple Color Emoji", sans-serif;
            white-space: nowrap;
            cursor: pointer;
        }
        #tm-top-right-controls button:hover { filter: brightness(1.12); }
        #tm-top-right-controls button:active { transform: translateY(1px); }
        #tm-close-clear-button {
            background: #d32f2f;
        }
        #tm-username-button {
            background: #1565c0;
        }
        #tm-copy-url-button {
            background: #5e35b1;
        }
        #tm-story-button {
            background: #ad1457;
        }
        #tm-back-button {
            background: #546e7a;
        }
        #tm-story-download-button {
            background: #00695c;
        }
        #tm-story-force-button {
            background: #bf360c;
        }
        #tm-story-settings-button {
            background: #546e7a;
        }
        #tm-job-button {
            background: #4a148c;
        }
        #tm-bridge-button {
            background: #0d47a1;
        }
        #tm-newscan-button {
            background: #4e342e;
        }
        #tm-feed-button {
            background: #00695c;
        }
        #tm-job-resume-button {
            background: #6a1b9a;
        }
        #tm-job-stop-button {
            background: #b71c1c;
        }
        #tm-top-right-controls {
            min-width: 128px;
        }
        #tm-top-right-controls .tm-group {
            display: flex;
            flex-direction: column;
            align-items: stretch;
            gap: 6px;
        }
        #tm-top-right-controls [hidden] {
            display: none !important;
        }
        #tm-top-right-controls .tm-auto-toggle {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            height: 34px;
            padding: 0 10px;
            border-radius: 6px;
            background: #263238;
            color: #fff;
            box-shadow: 0 2px 9px rgba(0, 0, 0, .45);
            font: 600 13px/1 "Segoe UI", sans-serif;
            cursor: pointer;
            user-select: none;
        }
        #tm-top-right-controls .tm-switch {
            appearance: none;
            -webkit-appearance: none;
            position: relative;
            flex: none;
            width: 34px;
            height: 18px;
            margin: 0;
            border-radius: 9px;
            background: #78909c;
            cursor: pointer;
            transition: background .15s;
        }
        #tm-top-right-controls .tm-switch::after {
            content: '';
            position: absolute;
            top: 2px;
            left: 2px;
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: #fff;
            transition: left .15s;
        }
        #tm-top-right-controls .tm-switch:checked { background: #2e7d32; }
        #tm-top-right-controls .tm-switch:checked::after { left: 18px; }
        #tm-top-right-controls button:disabled {
            cursor: wait;
            opacity: .65;
        }
        #tm-story-status {
            display: none;
            box-sizing: border-box;
            width: 0;
            min-width: 100%;
            padding: 6px 8px;
            border-radius: 6px;
            background: rgba(30, 30, 30, .92);
            color: #fff;
            font: 11px/1.3 "Segoe UI", sans-serif;
            overflow-wrap: anywhere;
        }
    `;
    document.head.appendChild(style);

    const controls = document.createElement('div');
    controls.id = 'tm-url-controls';
    controls.setAttribute('aria-label', 'Controles de URLs de Instagram');

    const btnLeft = crearBoton('◀️', `<-Auto (${DELAY_MS / 1000}s)`, '#1565c0', () => {
        detenerAutomatizaciones();
        leftInterval = setInterval(simularLeftArrow, DELAY_MS);
        btnLeft.classList.add('tm-running');
        console.log(`Auto izquierda iniciado — delay ${DELAY_MS}ms`);
    });

    const btnStop = crearBoton('🛑', 'Stop', '#d32f2f', detenerAutomatizaciones);

    const btnNext = crearBoton('▶️', `Auto -> (${NEXT_DELAY_MS / 1000}s)`, '#1565c0', () => {
        detenerAutomatizaciones();
        nextInterval = setInterval(irASiguiente, NEXT_DELAY_MS);
        btnNext.classList.add('tm-running');
        console.log(`Auto siguiente iniciado — delay ${NEXT_DELAY_MS}ms`);
    });

    const btnPageDown = crearBoton('🔽', `Pag down (${DELAY_MS / 1000}s)`, '#1565c0', () => {
        detenerAutomatizaciones();
        simularPageDown();
        pageDownInterval = setInterval(simularPageDown, DELAY_MS);
        btnPageDown.classList.add('tm-running');
        console.log(`Page down iniciado — delay ${DELAY_MS}ms`);
    });

    const btnClear = crearBoton('🧹', 'Clear URLs', '#b45309', limpiarURLs);
    btnClear.classList.add('tm-clear-button');
    const clearBadge = document.createElement('span');
    clearBadge.className = 'tm-url-count-badge';
    clearBadge.hidden = true;
    btnClear.appendChild(clearBadge);
    const btnView = crearBoton('🗒️', 'Ver URLs', '#1565c0', mostrarURLs);
    const btnOwnerId = crearBoton('🆔', 'ownerId', '#1565c0', obtenerYCopiarOwnerId);
    const btnGetDate = crearBoton('📅', 'Get Date', '#1565c0', obtenerYCopiarFecha);
    const btnCopy = crearBoton('📝', 'Copy URLs', '#5e35b1', () => copiarURLs());
    const btnCopyMinusOne = crearBoton('✂️', 'Copy URLs-1', '#5e35b1', () => copiarURLs());
    const btnGetUrls = crearBoton('🔗', 'Get URLs', '#5e35b1', copiarUrlsPerfil);
    btnGetUrls.classList.add('tm-get-urls-button');
    const getUrlsBadge = document.createElement('span');
    getUrlsBadge.className = 'tm-url-count-badge';
    getUrlsBadge.hidden = true;
    btnGetUrls.appendChild(getUrlsBadge);

    const btnDateSearch = crearBoton(
        '📆',
        'Buscar por fecha: baja el perfil hasta una fecha y copia las URLs más nuevas',
        '#5e35b1',
        buscarPorFecha
    );
    const btnHome = crearBoton('⏫', 'Subir al inicio de la página', '#1565c0', irAlInicio);
    const btnGetUrlsUntil = crearBoton('🎯', GET_URLS_UNTIL_LABEL, '#5e35b1', copiarUrlsHastaMediaCode);
    btnGetUrlsUntil.classList.add('tm-get-urls-button');
    const getUrlsUntilBadge = document.createElement('span');
    getUrlsUntilBadge.className = 'tm-url-count-badge';
    getUrlsUntilBadge.hidden = true;
    btnGetUrlsUntil.appendChild(getUrlsUntilBadge);

    controls.append(
        crearFila(btnLeft, btnNext, btnPageDown, btnHome),
        crearSeparador(),
        crearFila(btnClear, btnView, btnOwnerId, btnGetDate),
        crearSeparador(),
        crearFila(btnGetUrls, btnCopy, btnCopyMinusOne, btnGetUrlsUntil),
        crearSeparador(),
        crearFila(btnStop, btnDateSearch)
    );
    document.body.appendChild(controls);
    actualizarContadorClear();

    window.addEventListener('storage', (event) => {
        if (event.key === URLS_STORAGE_KEY || event.key === null) {
            actualizarContadorClear();
        }
    });
    document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') {
            actualizarContadorClear();
        }
    });

    const topRightControls = document.createElement('div');
    topRightControls.id = 'tm-top-right-controls';

    const btnCloseClear = crearBoton('Cerrar ❌', 'Cerrar pestaña y limpiar URLs/portapapeles', '#d32f2f', cerrarYLimpiar);
    btnCloseClear.id = 'tm-close-clear-button';

    const btnUsername = crearBoton('Username', 'Copiar username de la URL', '#1565c0', obtenerYCopiarUsername);
    btnUsername.id = 'tm-username-button';

    const btnCopyUrl = crearBoton('URL', 'Copiar URL actual', '#5e35b1', copiarUrlActual);
    btnCopyUrl.id = 'tm-copy-url-button';

    const btnStory = crearBoton('Story', 'Abrir descargador de stories', '#ad1457', abrirDescargadorStory);
    btnStory.id = 'tm-story-button';

    const btnBack = crearBoton('Atrás', 'Atrás (history.back)', '#546e7a', irAtras);
    btnBack.id = 'tm-back-button';

    // Download story (Shift+clic = forzar); Forzar ignora el set de pk ya descargados.
    const btnDownloadStory = crearBoton('Download story', 'Descargar stories activas (Shift+clic = forzar)', '#00695c', (event) => descargarStories(event.shiftKey));
    btnDownloadStory.id = 'tm-story-download-button';

    const btnStoryForce = crearBoton('Forzar', 'Descargar stories ignorando las ya descargadas', '#bf360c', () => descargarStories(true));
    btnStoryForce.id = 'tm-story-force-button';

    const btnStorySettings = crearBoton('⚙ Story', 'Ajustes de tiempos de Download story', '#546e7a', alternarPanelAjustesStory);
    btnStorySettings.id = 'tm-story-settings-button';

    const btnJob = crearBoton('▶ Escanear', 'Escanear job: pegar un job del GUI y escanear sus cuentas en esta pestaña (ventana visible)', '#6a1b9a', jobIniciar);
    btnJob.id = 'tm-job-button';

    const btnBridge = crearBoton('🔌 Conectar', 'Conectar con el GUI: pedir el job al orquestador por el puente local (código puerto:token) y devolverle el resultado', '#1565c0', bridgeConectar);
    btnBridge.id = 'tm-bridge-button';

    const btnFeed = crearBoton('▶ Feed', 'Escanear el feed «Para ti»: pide el job del feed al GUI por el puente local (código puerto:token), recarga instagram.com, baja stories por la API y detecta posts/reels sin descargar y cuentas nuevas', '#00695c', feedConectar);
    btnFeed.id = 'tm-feed-button';

    const btnNewscan = crearBoton('▶ Cuentas nuevas', 'Escanear cuentas nuevas (solo lectura): pide el job al GUI por el puente local (código puerto:token) y por cada cuenta lee owner id, fecha del primer post y URLs de publicaciones, reels y highlights', '#4e342e', newscanConectar);
    btnNewscan.id = 'tm-newscan-button';

    const btnJobResume = crearBoton('↻ Reanudar', 'Reanudar job: continuar el job detenido/interrumpido o ver su último resultado', '#8e24aa', jobReanudar);
    btnJobResume.id = 'tm-job-resume-button';

    const btnJobStop = crearBoton('🛑 Parar', 'Parar el job de escaneo (parada limpia, resultado parcial)', '#b71c1c', detenerAutomatizaciones);
    btnJobStop.id = 'tm-job-stop-button';

    const storyStatus = document.createElement('div');
    storyStatus.id = 'tm-story-status';

    // Interruptor «Automatic»: arriba del todo; debajo, SOLO el grupo del modo activo (el otro se oculta,
    // así el grupo visible siempre queda pegado al interruptor). Automático = escáner de jobs; manual =
    // descarga manual de URLs/stories (y la botonera de iconos de abajo).
    const MODO_AUTO_KEY = 'tm_modo_automatico';
    const toggleAuto = document.createElement('label');
    toggleAuto.className = 'tm-auto-toggle';
    toggleAuto.title = 'Automatic: muestra solo los botones del escáner de jobs. Desactivado: botones de descarga manual';
    const toggleTexto = document.createElement('span');
    toggleTexto.textContent = 'Automatic';
    const checkAuto = document.createElement('input');
    checkAuto.type = 'checkbox';
    checkAuto.className = 'tm-switch';
    checkAuto.id = 'tm-auto-switch';
    toggleAuto.append(toggleTexto, checkAuto);

    const grupoManual = document.createElement('div');
    grupoManual.className = 'tm-group';
    grupoManual.id = 'tm-group-manual';
    grupoManual.append(btnCloseClear, btnUsername, btnCopyUrl, btnStory, btnDownloadStory, btnStoryForce, btnStorySettings, btnBack);

    const grupoAuto = document.createElement('div');
    grupoAuto.className = 'tm-group';
    grupoAuto.id = 'tm-group-auto';
    grupoAuto.append(btnJob, btnBridge, btnFeed, btnNewscan, btnJobResume, btnJobStop);

    function aplicarModoAutomatico(auto) {
        checkAuto.checked = auto;
        grupoManual.hidden = auto;
        grupoAuto.hidden = !auto;
        controls.style.display = auto ? 'none' : ''; // botonera B (iconos de abajo)
    }
    checkAuto.addEventListener('change', () => {
        try {
            localStorage.setItem(MODO_AUTO_KEY, checkAuto.checked ? '1' : '0');
        } catch (error) {
            console.warn('No se pudo guardar el modo Automatic:', error.message);
        }
        aplicarModoAutomatico(checkAuto.checked);
    });
    const estadoJobInicial = jobLeerEstado();
    const estadoFeedInicial = feedLeerEstado();
    const estadoNewscanInicial = newscanLeerEstado();
    const hayJobEnEstaPestana = !!(estadoJobInicial && JOB_FASES_ACTIVAS.includes(estadoJobInicial.fase)
        && estadoJobInicial.tab === jobTabId())
        || !!(estadoFeedInicial && FEED_FASES_ACTIVAS.includes(estadoFeedInicial.fase) && estadoFeedInicial.tab === jobTabId())
        || !!(estadoNewscanInicial && NEWSCAN_FASES_ACTIVAS.includes(estadoNewscanInicial.fase) && estadoNewscanInicial.tab === jobTabId());
    let modoGuardado = null;
    try {
        modoGuardado = localStorage.getItem(MODO_AUTO_KEY);
    } catch (error) {
        modoGuardado = null;
    }
    // /robots.txt = pestaña «en blanco» de Instagram: sin feed ni carga, solo para ver los botones y pulsar
    // «▶ Feed» (que navega a instagram.com). Ahí el modo Automatic va siempre activo.
    const enPaginaLigera = /^\/robots\.txt$/.test(window.location.pathname);
    aplicarModoAutomatico(enPaginaLigera || uiModoAutomatico(modoGuardado, hayJobEnEstaPestana));

    topRightControls.append(toggleAuto, grupoManual, grupoAuto, storyStatus);
    document.body.appendChild(topRightControls);

    const floatingNextButton = crearBoton(
        '▶️',
        'Me gusta y siguiente (Mayús+Z)',
        '#d32f2f',
        darMeGustaEIrASiguiente
    );
    floatingNextButton.id = 'tm-like-next-button';

    const floatingCopyMinusOneButton = crearBoton(
        '✂️',
        'Copy URLs-1 (Mayús+X)',
        '#5e35b1',
        () => copiarURLs()
    );
    floatingCopyMinusOneButton.id = 'tm-floating-copy-minus-one-button';

    const floatingMediaCodeButton = crearBoton(
        '🏷️',
        'Copiar media code del post',
        '#00695c',
        obtenerYCopiarMediaCode
    );
    floatingMediaCodeButton.id = 'tm-floating-media-code-button';

    // Botonera C: crece hacia arriba (el botón inferior queda anclado sobre "Siguiente").
    const floatingControls = document.createElement('div');
    floatingControls.id = 'tm-floating-controls';
    floatingControls.append(floatingMediaCodeButton, floatingCopyMinusOneButton, floatingNextButton);
    document.body.appendChild(floatingControls);

    function actualizarBotonSiguienteFlotante() {
        const instagramNextButton = encontrarBotonSiguiente();
        if (!instagramNextButton) {
            floatingControls.style.display = 'none';
            return;
        }

        const rect = instagramNextButton.getBoundingClientRect();
        const buttonSize = 38;
        const gap = 14;
        // Anclado por "bottom" para que al añadir botones solo crezca hacia arriba.
        floatingControls.style.left = `${Math.round(rect.left + rect.width / 2 - buttonSize / 2)}px`;
        floatingControls.style.bottom = `${Math.round(window.innerHeight - rect.top + gap)}px`;
        floatingControls.style.display = 'flex';
    }

    // Instagram monta el visor del post de forma asíncrona (el botón "Siguiente"
    // puede existir pero aún sin tamaño/opacidad). Se reintenta tras cada cambio de
    // URL y, como red de seguridad, periódicamente.
    function programarActualizacionFlotante() {
        [0, 150, 400, 800, 1500, 3000].forEach((delay) => {
            window.setTimeout(actualizarBotonSiguienteFlotante, delay);
        });
    }
    window.setInterval(actualizarBotonSiguienteFlotante, 700);
    window.addEventListener('popstate', programarActualizacionFlotante);
    document.addEventListener('click', programarActualizacionFlotante, true);
    actualizarFlotanteListo = programarActualizacionFlotante;

    const nextButtonObserver = new MutationObserver((mutations) => {
        const instagramChanged = mutations.some((mutation) => (
            !floatingControls.contains(mutation.target)
            && !controls.contains(mutation.target)
        ));
        if (instagramChanged) actualizarBotonSiguienteFlotante();
    });
    nextButtonObserver.observe(document.body, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ['aria-label', 'hidden', 'style'],
    });
    window.addEventListener('resize', actualizarBotonSiguienteFlotante);
    window.addEventListener('scroll', actualizarBotonSiguienteFlotante, true);
    actualizarBotonSiguienteFlotante();

    function estaEscribiendo(target) {
        return !!target?.closest?.('input, textarea, select, [contenteditable="true"], [contenteditable=""]');
    }

    // Atajos: Mayús+Z = Me gusta y siguiente (solo con la botonera C visible);
    // Mayús+X = Copy URLs-1.
    window.addEventListener('keydown', (event) => {
        if (!event.isTrusted || event.repeat || estaEscribiendo(event.target)) return;

        if (
            event.code === 'KeyZ' && event.shiftKey &&
            !event.ctrlKey && !event.altKey && !event.metaKey
        ) {
            if (floatingControls.style.display === 'none' || floatingNextButton.disabled) return;
            event.preventDefault();
            event.stopPropagation();
            darMeGustaEIrASiguiente();
        } else if (
            event.code === 'KeyX' && event.shiftKey &&
            !event.ctrlKey && !event.altKey && !event.metaKey
        ) {
            event.preventDefault();
            event.stopPropagation();
            copiarURLs();
        }
    }, true);

    // Detecta los posts del perfil al cargar y a medida que el scroll (Pag down)
    // va añadiendo más al DOM.
    new MutationObserver(programarEscaneoPerfil).observe(document.body, {
        childList: true,
        subtree: true,
    });
    window.addEventListener('scroll', programarEscaneoPerfil, true);
    escanearPostsDelPerfil();
    actualizarBotonGetUrls();

    // Botón «Copiar username» en la botonera de cada post/reel del feed
    // (junto a Compartir). Usuario: aria-label «Compartir publicación de X»;
    // respaldo: primer enlace de perfil del article.
    const FEED_COPIAR_ATTR = 'data-tm-copiar-username';
    function usernameDePostFeed(articulo, botonCompartir) {
        const label = botonCompartir.getAttribute('aria-label') || '';
        const m = label.match(/\s(?:de|by)\s+([A-Za-z0-9._]{1,30})\s*$/i);
        if (m) return m[1];
        for (const a of articulo.querySelectorAll('a[href^="/"]')) {
            const h = (a.getAttribute('href') || '').match(/^\/([A-Za-z0-9._]{1,30})\/?$/);
            if (h && !['explore', 'reels', 'direct', 'stories'].includes(h[1])) return h[1];
        }
        return '';
    }
    function inyectarBotonesCopiarFeed() {
        document.querySelectorAll('article svg[aria-label="Compartir"], article svg[aria-label="Share"]').forEach((svg) => {
            const compartir = svg.closest('[role="button"]');
            const fila = compartir?.parentElement;
            if (!compartir || !fila || fila.querySelector(`[${FEED_COPIAR_ATTR}]`)) return;
            const articulo = compartir.closest('article');
            const boton = document.createElement('div');
            boton.setAttribute(FEED_COPIAR_ATTR, '1');
            boton.setAttribute('role', 'button');
            boton.tabIndex = 0;
            boton.title = 'Copiar username';
            boton.style.cssText = 'display:inline-flex;align-items:center;justify-content:center;cursor:pointer;padding:8px;opacity:.85;';
            boton.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="12" height="12" rx="2"></rect><path d="M5 15V5a2 2 0 0 1 2-2h8"></path></svg>';
            boton.addEventListener('click', async (e) => {
                e.preventDefault();
                e.stopPropagation();
                const usuario = usernameDePostFeed(articulo, compartir);
                if (!usuario) { mostrarToast('No se encontró el username', 2000); return; }
                await copiarTexto(usuario);
            });
            fila.appendChild(boton);
        });
    }
    let feedCopiarTimer = null;
    new MutationObserver(() => {
        if (feedCopiarTimer) return;
        feedCopiarTimer = window.setTimeout(() => { feedCopiarTimer = null; inyectarBotonesCopiarFeed(); }, 300);
    }).observe(document.body, { childList: true, subtree: true });
    inyectarBotonesCopiarFeed();

    // Si hay un job activo de esta pestaña, continúa donde lo dejó (carga completa de página / F5).
    // Con el código del GUI en la URL se conecta solo; si no, continúa lo que hubiera.
    const enlaceGui = bridgeCodigoDeHash(window.location.hash);
    if (enlaceGui && /(^|\.)instagram\.com$/i.test(window.location.hostname)) {
        window.history.replaceState(null, '', window.location.pathname + window.location.search);
        bridgeConectar({ codigo: enlaceGui });
    } else {
        jobContinuar();
        feedContinuar();
        newscanContinuar();
    }
})();
