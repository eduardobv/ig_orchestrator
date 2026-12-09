# feat-gui-46 · Userscript: interruptor «Automatic» y panel reorganizado (v4.52.0)

## Objetivo
Separar en el panel del script los botones de descarga manual de los del escáner de jobs, con etiquetas cortas y colores legibles.

## Resultado de la implementación
* Interruptor «Automatic» (botonera A, arriba): activado = ▶ Escanear, 🔌 Conectar, ↻ Reanudar, 🛑 Parar y botonera B oculta; desactivado = botones manuales + B. Grupos con `hidden`, el visible siempre bajo el interruptor. Modo en localStorage; job en curso fuerza automático.
* Colores oscuros; el botón Conectar no tenía regla de fondo (causa de que no se leyera).
* `uiModoAutomatico` en el núcleo puro con test Node.

## Qué no se hizo / decisiones
* Se añadió **🛑 Parar** al grupo automático (en B estaba el único 🛑 y B se oculta).
* La botonera C (iconos flotantes sobre «Siguiente») no cambia de modo.
* Los textos de los botones manuales no se acortaron (solo los nuevos).
* No probado en Chrome real.
