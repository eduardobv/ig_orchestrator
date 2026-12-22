# feat-gui-76 · Chrome conecta solo y la cadena automática tolera fallos (v5.51.0)

## Objetivo
Quitar los dos pasos que impiden escanear sin supervisión: pegar el código de enlace y que una cuenta fallida pare la cadena.

## Resultado de la implementación
* `chrome_scan/launch.py`: abre `chrome.exe` (o el navegador por defecto) en `robots.txt#tm-bridge=puerto:token`.
* Script 3.12.0: lee el fragmento, lo borra de la dirección y conecta sin preguntar.
* Casillas recordadas y apagadas por defecto; aviso si no conecta en 60 s.

## Decisiones
* El código va en el fragmento de la URL, que no se envía a Instagram.
* Con enlace, un trabajo sin terminar se sustituye sin preguntar (su puente ya no existe).
* Un aborto del escaneo sigue parando la cadena.
* Solo el escaneo de cuentas; el del feed y el de cuentas nuevas conservan su ventana.

## Límites
* Sin probar en Chrome real.
* Al ejecutar el lote pueden salir los avisos habituales de la app, que esperan a una persona (se revisa en feat-gui-77).
