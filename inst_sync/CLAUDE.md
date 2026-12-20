# inst_sync (v4.18.x, feat-uc4-7)

@README.md

**Qué es `inst1`:** servidor tipo «nube» que ejecuta lotes/procesos con el PC apagado o sin supervisión; **no tiene `G:`** (solo PC1). Meta a largo plazo: escanear y descargar también en `inst1` y traer a PC1 los archivos y lotes para visualizarlos y eliminar lo que sobre antes de renombrarlos o tratarlos.

Lógica en `sync.py`. **Si un feat necesita un paso manual en las instancias, añade una entrada a `CAMBIOS.md`; un cambio de datos va en `sql/NNN_nombre.sql`.**
