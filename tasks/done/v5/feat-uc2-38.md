# feat-uc2-38 · Carpetas vacías y ficha en la biblioteca (v5.32.0)

Quinto y último feat de la fase **F2** de `tasks/spikes/spike_media_viewer_funcional.md` (apartado 3.4).

## Objetivo
Que depurar no deje carpetas vacías ni fichas sin nada detrás, con vista previa y deshacer.

## Resultado de la implementación
* `library/prune.py` planifica por cuenta; `FsOperationService` ejecuta, anota en `fs_operations`, deshace y recupera.
* La ficha borrada se guarda entera en el diario (con nombres anteriores e historial de ciclo de vida); el índice se reconstruye del disco.
* Restaurar un fichero de la papelera deshace la eliminación de su cuenta.

## Decisiones
* Ficha: se borra solo si la cuenta no está en ningún lote (decisión del usuario); en lotes se conserva con `rel_path` vacío y sin cambiar de estado.
* Con un lote sin terminar la carpeta no se toca.
* `tagged` y `.thumb.stogram` vacías cuentan como vacías: las crea 4K Stogram (≈40 % de las cuentas).
* Restaurar exige mismo número de ficha y mismo nombre.

## No hecho
* `accounts_lite` no se actualiza al borrar una ficha.
* Al restaurar ficheros, una subcarpeta que se quitó sin eliminar la cuenta vuelve solo si contenía ficheros.
* La app abierta no se refresca sola.
* No probado sobre `G:` real.
