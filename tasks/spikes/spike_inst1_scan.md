# Spike · Escanear y descargar en `inst1`

Fecha: 2026-12-22 · Base: v5.47.0 · **Pendiente de visto bueno.** Sin cambios en `src/`.

Método: lectura del código y medidas sobre una copia de la base de PC1. **No se ha mirado `inst1`.**

## Conclusión

- Que PC1 envíe a `inst1` un **estado de escaneo por cuenta** (corte ya calculado más los ids recientes), no el índice completo. Unos 0,5 MB frente a 9–12 MB.
- Mismo canal que los descartes (carpeta compartida, foto completa, sustitución), en fichero aparte.
- Lo recibido se guarda en una tabla propia, **nunca en `media_index`**: el renombrador usa esa tabla como referencia y el escáner la reconstruye desde disco.
- Hay dos huecos que el índice no resuelve: las cuentas con **solo stories no viajan** a PC1, y el escaneo sin supervisión **se detiene ante cualquier cuenta que no salga OK**.

## 1. Qué necesita un escaneo

| Necesita | Para qué | ¿Lo tiene `inst1`? |
|---|---|---|
| Catálogo (`catalog_accounts`, estados, `catalog_folders`) | Elegir cuentas, ruta, id de Instagram, privada, favorita | No se sabe. `inst_sync` solo copia código, no datos |
| `media_index` y `media_index_state` | Corte, `known_recent_ids`, «ya en disco». **Sin filas, la cuenta se omite** (`skipped_no_files`) | No se sabe. No puede renovarlo: el escáner necesita la biblioteca |
| Lotes completados (`batch_urls`) | No repetir lo que ya bajó | Sí, lo suyo (sobrevive a publicar con *Mover*). No lo de PC1 |
| Descartes | No repetir lo borrado | Llegan desde v5.46.0, sin probar |
| Ajustes (velocidad, instancia, compartida) | Ritmo y envío | No se sabe |
| Chrome con sesión de Instagram, Tampermonkey 3.11.x, modo de descarga «Browser API», carpeta de descarga = carpeta de trabajo | Escanear y bajar stories y privadas | No se sabe |
| GUI abierta | El escaneo solo existe en la GUI (la CLI no lo tiene) | No se sabe |
| Sesión HTTP y Telegram | Descargar el lote | Telegram sí (ya ejecuta lotes); HTTP no se sabe |

Preguntas sobre `inst1` en el apartado 10.

## 2. Qué tiene que enviar PC1

Tamaños medidos en la base de PC1 (437 cuentas activas, 436 con índice; 1,08 millones de ficheros indexados en total).

| Opción | Tamaño (gzip) | Qué consigue | Problema |
|---|---|---|---|
| **A** Índice completo de las activas | 11,8 MB (4,5) · solo post/reel 9,1 MB (3,5) | Igual que PC1 | Mucho para reenviar en cada cambio; invita a escribirlo en `media_index` |
| **B** Ids recientes (50 por cuenta y tipo) y corte | 1,25 MB (0,5) | Casi igual | Los fijados antiguos quedan fuera de la ventana y se rebajarían |
| **C** Estado de escaneo por cuenta (recomendada) | ≈ 0,5 MB (50 ids de post/reel por cuenta) más stories de 48 h | Igual que B, y los fijados se resuelven con la regla de abajo | Una regla nueva que no existe en PC1 |
| **D** PC1 prepara el trabajo (`ig-scan-job/1`) y `inst1` solo lo ejecuta | Muy pequeño | No necesita índice para *escanear* | Sí lo necesita para *filtrar* el resultado, y depende de PC1 para cada escaneo |

**Contenido de C, por cuenta activa:** nombre actual y anteriores, id de Instagram, privada, favorita, ruta relativa, corte (calculado en PC1 con `cutoff_with_discards`), 50 ids recientes de post/reel, ids de post de URLs completadas cercanas o posteriores al corte, ids de stories de las últimas 48 h.

Los ids deben salir de tres sitios, no solo del índice:

1. `media_index` (lo que está en `G:`).
2. La carpeta de descargas de PC1: lo que aún no se ha renombrado ni movido no está indexado.
3. `batch_urls` completadas: en un carrusel los ficheros llevan el id de cada diapositiva, no el del post, y la ventana de 180 s no cubre el 3,9 %.

**Regla para los fijados:** el script mete en el resultado todos los fijados, antiguos incluidos. En `inst1`, un post/reel con id ≤ corte recibido se da por tenido, salvo que venga en `gaps` y no esté entre los ids recibidos.

**Frescura:** el fichero lleva `generated_at`. Se escribe en los mismos momentos que los descartes y además tras renombrar y tras volcar el almacén.

## 3. ¿Sirve el canal de los descartes?

Sí, con el patrón de `exchange/discard_sync.py`: `scan_state_PC1.json`, foto completa, escritura atómica, sustituir lo recibido, ignorar lo más antiguo, no tocar nada si falta o está roto. Fichero aparte porque su formato y su versión evolucionan por separado.

Si `inst1` lleva tiempo sin sincronizar:

- No se acumula nada: lee la última foto y queda al día.
- Si PC1 lleva tiempo sin escribirla, el corte es `max(recibido, propio)`. Se repite como mucho lo que PC1 bajó por su cuenta desde entonces.
- Con un corte viejo, una cuenta muy activa puede acabar en `CUTOFF_NOT_REACHED` (8 páginas por defecto) y **no importa nada** de ella.
- Cuenta sin estado recibido ni índice propio: se omite y se avisa. Nunca se escanea «desde cero».

## 4. Lo que `inst1` descarga y PC1 aún no tiene

En `inst1`:

- **Posts y reels:** `plan_import` ya salta lo completado, así que no se baja dos veces.
- **Corte:** hoy no avanza con sus propias descargas, así que cada escaneo relee lo mismo y acaba en `CUTOFF_NOT_REACHED`. Hay que subirlo con sus URLs completadas, con la misma protección que ya existe: nunca por encima de una URL sin completar.
- **Stories:** las recuerda el script (`localStorage` de ese Chrome, 5.000 ids en total). Para 48 h basta. No conoce las que bajó PC1: hace falta un campo nuevo en el trabajo (`known_story_ids`).

En PC1:

- Si escanea la misma cuenta antes de importar el paquete, **vuelve a bajarlo**. Solución: el fichero simétrico `scan_state_INST1.json` con lo completado y aún no importado. PC1 lo usa solo para filtrar (no mueve su corte) y muestra «ya está en inst1», con opción de bajarlo igualmente.
- Mientras no exista: no escanear la misma cuenta en las dos instancias el mismo día.

## 5. Escaneo sin supervisión en `inst1`

Ya existe: la cadena escanear → crear lote → ejecutar (casilla automática de la ventana de escaneo), la publicación automática y la recepción de descartes.

Falta:

| Hoy es manual | Propuesta |
|---|---|
| Abrir la ventana, elegir carpetas, enviar | Programar el escaneo (horas fijas, con la app abierta) |
| Pulsar «🔌 Conectar» y pegar `puerto:token` | La app abre Chrome con el código en el `#` de la URL y el script conecta solo (cambio en el userscript) |
| La cadena automática **para si una sola cuenta no sale OK** | En modo sin supervisión: seguir con las OK y dejar las demás anotadas. Se sigue parando ante 429, 401/403 o checkpoint |
| Tope de 50 cuentas (salvo favoritas) | Rotar: 437 activas son 9 tandas |

Seguiría siendo manual: iniciar sesión, resolver checkpoint o 429, revisar `NOT_FOUND`, `OWNER_MISMATCH` y cambios de nombre, mantener Chrome abierto, actualizar el script.

Sin probar: si Chrome frena los temporizadores en ese servidor con la ventana minimizada o la pantalla bloqueada. Usar la misma sesión de Instagram en los dos equipos a la vez sube el riesgo de 429.

## 6. ¿Las marcas recibidas deben seguir sin mover el corte?

**Sí.** El corte viaja ya calculado en PC1, que incluye sus descartes y su protección de URLs pendientes. `inst1` no tiene que deducirlo de marcas sueltas. Las marcas siguen filtrando por id.

## 7. Traer lotes y revisarlos antes de renombrar

Ya existe en el código: `inst1` publica, PC1 usa *Traer carpetas* (copia a la carpeta de descargas y crea el lote «Por renombrar»), el visor revisa esa carpeta y los descartados van a la papelera al llegar.

Falta:

1. **Stories de cuentas sin URLs nuevas.** `build_draft` no crea fila en el lote para ellas y `publish_batches` solo empaqueta las cuentas del lote: se quedan en la carpeta de trabajo de `inst1`. Lo mismo un escaneo que solo encuentre stories.
2. **Prueba de extremo a extremo** con `inst1` y la compartida real: nunca se ha hecho con F5 y el visor.
3. Opcional: traer automáticamente al abrir PC1.

No bloquea: la publicación automática no publica lotes con más de 10 URLs pendientes (ajustable).

## 8. Riesgo principal de cada opción

| Opción | Perder una descarga | Volver a descargar |
|---|---|---|
| A índice completo | Igual que PC1 hoy | Solo lo que PC1 aún no había enviado |
| B recientes y corte | Igual que PC1 hoy | Fijados antiguos fuera de la ventana |
| C estado y regla ≤ corte | Un fijado antiguo que PC1 nunca tuvo (o anterior al inicio de la cuenta) | Muy poco: lo bajado por PC1 desde la última foto |
| D PC1 prepara el trabajo | Según cómo se filtre | Fijados y carruseles si `inst1` no tiene datos |
| Corte propio de `inst1` | Si su paquete se pierde antes de importarlo, no lo vuelve a pedir | Sin él: releer en cada escaneo |
| Filtrar en PC1 lo de `inst1` | Si los ficheros de `inst1` se pierden y nadie mira el aviso | Sin él: doble descarga |

Criterio: volver a bajar cuesta tiempo y se arregla en el visor; perder no se arregla (las stories caducan). Ante la duda, descargar.

## 9. Propuesta de feats

| Orden | Feat | Qué entrega | Riesgo |
|---|---|---|---|
| 0 | (sin código) | Comprobar `inst1`; aplicar F0 y probar F5 con la compartida real | Bajo |
| 1 | `feat-uc4-12` | PC1 genera y envía el estado de escaneo; `inst1` lo recibe en tabla propia y muestra antigüedad y cuentas. No cambia el escaneo | Bajo |
| 2 | `feat-uc4-13` | `inst1` escanea con ese estado: cuentas, corte `max(recibido, propio)`, regla de fijados, ids conocidos | **Alto** (decide qué no se descarga) |
| 3 | `feat-uc4-14` | Las stories de cuentas sin URLs nuevas también se publican y se traen | Medio (mueve ficheros) |
| 4 | `feat-gui-76` | Conexión automática de Chrome y cadena tolerante a cuentas que fallan | Medio (no probable sin Chrome real) |
| 5 | `feat-gui-77` | Escaneo programado en `inst1`, por tandas | Medio-alto (429 sin nadie mirando) |
| 6 | `feat-uc4-15` | `inst1` avisa a PC1 de lo que ya bajó; PC1 lo filtra | Medio |
| 7 | `feat-uc4-16` | `known_story_ids` en el trabajo: no repetir stories que PC1 ya tiene | Bajo-medio (cambia el contrato y el script) |

Con 1 y 2 se cumple «`inst1` no vuelve a bajar lo que ya está en `G:`». Con 3, lo escaneado llega entero a PC1. Con 4 y 5, sin supervisión.

## 10. Preguntas antes de empezar

1. ¿Cómo se creó la base de `inst1`? ¿Es una copia de la de PC1 o empezó vacía?
2. ¿`inst1` tiene Chrome con Tampermonkey y sesión de Instagram iniciada? ¿Has hecho allí algún escaneo?
3. ¿Puedo leer su base (solo lectura, sobre una copia) por la ruta de red, o prefieres pasarme tú un recuento?
4. ¿`inst1` escaneará todas las activas o solo un grupo (favoritas, ciertas carpetas)? ¿Seguirás escaneando las mismas desde PC1?
5. ¿Aceptas la regla del apartado 2 para los fijados (≤ corte = ya tenido)?

## 11. Avance

Aprobado el 2026-12-22 (propuesta, orden y la regla de los fijados).

| Feat | Estado |
|---|---|
| Comprobación de `inst1` (orden 0) | Pendiente |
| `feat-uc4-12` | Hecho (v5.48.0). Sin probar con `inst1` ni con la compartida real |
| `feat-uc4-13`, `uc4-14`, `gui-76`, `gui-77`, `uc4-15`, `uc4-16` | Pendientes |

`feat-uc4-13`: hecho (v5.49.0). Sin probar con `inst1` ni con Chrome real.

`feat-uc4-14`: hecho (v5.50.0). Sin probar con `inst1` ni con la compartida real.

`feat-gui-76`: hecho (v5.51.0, script 3.12.0). Sin probar en Chrome real.

`feat-gui-77`: hecho (v5.52.0). Sin probar con `inst1` ni con Chrome real.

## 12. Fase 0 · comprobación de `inst1` (2026-12-22, solo lectura y ensayo sobre copias)

- `inst1` está en **v5.22.0**; faltan 112 ficheros (`empujar.bat --simular`) y en ella `sincronizar.bat` (SQL `003` = F0, dependencias). Sin `estado` de 5.46+: F5 nunca se ha usado.
- Base: 995.192 filas de `media_index` (copia de PC1), tablas de escaneo vacías (nunca ha escaneado).
- Ensayo de F0 en la copia: Archivada 722→210, Eliminada 47→551, Activa 491→481, Inactiva 36→72, Deshabilitada 18→0. La migración a 5.52.0 pasa `quick_check`.
- Ensayo F5 y estado de escaneo con carpeta temporal: 311 descartes aplicados; 437 cuentas recibidas, 425 conocidas; 457 candidatas; corte igual en 399 de 406 comunes, mayor en 7, menor en 0.
- Tras F0, `inst1` tendría 72 activas que PC1 no (57 eliminadas y 11 inactivas en PC1, 4 no existen): **las escanearía**. PC1 tiene 12 activas que `inst1` no conoce. Favoritas: PC1 70, `inst1` 30.
- La carpeta compartida real no tiene aún `discards_PC1.json` ni `scan_state_PC1.json`.
- Sin comprobar: Chrome, Tampermonkey y sesión en `inst1`.

`feat-uc4-15`: hecho (v5.53.0). Sin probar con `inst1`.

Fix v5.53.1: `inst1` solo escanea las cuentas que PC1 envía como activas.

`feat-uc4-16`: hecho (v5.54.0, script 3.13.0). Serie de código completa; falta la prueba real en `inst1`.
