# feat-gui-63 · Escaneo del feed «Para ti», fase 5: «Posibles cuentas a seguir» (v5.16.0)

## Objetivo
Fase 5 de 5 de `tasks/spikes/spike_foryou_scan.md`: revisar las cuentas candidatas (lista, abrir en Chrome, Guardar, Descartar).

## Resultado de la implementación
* `gui/chrome_scan/candidates_dialog.py` (`CandidatesDialog`), menú *Catálogo > Posibles cuentas a seguir…* (`mixin._chrome_candidates_open`) y botón en la ventana *Escanear Para ti*.
* `feed.py`: `list_candidates`, `candidate_counts`, `set_candidate_status`, `CandidateAccount`.
* Tests: `tests/chrome_scan/test_feed_gui.py` (lógica y ventana con Tk real; raíz de Tk compartida por módulo).

## Decisiones
* Guardar = `APPROVED` (para el futuro «escáner de nuevas cuentas», que **no** es parte de esta serie); Descartar = `DISMISSED`; *Volver a pendiente* deshace ambas.
* El filtro por defecto es *Pendientes*; abrir en Chrome limita a 10 pestañas por acción.

## Qué no se hizo
* El «escáner de nuevas cuentas» que consumirá las `APPROVED` ni añadir una cuenta aprobada al catálogo.
* No se probó abrir Chrome de verdad ni el escaneo del feed con Instagram real (ver feat-gui-61 y 62).
