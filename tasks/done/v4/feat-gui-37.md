# feat-gui-37 · Completar por bot, Parar ejecución cuenta y estado por URL (v4.40.0)

## Objetivo
Poder reintentar por bot las URLs fallidas de una cuenta (p. ej. «Media not found») desde el clic derecho, ver en la barra de estado cómo va (ok / media not found / otros) y poder pararlo, tanto el bot como el HTTP manual. Funciona en MAIN y en WORKER.

## Resultado de la implementación
* `orchestration/account_orchestrator.py`: `url_result_callback`, `stop_after_failures`, `stopped_by_failures`, `_record_attempt` (pase principal y reintentos). `orchestration/batch_orchestrator.py`: con la parada activa no sigue con más cuentas, ni fase HTTP ni ronda de reintentos.
* `cli/main.py`: `run_continue --stop-after-failures N`, líneas `[GUI_URL_RESULT]` y `[GUI_RUN_STOP]`. `gui/run/process_runner.py`: `build_run_continue_command(stop_after_failures=)`.
* `gui/batches/bot_complete.py`: `list_failed_candidates`, `reset_failed_urls` (FAILED_FINAL → PENDING, cuenta PARTIAL, lote PARTIAL), `finish_bot_completion` (lo no alcanzado vuelve a FAILED_FINAL; cuenta renombrada con descargas nuevas vuelve a *Por renombrar*), `mark_account_needs_rename`.
* `gui/batch_accounts/bot_complete_actions.py`: modal, arranque, contadores en la barra y cierre. `account_actions.py`: estado `bot_complete` (cualquier instancia) y *Parar ejecución cuenta* también para el HTTP manual (activa el `_complete_http_cancel` que antes nadie activaba). `problem_urls.py`: tras un *Completar por http…* con descargas, la cuenta renombrada vuelve a *Por renombrar*.
* `gui/run/controller.py`: `_start_batch(stop_after_failures=)`, lectura de las líneas nuevas y cierre al terminar el proceso.
* Textos `botc.*` y `acct.stop.http_requested` (es/en); `acct.menu.stop` ahora «Parar ejecución cuenta».

## No se hizo
* Los contadores de la barra son por intento (incluye reintentos), no por URL distinta.
* No se publica nada tras completar: agregar lo descargado al paquete ya publicado es el bloque C del plan.
* Sin probar contra Telegram ni Instagram reales; sí con orquestador simulado, SQLite temporal y Tk de prueba.
