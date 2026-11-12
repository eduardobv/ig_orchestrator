# feat-uc2-30 · Preview del último post / reel

**Objetivo:** identificar en Instagram cuál fue la última publicación descargada de una cuenta.

## Resultado de la implementación (v4.32.0)
* Menú contextual del catálogo: **Preview** (cascada) > last post / last reel.
* `library/last_media.py`: elige por fecha en el nombre; si no hay, mtime. Post = raíz, reel = `reels`.
* `gui/library/media_preview.py`: modal (Pillow + OpenCV), hilos para disco/decodificación, ▶ Play sin sonido, copiables, abrir carpeta (`explorer /select,`).
* No se hizo: audio en la reproducción interna (hay *Abrir con reproductor*); historias/highlights.

## Fix v4.32.1
* El mixin no estaba enlazado en `gui/shell/app.py` (AttributeError al abrir Preview). Corregido y con test de regresión.

## v4.33.0
* Navegación `<` / `>` / ←→ por orden de filename (`list_media`), contador, fecha solo `YYYY-MM-DD`. No se hizo: saltar a una fecha concreta.
