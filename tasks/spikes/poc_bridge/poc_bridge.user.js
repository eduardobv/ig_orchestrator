// ==UserScript==
// @name         POC puente GUI (desechable)
// @namespace    http://tampermonkey.net/
// @version      0.1
// @description  Prueba GM_xmlhttpRequest -> http://127.0.0.1:8765 desde instagram.com (GET /job y POST /result)
// @match        https://www.instagram.com/*
// @grant        GM_xmlhttpRequest
// @connect      127.0.0.1
// ==/UserScript==
(function () {
    'use strict';
    const BASE = 'http://127.0.0.1:8765';
    const TOKEN = 'poc-token';
    const req = (method, path, data) => new Promise((resolve, reject) => GM_xmlhttpRequest({
        method, url: BASE + path, timeout: 8000,
        headers: { 'X-Token': TOKEN, 'Content-Type': 'application/json' },
        data: data ? JSON.stringify(data) : undefined,
        onload: (r) => resolve({ status: r.status, text: r.responseText }),
        onerror: () => reject(new Error('error de red / @connect rechazado')),
        ontimeout: () => reject(new Error('timeout')),
    }));
    const btn = document.createElement('button');
    btn.textContent = 'POC puente';
    btn.style.cssText = 'position:fixed;left:8px;bottom:8px;z-index:2147483647;padding:6px 10px;background:#0a7;color:#fff;border:0;border-radius:6px;cursor:pointer';
    btn.onclick = async () => {
        try {
            const job = await req('GET', '/job');
            const big = job.text.match(/"cutoff_media_id":\s*"(\d+)"/)?.[1];
            const result = { schema: 'ig-scan-result/1', job_id: 'poc', ok: true, cutoff_roundtrip: big, from: location.href };
            const post = await req('POST', '/result', result);
            btn.textContent = `GET ${job.status} / POST ${post.status}`;
        } catch (e) { btn.textContent = 'ERR ' + e.message; }
    };
    document.body.appendChild(btn);
})();
