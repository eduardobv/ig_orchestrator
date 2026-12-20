# orchestration — orden, reintentos y ajustes de ejecución

## Orden de procesamiento del lote (`processing.stories_first`, v4.3.0)

1. **Barrida de stories:** todas las cuentas con stories pendientes; primero las de *prioridad* (rango 1, 2…), después por orden de alta en el lote. Cuentas solo-stories primero; las mixtas quedan `INCOMPLETE` hasta la barrida 2.
2. **Barrida de posts/reels/highlights:** de la cuenta con menos URLs pendientes a la que más; empate → más reels; empate → menos posts; empate → cuenta ya existente antes que nueva; empate → orden del lote. Al terminar → `COMPLETED`.

Modo legado (`stories_first` apagado): cuenta entera y siguiente.

## Reintentos

- No son inmediatos mientras queden URLs nuevas. Cola global al final del lote (`run.retry.global_queue`, v4.9.0), ordenada por `next_retry_at`. Stories generadas primero, URLs manuales después.
- Backoff por defecto: 90, 180, 360, 720, 900 s. Tras `MAX_RETRIES` → `FAILED_FINAL`.
- `STORY`: máximo **2 reintentos** (si `MAX_RETRIES` es menor, manda el menor).
- `NO_BOT_RESPONSE`: máximo 3 (`run.retry.no_response_max`).
- `Media not found or unavailable`: máximo 3 aunque `MAX_RETRIES > 1`, y solo si el post sigue existiendo. Antes de reintentar se consulta la página pública del post (sin login, `post_availability.py`): `PolarisErrorRoot` + `httpErrorPage` = ya no existe → `FAILED_FINAL` tipo `MEDIA_REMOVED`; página normal (`og:title`) o indeterminado (muro de login, 429, red caída) → se reintenta. Solo posts/reels.

### Errores definitivos (no reintentar)

```
We're sorry, we couldn't find that.
Stories for {username} not found          # se detecta por patrón: {username} cambia
We can't get stories from a private account (instagram limit)
```

En respuestas mixtas se conservan todos los videos y fotos; un documento sin nombre no invalida fotos sin nombre.

### Errores reintentables

```
The service is overloaded, please try again later.
geoblock_required
Media not found or unavailable
NO_BOT_RESPONSE                           # sin mensaje ni archivo antes del timeout
```

## Ajustes de ejecución (`run.*`, v4.7.0)

Viven en `app_settings`, editables en *Configuración > Ejecución*; precedencia GUI > `.env` > defecto (`run_settings.py`). **Una opción nueva de la descarga debe añadirse a `RUN_SETTING_SPECS` y a los locales** (`gui/locales`).

## Pausa entre URLs y bot mudo (v4.16.0)

`run.bot.between_urls_seconds` (2 s) espacia los envíos. Tras una URL sin respuesta, la siguiente espera `run.bot.stall_probe_delay_seconds` (10 s); si tampoco responde, modo espera sin enviar más (barra de estado de la GUI, marcador `[GUI_BOT_STATUS]`) hasta que el bot conteste, y se recogen las dos respuestas (`BotConversationResult.late_results`, atribución por `reply_to`). `run.bot.stall_enabled` lo desactiva. Código: `url_job_processor.py` y `telegram/bot_conversation_service.py`.

## Respaldo HTTP y bot caído (v4.20.0)

`AccountOrchestrator` y `BatchOrchestrator` reciben `fallback=` (el coordinador de `http_fallback/`, duck-typed para evitar ciclos). Tras cada intento del pase principal llaman a `after_attempt`; si pide aparcar la cuenta, el bucle de la cuenta se corta. `BatchOrchestrator._process_http_phase` (antes de la ronda de reintentos) corre el modo final. Con HTTP o bot caído activos, `cli/main.py` apaga el modo espera sin límite de v4.16.0. Detalle: `http_fallback/CLAUDE.md`. Ajustes `run.http.*`, `run.night.*`, `run.botdown.*`, `run.httpsession.*` (tipos nuevos `text`, `secret`, `list`, `time` en `RunSettingSpec`).

## Run solo HTTP (v5.40.1, feat-run-45)

`run_continue --http-only` reutiliza `BatchOrchestrator`/`AccountOrchestrator` con un coordinador `http_only`: no hay pasada de stories, las stories/highlights se saltan y las cuentas con todas sus URLs completadas se cierran (`_finalize_idle_accounts`). Detalle: `http_fallback/CLAUDE.md`.

## Resultado por URL y parada por fallos seguidos (v4.40.0, feat-gui-37)

`AccountOrchestratorConfig.url_result_callback(account, job, is_retry)` se llama tras cada intento (pase principal y reintentos); el CLI lo imprime como `[GUI_URL_RESULT] usuario: OK|FAIL <error> [retry]` bajo `IG_ORCHESTRATOR_GUI_PROGRESS=1`. `stop_after_failures` (CLI `run_continue --stop-after-failures N`, 0 = nunca) corta la ejecución tras N intentos fallidos **seguidos** (un `COMPLETED` reinicia la cuenta): `AccountOrchestrator.stopped_by_failures`; `BatchOrchestrator` entonces no sigue con más cuentas, ni fase HTTP ni ronda de reintentos, y el CLI imprime `[GUI_RUN_STOP] N`. Lo usa «Completar por bot…» de la GUI (`gui/batch_accounts/bot_complete_actions.py`, `gui/batches/bot_complete.py`).

## Descartados que vuelven (v5.26.0, feat-uc2-36)

`UrlJobProcessorConfig.arrival_filter` recibe los ficheros ya movidos; `media_viewer/arrivals.py` manda a la papelera los descartados. La URL queda `COMPLETED`.

## Post-proceso

`post_processing.py` (`POST_PROCESS_ENABLED`); al final del lote real se limpian `telegram_media*` en la raíz y `*_1.mp4` duplicados en `reels\` (`filesystem/batch_cleanup.py`).

## Cuarentena (v4.46.0, feat-uc2-33)

`AccountOrchestrator(quarantine=)` recibe `quarantine/guard.py`: `before_account` (cuentas con más de N URLs, o ya en cuarentena) y `after_attempt` (errores seguidos), antes que el respaldo HTTP. Una cuenta `QUARANTINED` no se sigue procesando y sus URLs no cuentan en el estado final del lote. Ajustes `run.quarantine.*`.
