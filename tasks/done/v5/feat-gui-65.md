# feat-gui-65 · Posibles cuentas a seguir: «Renombrada» y avisos de cuentas que no son nuevas (v5.18.0)

## Objetivo
Cuentas «nuevas» del feed que no lo eran: renombradas, o presentes en la app como borradas/inactivas/en cuarentena (caso `linadiaaa`).

## Resultado de la implementación
* Estado `RENAMED` + botón en *Posibles cuentas a seguir* y en el *Informe del feed*; columna *Aviso*; filtro del informe *En la app sin controlar*.
* `save_report` crea candidatas `origin=CATALOG` para cuentas del catálogo no controladas vistas en el feed (aviso ⚠ de posible reactivación).
* `feed.candidate_hint`: catálogo en cualquier estado, nombre anterior (`account_usernames`), post de ejemplo en `media_index`, nombre parecido (`difflib`).
* Migración de `feed_candidate_accounts` (CHECK + `origin`).
* Tests: `test_feed_report.py` (3 nuevos), `test_feed_gui.py` (conteos).

## Qué no se hizo
* Comparar el owner id: no viene en el DOM del feed; exigiría una petición HTTP a Instagram (el usuario pidió no hacerla).
* «Renombrada» no registra el nuevo nombre en `account_usernames` ni actualiza la cuenta; solo la saca de la lista.
* No se probó con Instagram real ni a mano con Tk.
