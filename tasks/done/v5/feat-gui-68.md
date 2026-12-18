# feat-gui-68 · Ventana «Escaneo de cuentas nuevas» y verificación (v5.21.0)

## Objetivo
Fase 3 de `tasks/spikes/spike_new_accounts_scan.md`: ver lo que leyó el script, verificarlo y corregir a mano antes de crear el lote.

## Resultado de la implementación
* `newscan_dialog.py`: opciones, puente, tabla de verificación, edición a mano, reescanear, quitar.
* Lógica sin Tk en `newaccounts.py` (`ScanRow` y funciones de edición).
* Abre desde «Posibles cuentas a seguir»; sin entrada de menú nueva (no toca `menubar.py`).
* Decisión: la ruta de la fila (GUI) manda sobre la del script; un resultado parcial deja la cuenta en curso pendiente.
* Tests: `test_newscan_window.py`.

## Qué no se hizo
* «Crear lote» y marcar las candidatas como tratadas: fase 4.
* No se probó contra el script en Chrome real.
