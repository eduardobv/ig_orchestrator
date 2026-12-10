# feat-gui-50 · Tabla de cuentas en «Preparar escaneo en Chrome», escaneos guardados y cuentas escaneadas recientemente (v5.3.0)

## Objetivo
* En la modal *Preparar escaneo en Chrome* una tabla (como la de *Estado de las cuentas*) con todas las cuentas: usuario, estado del escaneo, hecha, stories, URLs post y URLs reels nuevas (más columnas útiles). La tabla se actualiza al final o al parar desde Chrome, no con cada cuenta. Fallos, progreso y éxito se ven en la modal, no en alerts.
* Escaneos con tabla propia en la base: parar, crear el lote con lo escaneado, reabrir el escaneo y continuar con las restantes.
* Carpeta contenedora: la modal lista todas las cuentas implicadas y marca por defecto el máximo permitido; se pueden elegir otras.
* Preparar el escaneo de cuentas sueltas seleccionadas en lista o en árbol (1, 2, 10, 20 o más).
* Saber qué cuentas se escanearon en las últimas 12 h: no se marcan por defecto, texto azul en el catálogo (fondo de «en lote» si además están en el lote) y todo configurable en *Configuración*.

## Resultado de la implementación
* **Base (`chrome_scan/schema.py`, registrado en `db/gui_migrations.py`):** `chrome_scan_jobs`, `chrome_scan_job_accounts`, `chrome_scan_runs` (aditivas).
* **`chrome_scan/store.py` (sin Tk):** `create_scan_job`, `add_candidates`, `start_run` (un *run* por envío, id `<job_id>` / `<job_id>-rN` con su fichero de job), `save_selection`, `record_account` (cuenta a cuenta, con URLs post/reel nuevas ya filtradas contra `media_index`, en disco, stories), `record_result`, `finish_run`, `list_scan_jobs`, `load_rows`, `delete_scan_job`, `stored_scan` + `mark_batch` (lote desde lo guardado, solo cuentas sin lote), `last_scans`, `recently_scanned`, `default_selection`, ajustes `chrome.scanned_highlight`, `chrome.scanned_hours` (12), `ui.color_scanned_fg` (`#1565c0`) y `highlighted_usernames`.
* **`chrome_scan/job.py`:** `JobPlan.chosen` (selección explícita; `selected`/`left_out`/`max_accounts` del job salen de ella).
* **`chrome_scan/result.py`:** `stories_skipped`, `parse_account`, `is_interrupted`; `plan_import` deja la cuenta interrumpida por 🛑/aborto como pendiente (antes salía como `ERROR` rechazada).
* **`gui/chrome_scan/scan_dialog.py` (nuevo, `ChromeScanDialog`):** ventana redimensionable con resumen, opciones, selección (*Marcar las primeras N* saltando recientes, marcar/desmarcar seleccionadas, ninguna, contador y tope), aviso y sincronización de desfasadas (feat-gui-49, portado), tabla ordenable con casillas, zona de estado con colores, barra de progreso y código de enlace del puente en la misma ventana (desaparece *Esperando a Chrome*), recuadro *Lote con lo escaneado* (nombre, guardar owner ids, Crear lote, Abrir lote), *Continuar con las marcadas* en un escaneo reabierto. Sin messagebox durante el escaneo.
* **`gui/chrome_scan/table.py` (nuevo, sin Tk):** filas (`build_rows`, `row_values`, `row_tags`, `summary_counts`).
* **`gui/chrome_scan/mixin.py`:** abre la nueva ventana, *Catálogo > Escaneos de Chrome guardados…* (lista, abrir, borrar), reabrir con cortes recalculados; *Importar resultado de Chrome…* también registra el resultado y el lote en su escaneo. Se eliminan la ventana del puente y la importación con alerts.
* **Catálogo:** la lista admite selección múltiple (Ctrl/Mayús; el clic derecho conserva la selección); `_selected_catalog_usernames` devuelve todas. Texto en el color de «escaneada» (lista y árbol, tag `scanned`) salvo cuentas privadas.
* **Configuración > Chrome:** recuadro *Cuentas escaneadas recientemente* (resaltar, horas 0–720, color con selector; *Restaurar* lo repone).
* **Userscript v3.6.0:** `bridgeProgreso` incluye `account`; 🛑 con puente envía el parcial por `/result` y deja el job en `fin` si el GUI lo recibe.

## Decisiones
* Cada cuenta se guarda en la base en cuanto llega (progreso del puente), aunque la tabla solo se redibuja al final o al parar: así *Detener el puente* o una caída no pierden lo escaneado.
* Continuar = un *run* nuevo con id propio y fichero de job (un resultado pegado a mano encuentra su escaneo); el corte se recalcula al reabrir.
* «Escaneada recientemente» cuenta cualquier estado procesado salvo `ERROR` (y `PENDING`); un fallo de red no marca la cuenta.
* *Pedir confirmación antes de guardar el lote* sigue: con ella se revisa y se pulsa *Crear lote*; sin ella el lote se crea solo al recibir el resultado. La pregunta de owner ids pasa a casilla.
* El tope de 50 (favoritas: su número) se mantiene: no deja marcar más.
* «Escaneada y en lote»: fondo de «en lote» del lote cargado (color existente) + texto azul, como pidió el usuario; en la tabla, la columna *Lote* y el mismo fondo.

## No hecho / limitaciones
* **No probado en Chrome real** ni con `G:` real: probado con base temporal, el puente real por HTTP local y la ventana Tk real (test y captura).
* La ventana no puede pedir a Chrome que pare: *Detener el puente* cierra el servidor (lo guardado se conserva, la cuenta en curso no); para entregarla, parar desde Chrome.
* Las claves antiguas del diálogo (`chrome.cap`, `chrome.bridge_title`…) quedan en los locales sin uso.
