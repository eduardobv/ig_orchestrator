# feat-gui-47 · Modos de velocidad del escaneo desde Chrome (v4.53.0)

## Objetivo
Elegir el ritmo del escaneo (Intenso/Medio/Moderado) desde el GUI, con rangos editables, sin configurar nada en Chrome.

## Resultado de la implementación
* `chrome_scan/speed.py` + pestaña *Configuración > Chrome* (rangos mín/máx por modo, modo por defecto, restaurar, confirmación antes de guardar) + selector «Velocidad» en el diálogo de preparar escaneo. El job lleva `speed_mode` y los rangos.
* Script v3.4.0: el enfriamiento de stories de «⚙ Story» no se aplica en jobs.

## Decisiones
* Opción «rangos editables»: cada modo es un rango aleatorio (mín–máx), no un valor fijo.
* No se añadió «Personalizado» en el diálogo: se edita en Configuración.
* Los valores de Intenso son una propuesta, no un mínimo probado sin límite de Instagram.
* No probado en Chrome real.
