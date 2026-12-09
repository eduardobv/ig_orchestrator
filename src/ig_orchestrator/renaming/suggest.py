"""Suggest a start date for a folder whose files carry only a media id (feat-run-43)."""

from __future__ import annotations

import os
from datetime import datetime, timedelta

# Instagram media ids embed the creation time: (id >> 23) milliseconds after this epoch.
_INSTAGRAM_EPOCH_MS = 1_314_220_021_721
_MIN_YEAR = 2010


def media_id_datetime(media_id: int) -> datetime | None:
    """Approximate post date deduced from the media id, or ``None`` when it is not plausible."""

    if int(media_id) < 2**40:  # too small to hold a timestamp
        return None
    try:
        stamp = datetime(1970, 1, 1) + timedelta(milliseconds=(int(media_id) >> 23) + _INSTAGRAM_EPOCH_MS)
    except (OverflowError, ValueError):
        return None
    return stamp if _MIN_YEAR <= stamp.year <= datetime.now().year + 1 else None


def suggest_start_date(paths: list[str]) -> tuple[str, str]:
    """``(YYYY-MM-DD, source)`` where source is ``media_id`` | ``mtime`` | ``today``.

    The oldest media id gives the oldest post date; if no id is plausible the oldest modification time is used.
    """

    from ig_orchestrator.renaming.files import FILENAME_MANUAL_RE

    dated = []
    for path in paths:
        match = FILENAME_MANUAL_RE.match(os.path.basename(path))
        found = media_id_datetime(int(match.group(1))) if match else None
        if found is not None:
            dated.append(found)
    if dated:
        return min(dated).strftime("%Y-%m-%d"), "media_id"
    times = []
    for path in paths:
        try:
            times.append(datetime.fromtimestamp(os.path.getmtime(path)))
        except OSError:
            continue
    if times:
        return min(times).strftime("%Y-%m-%d"), "mtime"
    return datetime.now().strftime("%Y-%m-%d"), "today"
