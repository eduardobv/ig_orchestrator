# Módulo: `gui/quarantine` (feat-uc2-33)

| Archivo | Qué hace |
|---|---|
| `mixin.py` | `QuarantineMixin`: nodo `07.QUARANTINE` y sus menús, alta manual (lote, catálogo, estado de cuentas), acciones, bloqueo del editor y paso previo/posterior al renombrado. Red y disco en `_quarantine_task` (hilo con conexión propia). |
| `dialogs.py` | Ventana de información, *Continuar descarga* y selector de cuenta para *Unificar*. |
| `text.py` | Textos del árbol y de la ficha (sin Tk). |

Enganches fuera del paquete: `catalog/panel.py`, `batch_accounts/`, `editor/panel.py`, `run/rename.py` e `integrated_rename.py` (`source_folder`, `quarantine_plan`, `QuarantineRenameScope`), `library/account_status_dialog.py`. Textos: claves `quar.*`.
