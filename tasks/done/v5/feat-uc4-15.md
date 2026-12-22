# feat-uc4-15 · El principal se entera de lo que la instancia ya bajó (v5.53.0)

## Objetivo
No descargar dos veces cuando `inst1` y PC1 escanean la misma cuenta antes de traer el paquete.

## Resultado de la implementación
* Fichero `downloaded_<inst>.json` (foto completa, 30 días), tabla `remote_downloaded` y filtro en `plan_import`.
* Casilla en la ventana del escaneo para incluirlo; aviso en la importación manual de resultados.

## Decisiones
* Fichero propio en vez del `scan_state_INST1.json` del spike: otro sentido y otro formato.
* No mueve el corte del PC.
* «Completado en 30 días» en vez de «completado y no importado»: la instancia no sabe qué importó el PC, y lo importado ya se filtra por otra vía.

## Límites
* No cubre stories ni el informe del feed (`check_posts` los da como pendientes; el lote sí los deja fuera).
* Sin probar con `inst1`.
