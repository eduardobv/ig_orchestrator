-- v4.31.0: el lote descargas_2026_11_10_update212 (id 189 en inst1) se publico con 652 URLs sin descargar.
-- Se reabre su publicacion para poder completarlo y publicarlo entero. Acotado por package_id:
-- en cualquier otra instancia no coincide ninguna fila y no hace nada.
UPDATE exchange_publications
   SET status = 'FAILED',
       error = 'Reabierta a mano: lote publicado con URLs pendientes (v4.31.0)',
       updated_at = datetime('now')
 WHERE package_id = '8e01ffb704464f6c91067cca88af3eb9'
   AND status = 'PUBLISHED';
