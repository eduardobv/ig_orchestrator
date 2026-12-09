# feat-uc4-8 · No publicar solo lotes con muchas URLs pendientes (v4.31.0)

## Objetivo
Evitar que la auto-publicación de una instancia WORKER suba un lote a medias (caso `descargas_2026_11_10_update212`: 652 URLs pendientes tras caer el bot y agotarse el HTTP) y reabrir ese lote.

## Qué se hizo
* Regla `pendientes ≤ exchange.auto_publish_max_pending` (def. 10) en la auto-publicación; pendiente = no `COMPLETED` ni `FAILED_FINAL`.
* Avisos en consola/estado, columna y confirmación en *Publicar descargas…*, aviso en el pull, ajuste en *Instancias*.
* SQL `001_reopen_publication_update212.sql` + entrada en `inst_sync/CAMBIOS.md`.

## Qué no se hizo
* Función «despublicar» (decidido con el usuario: SQL puntual).
* Cambiar el código de salida del guard de bot caído ni el estado `FAILED` de cuentas con pendientes.

## Resultado de la implementación
Ver `CHANGELOG.md` v4.31.0. Decisiones del usuario: umbral 10, suma de pendientes del lote, aviso en el pull, feat nuevo.
