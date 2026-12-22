# Módulo: chrome_scan

Puente entre la GUI y el script de Tampermonkey que escanea cuentas en Chrome (feat-gui-42). Sin Tk; la red es solo el puente loopback.

| Archivo | Qué hace |
|---|---|
| `job.py` | `plan_job` elige cuentas (ENABLED, sin `07.QUARANTINE`, con ficheros en disco), corte `max(kind 0/1)`, tope 1–50 (favoritas: 1–número de favoritas, `account_limit`, feat-gui-48); `JobPlan.to_dict` = `ig-scan-job/1`; `save_job_file` → `data/chrome_jobs/<job_id>.json` |
| `result.py` | `parse_result` valida `ig-scan-result/1` y el `job_id`; `plan_import` descarta lo ya en disco o ya completado en un lote y pliega carruseles; `build_draft` (stories siempre off, repetidas unidas); `save_owner_ids`; `suggest_batch_name` |

Reglas: **todos los media id son string** (superan 2^53); shortcode→id en base 64 (`A-Za-z0-9-_`). `result.py` importa `gui.draft` dentro de `build_draft` para evitar un import circular. Fase 2 (runner en el userscript): `userscript/` (feat-gui-43). Fases 3–4 (puente HTTP, verificar recientes): `tasks/spikes/prompts_chrome_batch_automation.md`.

| `bridge.py` | `ScanBridge`: puente HTTP local (127.0.0.1, token por job, eventos por cola; feat-gui-44). Con un `ig-feed-job/1` añade `POST /check` y valida el resultado del feed (feat-gui-60) |

| `speed.py` | Modos de velocidad Intenso/Medio/Moderado: carga/guarda rangos en `app_settings`, valida (feat-gui-47) |

| `stale_sync.py` | Sincroniza con el disco solo las cuentas con índice desfasado del diálogo y clasifica el resultado (feat-gui-49) |

| `store.py`, `schema.py` | Escaneos guardados (tablas `chrome_scan_*`): crear, runs, registrar cuentas/resultado, lote desde lo guardado, «escaneada recientemente» y sus ajustes (feat-gui-50) |

| `feed.py` | Escaneo del feed «Para ti» (feat-gui-59, fase 1): `ig-feed-job/1`/`ig-feed-result/1`, `check_posts`, `to_scan_result`, `save_candidates` (tabla `feed_candidate_accounts`), `load/save_feed_settings`, `feed_scan_plan` (feat-gui-62), `list_candidates`, `candidate_counts`, `set_candidate_status` (feat-gui-63), `candidate_hint(s)`, `RENAMED`/`origin` (feat-gui-65) |
| `newaccounts.py` | Escaneo de cuentas nuevas (feat-gui-66): `NewScanPlan`/`NewScanOptions`, `plan_from_candidates`, `to_dict` = `ig-newscan-job/1`, ruta por defecto (`chrome.newscan.path`), `save_newscan_job_file`; fase 2 (feat-gui-67): `parse_newscan_result`, `verify_account`, almacén `chrome_newscan_*`; fase 3 (feat-gui-68): `ScanRow`, `apply_account`, `summary_counts`, `plan_for_rows`, `edit_*`; fase 4 (feat-gui-69): `build_newscan_draft`, `batch_urls`, `suggest_newscan_batch_name` |
| `feed_report.py` | Informe del feed (feat-gui-64): veredictos de lo visto (`seen[]`), `save_report`/`list_reports`/`load_report`, `mark_unknown_accounts`, `report_counts` (tablas `feed_reports`, `feed_report_rows`) |

| `schedule.py` | Escaneo programado: horas, tanda (cuentas que llevan más sin escanear) y ajustes (feat-gui-77) |
| `launch.py` | Abrir Chrome con el código de enlace en la URL y las casillas recordadas (feat-gui-76) |
| `remote.py` | Instancias que no son `MAIN`: `remote_state` (lo recibido de la principal) y `advance_with_own_downloads` (feat-uc4-13) |

| `private_downloads.py` | URLs de cuentas privadas que bajó Chrome → COMPLETED con sus archivos al crear el lote; tabla `chrome_downloads` (feat-gui-51) |

Tras el escaneo, las cuentas `NOT_FOUND` se pueden marcar como eliminadas desde la GUI (feat-gui-54; `store.deleted_usernames`, disco en `library/account_lifecycle.py`).

Tests: `tests/chrome_scan/`.

Reparto GUI/script, contrato y reglas: `CLAUDE.md` de esta carpeta.
