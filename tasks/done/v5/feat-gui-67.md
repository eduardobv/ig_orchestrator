# feat-gui-67 · Contrato `ig-newscan-result/1` y runner del userscript (v5.20.0)

## Objetivo
Fase 2 de `tasks/spikes/spike_new_accounts_scan.md`: el script escanea cuentas nuevas (solo lectura) y la app valida, guarda y verifica lo que devuelve.

## Resultado de la implementación
* Userscript 3.11.0: `newscan*` (núcleo puro + runner + botón **▶ Cuentas nuevas**), una cuenta por vez, navegación con carga completa, highlights con «Siguiente», tipado por media code, fecha del id mínimo.
* `newaccounts.py`: `parse_newscan_result`, `verify_account`, almacén SQLite (`chrome_newscan_runs/accounts`).
* `bridge.py` acepta `ig-newscan-job/1` / `ig-newscan-result/1`.
* Tests: `test_newscan_result.py` (Python), `test_pure_core.js` (Node).

## Qué no se hizo
* Ventana, verificación visible y lote: fases 3–4.
* No se probó el DOM real; los highlights con varias burbujas siguen sin probar (como dice el spike).
* Sin «Reanudar» propio: parar envía el parcial y se reescanea desde la GUI.
