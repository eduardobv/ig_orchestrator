# quarantine

@MODULE.md

- **Nunca se pone en cuarentena con duda.** La vía automática exige `MISSING` (la cuenta de control debe responder). Tras un límite de peticiones no se comprueba más en esa ejecución.
- **No se pierde información:** las entradas se cierran (`RELEASED`/`DELETED`/`HANDED_OVER`), no se borran. *Eliminar* manda solo ficheros a la papelera.
- Mover ficheros exige confirmación del usuario (regla de renombrado v4.30.0); nunca sobrescribir. `07.Quarantine` queda fuera del escáner.
- **Continuar descarga** solo con `EXISTS` recién comprobado. La cuenta no sale sola: sale con *Sacar de cuarentena* o al renombrar el lote de continuación.
- Una cuenta *nueva* (sin carpeta en la biblioteca) y una *existente* se tratan distinto; el caso A/B se guarda para un feat posterior.
- Tests sin red: inyectar el verificador.
