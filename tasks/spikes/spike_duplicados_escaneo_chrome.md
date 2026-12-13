# Spike: ¿por qué hay duplicados en cada escaneo de Chrome?

Fecha: 2026-12-13. Lote analizado: 398 (`Chrome_2026-12-13_favorites`). El análisis fue de solo lectura.

## Resultado
No es percepción. El renombrado 276 de ese lote marcó **69 archivos duplicados** (de 173 bajados por el bot).
Los 69 salen de **14 publicaciones de 80** que ya se habían descargado en lotes anteriores.
La biblioteca no se ensucia (se detectan por media id y se borran): se pierde tiempo y uso del bot.

Publicaciones repetidas en lotes Chrome recientes (URL ya `COMPLETED` antes): 383: 17/141, 386: 12/78,
391: 12/72, 392: 10/56, 395: 10/283, 396: 10/53, 398: 15/80. Escanear más a menudo no lo reduce.

## Causas
1. **Fijados antiguos (casi todo).** El script incluye en `urls` todos los fijados (id <= corte se presume
   fijado) y deja el filtro a `plan_import`. Algunos se han bajado 5 veces (lotes 375, 377, 386, 392, 398).
2. **La ventana de carrusel se queda corta.** En disco están los ids de las diapositivas, no el del post.
   `result.on_disk` acepta un post si hay un post/reel hasta **180 s** por debajo de su id
   (`CAROUSEL_WINDOW_SECONDS`). En este lote los huecos fueron de 235 s a 40.921 s (11 h).
   En 16.661 publicaciones de los logs: > 60 s 7,5 %, > 180 s 3,9 %, > 1 h 1,9 %, > 1 día 1,2 %.
3. **El corte es un id de diapositiva.** El corte es `max(media_id)` del disco, menor que el id de su propio
   post, así que el último carrusel vuelve a parecer nuevo; si además supera 180 s se re-descarga hasta que
   haya una publicación más nueva (`theoliviabaileyy`, `Dg0BnnOn6ve`, 6 archivos, 235-250 s).
4. **Índice de disco incompleto (secundario).** En 3 de 68 favoritas hay archivos en `G:` que no están en
   `media_index`: `jadepixelxo` posts (613 archivos en la carpeta, índice 243, origen `accounts_complete`,
   370 ids sin indexar), `ella_valerius1` reels (150), `salahova` (6). Por qué el escáner no los releyó: sin
   investigar.

`recent_check` estaba en 0: los huecos (`gaps`) no intervienen.

## Solución propuesta (punto 1 aplicado en v5.7.1; el 2 es un paso manual)
1. En `plan_import`, saltar la URL cuyo shortcode ya esté `COMPLETED` en `batch_urls` de la **misma cuenta**
   (`catalog_account_id`, comparando shortcode para que `/p/` y `/reel/` coincidan) y contarla como
   «ya en disco». No requiere tabla nueva ni relleno de datos. En el lote 398 habría evitado las 14
   publicaciones (69 archivos). No depende de fechas ni del índice.
   - Contrapartida: si esos archivos se borraron o perdieron, el escaneo no los volverá a pedir (hay que
     añadir la URL a mano). En el lote 398 `annakonda_fit` `Dc11asvNCWL` (lote 34) no salió como duplicado:
     posiblemente no estaba en disco.
   - Para publicaciones bajadas fuera de la app no hay historial: se bajan una vez y quedan registradas.
2. Sincronizar las 3 cuentas: *Sincronizar con el disco ▸ Verificar cuenta seleccionada*.

**Descartado:** ampliar la ventana. No alcanza los huecos de horas y marcaría como ya descargadas
publicaciones nuevas cercanas a otra (se perderían).
