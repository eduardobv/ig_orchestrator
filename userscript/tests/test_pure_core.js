// Prueba el núcleo puro del runner de job (bloque PURE-CORE de tampermonkey-save-url.js).
// Uso: node userscript/tests/test_pure_core.js   (sin dependencias; sale con código != 0 si falla)
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const fuente = fs.readFileSync(path.join(__dirname, '..', 'tampermonkey-save-url.js'), 'utf8');
const inicio = fuente.indexOf('// <<PURE-CORE-INICIO>>');
const fin = fuente.indexOf('// <<PURE-CORE-FIN>>');
assert(inicio > 0 && fin > inicio, 'no se encuentran los marcadores PURE-CORE');

const nombres = [
    'jobMediaIdDeCode', 'jobNormalizar', 'jobClasificarGrid', 'jobUrlDeItem', 'jobClasificarTexto',
    'jobFechaLocalISO', 'jobCuentaAResultado', 'jobConstruirResultado', 'bridgeParsearCodigo', 'bridgeCodigoDeHash', 'storyPendientes', 'bridgeProgreso', 'jobCalcularGaps', 'jobRecientesNoFijados', 'uiModoAutomatico', 'jobPrivadaActiva', 'jobPrivadasPendientes', 'jobPrivadaArchivos', 'JOB_SCHEMA', 'RESULT_SCHEMA',
    'FEED_JOB_SCHEMA', 'FEED_RESULT_SCHEMA', 'feedNormalizar', 'feedPostDeDatos', 'feedHistoriaDeAria', 'feedElegirStories',
    'feedCrearContexto', 'feedRegistrarStory', 'feedStoriesLlenas', 'feedRegistrarPost', 'feedPostsLlenos',
    'feedRegistrarPaso', 'feedMotivoFin', 'feedConstruirResultado', 'feedCuerposCheck', 'feedRespuestasCheck', 'feedProgreso', 'feedAnotarBandeja', 'perfilCambioDePestana',
    'NEWSCAN_JOB_SCHEMA', 'NEWSCAN_RESULT_SCHEMA', 'newscanNormalizar', 'newscanFechaDeId', 'newscanPrimerPost',
    'newscanClasificarUrls', 'newscanHighlights', 'newscanCuentaAResultado', 'newscanConstruirResultado', 'newscanProgreso',
];
const codigo = fuente.slice(inicio, fin) + `\n;({ ${nombres.join(', ')} })`;
const nucleo = vm.runInNewContext(codigo, {});
// Los objetos vienen de otro realm de vm: se comparan vía JSON.
const plano = (x) => JSON.parse(JSON.stringify(x));

let pruebas = 0;
const prueba = (nombre, fn) => {
    fn();
    pruebas += 1;
    console.log(`ok - ${nombre}`);
};

const jobBase = (extra = {}) => ({
    schema: 'ig-scan-job/1',
    job_id: '20261209-1530-00.MODELS',
    options: {},
    accounts: [{ username: 'murbovision', owner_id: '11205704550', cutoff_media_id: '4043975787280418812' }],
    ...extra,
});

prueba('media id desde shortcode (ejemplos del spike)', () => {
    assert.strictEqual(nucleo.jobMediaIdDeCode('DJryedPJmGk').toString(), '3633219519706980772');
    assert.strictEqual(nucleo.jobMediaIdDeCode('DgfFo15IUf8').toString(), '4043975787280418812');
    assert.strictEqual(nucleo.jobMediaIdDeCode('abc$'), null);
    assert.strictEqual(nucleo.jobMediaIdDeCode(''), null);
});

prueba('código largo: solo cuentan los 11 primeros caracteres', () => {
    assert.strictEqual(
        nucleo.jobMediaIdDeCode('DgfFo15IUf8AAAAAAAAAAAAAA').toString(),
        '4043975787280418812'
    );
});

prueba('job válido: valores por defecto y ids como string', () => {
    const r = nucleo.jobNormalizar(jobBase());
    assert(r.ok, r.error);
    assert.strictEqual(r.job.options.stories, true);
    assert.strictEqual(r.job.options.mark_like, false);
    assert.strictEqual(r.job.options.max_pages, 8);
    assert.deepStrictEqual(plano(r.job.options.delay_between_accounts_s), [20, 60]);
    assert.strictEqual(r.job.accounts[0].cutoff_media_id, '4043975787280418812');
});

prueba('job: esquema, job_id y cuentas obligatorios', () => {
    assert(!nucleo.jobNormalizar(null).ok);
    assert(!nucleo.jobNormalizar(jobBase({ schema: 'otro' })).ok);
    assert(!nucleo.jobNormalizar(jobBase({ job_id: ' ' })).ok);
    assert(!nucleo.jobNormalizar(jobBase({ accounts: [] })).ok);
});

prueba('job: ids numéricos (number) rechazados, usernames inválidos rechazados', () => {
    assert(!nucleo.jobNormalizar(jobBase({ accounts: [{ username: 'a', cutoff_media_id: 4043975787280418812 }] })).ok);
    assert(!nucleo.jobNormalizar(jobBase({ accounts: [{ username: 'a', owner_id: 123 }] })).ok);
    assert(!nucleo.jobNormalizar(jobBase({ accounts: [{ username: 'no válido' }] })).ok);
    assert(!nucleo.jobNormalizar(jobBase({ accounts: [{ username: 'a/../b' }] })).ok);
});

prueba('job: corte ausente = "0"; owner_id vacío permitido; repetidas fuera', () => {
    const r = nucleo.jobNormalizar(jobBase({ accounts: [{ username: 'A' }, { username: 'a', owner_id: '' }, { username: 'b' }] }));
    assert(r.ok, r.error);
    assert.strictEqual(r.job.accounts.length, 2);
    assert.strictEqual(r.job.accounts[0].cutoff_media_id, '0');
    assert.strictEqual(r.job.accounts[0].owner_id, '');
});

prueba('job: tope max_accounts y suelo de esperas', () => {
    const cuentas = Array.from({ length: 60 }, (_, i) => ({ username: `user${i}` }));
    const r = nucleo.jobNormalizar(jobBase({
        accounts: cuentas,
        options: { max_accounts: 3, delay_between_accounts_s: [1, 2], delay_between_steps_ms: [10, 20] },
    }));
    assert.strictEqual(r.job.accounts.length, 3);
    assert.strictEqual(r.job.omitidas_por_tope, 57);
    assert.deepStrictEqual(plano(r.job.options.delay_between_accounts_s), [10, 10]);
    assert.deepStrictEqual(plano(r.job.options.delay_between_steps_ms), [1000, 1000]);
    const grande = nucleo.jobNormalizar(jobBase({ accounts: cuentas, options: { max_accounts: 500 } }));
    assert.strictEqual(grande.job.accounts.length, 50);
});

prueba('job: favoritas sin el tope de 50 (el máximo es su número de cuentas)', () => {
    const cuentas = Array.from({ length: 120 }, (_, i) => ({ username: `fav${i}` }));
    const fav = nucleo.jobNormalizar(jobBase({
        source: { kind: 'favorites', path: 'favorites' }, accounts: cuentas, options: { max_accounts: 120 },
    }));
    assert.strictEqual(fav.job.accounts.length, 120);
    assert.strictEqual(fav.job.omitidas_por_tope, 0);
    const exceso = nucleo.jobNormalizar(jobBase({
        source: { kind: 'favorites' }, accounts: cuentas, options: { max_accounts: 999 },
    }));
    assert.strictEqual(exceso.job.accounts.length, 120);
    const bajado = nucleo.jobNormalizar(jobBase({ source: { kind: 'favorites' }, accounts: cuentas, options: { max_accounts: 70 } }));
    assert.strictEqual(bajado.job.accounts.length, 70);
    const carpeta = nucleo.jobNormalizar(jobBase({ source: { kind: 'folder' }, accounts: cuentas, options: { max_accounts: 120 } }));
    assert.strictEqual(carpeta.job.accounts.length, 50);
});

prueba('grid: corte al primer NO fijado con id <= corte; fijados antiguos no cortan', () => {
    const corte = '4043975787280418812'; // DgfFo15IUf8
    const items = [
        { code: 'DAAAAAAAAAA', tipo: 'p', fijado: true }, // fijado antiguo
        { code: 'DgfFo15IUf8', tipo: 'p', fijado: false }, // == corte
    ];
    const r = nucleo.jobClasificarGrid(items, corte);
    assert.strictEqual(r.alcanzado, true);
    // el fijado antiguo entra como candidato (el GUI lo filtra contra media_index); el post del corte no
    assert.deepStrictEqual(plano(r.nuevos.map((x) => x.code)), ['DAAAAAAAAAA']);

    const soloFijado = nucleo.jobClasificarGrid([items[0]], corte);
    assert.strictEqual(soloFijado.alcanzado, false);
    assert.strictEqual(soloFijado.nuevos.length, 1);
});

prueba('grid: cuenta de 800 posts que borró todo lo anterior al corte: no hay post == corte', () => {
    const corte = '4043975787280418812'; // DgfFo15IUf8
    const nuevo = (n) => ({ code: `DgfFo15IUg${'ABCDEFGHIJKL'[n]}`, tipo: 'p', fijado: false });
    // 3 nuevos (> corte) y luego posts de hace meses; no existe ni el del corte ni nada entre medias
    const items = [nuevo(2), nuevo(1), nuevo(0), { code: 'DJryedPJmGk', tipo: 'p', fijado: false }];
    for (let i = 0; i < 100; i += 1) items.push({ code: 'DJryedPJmGk', tipo: 'p', fijado: false });
    const r = nucleo.jobClasificarGrid(items, corte);
    assert.strictEqual(r.alcanzado, true); // corta en el primero más antiguo que el corte
    assert.strictEqual(r.nuevos.length, 3);
    // cuenta que solo conserva posts antiguos: ninguna URL
    const antiguos = nucleo.jobClasificarGrid(items.slice(3), corte);
    assert.strictEqual(antiguos.alcanzado, true);
    assert.strictEqual(antiguos.nuevos.length, 0);
});

prueba('grid: fijado antiguo no detectado en las primeras posiciones no corta el escaneo', () => {
    const corte = '4043975787280418812';
    const items = [
        { code: 'DJryedPJmGk', tipo: 'p', fijado: false }, // fijado antiguo SIN icono detectado
        { code: 'DgfFo15IUgA', tipo: 'p', fijado: false }, // nuevo
        { code: 'DgfFo15IUf8', tipo: 'p', fijado: false }, // corte
    ];
    const r = nucleo.jobClasificarGrid(items, corte);
    assert.strictEqual(r.alcanzado, true); // por el tercero
    assert.deepStrictEqual(plano(r.nuevos.map((x) => x.code)), ['DgfFo15IUgA', 'DJryedPJmGk']);
    const sinCorteReal = nucleo.jobClasificarGrid(items.slice(0, 2), corte);
    assert.strictEqual(sinCorteReal.alcanzado, false); // el antiguo fuera de orden no cuenta como corte
});

prueba('grid: nuevos (id > corte) ordenados de más nuevo a más antiguo, sin repetidos', () => {
    // 'Dgz...' > corte > 'DJryedPJmGk'
    const nuevoA = 'DgfFo15IUf9'; // id corte + 1
    const nuevoB = 'DgfFo15IUgA'; // mayor
    const items = [
        { code: nuevoA, tipo: 'p', fijado: false },
        { code: nuevoB, tipo: 'reel', fijado: false },
        { code: nuevoA, tipo: 'reel', fijado: false }, // repetido (grid + /reels/)
        { code: 'DJryedPJmGk', tipo: 'p', fijado: false },
    ];
    const r = nucleo.jobClasificarGrid(items, '4043975787280418812');
    assert.deepStrictEqual(plano(r.nuevos.map((x) => x.code)), [nuevoB, nuevoA]);
    assert.strictEqual(r.nuevos[1].tipo, 'p'); // gana la primera aparición
    assert.strictEqual(r.alcanzado, true);
    assert.strictEqual(r.newest, nucleo.jobMediaIdDeCode(nuevoB).toString());
    assert.strictEqual(typeof r.newest, 'string');
});

prueba('grid: fijado con id > corte es nuevo; corte "0" nunca alcanza', () => {
    const r = nucleo.jobClasificarGrid([{ code: 'DgfFo15IUgA', tipo: 'p', fijado: true }], '4043975787280418812');
    assert.strictEqual(r.nuevos.length, 1);
    const cero = nucleo.jobClasificarGrid([{ code: 'DJryedPJmGk', tipo: 'p', fijado: false }], '0');
    assert.strictEqual(cero.alcanzado, false);
    assert.strictEqual(cero.nuevos.length, 1);
});

prueba('grid: códigos ilegibles se ignoran; vacío no rompe', () => {
    const r = nucleo.jobClasificarGrid([{ code: '$$$', tipo: 'p', fijado: false }], '5');
    assert.strictEqual(r.nuevos.length, 0);
    assert.strictEqual(r.newest, null);
    assert.strictEqual(nucleo.jobClasificarGrid([], '5').alcanzado, false);
});

prueba('URL de item: p / reel', () => {
    assert.strictEqual(nucleo.jobUrlDeItem({ code: 'ABC', tipo: 'reel' }), 'https://www.instagram.com/reel/ABC/');
    assert.strictEqual(nucleo.jobUrlDeItem({ code: 'ABC', tipo: 'p' }), 'https://www.instagram.com/p/ABC/');
});

prueba('texto de página: grid manda; no encontrada, privada, límite, vacía', () => {
    assert.strictEqual(nucleo.jobClasificarTexto('Esta página no está disponible', true), 'GRID');
    assert.strictEqual(nucleo.jobClasificarTexto('Esta página no está disponible.', false), 'NOT_FOUND');
    assert.strictEqual(nucleo.jobClasificarTexto("Sorry, this page isn't available.", false), 'NOT_FOUND');
    assert.strictEqual(nucleo.jobClasificarTexto('Esta cuenta es privada', false), 'PRIVATE');
    assert.strictEqual(nucleo.jobClasificarTexto('Espera unos minutos antes de volver a intentarlo', false), 'RATE');
    assert.strictEqual(nucleo.jobClasificarTexto('Aún no hay publicaciones', false), 'EMPTY');
    assert.strictEqual(nucleo.jobClasificarTexto('cargando…', false), null);
});

prueba('fecha local ISO sin zona', () => {
    assert.strictEqual(nucleo.jobFechaLocalISO(new Date(2026, 11, 9, 15, 30, 5)), '2026-12-09T15:30:05');
});

prueba('resultado: contrato ig-scan-result/1', () => {
    const cuenta = {
        username: 'murbovision', status: 'OK', owner_id_seen: '11205704550', urls: ['https://www.instagram.com/p/X/'],
        newest_media_id: '4046000000000000000', pages_scanned: 2, stories: { downloaded: 4, skipped: 0, dir: 'murbovision/story' },
        liked: false, notes: [], campo_interno: 1,
    };
    const resultado = nucleo.jobConstruirResultado(
        { job_id: 'J1' }, [nucleo.jobCuentaAResultado(cuenta)], null, '2026-12-09T15:30:00', '2026-12-09T16:00:00'
    );
    assert.strictEqual(resultado.schema, 'ig-scan-result/1');
    assert.strictEqual(resultado.aborted, null);
    const a = resultado.accounts[0];
    assert.deepStrictEqual(plano(Object.keys(a).sort()), [
        'current_username', 'gaps', 'liked', 'newest_media_id', 'notes', 'owner_id_seen',
        'pages_scanned', 'private_downloads', 'status', 'stories', 'urls', 'username',
    ]);
    assert.deepStrictEqual(plano(a.gaps), []);
    assert.strictEqual(a.current_username, null);
    assert.strictEqual(nucleo.jobCuentaAResultado({ username: 'x' }).status, 'ERROR');
    assert.doesNotThrow(() => JSON.stringify(resultado)); // sin BigInt
});

prueba('puente: código de enlace puerto:token', () => {
    assert.deepStrictEqual(plano(nucleo.bridgeParsearCodigo(' 51234:abcDEF123_-xyz ')), { puerto: 51234, token: 'abcDEF123_-xyz' });
    assert.strictEqual(nucleo.bridgeParsearCodigo('80:abcdefghij'), null); // puerto privilegiado
    assert.strictEqual(nucleo.bridgeParsearCodigo('51234:corto'), null);
    assert.strictEqual(nucleo.bridgeParsearCodigo('http://127.0.0.1:51234'), null);
    assert.strictEqual(nucleo.bridgeParsearCodigo(''), null);
    assert.strictEqual(nucleo.bridgeParsearCodigo(null), null);
});

prueba('puente: cuerpo de progreso', () => {
    const job = { job_id: 'J1', accounts: [{}, {}, {}] };
    const res = [
        { username: 'a', status: 'OK', urls: ['u1', 'u2'], stories: { downloaded: 3 } },
        { username: 'b', status: 'OK', urls: ['u3'], stories: { downloaded: 0 } },
    ];
    const p = nucleo.bridgeProgreso(job, res);
    assert.deepStrictEqual(plano(p), {
        job_id: 'J1', index: 2, total: 3, username: 'b', status: 'OK', urls_total: 3, stories_total: 3, last_url: 'u3',
        account: { username: 'b', status: 'OK', urls: ['u3'], stories: { downloaded: 0 } },
    });
    assert.strictEqual(nucleo.bridgeProgreso(job, []).username, '');
    assert.strictEqual(nucleo.bridgeProgreso(job, []).account, null);
});

// ids reales: DgfFo15IUf8 = 4043975787280418812; los demás se generan restando al id.
const codigoDeId = (id) => {
    const alfabeto = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
    let n = BigInt(id);
    let out = '';
    while (out.length < 11) { out = alfabeto[Number(n % 64n)] + out; n /= 64n; }
    return out;
};

prueba('fase 4: id intermedio ausente de disco aparece en gaps; presente no', () => {
    const base = 4043975787280418812n;
    const ids = [0n, 1n, 2n, 3n, 4n].map((k) => base - k * 1000000000n);
    const items = ids.map((id) => ({ code: codigoDeId(id), tipo: 'post', fijado: false }));
    const corte = ids[0].toString(); // todo <= corte
    const conocidos = [ids[0], ids[1], ids[3], ids[4]].map(String); // falta ids[2]
    const huecos = nucleo.jobCalcularGaps(items, corte, conocidos, 5);
    assert.deepStrictEqual(plano(huecos.map((h) => h.code)), [items[2].code]);
    assert.deepStrictEqual(plano(nucleo.jobCalcularGaps(items, corte, ids.map(String), 5)), []);
});

prueba('fase 4: solo los N primeros no fijados, fijados fuera y > corte no cuentan', () => {
    const base = 4043975787280418812n;
    const mk = (k, fijado = false) => ({ code: codigoDeId(base - BigInt(k) * 1000000000n), tipo: 'post', fijado });
    const items = [mk(50, true), mk(0), mk(1), mk(2), mk(3)];
    // N=2: solo mk(0) y mk(1) (el fijado no cuenta); corte = id de mk(1) -> mk(0) es > corte
    const corte = (base - 1000000000n).toString();
    const huecos = nucleo.jobCalcularGaps(items, corte, [], 2);
    assert.deepStrictEqual(plano(huecos.map((h) => h.code)), [items[2].code]);
    assert.deepStrictEqual(plano(nucleo.jobCalcularGaps(items, corte, [], 0)), []);
    assert.strictEqual(nucleo.jobRecientesNoFijados(items, 3).length, 3);
});

prueba('fase 4: fijado antiguo sin icono en las 3 primeras posiciones no cuenta como reciente', () => {
    const base = 4043975787280418812n;
    const mk = (k) => ({ code: codigoDeId(base - BigInt(k) * 1000000000n), tipo: 'reel', fijado: false });
    const items = [mk(900), mk(0), mk(1)];
    const r = nucleo.jobRecientesNoFijados(items, 2);
    assert.deepStrictEqual(plano(r.map((x) => x.code)), [items[1].code, items[2].code]);
});

prueba('interruptor Automatic: guardado y job activo', () => {
    assert.strictEqual(nucleo.uiModoAutomatico(null, false), false); // por defecto, manual
    assert.strictEqual(nucleo.uiModoAutomatico('0', false), false);
    assert.strictEqual(nucleo.uiModoAutomatico('1', false), true);
    assert.strictEqual(nucleo.uiModoAutomatico('0', true), true); // un job en curso fuerza el automático
});

// ---- Cuentas privadas (feat-gui-51) ---------------------------------------------
prueba('privada: el job pasa la marca private', () => {
    const r = nucleo.jobNormalizar(jobBase({ accounts: [
        { username: 'irene_fit14', cutoff_media_id: '1', private: true },
        { username: 'publica', cutoff_media_id: '1' },
    ] }));
    assert.ok(r.ok);
    assert.strictEqual(r.job.accounts[0].private, true);
    assert.strictEqual(r.job.accounts[1].private, false);
});

prueba('privada: activa por marca o por códigos largos', () => {
    const corto = { code: 'DVrVbqHDT_G', tipo: 'post' };
    const largo = { code: 'DVrVbqHDT_Gd25OuRolNqzR9IJ4QSvS70Dim4Y0', tipo: 'post' };
    assert.strictEqual(nucleo.jobPrivadaActiva({ private: true }, [corto]), true);
    assert.strictEqual(nucleo.jobPrivadaActiva({ private: false }, [corto]), false);
    assert.strictEqual(nucleo.jobPrivadaActiva({}, [corto, largo]), true);
    // el código largo lleva el id en sus 11 primeros caracteres
    assert.strictEqual(nucleo.jobMediaIdDeCode(largo.code).toString(), '3849264566136291270');
});

prueba('privada: solo se bajan los nuevos de id > corte (fijados antiguos al lote)', () => {
    const nuevos = [
        { code: 'DVrVbqHDT_Gd25OuRolNqzR9IJ4QSvS70Dim4Y0', tipo: 'post', fijado: false }, // 3849264566136291270
        { code: 'CWJtN89KJRvKWpaX1Riz17TMg6UMJPJNCBx_uk0', tipo: 'reel', fijado: true }, // 2704891922109469807
    ];
    const r = nucleo.jobPrivadasPendientes(nuevos, '3000000000000000000');
    assert.deepStrictEqual(plano(r), [{ code: nuevos[0].code, tipo: 'post' }]);
});

prueba('privada: archivos de la API (mejor resolución, rutas como el GUI)', () => {
    const foto = { pk: '111', image_versions2: { candidates: [
        { url: 'https://x.fbcdn.net/a_small.jpg?s=1', width: 320, height: 320 },
        { url: 'https://x.fbcdn.net/a_big.jpg?s=1', width: 1440, height: 1800 },
    ] } };
    const video = { pk: '222', video_versions: [
        { url: 'https://x.fbcdn.net/v_lo.mp4?s=1', width: 480, height: 854 },
        { url: 'https://x.fbcdn.net/v_hi.mp4?s=1', width: 720, height: 1280 },
    ], image_versions2: { candidates: [{ url: 'https://x.fbcdn.net/thumb.jpg', width: 720, height: 1280 }] } };
    const r1 = nucleo.jobPrivadaArchivos('u', 'post', foto);
    assert.deepStrictEqual(plano(r1), [{ pk: '111', url: 'https://x.fbcdn.net/a_big.jpg?s=1', ext: 'jpg', ruta: 'u/111.jpg' }]);
    const r2 = nucleo.jobPrivadaArchivos('u', 'reel', video);
    assert.strictEqual(r2[0].ruta, 'u/reels/222.mp4');
    assert.strictEqual(r2[0].url, 'https://x.fbcdn.net/v_hi.mp4?s=1');
    // carrusel en /p/: todo a la raíz de la cuenta (vídeos incluidos), un archivo por diapositiva
    const carrusel = { pk: '999', carousel_media: [foto, { ...video, pk: undefined, id: '333_47075328888' }] };
    const r3 = nucleo.jobPrivadaArchivos('u', 'post', carrusel);
    assert.deepStrictEqual(plano(r3.map((a) => a.ruta)), ['u/111.jpg', 'u/333.mp4']);
    // un reel que solo trae imagen va a la raíz (como el GUI: REEL sin vídeo = POST)
    assert.strictEqual(nucleo.jobPrivadaArchivos('u', 'reel', foto)[0].ruta, 'u/111.jpg');
    assert.deepStrictEqual(plano(nucleo.jobPrivadaArchivos('u', 'post', { pk: '1' })), []);
    assert.deepStrictEqual(plano(nucleo.jobPrivadaArchivos('u', 'post', null)), []);
});

prueba('privada: el resultado lleva private_downloads (vacío por defecto)', () => {
    assert.deepStrictEqual(plano(nucleo.jobCuentaAResultado({ username: 'x' }).private_downloads),
        { downloaded: [], failed: [] });
    const privadas = { downloaded: [{ url: 'https://www.instagram.com/p/A/', files: ['x/1.jpg'] }],
        failed: [{ url: 'https://www.instagram.com/p/B/', error: 'HTTP 404' }] };
    assert.deepStrictEqual(plano(nucleo.jobCuentaAResultado({ username: 'x', privadas }).private_downloads), privadas);
});

// ---- Feed «Para ti» (feat-gui-59, fase 1) ----
const feedJob = (extra = {}) => nucleo.feedNormalizar({
    schema: 'ig-feed-job/1', job_id: 'f1', limits: { stories: 2, posts: 2, new_accounts: 1 },
    options: {}, known_accounts: ['ana', 'Bea', 'ANA', 'mal nombre'], ...extra,
}).job;

prueba('feed: job normalizado con topes y valores por defecto del spike', () => {
    const r = nucleo.feedNormalizar({ schema: 'ig-feed-job/1', job_id: 'f1', limits: { stories: 99999, posts: -4 },
        options: { no_news_presses: 0, max_steps: 99999 }, known_accounts: ['ana', 'ANA', 'x y', 5] });
    assert.strictEqual(r.ok, true);
    assert.deepStrictEqual(plano(r.job.limits), { stories: 500, posts: 0, new_accounts: 10 });
    assert.strictEqual(r.job.options.no_news_presses, 1);
    assert.strictEqual(r.job.options.max_steps, 2000);
    assert.strictEqual(r.job.options.skip_seen_stories, true);
    assert.strictEqual(r.job.options.wait_new_s, 4);
    assert.deepStrictEqual(plano(r.job.known_accounts), ['ana']);
    const def = nucleo.feedNormalizar({ schema: 'ig-feed-job/1', job_id: 'f1' }).job;
    assert.strictEqual(def.options.no_news_presses, 5);
    assert.strictEqual(def.options.max_steps, 200);
    assert.strictEqual(nucleo.feedNormalizar({ schema: 'ig-scan-job/1', job_id: 'x' }).ok, false);
    assert.strictEqual(nucleo.feedNormalizar({ schema: 'ig-feed-job/1' }).ok, false);
});

prueba('feed: post desde datos del DOM (reel como /p/, respaldo de username, anuncio)', () => {
    const p = nucleo.feedPostDeDatos({ enlaces: ['/p/DgfFo15IUf8/', '/p/DgfFo15IUf8/liked_by/'],
        ariaCompartir: 'Compartir publicación de murbovision', enlacesPerfil: [], botonSeguir: true });
    assert.deepStrictEqual(plano(p), { shortcode: 'DgfFo15IUf8', media_id: '4043975787280418812',
        username: 'murbovision', follow: true });
    const r = nucleo.feedPostDeDatos({ enlaces: ['https://www.instagram.com/reel/DJryedPJmGk/'],
        ariaCompartir: '', enlacesPerfil: ['/explore/', '/p/', '/ana.b/'] });
    assert.strictEqual(r.username, 'ana.b');
    assert.strictEqual(r.media_id, '3633219519706980772');
    assert.strictEqual(r.follow, false);
    assert.strictEqual(nucleo.feedPostDeDatos({ enlaces: ['https://facebook.com/ads/ig_redirect'] }), null);
    assert.strictEqual(nucleo.feedPostDeDatos({ enlaces: ['/p/DgfFo15IUf8/'], ariaCompartir: '', enlacesPerfil: [] }), null);
    assert.strictEqual(nucleo.feedPostDeDatos(null), null);
});

prueba('feed: aria-label de la bandeja y selección de stories', () => {
    assert.deepStrictEqual(plano(nucleo.feedHistoriaDeAria('Historia de ana, no vista')), { username: 'ana', vista: false });
    assert.deepStrictEqual(plano(nucleo.feedHistoriaDeAria('Historia de bea, vista')), { username: 'bea', vista: true });
    assert.strictEqual(nucleo.feedHistoriaDeAria('Otra cosa'), null);
    const entradas = [{ username: 'ana', vista: false }, { username: 'bea', vista: true },
        { username: 'zed', vista: false }, { username: 'ANA', vista: false }, { username: 'ok', vista: null }];
    const job = feedJob({ known_accounts: ['ana', 'bea', 'ok'] });
    assert.deepStrictEqual(plano(nucleo.feedElegirStories(entradas, job)), ['ana', 'ok']);
    const todas = feedJob({ known_accounts: ['ana', 'bea', 'ok'], options: { skip_seen_stories: false } });
    assert.deepStrictEqual(plano(nucleo.feedElegirStories(entradas, todas)), ['ana', 'bea', 'ok']);
});

prueba('feed: stories solo cuentan si bajó alguna', () => {
    const ctx = nucleo.feedCrearContexto(feedJob());
    assert.strictEqual(nucleo.feedRegistrarStory(ctx, 'ana', { downloaded: 0, skipped: 4 }), false);
    assert.strictEqual(nucleo.feedStoriesLlenas(ctx), false);
    assert.strictEqual(nucleo.feedRegistrarStory(ctx, 'ana', { downloaded: 3, skipped: 1, dir: 'ana/story' }), true);
    assert.strictEqual(nucleo.feedRegistrarStory(ctx, 'bea', { downloaded: 1 }), true);
    assert.strictEqual(nucleo.feedStoriesLlenas(ctx), true);
    assert.deepStrictEqual(plano(ctx.stories.map((s) => s.username)), ['ana', 'bea']);
});

prueba('feed: contadores independientes de posts y cuentas nuevas', () => {
    const ctx = nucleo.feedCrearContexto(feedJob()); // posts 2, cuentas nuevas 1
    const post = (sc, u) => ({ shortcode: sc, media_id: '1', username: u, follow: false });
    const reg = (sc, u, state, extra = {}) => nucleo.feedRegistrarPost(ctx, post(sc, u), { state, ...extra });
    assert.strictEqual(reg('AAAAAAAAAAA', 'ana', 'downloaded'), 'downloaded');
    assert.strictEqual(reg('AAAAAAAAAAA', 'ana', 'pending'), 'duplicate'); // mismo shortcode: no se re-evalúa
    assert.strictEqual(reg('BBBBBBBBBBB', 'ana', 'pending'), 'added');
    assert.strictEqual(reg('CCCCCCCCCCC', 'off', 'uncontrolled'), 'ignored');
    assert.strictEqual(reg('DDDDDDDDDDD', 'nova', 'unknown_account'), 'new_account');
    assert.strictEqual(reg('EEEEEEEEEEE', 'nova', 'unknown_account'), 'seen_again'); // varios posts = 1 cuenta
    assert.strictEqual(reg('FFFFFFFFFFF', 'otra', 'unknown_account'), 'full'); // límite de cuentas lleno
    assert.strictEqual(reg('GGGGGGGGGGG', 'guardada', 'unknown_account', { candidate_known: true }), 'known_account');
    assert.deepStrictEqual(plano(ctx.contadores), { stories: 0, posts: 1, nuevas: 1 });
    assert.strictEqual(nucleo.feedPostsLlenos(ctx), false); // faltan posts
    assert.deepStrictEqual(plano(ctx.existentes), [{ shortcode: 'AAAAAAAAAAA', username: 'ana' }]);
    assert.strictEqual(reg('HHHHHHHHHHH', 'bea', 'pending'), 'added');
    assert.strictEqual(reg('IIIIIIIIIII', 'bea', 'pending'), 'full'); // ya hay 2 posts
    assert.strictEqual(nucleo.feedPostsLlenos(ctx), true);
    assert.strictEqual(nucleo.feedMotivoFin(ctx), 'limits');
    // las cuentas nuevas ya guardadas se informan (suben times_seen) pero no suman; sus posts no entran
    assert.deepStrictEqual(plano(ctx.nuevas.map((n) => [n.username, n.contada, n.posts_seen])),
        [['nova', true, 2], ['guardada', false, 1]]);
    assert.deepStrictEqual(plano(ctx.posts.map((p) => p.username)), ['ana', 'bea']);
});

prueba('feed: fin por FIN_DEL_FEED, MAX_STEPS y límites a 0', () => {
    const ctx = nucleo.feedCrearContexto(feedJob({ options: { no_news_presses: 3, max_steps: 6 } }));
    assert.strictEqual(nucleo.feedMotivoFin(ctx), null);
    nucleo.feedRegistrarPaso(ctx, false);
    nucleo.feedRegistrarPaso(ctx, false);
    nucleo.feedRegistrarPaso(ctx, true); // una novedad reinicia la cuenta
    assert.strictEqual(ctx.sinNovedades, 0);
    nucleo.feedRegistrarPaso(ctx, false);
    nucleo.feedRegistrarPaso(ctx, false);
    assert.strictEqual(nucleo.feedMotivoFin(ctx), null);
    nucleo.feedRegistrarPaso(ctx, false);
    assert.strictEqual(nucleo.feedMotivoFin(ctx), 'FIN_DEL_FEED'); // 3 seguidas
    const tope = nucleo.feedCrearContexto(feedJob({ options: { no_news_presses: 50, max_steps: 2 } }));
    nucleo.feedRegistrarPaso(tope, true);
    nucleo.feedRegistrarPaso(tope, true);
    assert.strictEqual(nucleo.feedMotivoFin(tope), 'MAX_STEPS');
    // El límite de posts manda: lleno aunque falten cuentas nuevas
    const manda = nucleo.feedCrearContexto(feedJob({ limits: { stories: 0, posts: 1, new_accounts: 5 } }));
    nucleo.feedRegistrarPost(manda, { shortcode: 'AAAAAAAAAAA', media_id: '1', username: 'ana' }, { state: 'pending' });
    assert.strictEqual(nucleo.feedMotivoFin(manda), 'limits');
    // con posts = 0 manda el de cuentas nuevas
    const soloNuevas = nucleo.feedCrearContexto(feedJob({ limits: { stories: 0, posts: 0, new_accounts: 1 } }));
    assert.strictEqual(nucleo.feedMotivoFin(soloNuevas), null);
    nucleo.feedRegistrarPost(soloNuevas, { shortcode: 'AAAAAAAAAAA', media_id: '1', username: 'n' }, { state: 'unknown_account' });
    assert.strictEqual(nucleo.feedMotivoFin(soloNuevas), 'limits');
    const sinPosts = nucleo.feedCrearContexto(feedJob({ limits: { stories: 5, posts: 0, new_accounts: 0 } }));
    assert.strictEqual(nucleo.feedMotivoFin(sinPosts), 'limits'); // solo stories: no hay bucle de posts
});

prueba('feed: resultado ig-feed-result/1 (sin campos internos)', () => {
    const ctx = nucleo.feedCrearContexto(feedJob());
    nucleo.feedRegistrarStory(ctx, 'ana', { downloaded: 2, skipped: 0, dir: 'ana/story' });
    nucleo.feedRegistrarPost(ctx, { shortcode: 'BBBBBBBBBBB', media_id: '77', username: 'ana', follow: false }, { state: 'pending' });
    nucleo.feedRegistrarPost(ctx, { shortcode: 'DDDDDDDDDDD', media_id: '5', username: 'nova', follow: true }, { state: 'unknown_account' });
    nucleo.feedRegistrarPaso(ctx, true);
    const r = plano(nucleo.feedConstruirResultado(ctx, null, 'limits', '2026-12-18T12:00:00', '2026-12-18T12:05:00'));
    assert.strictEqual(r.schema, 'ig-feed-result/1');
    assert.strictEqual(r.aborted, null);
    assert.strictEqual(r.stopped_by, 'limits');
    assert.strictEqual(r.steps, 1);
    assert.deepStrictEqual(r.posts, [{ shortcode: 'BBBBBBBBBBB', media_id: '77', username: 'ana' }]);
    assert.deepStrictEqual(r.already_downloaded, []);
    assert.deepStrictEqual(r.new_accounts, [{ username: 'nova', example_shortcode: 'DDDDDDDDDDD', follow: true, posts_seen: 1 }]);
    const parada = plano(nucleo.feedConstruirResultado(ctx, 'user_stop', null, 'a', 'b'));
    assert.strictEqual(parada.aborted, 'user_stop');
    assert.strictEqual(parada.stopped_by, 'user_stop');
});

prueba('feed: registro de todo lo visto con su veredicto (informe)', () => {
    const ctx = nucleo.feedCrearContexto(feedJob({ known_accounts: ['ana', 'bea', 'cris'], limits: { stories: 1, posts: 1, new_accounts: 1 } }));
    const bandeja = [{ username: 'ana', vista: false }, { username: 'zed', vista: false }, { username: 'bea', vista: true }, { username: 'cris', vista: false }];
    assert.strictEqual(nucleo.feedAnotarBandeja(ctx, bandeja), 4);
    assert.strictEqual(nucleo.feedAnotarBandeja(ctx, bandeja), 0); // sin repetir
    nucleo.feedRegistrarStory(ctx, 'ana', { downloaded: 2 });
    const post = (sc, u) => ({ shortcode: sc, media_id: '1', username: u, follow: false });
    const reg = (sc, u, state, extra = {}) => nucleo.feedRegistrarPost(ctx, post(sc, u), { state, ...extra });
    reg('AAAAAAAAAAA', 'ana', 'downloaded');
    reg('BBBBBBBBBBB', 'ana', 'pending');
    reg('CCCCCCCCCCC', 'ana', 'pending'); // límite de posts (1) lleno
    reg('DDDDDDDDDDD', 'nova', 'unknown_account');
    reg('EEEEEEEEEEE', 'otra', 'unknown_account'); // límite de cuentas nuevas (1) lleno
    reg('FFFFFFFFFFF', 'vieja', 'unknown_account', { candidate_known: true });
    reg('GGGGGGGGGGG', 'off', 'uncontrolled');
    const r = plano(nucleo.feedConstruirResultado(ctx, null, 'limits', 'a', 'b'));
    assert.deepStrictEqual(r.seen.map((x) => `${x.kind}:${x.username}:${x.verdict}`), [
        'story:ana:story_downloaded', 'story:zed:story_uncontrolled', 'story:bea:story_seen', 'story:cris:story_over_limit',
        'post:ana:post_downloaded', 'post:ana:post_added', 'post:ana:post_over_limit', 'post:nova:post_unknown_saved',
        'post:otra:post_unknown_over_limit', 'post:vieja:post_unknown_known', 'post:off:post_uncontrolled',
    ]);
    assert.strictEqual(r.seen[0].count, 2);
    assert.strictEqual(r.seen[4].shortcode, 'AAAAAAAAAAA');
});

prueba('feed: cuerpos de /check por lotes y respuesta del GUI', () => {
    const job = feedJob();
    const posts = Array.from({ length: 205 }, (_, i) => ({ shortcode: `S${i}`, username: 'ana', media_id: '1', follow: true }));
    const cuerpos = plano(nucleo.feedCuerposCheck(job, posts));
    assert.deepStrictEqual(cuerpos.map((c) => c.posts.length), [100, 100, 5]);
    assert.deepStrictEqual(cuerpos[0].posts[0], { shortcode: 'S0', username: 'ana' }); // solo lo que el GUI lee
    assert.strictEqual(cuerpos[2].job_id, 'f1');
    assert.deepStrictEqual(plano(nucleo.feedCuerposCheck(job, [])), []);
    const mapa = plano(nucleo.feedRespuestasCheck(JSON.stringify({ results: [
        { shortcode: 'A', state: 'pending' }, { shortcode: 'B', state: 'unknown_account', candidate_known: true }, { state: 'x' }] })));
    assert.deepStrictEqual(Object.keys(mapa), ['A', 'B']);
    assert.strictEqual(mapa.B.candidate_known, true);
    assert.strictEqual(nucleo.feedRespuestasCheck('no json'), null);
    assert.strictEqual(nucleo.feedRespuestasCheck('{"results": 5}'), null);
});

prueba('feed: progreso para el GUI', () => {
    const ctx = nucleo.feedCrearContexto(feedJob());
    nucleo.feedRegistrarStory(ctx, 'ana', { downloaded: 1 });
    nucleo.feedRegistrarPaso(ctx, true);
    assert.deepStrictEqual(plano(nucleo.feedProgreso(ctx, 'stories', 'ana')), {
        job_id: 'f1', phase: 'stories', counters: { stories: 1, posts: 0, new_accounts: 0 },
        limits: { stories: 2, posts: 2, new_accounts: 1 }, steps: 1, username: 'ana' });
    assert.strictEqual(nucleo.feedProgreso(ctx, 'posts').username, '');
});

prueba('Get URLs: el contador solo se reinicia al cambiar de pestaña del perfil', () => {
    assert.strictEqual(nucleo.perfilCambioDePestana('ana/posts', 'ana/reels'), true);
    assert.strictEqual(nucleo.perfilCambioDePestana('ana/reels', 'ana/posts'), true);
    assert.strictEqual(nucleo.perfilCambioDePestana('ana/posts', 'ana/posts'), false);
    assert.strictEqual(nucleo.perfilCambioDePestana(null, 'ana/posts'), false); // primera lectura
    assert.strictEqual(nucleo.perfilCambioDePestana('ana/posts', null), false); // post abierto
});

// ---- Escaneo de cuentas nuevas (feat-gui-67) ----
const newscanJob = (extra = {}) => ({
    schema: 'ig-newscan-job/1', job_id: '20261218-1000-newscan', options: {},
    accounts: [{ username: 'linadiaaa', path: 'G:\\4K Stogram\\02.NEWS' }], ...extra,
});
const NEW_A = 'DgfFo15IUf8'; // id 4043975787280418812 (el más nuevo)
const NEW_B = 'DJryedPJmGk'; // id 3633219519706980772 (el más antiguo)
const NEW_C = 'DNAAAAAAAAA'; // id intermedio

prueba('newscan: job válido, valores por defecto y duplicados fuera', () => {
    const r = nucleo.newscanNormalizar(newscanJob({ accounts: [{ username: 'Ana', path: 'D:\\x' }, { username: 'ana' }, { username: 'bea' }] }));
    assert(r.ok, r.error);
    assert.strictEqual(r.job.options.max_pages, 400);
    assert.deepStrictEqual(plano(r.job.options.delay_between_accounts_s), [20, 60]);
    assert.deepStrictEqual(plano(r.job.accounts), [{ username: 'Ana', path: 'D:\\x' }, { username: 'bea', path: '' }]);
});

prueba('newscan: validación del job y suelos de seguridad', () => {
    assert(!nucleo.newscanNormalizar(null).ok);
    assert(!nucleo.newscanNormalizar(newscanJob({ schema: 'ig-scan-job/1' })).ok);
    assert(!nucleo.newscanNormalizar(newscanJob({ job_id: ' ' })).ok);
    assert(!nucleo.newscanNormalizar(newscanJob({ accounts: [] })).ok);
    assert(!nucleo.newscanNormalizar(newscanJob({ accounts: [{ username: 'a b' }] })).ok);
    const r = nucleo.newscanNormalizar(newscanJob({ options: { max_pages: 10 ** 9, delay_between_accounts_s: [1, 2], delay_between_steps_ms: [1, 2] } }));
    assert.strictEqual(r.job.options.max_pages, 5000);
    assert.deepStrictEqual(plano(r.job.options.delay_between_accounts_s), [10, 10]);
    assert.deepStrictEqual(plano(r.job.options.delay_between_steps_ms), [1000, 1000]);
});

prueba('newscan: tope de 50 cuentas', () => {
    const muchas = Array.from({ length: 53 }, (_, i) => ({ username: `user${i}` }));
    const r = nucleo.newscanNormalizar(newscanJob({ accounts: muchas }));
    assert.strictEqual(r.job.accounts.length, 50);
    assert.strictEqual(r.job.omitidas_por_tope, 3);
});

prueba('newscan: reel y post sin duplicados; el reel gana', () => {
    const posts = [
        { code: NEW_A, tipo: 'p' }, { code: NEW_C, tipo: 'reel' }, { code: NEW_B, tipo: 'p' },
    ];
    const reels = [{ code: NEW_B, tipo: 'reel' }, { code: NEW_C, tipo: 'reel' }];
    const c = plano(nucleo.newscanClasificarUrls(posts, reels));
    assert.deepStrictEqual(c.posts, [`https://www.instagram.com/p/${NEW_A}/`]);
    assert.deepStrictEqual(c.reels, [`https://www.instagram.com/reel/${NEW_C}/`, `https://www.instagram.com/reel/${NEW_B}/`]);
    assert.strictEqual(c.codigos.length, 3);
    // un código solo está en una lista
    assert(!c.posts.some((u) => c.reels.includes(u.replace('/p/', '/reel/'))));
});

prueba('newscan: orden por id descendente (fijados antiguos arriba no mandan) y códigos largos', () => {
    const largo = NEW_A + 'AAAAAAAAAAAAAAAAAAAAAAAAAAAA';
    const c = plano(nucleo.newscanClasificarUrls([{ code: NEW_B, tipo: 'p', fijado: true }, { code: NEW_C, tipo: 'p' }, { code: NEW_A, tipo: 'p' }], [{ code: largo, tipo: 'reel' }]));
    assert.deepStrictEqual(c.posts, [`https://www.instagram.com/p/${NEW_C}/`, `https://www.instagram.com/p/${NEW_B}/`]);
    assert.deepStrictEqual(c.reels, [`https://www.instagram.com/reel/${largo}/`]); // misma clave que NEW_A: una sola URL
    assert.strictEqual(c.codigos.length, 3);
});

prueba('newscan: código inválido ignorado', () => {
    const c = plano(nucleo.newscanClasificarUrls([{ code: 'corto' }, { code: 'abc$defghijk' }, { code: NEW_A, tipo: 'p' }], []));
    assert.strictEqual(c.posts.length, 1);
});

prueba('newscan: primer post = id mínimo de todo lo recogido', () => {
    const p = plano(nucleo.newscanPrimerPost([NEW_A, NEW_B, NEW_C]));
    assert.strictEqual(p.code, NEW_B);
    assert.strictEqual(p.id, '3633219519706980772');
    assert(/^\d{4}-\d{2}-\d{2}$/.test(p.date));
    assert.strictEqual(nucleo.newscanPrimerPost([]), null);
    assert.strictEqual(nucleo.newscanPrimerPost(['no$valido']), null);
});

prueba('newscan: fecha de un media id (época de Instagram, a mediodía no depende de la zona)', () => {
    // id = (ms desde la época << 23): 2020-01-15 12:00 UTC
    const ms = BigInt(Date.UTC(2020, 0, 15, 12, 0, 0)) - 1314220021721n;
    assert.strictEqual(nucleo.newscanFechaDeId(((ms << 23n) + 5n).toString()), '2020-01-15');
    assert.strictEqual(nucleo.newscanFechaDeId('abc'), '');
});

prueba('newscan: highlights únicos por id y en su orden', () => {
    const urls = plano(nucleo.newscanHighlights([
        '/stories/highlights/17991234567890123/', '/stories/highlights/17991234567890123/?x=1',
        '/stories/highlights/18001234567890123/', '/otra/cosa/', null,
    ]));
    assert.deepStrictEqual(urls, [
        'https://www.instagram.com/stories/highlights/17991234567890123/',
        'https://www.instagram.com/stories/highlights/18001234567890123/',
    ]);
});

prueba('newscan: cuenta -> resultado (OK trae fecha; tope no; privada por códigos largos)', () => {
    const base = { username: 'lina', owner_id: '971004016', path: 'G:\\N', postsItems: [{ code: NEW_A, tipo: 'p' }, { code: NEW_B, tipo: 'p' }], reelsItems: [{ code: NEW_C, tipo: 'reel' }], highlights: ['h'], pages_scanned: 7, notes: [] };
    const ok = plano(nucleo.newscanCuentaAResultado({ ...base, status: 'OK' }));
    assert.strictEqual(ok.first_post_media_id, '3633219519706980772');
    assert(/^\d{4}-\d{2}-\d{2}$/.test(ok.first_post_date));
    assert.deepStrictEqual([ok.posts.length, ok.reels.length, ok.highlights.length, ok.private, ok.current_username], [2, 1, 1, false, null]);
    const tope = plano(nucleo.newscanCuentaAResultado({ ...base, status: 'CUTOFF_NOT_REACHED' }));
    assert.strictEqual(tope.first_post_date, '');
    assert.strictEqual(tope.first_post_media_id, '');
    assert.strictEqual(plano(nucleo.newscanCuentaAResultado({ username: 'x' })).status, 'ERROR');
    const privada = plano(nucleo.newscanCuentaAResultado({ ...base, status: 'OK', postsItems: [{ code: NEW_A + 'AAAAAAAA', tipo: 'p' }] }));
    assert.strictEqual(privada.private, true);
});

prueba('newscan: resultado y progreso para el GUI', () => {
    const job = { job_id: 'n1', accounts: [{ username: 'a' }, { username: 'b' }] };
    const cuenta = nucleo.newscanCuentaAResultado({ username: 'a', status: 'OK', postsItems: [{ code: NEW_A, tipo: 'p' }], reelsItems: [], highlights: [] });
    const r = plano(nucleo.newscanConstruirResultado(job, [cuenta], 'user_stop', '2026-12-18T10:00:00', '2026-12-18T10:05:00'));
    assert.deepStrictEqual([r.schema, r.job_id, r.aborted, r.accounts.length], ['ig-newscan-result/1', 'n1', 'user_stop', 1]);
    assert.strictEqual(nucleo.newscanConstruirResultado(job, [], null, 'a', 'b').aborted, null);
    const p = plano(nucleo.newscanProgreso(job, [cuenta]));
    assert.deepStrictEqual([p.job_id, p.index, p.total, p.username, p.status, p.urls_total], ['n1', 1, 2, 'a', 'OK', 1]);
    assert.strictEqual(p.account.username, 'a');
    assert.strictEqual(nucleo.newscanProgreso(job, []).account, null);
});

prueba('código del GUI en el hash de la URL', () => {
    assert.strictEqual(nucleo.bridgeCodigoDeHash('#tm-bridge=51234:abcDEF_-123456'), '51234:abcDEF_-123456');
    for (const malo of ['', '#tm-story=ana', '#tm-bridge=80:abcdefgh', '#tm-bridge=51234:x', 'tm-bridge=51234:abcdefgh']) {
        assert.strictEqual(nucleo.bridgeCodigoDeHash(malo), null);
    }
});

prueba('stories: se saltan las bajadas aquí y las que ya tiene la principal', () => {
    const items = [{ pk: '1' }, { pk: '2' }, { pk: '3' }];
    const pks = (x) => plano(x).map((i) => i.pk);
    assert.deepStrictEqual(pks(nucleo.storyPendientes(items, ['1'], ['2'], false)), ['3']);
    assert.deepStrictEqual(pks(nucleo.storyPendientes(items, undefined, undefined, false)), ['1', '2', '3']);
    assert.deepStrictEqual(pks(nucleo.storyPendientes(items, ['1'], ['2'], true)), ['1', '2', '3']);
});

console.log(`\n${pruebas} pruebas OK`);
