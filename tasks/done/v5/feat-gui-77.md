# feat-gui-77 · Escaneo programado por tandas (v5.52.0)

## Objetivo
Que `inst1` escanee a horas fijas sin nadie delante.

## Resultado de la implementación
* Menú Escaneo ▸ Escaneo programado…: horas, cuentas por tanda, todas o favoritas, lanzar ahora.
* Tanda = cuentas activas que llevan más tiempo sin escanear (un intento fallido también cuenta), sin las escaneadas recientemente.
* Usa la ventana de escaneo con la cadena automática; no cambia las casillas guardadas.

## Decisiones
* Alcance como ajuste (la pregunta 4 del spike sigue sin respuesta).
* Hueco perdido: se espera 60 min y se descarta; no se acumulan tandas.
* Aborto del script o dos tandas sin Chrome: se desactiva.
* Sin elegir carpetas concretas.

## Límites
* Requiere la app abierta; no la arranca Windows.
* Sin probar en Chrome real ni en `inst1`.
