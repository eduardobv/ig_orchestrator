# gui

@MODULE.md

- **No abrir `gui/app.py`** (es un shim); la clase vive en `gui/shell/app.py`. Leer antes `docs/modularizacion_v2.md`.
- Cada subpaquete tiene su `MODULE.md`; léelo antes de tocarlo. No introducir event-bus: los paneles hablan por atributos de `InstagramOrchestratorApp`.
- **Todo menú, menú contextual, modal, botón o ajuste nuevo/cambiado/eliminado** exige actualizar `docs/manual-usuario.md` (qué hace y qué abre) y los textos en `gui/locales`.
- **Organización de menús (obligatorio para todo feat/fix con opciones nuevas):** antes de añadir una opción, decide su sitio por tema y colócala ahí; si no encaja, crea un menú o submenú nuevo (con textos en `gui/shared/locales` es y en). No la dejes suelta al final de un menú ni dupliques el criterio.
  - Barra (`gui/chrome/menubar.py`): **Archivo** (lotes, importar, salir) · **Edición** (editor del lote) · **Ver** · **Lote** (ejecución y seguimiento; submenús *Renombrar ▸* e *Intercambio y almacén ▸*) · **Catálogo** (cuenta seleccionada: abrir, ficha, marcas, estado; *Cuentas eliminadas de Instagram ▸*) · **Escaneo** (disco, Chrome, feed «Para ti») · **Biblioteca** (auditoría, índice, ids repetidos, importar, operaciones de disco, papelera) · **Configuración** · **Ayuda**.
  - Límite: ~9 opciones directas por menú; más que eso se agrupa en submenú ▸ y se separa por temas con líneas. Test guardián: `tests/gui/test_menu_structure.py` (actualízalo si cambia la barra).
  - Visor multimedia: las entradas *Ver en el visor* van en *Carpeta ▸* (cuentas) y *Ver / copiar ▸* (carpetas); lógica en `library/media_viewer_actions.py`. Clic derecho del catálogo (`catalog/panel.py`): *Abrir*, *Ficha*, submenús *Marcas ▸ / Estado ▸ / Carpeta ▸ / Escaneo ▸*, y lo destructivo aparte al final. Clic derecho de cuentas del lote (`batch_accounts/panel.py`): acciones sueltas + *Completar cuenta ▸ / Sacar del lote ▸ / Ver URLs ▸ / Cuarentena ▸*. Las entradas de estos menús se registran por clave (`_batch_menu_entries`, `_catalog_move_menu_entry`), no se buscan por texto, porque viven en submenús.
  - Documenta el lugar elegido en `docs/manual-usuario.md` (§3 tabla «Quiero… → menú», §5, §6).
- El disco y la red nunca se tocan en el hilo de Tk (hilos de trabajo con su propia conexión SQLite).
- No escribir en SQLite v1 desde la GUI.

## Reglas por área

- **Lotes** (`gui/batches/`): *Reiniciar desde cero…* (`restart.py`, menú Lote y botón/clic derecho **Reiniciar…** del modal de lotes, cualquier estado salvo GUARDADO; v4.11.0–v4.12.1; no toca archivos, solo la base de la GUI). *Sacar completadas…* (`extract.py`, v4.22.0: de un lote PARTIAL a un lote nuevo POR RENOMBRAR; las incompletas se quedan). *Cargar* (v4.22.0) abre un lote activo en la ventana principal sin ejecutarlo. *Informe de ejecución…* (`execution_report.py`, menú Lote y clic derecho del modal de lotes; v4.10.0).
- **Cuentas del lote (clic derecho)**: *Completar por bot…* (`batch_accounts/bot_complete_actions.py`, servicio `batches/bot_complete.py`, v4.40.0): reabre URLs `FAILED_FINAL`, lanza `run_continue --accounts` con `--stop-after-failures`, estado por URL en la barra (`[GUI_URL_RESULT]`) y cierre con `finish_bot_completion` (lo no alcanzado vuelve a `FAILED_FINAL`). Vale en cualquier instancia; *Ejecutar/Renombrar* siguen siendo solo MAIN. *Parar ejecución cuenta* cubre bot y HTTP.
- **Agregar a la publicación** (v4.41.0, `exchange/publish_dialog._offer_publish_update`): tras *Completar por bot/http* en un WORKER con el lote ya publicado, pregunta y actualiza el mismo package (`exchange/publish_update.py`); el pull de MAIN muestra «Actualizado (rev N)».
- **Estado de cuentas**: ver `account_status/CLAUDE.md`.
- **Ajustes de ejecución** (*Configuración > Ejecución*): ver `orchestration/CLAUDE.md`.
