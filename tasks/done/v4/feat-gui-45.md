# feat-gui-45 · Escaneo desde Chrome, fase 4: verificar recientes (v4.51.0)

## Objetivo
Recuperar posts archivados y desarchivados después (quedan bajo el corte por media id y nunca se vuelven a ver).

## Resultado de la implementación
* Script v3.2.0: `jobEscanear` sigue hasta ver N no fijados por grid; `jobCalcularGaps` → `gaps`.
* GUI: acción «Verificar últimos 48 en Chrome…» en el menú de cuenta (preselecciona `recent_check`=48). Job (`known_recent_ids`) e importación (`recovered`) ya existían desde fases 1–2.
* Tests: Node (grid simulado) y pytest (gap en disco descartado).

## Qué no se hizo
* La acción suelta usa el corte real de la cuenta (no `cutoff=0` del prompt: con 0 todo sería «nuevo» y se escanearía hasta `max_pages`).
* No probado en Chrome real. Si el disco tiene posts ya borrados en Instagram, algunos del grid pueden aparecer como hueco; el importador los descarta contra `media_index`.
