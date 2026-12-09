# renaming

@MODULE.md

Reglas rápidas:
- **Regla de renombrado (v4.30.0):** ningún archivo descargado que solo tenga media id (`{id}.ext`) pasa al destino (`G:`/almacén) sin que el usuario lo haya aceptado o permitido. La app ofrece modales (fecha de inicio por carpeta, «solo mover» con confirmación) para decidir; si no hay decisión, la carpeta no se mueve (`NEEDS_DECISION`).
- **El orden de llamadas al generador aleatorio es el de `sc2`** y vista previa = ejecución (misma semilla y reloj); no reordenar.
- **Renew (v4.17.0)**: casilla del editor (`AccountDraft.is_renew`) que pide solo la fecha del primer post. `planner.process_renew_tree` une los ficheros solo-id de `G:` con los descargados y los renombra como cuenta nueva (los de `G:` **en sitio**, irreversible: probar con copias); ignora cualquier otro nombre. Estado `RENEW`; necesita `G:` accesible y el Owner Id del catálogo. Sin columna nueva: se infiere de `rename_start_init_date`.
- Sin `G:` el renombrado sigue con el índice (`media_index`) y la cuenta queda `RENAMED_PENDING_MOVE`.
