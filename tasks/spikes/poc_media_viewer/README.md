# Prototipo del visor multimedia (POC)

Spike: `../spike_media_viewer_visual.md`. Solo lectura: nada se escribe, mueve ni borra; la base se abre en `mode=ro`.

1. Doble clic en `ejecutar_visor.bat` (la primera vez, si falta `.venv`, instala PySide6 y pillow).
2. Elige una carpeta en el árbol (Descargas, ★ Favs, Inactivas o Biblioteca). Tamaño: deslizador o Ctrl+rueda.
3. Doble clic o Enter: vista grande. ←/→, Supr, Espacio, F (pantalla completa), Ctrl+Z, Esc.
4. Selección: clic, Ctrl, Mayús, recuadro, Ctrl+A, Ctrl+I o la casilla *Seleccionar*. Clic derecho: menús.
5. Eliminar, mover, renombrar, carpetas y marcas son **simulados**: Ctrl+Z deshace, **⟳ Recargar** (F5) recupera todo.
6. Abajo a la derecha: tiempo de listado y memoria. La disposición se guarda en `ui_state.ini`.

Límites del prototipo: el zoom es solo para fotos; «Abrir en Instagram» no abre nada; el árbol de la biblioteca
sale de la base (una carpeta que no esté en el catálogo se ve en el centro, no en el árbol).

## Deleted y «Mostrar solo…»

- El árbol tiene la sección **Deleted**: cuentas dentro de carpetas `09.DELETED` o `…-Deleted`.
- Clic derecho en una carpeta, sección o cuenta → **Mostrar solo storys / reels / posts / highlights**: junta los ficheros de todas las cuentas que hay debajo. La etiqueta de cada miniatura es la cuenta; *Ordenar: Cuenta* las agrupa.
- *posts* = lo que no está en `reels/`, `story/` ni `highlights/`.
- Para volver: clic en cualquier carpeta del árbol, en la ruta superior o Retroceso.

## Segunda ronda

- **Eliminar, Mover, Renombrar** están arriba, en una segunda barra.
- **Mostrar solo** (barra o clic derecho) funciona también con varias carpetas seleccionadas.
- Al eliminar, las carpetas de cuenta que quedan vacías se eliminan (simulado).
- **Duplicados**: elige el criterio, pulsa *Marcar sobrantes*, revisa y pulsa Supr.
