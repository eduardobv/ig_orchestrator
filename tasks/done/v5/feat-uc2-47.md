# feat-uc2-47 · Convertir imagen y vídeo desde el visor (v5.43.0)

## Objetivo
Tercer feat de F4: convertir de verdad (no solo cambiar la extensión) para que esos ficheros entren en el renombrador.

## Resultado de la implementación
* `media_viewer/convert.py` (`Converter`, sin Qt): `plan`, `produce` (hilo), `commit` (hilo de la base), `undo`.
* `ui/convert_dialog.py`: vista previa, casilla de recodificar, progreso y **Cancelar**.
* `TrashService.delete(prune=False)`: al apartar el original no se podan carpetas ni ficha.

## Decisiones
* El original va a la papelera (se puede restaurar), sin anotar descarte.
* Destino `.jpeg` (se respeta `.jpg`) y `.mp4`; se conserva el nombre y la fecha.
* Calidad JPEG 95; se conservan EXIF e ICC. Vídeo: copia de pistas; si MP4 no las admite, libx264 CRF 18 + AAC.

## Límites
* No convierte imágenes animadas ni HEIC. No copia subtítulos ni pistas de datos.
* El progreso es por fichero, no dentro de un vídeo.
* `commit` corre en el hilo de la interfaz (rápido: dos renombrados).
* Sin probar con ficheros reales grandes, en `G:` ni en `Telegram_Desktop` reales.
