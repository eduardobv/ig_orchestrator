# Spike: stories mixtas (video + foto) no guardan las fotos en disco

Fecha: 2026-11-23 · Sin cambios en `src/` · Rama `v4/main` (v4.43.0)

## Síntoma
En stories con videos y fotos mezclados solo los videos llegan a disco, aunque el bot envía todo.
Casos: `joellperry` (1 video + 2 fotos → 1 archivo), `mellifelice` (2 videos + 2 fotos → 2 archivos).
Sí funcionan: `bela4ka_star` (5 videos), `baana25a` (2 fotos).

## Causa raíz (confirmada con datos)
`telegram/bot_conversation_service.py::_finish_downloads_inner`, rama:

```python
if self._story_job and bool(named_paths) and len(previews) <= 2:
    skip_previews = True   # «las sin nombre son miniaturas de los adjuntos»
```

Esa regla (introducida en **v4.11.0**, feat-run-37) supone que, si hay documentos con nombre,
los mensajes sin nombre (`PHOTO`) son miniaturas. Pero el bot envía las stories de 3+ items como
**un álbum**: los videos van como documento con nombre (`video/mp4`) y las **fotos como `PHOTO`
sin nombre, que son el contenido real**. Con video(s) + **1 o 2 fotos** se cumple
`named_paths` y `len(previews) <= 2` → las fotos se descartan («previews not downloaded»).

- Con ≥3 fotos (`len(previews) > 2`) sí se descargan → por eso a veces «funciona».
- Solo fotos (`named_paths` vacío) → se descargan. Solo videos → no hay previews.

## Evidencia (`bot_message_events`, `url_job_attempts`)
- Intento 13179 `joellperry`: doc video + 2 PHOTO, **mismo `grouped_id`** → `media_count=3, files_count=1`.
- Intento 13174 `mellifelice`: 2 PHOTO + 2 docs video, mismo `grouped_id` → `4 → 2`.
- 13176 `bela4ka_star`: 5 docs video → 5/5. 13177 `baana25a`: 2 PHOTO sin docs → 2/2.
- Todas las stories con media: 177 intentos mixtos perdieron fotos (≈241 fotos) desde 2026-10-27.
  Los 162 casos legítimos de «miniatura + adjunto» son siempre 1 PHOTO + 1 documento,
  **ambos sin `grouped_id`** (story de 1 item).

## Solución propuesta
Distinguir por `grouped_id` en vez de por cantidad: un `PHOTO` sin nombre **con `grouped_id`** es
contenido del álbum (se descarga siempre); solo se omite como miniatura el `PHOTO` **sin `grouped_id`**
cuando hay adjunto con nombre. Se debe guardar el `grouped_id` por preview (ya se lee en el bucle
de `_wait_for_downloads`, ~l.808) y filtrar en `_finish_downloads_inner` en lugar de `len(previews) <= 2`.
Ojo: no usar «mismo grupo que un documento»: en stories >10 items Telegram parte el álbum en varios
`grouped_id` y habría fotos sueltas sin documento en su grupo.

Validación offline (replay de la regla sobre 776 intentos reales de stories): 445 sin cambio,
**331 recuperarían todas sus fotos, 0 anomalías**.

## Pendiente / no probado
- No se lanzó el bot real: los datos históricos ya cubren el caso; el fix debería validarse con
  `joellperry` y `mellifelice` en una copia, no sobre `G:`.
- Las fotos ya perdidas hay que re-descargarlas (reiniciar esas URLs); no se recuperan solas.
- Test de regresión a añadir: álbum con 1 video + 2 PHOTO agrupados → 3 archivos; 1 PHOTO + 1 doc
  sin grupo → 1 archivo.
- Corregir `telegram/CLAUDE.md` («con 3+ solo miniaturas» es falso para álbumes mixtos).

## Resultado final (feat-run-44, v4.44.0)
Regla implementada: se mantiene `len(previews) <= 2` y se omiten las previews salvo que alguna comparta `grouped_id` con un documento con nombre. Así el caso de 2 items (miniaturas agrupadas entre sí, adjuntos aparte) no cambia y las stories mixtas conservan sus fotos.
