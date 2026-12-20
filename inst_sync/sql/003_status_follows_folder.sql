-- feat-uc2-34 (v5.23.0): cada cuenta dentro de una carpeta de eliminadas (09.DELETED o "-Deleted") queda
-- Eliminada, y dentro de una de inactivas (05.INACTIVE o "-Inactive") queda Inactiva. No toca el disco.
-- Misma regla que AccountLifecycleService.align_statuses; el estado anterior queda en account_lifecycle.
-- Se puede ejecutar varias veces.
CREATE TEMP TABLE status_fix AS
SELECT a.id AS account_id,
       a.status_id,
       a.is_favorite,
       CASE
         WHEN a.rel_path LIKE COALESCE((SELECT NULLIF(TRIM(value), '') FROM app_settings
                                         WHERE key = 'library.deleted_folder_rel'), '09.DELETED') || '\%'
           OR a.rel_path LIKE '%-Deleted\%'
           OR a.rel_path LIKE '%-Delete\%' THEN 'DELETED'
         WHEN a.rel_path LIKE COALESCE((SELECT NULLIF(TRIM(value), '') FROM app_settings
                                         WHERE key = 'library.inactive_folder_rel'), '05.INACTIVE') || '\%'
           OR a.rel_path LIKE '%-Inactive\%'
           OR a.rel_path LIKE '%-Inactiva\%'
           OR a.rel_path LIKE '%-Inactivo\%' THEN 'INACTIVE'
       END AS target
  FROM catalog_accounts a
  JOIN catalog_account_statuses s ON s.id = a.status_id
 WHERE a.rel_path IS NOT NULL AND s.code <> 'DELETED';

DELETE FROM status_fix
 WHERE target IS NULL
    OR status_id = (SELECT id FROM catalog_account_statuses WHERE code = status_fix.target);

INSERT INTO account_lifecycle (op_group, account_id, kind, prev_status_id, prev_favorite, created_at)
SELECT NULL, account_id, CASE target WHEN 'DELETED' THEN 'LABEL' ELSE 'INACTIVATE' END,
       status_id, is_favorite, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')
  FROM status_fix;

UPDATE catalog_accounts
   SET status_id = (SELECT s.id FROM catalog_account_statuses s
                      JOIN status_fix f ON f.target = s.code WHERE f.account_id = catalog_accounts.id),
       is_favorite = CASE WHEN id IN (SELECT account_id FROM status_fix WHERE target = 'DELETED')
                          THEN 0 ELSE is_favorite END,
       deleted_at = CASE WHEN id IN (SELECT account_id FROM status_fix WHERE target = 'DELETED')
                         THEN strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now') ELSE NULL END,
       updated_at = strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')
 WHERE id IN (SELECT account_id FROM status_fix);

DROP TABLE status_fix;
