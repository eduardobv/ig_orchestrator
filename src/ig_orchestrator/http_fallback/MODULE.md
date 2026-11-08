# Módulo: http_fallback

| Quiero cambiar… | Archivo |
|---|---|
| Petición a Instagram, extracción de archivos, errores | `client.py` |
| Reglas (aparcar cuenta, modo final, bot caído, 401/403/429) | `coordinator.py` |
| Franja nocturna, pausa con variación | `schedule.py` |
| URL de prueba del bot | `probe.py` |
| Estado del bot UP/SUSPECT/DOWN | `bot_health.py` |
| Descarga manual desde la modal y «Probar sesión» | `manual.py` |
| Qué URLs se bajaron por HTTP | `store.py` |
| Valores por defecto de los ajustes | `config.py` y `orchestration/run_settings.py` |
