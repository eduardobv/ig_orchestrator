# feat-gui-48 · Escaneo de todas las favoritas sin tope de 50 (v5.1.0)

## Objetivo
Preparar el escaneo en Chrome de **todas** las cuentas favoritas sin seleccionarlas una a una y sin el límite de 50 cuentas por job.

## Resultado de la implementación
* La opción ya existía en el menú superior: *Catálogo > Preparar escaneo en Chrome (favoritos)…* (`plan_job(favorites=True)` busca sola las favoritas, con el catálogo en lista o árbol). Lo nuevo es el tope.
* `chrome_scan/job.py`: `FAVORITES_KIND`, `JobPlan.account_limit` (50, o el número de favoritas candidatas si `source_kind == "favorites"`), `JobOptions.clamped(limit)`; `plan_job(favorites=True)` deja `max_accounts` = número de favoritas.
* `gui/chrome_scan/mixin.py`: el diálogo usa `account_limit` como valor inicial y máximo del spinbox; etiqueta «Tope de cuentas (1–N)»; línea «Origen: todas las cuentas favoritas (N)…»; aviso propio si no hay favoritas escaneables (`chrome.none_favorites`).
* Userscript v3.5.0: `jobNormalizar` no recorta a 50 un job con `source.kind = 'favorites'`.
* Documentación: nuevo `docs/tutorial-v5.md` (tutorial de la serie v5: crear lotes desde Chrome + este feat).

## Decisiones
* Sin entrada nueva en el clic derecho del catálogo: el usuario lo descartó porque ya existe la opción del menú Catálogo.
* El tope se puede bajar (el campo empieza en N y no pasa de N).
* El script levanta el tope solo por `source.kind` (campo que el job ya llevaba): sin cambio de esquema.

## No hecho / limitaciones
* El puente sigue caducando a las 12 h; un job de favoritas más largo termina en el modal Copiar e importación manual (documentado).
* No probado en Chrome real ni con > 50 favoritas reales; sí con tests (Python y Node).
