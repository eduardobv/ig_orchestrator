# Módulo: media_viewer

Visor multimedia (feat-gui-70; borrado feat-uc2-35; descartados feat-uc2-36; «Mostrar solo» feat-gui-71; biblioteca feat-gui-72 y feat-gui-73; abrir desde la app feat-gui-74; borrado en la biblioteca feat-uc2-37; renombrar feat-uc2-45 y 46; convertir feat-uc2-47; mover ficheros feat-uc2-48). Los ficheros los cambian `file_ops.py` (nombres), `convert.py` (formato), `file_move.py` (carpeta) y `trash.py` con su subclase `library_trash.py` (solo ficheros de carpetas de cuenta, papelera `.trash\files`; las carpetas vacías y la ficha, por `FsOperationService` y `library/prune.py`, feat-uc2-38); en la base escribe `media_discarded` y, por `ui/reindex.py`, el índice y contadores de las cuentas tocadas.

| Fichero | Contenido |
|---|---|
| `files.py` | `Entry`, tipos, media id, fechas, `list_folder` (con *Ver todo junto*). Ignora residuales del sistema |
| `collect.py` | «Mostrar solo»: ficheros de un tipo (o todos) bajo unas carpetas, por cuenta (`origin`) |
| `content.py` | Hashes por etapas (tamaño, 64 KB, entero), con caché `data/media_hashes.sqlite` (feat-uc2-41); `forget_under` al mover carpetas |
| `duplicates.py` | Grupos por media id o por tamaño y extensión y cuál se queda; solo crea `Entry` para lo agrupado (feat-uc2-39). `review` comprueba en disco qué se puede borrar (feat-uc2-40) |
| `view.py` | Filtro, orden y formatos |
| `trash.py` | Borrar a la papelera, restaurar, vaciar, carpetas vacías y descartes (Descargas) |
| `library_move.py` | Crear carpetas y mover cuentas y carpetas, una o varias (feat-uc2-42, 43 y 44; soltar sobre el árbol, feat-gui-75) con `FsOperationService` + `account_lifecycle`: plan, ejecutar, deshacer y guardas (feat-uc2-42) |
| `library_trash.py` | Lo mismo en la biblioteca: papelera `.trash\files`, plan y vista previa; carpetas vacías y ficha con `library/prune.py` |
| `file_ops.py` | `FileRenamer`: renombrar uno o varios (patrón) con vista previa, avisos, diario propio (`.visor_ops`, `.trash\ops`) y deshacer (feat-uc2-45) |
| `convert.py` | Imagen a JPEG y vídeo a MP4: `produce` (en hilo, escribe en el diario) y `commit` (original a la papelera); deshacer (feat-uc2-47) |
| `file_move.py` | `FileMover`: mover ficheros dentro de un árbol; subcarpetas y carpetas vacías por `FsOperationService`; deshacer (feat-uc2-48) |
| `arrivals.py` | Descartados que vuelven a descargarse: a la papelera. Lo llaman el procesador de URLs, la GUI tras un resultado de Chrome y lo que se trae de otra instancia (`exchange/`, feat-uc4-9). Una marca recibida solo actúa en la carpeta de su cuenta (feat-uc4-10) |
| `tree.py` | Árbol de carpetas con contadores |
| `library.py` | Índice de la biblioteca desde el catálogo (con `deleted_at`): árbol, Favs / Inactivas / Deleted, filtro «Carpetas» y qué lee «Mostrar solo». Las agrupaciones son rutas ficticias `?nombre` |
| `texts.py` | Textos desde los `locales` de la GUI, sin importar Tk |
| `launch.py` | Dependencias y arranque del proceso (lo usa `gui/library/media_viewer_actions.py`) |
| `ui/` | PySide6: `window`, `center` (rejilla/detalles), `panels` (árbol, vista previa), `large`, `loading` (hilos, miniaturas), `collector` (recorrido por tandas y búsqueda de duplicados, en dos fases para el contenido), `reindex` (índice tras borrar), `trash_dialog`, `plan_dialog` (vista previa de operaciones de la biblioteca), `rename_dialog`, `rename_many_dialog`, `convert_dialog` (vista previa y progreso), `move_dialog`, `folder_picker` (destino de «Mover a…»), `dragdrop` (arrastrar carpetas sobre el árbol), `watch`, `style` |

Reglas:
* En Descargas escriben `TrashService` y `FileRenamer`; en la biblioteca, `LibraryTrash` y `FileRenamer` (ficheros) y `FsOperationService` (carpetas vacías y ficha). `window.writable` significa «es Descargas» (carpeta vigilada); la biblioteca no se vigila.
* Las operaciones de carpetas de la biblioteca (`library_move.py`) las ejecuta solo `FsOperationService`; el visor muestra la vista previa y guarda el paso de deshacer (`mv:`; los renombrados, `fr:`; las conversiones, `cv:`; los ficheros movidos, `mf:`). No se opera con la marca `.ig_biblioteca` ni con la biblioteca desconectada.
* Sin base de datos (sin catálogo) la biblioteca es de solo lectura (`window.library_trash is None`).
* Listas grandes: añadir con `EntryModel.append`, rejilla en lista por lotes (no `IconMode`) y claves de orden calculadas en el hilo que lee.
* Nada se sobrescribe ni se borra con recursión fuera de la papelera. Lo que se elimina para siempre es solo lo que tiene `manifest.json`.
* Los módulos fuera de `ui/` no importan Qt (se prueban sin PySide6).
* Ficheros: leer entero y cerrar; los vídeos se reproducen desde memoria. Así un lote puede moverlos.
* El disco no se lee en el hilo de la interfaz (`ui/loading.Loader`), salvo comprobar si una carpeta existe.
* `ig_orchestrator.gui` no se importa aquí: su `__init__` carga toda la app Tk.
