# Módulo: `quarantine` (feat-uc2-33)

Cuentas que dejan de estar disponibles: se apartan sin perder URLs, datos ni ficheros. Sin Tk. Requiere la base de la GUI (v2).

| Archivo | Qué hace |
|---|---|
| `schema.py` | Estado `QUARANTINED`, error interno `ACCOUNT_QUARANTINED` y tablas `quarantine_entries/urls/events` (aditivo; lo llama `db/gui_migrations`). |
| `verify.py` | `verify_account` → `EXISTS` / `MISSING` / `DOUBTFUL`; `MISSING` solo si la cuenta de control responde. |
| `service.py` | `QuarantineService`: altas (`quarantine_batch_account`, `quarantine_catalog_account`), URLs, comprobaciones, historial, continuación y cierre. |
| `disk.py` | `QuarantineDisk`: mover a `07.Quarantine\<cuenta>` (o carpeta vacía), devolver a la carpeta de trabajo, sacar, eliminar a la papelera, seguir un cambio de username. |
| `guard.py` | `QuarantinePolicy` / `QuarantineGuard`: `before_account` y `after_attempt` que usa `AccountOrchestrator`. |
| `actions.py` | Continuar descarga, renombrado selectivo, paso previo y posterior al renombrado de un lote, cambio de username. |
| `exchange.py` | Sección `quarantine` del package: exportar, importar, entregar a MAIN (`HANDED_OVER`). |

Interfaz: `gui/quarantine/`. Tests: `tests/quarantine/test_quarantine.py`.
