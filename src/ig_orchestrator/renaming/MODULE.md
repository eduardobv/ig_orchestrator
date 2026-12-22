# Módulo: `renaming`

Renombrado integrado de descargas (port de `ManualRenameFiles --newRename`). Sin Tk.

## Archivos

- `files.py` — expresiones regulares y listados (`os.listdir`, mismo orden que `sc2`), `ConsultItem`, `group_manual_files_by_prefix`.
- `timeline.py` — asignación de fechas e id de propietario (`TimelineContext(rng, now, forced_user_id, flag_new)`). **El orden de llamadas al generador aleatorio es el de `sc2`**.
- `planner.py` — `process_folder_tree` (recursivo por subcarpetas), `DiskConsultProvider` (referencia = ficheros de la carpeta de la cuenta en la biblioteca), `DryOps` / `RealOps`.
- `mover.py` — `move_renamed_folder` / `preview_move`: destino = carpeta padre de la cuenta en la biblioteca + nombre de la carpeta descargada; fusión sin sobrescribir (un choque cancela esa cuenta).
- `service.py` — `RenameService(conn).preview(job, seed=, now=)` y `.run(preview)`; guarda `rename_runs` / `rename_run_accounts`; registra cuentas nuevas en la app (y en lite si el espejo está activo); refresca contadores con el escáner (`ACCOUNT`).
- `consult.py` — `IndexConsultProvider` (referencia desde `media_index`), `write_through`, `verify_index`, `has_index`, `index_status`.
- `owner_id.py` — regla del Owner Id (solo dígitos 0-9) y mensaje de error.
- `settings.py` — `renaming.engine` (`integrated` | `legacy_sc2`), `renaming.preview`, `compat.lite.enabled`.

## Reglas heredadas de `sc2`

- Ficheros descargados `^\d{10,}\.(jpg|jpeg|mp4)$`; si el id ya está en la carpeta de referencia **de la misma subcarpeta** → `{id}_duplicated.ext` (se borra con *Eliminar duplicados*, solo nombres con `_duplicated` dentro de la carpeta procesada).
- Grupos por los 6 primeros dígitos; fechas por interpolación entre vecinos de la biblioteca; por encima del último fichero, entre su fecha y `startNowDate`; nombre `{fecha} {id}_{owner}_manual.ext` (con `(n)` si choca).
- **Renew (v4.17.0)**: `process_renew_tree` junta, por carpeta, los ficheros de la cuenta en la biblioteca con nombre solo-id y los descargados y los renombra como una cuenta nueva (primer post → `startNowDate`); los de la biblioteca se renombran en sitio (`FileAction.in_library`). Estado `RENEW` en `service.py` (`NewAccountSpec.renew`): exige cuenta registrada, carpeta accesible y Owner Id en el catálogo; guarda `start_init_date`.
- Cuenta nueva: fechas repartidas entre su fecha de inicio y `startNowDate`; el id de propietario viene del lote.
- Una subcarpeta que no existe en la biblioteca ya no se salta (como hacía `sc2`): desde v4.30.0 queda pendiente de una fecha de inicio elegida por el usuario.

## feat-run-42 (v4.29.0)

`AccountPlan.blockers` = motivos por los que no se renombraría (Owner Id inválido, sin fecha, `_unknown_manual`, errores, nada renombrable). `RenameJob.move_only_usernames`: aceptadas por el usuario → solo se mueven (el generador aleatorio sigue alineado con la vista previa). Sin aceptar → `SKIPPED`. `RenameJob.force_new`: cuentas declaradas nuevas se renombran como nuevas aunque estén registradas. Si el renombrado real da errores, la carpeta no se mueve.

## feat-run-43 (v4.30.0)

Por carpeta (cuenta, `reels`, `story`, `highlights`) del destino:
- **Caso 2** (hay ficheros con fecha en el nombre y también solo-id): los solo-id de la biblioteca se renombran **en sitio**, intercalados con los descargados por orden de media id (`DiskConsultProvider.raw_items`); solo avisa, no bloquea.
- **Casos 1 y 3** (ningún fichero con fecha, con o sin solo-id; o la subcarpeta no existe): la carpeta queda **pendiente** (`TreeResult.pending`, `PendingFolder`) con fecha sugerida (`suggest.py`: el media id lleva la hora de creación, `id >> 23` ms desde 2011-08-24; si no, la fecha del fichero). Con `RenameJob.folder_start_dates[{usuario}][{rel}]` la carpeta se trata como nueva desde esa fecha usando el Owner Id del catálogo (`FolderPolicy`).
- Salvaguarda: `leftover_id_files` — si tras renombrar quedan solo-id en lo descargado (`ID_ONLY_RE`: `{id}` con **cualquier** extensión, no solo las que renombra; v5.44.1) y el usuario no aceptó «solo mover», la cuenta no se mueve (`NEEDS_DECISION`).
- Mensajes con el nombre de la cuenta/subcarpeta en vez de `'.'`, y diagnóstico de por qué la referencia parece vacía (`DiskConsultProvider.diagnose`).

## Sin biblioteca (feat 10)

`RenameJob.reference`: `auto` (disco si la carpeta es accesible, si no índice), `index`, `disk`. Con la biblioteca no disponible la cuenta queda `RENAMED_PENDING_MOVE`
(`rename_run_accounts.resolved = 0`); `RenameService.move_pending()` las mueve y registra las cuentas nuevas. Una subcarpeta vacía sin estado en el índice se trata como ausente.

## Tests

`tests/renaming/test_parity_sc2.py` (se omite si `sc2` no está instalado), `test_service.py`, `test_settings_and_gui.py`.
