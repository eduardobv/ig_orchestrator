# feat-run-44 · Stories mixtas conservan sus fotos (v4.44.0)

## Objetivo
Que las fotos de stories con videos y fotos mezclados lleguen a disco. Origen: `tasks/spikes/spike_stories_fotos_no_descargadas.md`.

## Resultado de la implementación
* `bot_conversation_service.py`: se registran los `grouped_id` de los documentos con nombre (`_named_group_ids`); en `_finish_downloads_inner` las previews se omiten solo si ninguna comparte grupo con ellos.
* Tests: `test_mixed_story_album_keeps_the_two_photos_next_to_the_video`, `test_single_item_story_still_skips_its_ungrouped_thumbnail`; sigue verde `test_two_item_story_downloads_both_attachments_not_the_thumbnails`.

## No se hizo / límites
* Sin Telegram real. Las fotos ya perdidas no se recuperan solas (reiniciar las URLs).
* Si el bot enviase miniaturas con el mismo `grouped_id` que los adjuntos, se descargarían como fotos extra; no se ha visto en los datos.
