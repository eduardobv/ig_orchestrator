# feat-run-40 · Ejecutar, Parar y Renombrar cuentas desde el clic derecho (v4.25.0)

## Objetivo
Trabajar cuenta a cuenta en un lote guardado, solo desde la instancia MAIN.

## Resultado de la implementación
* `run_continue --accounts` + `BatchOrchestratorConfig.only_account_ids` filtran pasadas, fase HTTP y ronda de reintentos.
* `batch_accounts.renamed_at` (migración aditiva, expuesta en la vista `accounts` y su trigger) marca la cuenta renombrada.
* `RenameJob.only_usernames` / `skip_usernames`; el renombrado del lote salta las renombradas.
* Mixin `AccountActionsMixin` (Ejecutar / Parar / Renombrar) y estado «Renombrada x/y».

## Decisiones (confirmadas con el usuario)
MAIN = instancia local con rol MAIN · una ejecución a la vez · Renombrar solo COMPLETADAS (selección mixta: avisa) · renombrada bloquea Ejecutar/Renombrar.

## No se hizo / límites
* Renombrar por cuenta requiere el motor integrado (no el script externo).
* Una cuenta con MOVE_CONFLICT/ERROR no se marca renombrada (se puede reintentar); PENDING_MOVE sí.
* Sin pausa de lote mientras corre una ejecución por cuenta: se usa Parar.
