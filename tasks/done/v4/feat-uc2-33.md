# feat-uc2-33 · Cuarentena de cuentas (v4.46.0)

## Objetivo
Cuando una cuenta deja de estar disponible (bloqueada o cancelada; a veces vuelve), apartarla en `07.Quarantine` sin perder lo descargado ni lo pendiente y poder verificarla, continuarla o eliminarla más tarde, también si ocurre en inst1.

## Decisiones acordadas
* Automática y configurable: comprobación antes de cuentas con más de 30 URLs y tras 3 errores «Media not found or unavailable»; con duda no se actúa. Se registra cuándo entró y qué respondió la comprobación.
* Cuenta nueva y cuenta existente se distinguen; en cada una, caso A (nada descargado) y B (descargado y pendientes). La existente conserva su carpeta y tiene además la de cuarentena.
* `07.Quarantine\<usuario>` sin carpeta de grupo, con menú propio. Renombrar el lote la mueve sin renombrar y la confirmación vale como permiso.
* *Eliminar* manda solo los ficheros de cuarentena a la papelera; *Eliminada en Instagram* se pregunta aparte y solo para cuentas existentes.
* La salida no es automática; el cambio de username y la revisión periódica son manuales.
* Importación: cuenta sin pendientes y con descargas llega completada con «N fallida(s)».

## Resultado de la implementación
* Núcleo en `quarantine/` e interfaz en `gui/quarantine/` (ver sus `MODULE.md`).
* Decisiones tomadas al implementar: *Unificar* usa la fusión existente (si ambas cuentas tienen carpeta, también se fusionan; bloqueado si las dos están en cuarentena); *Eliminar* de una cuenta nueva la deja como eliminada en el catálogo; tras una comprobación que no confirma, la siguiente exige el doble de errores; tras un 429 no se comprueba más en esa ejecución; una cuenta ya en cuarentena en otro lote queda marcada allí y sus URLs se suman a la entrada; *Continuar descarga* no añade con respuesta dudosa; la alta desde catálogo o estado de cuentas copia datos y URLs del último lote sin modificarlo.

* Fix v4.46.1: el nodo del árbol cuelga de la raíz de la biblioteca (antes salía al mismo nivel) y la carpeta pasa a llamarse `07.QUARANTINE`.

## No se hizo
* Tratamiento específico de los casos A y B (otro feat).
* Detección automática de cambio de username y revisión periódica.
* Sin pruebas con Instagram, Telegram, `G:` ni dos instancias reales, ni con ratón en la ventana. La interfaz se probó por código sobre una copia de la base (lote 320).
