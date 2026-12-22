# feat-uc4-16 · La instancia no repite stories del principal (v5.54.0)

## Objetivo
Que `inst1` no vuelva a bajar las stories que PC1 ya tiene.

## Resultado de la implementación
* `known_story_ids` en `ig-scan-job/1`, desde `remote_scan_state`; script 3.13.0 las salta.
* PC1 reenvía el estado tras un escaneo o un lote.

## Límites
* Solo en el escaneo de cuentas; el feed *Para ti* de `inst1` no lo aplica.
* Depende de que PC1 haya enviado el estado después de bajarlas.
* Sin probar en Chrome real.
