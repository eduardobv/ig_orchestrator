# feat-gui-53 · Copiar username en el feed (v5.6.0)

## Objetivo
En el feed «Para ti» de instagram.com, un botón minimalista «Copiar» junto a Compartir que copie el username del post/reel.

## Resultado de la implementación
* `userscript/tampermonkey-save-url.js` (3.8.0): `inyectarBotonesCopiarFeed` + `usernameDePostFeed`; botón con icono SVG de 20 px añadido a la fila de la botonera; reinyección con MutationObserver (debounce 300 ms).
* Username desde el `aria-label` «Compartir publicación de X» (verificado en el DOM real); respaldo: primer enlace `/<user>/` del `article`.

## Qué no se hizo
* No se probó el botón instalado en Tampermonkey; no hay test automático (DOM). Otros idiomas de Instagram solo cubiertos por «de/by» o el respaldo.
