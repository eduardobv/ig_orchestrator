# feat-run-42 · Owner Id numérico, aviso de renombrado fallido, forzar nueva y renombrado selectivo (v4.29.0)

## Objetivo
Evitar que una cuenta con Owner Id inválido se mueva a G: sin renombrar; permitir forzar el renombrado como nueva y renombrar selectivamente carpetas de Telegram Desktop.

## Resultado de la implementación
Ver `CHANGELOG.md` v4.29.0. Hecho: validación 0-9 (editor, borrador, servicio), bloqueos con decisión del usuario (solo mover), casilla *Forzar como nuevas*, modal *Renombrado selectivo…*. No hecho: validación en el importador JSON/CLI ni en el campo de la ficha de cuenta al teclear (esta ya bloquea al guardar). No probado en Tk real ni en `G:` real.
