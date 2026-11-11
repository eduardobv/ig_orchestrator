-- El guard de bot caido dejo en FAILED las cuentas del lote descargas_2026_11_10_update212 que aun tienen
-- URLs por descargar, y la modal de lotes solo lista lotes parados con cuentas PENDING/PROCESSING/PARTIAL/INCOMPLETE:
-- el lote desaparecia al reiniciar la app. Se pasan a PARTIAL solo esas cuentas (con alguna URL que no sea
-- COMPLETED ni FAILED_FINAL). Acotado por nombre de lote: en otra instancia no coincide ninguna fila.
UPDATE batch_accounts
   SET status_id = (SELECT id FROM batch_account_statuses WHERE code = 'PARTIAL'),
       updated_at = datetime('now')
 WHERE status_id = (SELECT id FROM batch_account_statuses WHERE code = 'FAILED')
   AND batch_id = (SELECT id FROM batches WHERE name = 'descargas_2026_11_10_update212')
   AND EXISTS (
         SELECT 1
           FROM batch_urls u
           JOIN batch_url_statuses s ON s.id = u.status_id
          WHERE u.batch_account_id = batch_accounts.id
            AND s.code NOT IN ('COMPLETED', 'FAILED_FINAL')
       );
