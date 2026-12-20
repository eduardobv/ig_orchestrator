# Spike visor multimedia · Parte 1: VISUAL

Fecha: 2026-12-20 · Base: v5.22.0 · **Aprobado (2026-12-20); estado en §8.** La parte funcional está en `spike_media_viewer_funcional.md` y **no se empieza** hasta que el usuario apruebe esta.

## 0. Encargo para la sesión que lo ejecute

> Implementa el prototipo visual de `tasks/spikes/spike_media_viewer_visual.md`. Es un POC: solo lectura, sin tocar `src/`, la base ni los ficheros; sin commit, versión ni tag.

## 1. Objetivo

Que el usuario vea e use el visor con sus ficheros reales y lo vaya cambiando hasta que le guste, **antes** de escribir funcionalidad, tablas o módulos del producto.

## 2. Reglas del prototipo

| Regla | Detalle |
|---|---|
| Ubicación | `tasks/spikes/poc_media_viewer/`, con entorno propio (`.venv` dentro, ignorado por git). No añadir nada a `requirements.txt` ni a `pyproject.toml` |
| Dependencias | PySide6, pillow |
| Ficheros | Solo lectura. Ninguna operación escribe, mueve, renombra ni borra |
| Base | `orchestrator_gui.sqlite` abierta con `mode=ro` |
| Miniaturas | No se guardan. Imagen original reducida en memoria, solo lo visible |
| Ficheros abiertos | Leer entero y cerrar. Los vídeos se liberan al cambiar o cerrar (un vídeo abierto puede impedir que un lote en marcha mueva ese fichero) |
| Acciones | Eliminar, mover, renombrar, nueva carpeta, marcar: **simuladas**. Cambian solo la vista, muestran «(simulado)» y se recuperan con *Recargar* |

## 3. Separación que evita rehacer

La interfaz no lee disco ni SQL directamente: pide todo a una fuente de datos (`data_source.py`): árbol, contenido de carpeta, bytes de imagen, primer fotograma, datos de un fichero y acciones. En este prototipo las lecturas son reales y las acciones simuladas. La parte funcional sustituye las acciones sin redibujar la interfaz.

## 4. Qué hay que ver

### 4.1 Disposición

```
┌ Barra: ⟳ Recargar │ Miniaturas · Detalles │ Tamaño ▭───○ │ Ordenar ▾ │ Filtro ▾ │ Buscar… │ ☐ Seleccionar ┐
│ 🗑 Eliminar · 📂 Mover… · ✏ Renombrar… │ 🎞 Mostrar solo ▾ │ ⧉ Duplicados ▾     │
├──────────────┬───────────────────────────────────────────┬──────────────────┤
│ ▸ Descargas  │  ruta > de > migas                        │  Vista previa    │
│ ▸ ★ Favs     │  ▢ ▢ ▢ ▢ ▢ ▢                             │  nombre, fecha,  │
│ ▸ Inactivas  │  ▢ ▢ ▢ ▢ ▢ ▢                             │  tamaño, medidas │
│ ▸ Deleted    │                                           │  media id, ruta  │
│ ▸ Biblioteca │                                           │                  │
├──────────────┴───────────────────────────────────────────┴──────────────────┤
│ 214 elementos · 3 seleccionados · 12,4 MB           mensaje «(simulado)»      │
└──────────────────────────────────────────────────────────────────────────────┘
```
Los tres paneles se pueden redimensionar; la vista previa se puede ocultar. Ventana normal (no modal), grande y maximizable.

### 4.2 Árbol
- **Descargas:** `C:\Users\eduba\Downloads\DW\Telegram_Desktop` tal cual, con sus subcarpetas.
- **★ Favs:** cuentas favoritas, con su carpeta real en gris.
- **Inactivas:** estado Inactiva **o** dentro de una carpeta `-Inactive` / `05.INACTIVE`.
- **Deleted:** cuentas con estado Eliminada **o** dentro de `09.DELETED` / `…-Deleted`.
- **Biblioteca (G:):** categorías, grupos, cuentas y sus `reels`, `story`, `highlights`. Si `G:` no está, se ve deshabilitada.
- Filtro **Carpetas:** Normal / + Deleted / + Inactive / + Ambas / Solo Deleted / Solo Inactive / Solo ambas (igual que el catálogo).
- Cada nodo con número de elementos; colores de favorita, inactiva y eliminada como en el catálogo.
- Buscador de carpeta o cuenta encima del árbol.

### 4.3 Centro
- **Miniaturas:** tamaño continuo (deslizador y Ctrl+rueda), nombre opcional, icono ▶ y duración en vídeos, carpetas primero, no multimedia con icono y extensión.
- **Detalles:** miniatura pequeña, nombre, tipo, fecha del nombre, fecha del archivo, tamaño, dimensiones; columnas ordenables y ajustables.
- Orden por nombre, antigüedad o tamaño, ascendente/descendente. Filtro foto / vídeo / otros.
- Opción **ver todo junto:** cuenta completa con `reels`, `story` y `highlights` en una sola rejilla, con etiqueta de origen.
- **Selección:** modo casillas, clic, Ctrl, Mayús, arrastrar un recuadro, todo, invertir.

### 4.4 Vista grande
- Doble clic o Enter. Ajustada a la ventana; **F** pantalla completa; rueda para zoom, arrastrar para desplazar, tamaño real.
- ←/→ anterior y siguiente, **Supr** eliminar (simulado) y pasar al siguiente, **Espacio** reproducir/pausar, **Ctrl+Z** deshacer el último simulado, **Esc** volver al mismo sitio.
- Vídeo con sonido, barra de tiempo, volumen y repetir.
- Tira inferior de vecinos, ocultable.

### 4.5 Menús contextuales (solo su aspecto)
- **Fichero:** Ver · Pantalla completa · Renombrar… · Cambiar extensión ▸ · Mover a… · Copiar ▸ (nombre, ruta, media id) · Abrir en Instagram · Eliminar.
- **Cuenta / carpeta:** Abrir · Ficha · Mover a… · Nueva carpeta… · Marcas ▸ · Estado ▸ · Abrir en Explorador · Eliminar.
- **Selección múltiple:** Visualizar · Mover · Renombrar · Eliminar.
- Arrastrar ficheros o carpetas sobre el árbol: resaltar destino y pedir confirmación (simulado).

### 4.6 Otros
- Modal **Papelera** con datos de ejemplo: restaurar, vaciar, tamaño ocupado.
- Tema claro y oscuro (tomar el de la app), textos en español, recordar disposición y tamaños dentro de la carpeta del POC.

### 4.7 Mostrar solo storys / reels / posts / highlights
- En el clic derecho de: Descargas, Favs, Inactivas, Deleted, Biblioteca, cualquier subcarpeta o cuenta; y en el botón **Mostrar solo** de la barra.
- Con varias carpetas seleccionadas en el centro (casillas o Ctrl/Mayús) actúa sobre todas ellas. Cambiar de apartado conserva la selección de carpetas.
- Junta en una rejilla los ficheros de todas las cuentas de debajo; cada miniatura lleva la etiqueta de la cuenta; orden por **Cuenta**; el buscador filtra también por cuenta.
- *posts* = lo que no está en `reels/`, `story/` ni `highlights/`.
- Carga por tandas con «carpeta N de M»; se puede revisar mientras carga y navegar la cancela.
- Volver: clic en el árbol, en la ruta superior o Retroceso.

### 4.8 Carpetas vacías
- Si al eliminar (o mover) queda vacía `cuenta/story` (o `reels`, `highlights`), se elimina; si con eso queda vacía la carpeta de la cuenta, también. Nunca las raíces ni las carpetas contenedoras (`00.MODELS-A`, carpetas de persona). Los residuales del sistema (`Thumbs.db`, `desktop.ini`…) no cuentan.
- La ficha de la cuenta en el catálogo se elimina con su carpeta (simulado).
- Se avisa en el mensaje, Ctrl+Z y Restaurar las devuelven, y si era la carpeta abierta se sube a la primera que siga.

### 4.9 Duplicados
- Botón **Duplicados** sobre lo que se está viendo (carpeta o resultado de «Mostrar solo»). Criterios: mismo media id · mismo tamaño y extensión · contenido idéntico (lee los ficheros, solo los de igual tamaño).
- Resultado agrupado, con «grupo N» y fondo alterno. **Marcar sobrantes** selecciona todos menos el primero de cada grupo (el mayor; a igualdad, el más antiguo); el usuario revisa y pulsa Supr. Nada se borra solo. Los grupos entre cuentas distintas no se marcan.

## 5. Cómo se ejecuta y se revisa

Entregar un `.bat` de doble clic y 5–6 líneas de cómo usarlo. Revisar con: `Telegram_Desktop` con descargas reales, una cuenta mediana y la mayor de `G:` (28.486 ficheros).

Lista para el usuario:
1. ¿Se ve cada foto lo bastante grande para decidir sin abrirla?
2. ¿Borrar varias seguidas es cómodo (rejilla y pantalla completa)?
3. ¿Sobra o falta algo en el árbol, la barra o los paneles?
4. ¿Llegas a lo que quieres con menos pasos que en el Explorador?
5. ¿Se siente fluido? Anotar dónde se traba.

## 6. Criterios técnicos a informar

| Medida | Objetivo |
|---|---|
| Primera pantalla de la cuenta mayor | pocos segundos, ventana usable desde el inicio |
| Desplazamiento | sin bloqueos (lectura en hilos, cancelando lo que sale de la vista) |
| Memoria con la cuenta mayor | con tope; informar el valor real |
| Vídeo | reproduce con sonido y libera el fichero al cambiar |

Referencias medidas en `G:` (HDD USB), incluyendo guardar la miniatura y con posible caché de Windows: 55 ms por imagen, 122 ms por vídeo, 1,4 s en listar la cuenta mayor. Sin caché en disco puede ir peor; sobre SSD no está medido.

## 7. Salida

Se itera sobre el prototipo hasta que el usuario diga que le gusta. Entonces se anotan aquí los cambios aprobados, se actualiza la parte funcional con ellos y se implementa como feats; recién ahí la interfaz pasa a `src/`.

## 8. Estado de la revisión (para retomar en otra sesión)

**Aprobado el 2026-12-20.** La barra de acciones y la primera versión de Duplicados entran en la aprobación; los retoques que surjan al implementar se anotan en el feat correspondiente.

### 8.1 Lo que ha dicho el usuario
| Ronda | Comentario o petición | Estado en el prototipo |
|---|---|---|
| 1 | Le gusta el visor; Descargas primero en el árbol (es lo que más usará) | Mantener |
| 1 | Faltaba la sección **Deleted** | Hecho |
| 1 | **Mostrar solo storys / reels / posts / highlights** por clic derecho | Hecho (§4.7) |
| 2 | Eliminar, Mover y Renombrar estaban abajo; los quiere arriba | Hecho: segunda barra. Pendiente de su visto bueno |
| 2 | Le encanta la etiqueta con el usuario en cada elemento | Mantener |
| 2 | Sin carpetas vacías tras eliminar | Hecho (§4.8) |
| 2 | «Mostrar solo» sobre varias carpetas seleccionadas | Hecho |
| 2 | Objetivo: depurar duplicados en `G:` (media id, tamaño y extensión, hash de vídeo, etc.) | Primera versión visual (§4.9), propuesta nuestra: sin revisar |

### 8.2 Archivos del prototipo (`poc_media_viewer/`)
| Archivo | Contenido |
|---|---|
| `app.py` | Ventana, barras, navegación, «Mostrar solo», duplicados, menús |
| `data_source.py` | Lecturas reales, acciones simuladas, poda de vacías, recorrido por apartado, duplicados |
| `collect.py` | Hilos: recorrido por tandas y búsqueda de duplicados |
| `center.py` | Modelo, rejilla y detalles |
| `panels.py` · `viewer.py` · `thumbs.py` · `style.py` | Árbol y vista previa · vista grande · miniaturas · tema |

Al pasar al producto: `data_source.py` marca la frontera (§3), pero es código de POC sin tests; la lógica se reescribe en `media_viewer/` con tests.

### 8.3 Medidas (PC1, `G:` HDD USB, con posible caché de Windows)
| Caso | Resultado |
|---|---|
| Cuenta mayor (28.487) | listar 0,8 s · primera pantalla 1,3 s |
| Favs, storys (24.420) | primera tanda 0,8 s · completo 8 s |
| Biblioteca, storys (114.204, con eliminadas) | completo 17 s con caché; 67 s en frío con 98.817 |
| Biblioteca, posts (378.183, sin las 364 cuentas con estado Eliminada) | 16 s · 770 MB · parón de ~2 s · eliminar 5: 1 s |
| Contenido idéntico, todas las storys | **508 s** · 1.119 grupos · 1,9 GB sobrantes · 420 grupos entre cuentas distintas |

Vista y criterios en 5 carpetas de `00.MODELS-A` (529 storys): 0 grupos por media id, 9 por tamaño y extensión, 7 por contenido.

### 8.4 Sin probar
Sonido audible, arrastrar y soltar sobre el árbol, elegir opciones de menú con el ratón, biblioteca con `G:` desconectado, memoria durante la búsqueda de duplicados.

### 8.5 Límites conocidos del prototipo
Zoom solo en fotos; «Abrir en Instagram» no hace nada; el árbol de la biblioteca sale del catálogo, no del disco (sus contadores no bajan al eliminar).
