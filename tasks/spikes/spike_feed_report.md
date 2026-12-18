# Spike — Informe del escaneo del feed «Para ti»

Estado: **implementado en v5.17.0 (feat-gui-64)**; diseño acordado con el usuario el 2026-12-18. Continúa `spike_foryou_scan.md`.

## Problema
Al escanear el feed el usuario no sabe qué hay en él. Hoy el script descarta casi todo lo que ve (solo conserva los posts pendientes y las stories que bajaron algo) y no guarda el motivo. Si ve un post «interesante» y no aparece en la modal del scan, no sabe por qué.

## Premisa (usuario)
Todo lo que el usuario puede ver en el feed, **hasta donde se cortó el escaneo**, va al informe, con **qué se descargó, qué no y por qué** (incluida si la cuenta es nueva). Solo aplica al scan de feed (favoritos y cuentas seleccionadas no cambian).

## Decisiones
1. **Alcance:** desde el inicio del feed hasta el punto de corte por límite. Lo que quedó más abajo no aparece.
2. **Modal propia «Informe del feed»** que se abre al terminar el escaneo. Su botón «Preparar lote» abre la `ChromeScanDialog` actual solo con lo importable (se reutiliza `apply_scan_result`, lote y flujo automático; no se duplica).
3. **Cuenta nueva (no está en la base):** solo informar y botones Guardar/Descartar candidata (misma lógica que «Posibles cuentas a seguir»). «Descargar todo» queda para el futuro escáner de nuevas cuentas.
4. **Historial:** cada informe se guarda en SQLite y se puede reabrir desde un menú (como los escaneos guardados).

## Datos nuevos
- Resultado `ig-feed-result/1` (versión nueva del esquema o campo opcional) con `seen[]`: `{kind: story|post|reel|ad, username, shortcode?, state, outcome, detail?}` en el orden en que se vieron.
- Veredictos de un post: `added` · `already_downloaded` (historial del lote / `media_index`) · `new_account` (+ `saved_candidate` | `known_candidate` | `over_limit`) · `uncontrolled` (en catálogo, no ENABLED / cuarentena / -Deleted / -Inactive) · `over_limit` (pendiente pero límite de posts lleno) · `ad`.
- Veredictos de una story: `downloaded` (n) · `no_new` · `seen_skipped` · `uncontrolled`.
- Cada veredicto lleva un texto de ayuda (locales `feed.report.*`): «esta cuenta no está en la base de datos; puedes guardarla como candidata…», «este post ya está descargado», etc.
- Tabla SQLite nueva para informes (cabecera + filas) con migración.

## Piezas a tocar (cuando se implemente)
- `userscript`: registrar cada item visto en `feedRegistrarPost` / fase de stories (núcleo puro + tests Node); incluir la bandeja montada (entradas no controladas y vistas).
- `chrome_scan/feed.py`: parseo de `seen[]`, almacenamiento, textos de veredicto.
- `gui/chrome_scan/feed_report_dialog.py` (+ menú «Informes del feed…»), locales es/en, `docs/manual-usuario.md`, `docs/tutorial-v5.md`, CHANGELOG, `MODULE.md`/`CLAUDE.md`.

## Ya hecho antes de este spike (sin commit, en el árbol de trabajo)
Bandeja perezosa, el límite de posts manda, `already_downloaded` en el resultado y botones visibles en `/robots.txt`. El informe completo lo sustituye y amplía.
