# Módulo: userscript

Script de Tampermonkey para instagram.com mantenido desde el orquestador (feat-gui-43).

| Archivo | Qué hace |
|---|---|
| `tampermonkey-save-url.js` | IIFE única: captura de URLs, botoneras A/B/C, Download story y **runner de job** (`ig-scan-job/1` → `ig-scan-result/1`) |
| `tests/test_pure_core.js` | Prueba el bloque `PURE-CORE` (validación del job, corte por media id, clasificación de página, contrato del resultado): `node userscript/tests/test_pure_core.js` |
| `CLAUDE.md` | Reglas de trabajo, tabla de botones e historial del script |

Se instala copiando el contenido en Tampermonkey (no se empaqueta con la app). Contratos: `src/ig_orchestrator/chrome_scan/MODULE.md`.
