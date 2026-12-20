"""Reading in threads, in-memory thumbnails (never saved) and first video frames.

Files are read whole and closed at once, so a running batch can move them.
"""

from __future__ import annotations

import io
import threading
from collections import OrderedDict, deque
from pathlib import Path

from PIL import Image, ImageOps
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtMultimedia import QMediaPlayer, QVideoSink

from ig_orchestrator.media_viewer.files import Entry

SIZES = (128, 256, 384, 512)
CACHE_BYTES = 300 * 1024 * 1024
JOIN_SECONDS = 2  # a worker must end while its QObject is still referenced elsewhere
Image.MAX_IMAGE_PIXELS = 200_000_000


def decode_image(data: bytes, max_side: int | None = None) -> tuple[QImage, tuple[int, int]]:
    """Image (reduced to ``max_side``) and its original dimensions, EXIF applied."""

    with Image.open(io.BytesIO(data)) as source:
        width, height = source.size
        if max_side:
            source.draft("RGB", (max_side, max_side))
        drafted_landscape = source.width > source.height
        image = ImageOps.exif_transpose(source)
        if (image.width > image.height) != drafted_landscape:
            width, height = height, width
        if max_side:
            image.thumbnail((max_side, max_side), Image.Resampling.BILINEAR, reducing_gap=2.0)
        rgba = image.convert("RGBA")
        result = QImage(rgba.tobytes(), rgba.width, rgba.height, rgba.width * 4,
                        QImage.Format.Format_RGBA8888)
        return result.copy(), (width, height)


class Loader(QObject):
    """Worker threads over a LIFO queue: what was asked last (visible) goes first."""

    done = Signal(object, object, object)  # tag, result, error

    def __init__(self, workers: int = 1) -> None:
        super().__init__()
        self._jobs: deque = deque()
        self._ready = threading.Condition()
        self._stopped = False
        self._threads = [threading.Thread(target=self._work, daemon=True) for _ in range(workers)]
        for thread in self._threads:
            thread.start()

    def submit(self, tag, function) -> None:
        with self._ready:
            self._jobs.append((tag, function))
            self._ready.notify()

    def cancel(self) -> list:
        """Drop what has not started; returns the dropped tags."""

        with self._ready:
            tags = [tag for tag, _ in self._jobs]
            self._jobs.clear()
        return tags

    def stop(self) -> None:
        with self._ready:
            self._stopped = True
            self._jobs.clear()
            self._ready.notify_all()
        # Otherwise the thread could drop the last reference and destroy the QObject there: crash.
        for thread in self._threads:
            thread.join(JOIN_SECONDS)

    def _work(self) -> None:
        while True:
            with self._ready:
                while not self._jobs and not self._stopped:
                    self._ready.wait()
                if self._stopped:
                    return
                tag, function = self._jobs.pop()
            result, error = None, None
            try:
                result = function()
            except Exception as exc:  # noqa: BLE001 - a bad file must not stop the viewer
                error = exc
            if not self._stopped:
                self.done.emit(tag, result, error)


class VideoFrames(QObject):
    """First frame and duration of videos, one at a time, played from memory."""

    grabbed = Signal(object, object, int)  # path, QImage or None, duration in ms

    def __init__(self) -> None:
        super().__init__()
        self._queue: deque[Path] = deque()
        self._current: Path | None = None
        self._player: QMediaPlayer | None = None
        self._reader = Loader()
        self._reader.done.connect(self._on_bytes)
        self._timeout = QTimer(self, singleShot=True, interval=5000)
        self._timeout.timeout.connect(lambda: self._finish(self._current, None))

    def request(self, path: Path) -> None:
        if path != self._current and path not in self._queue:
            self._queue.append(path)
        self._next()

    def cancel(self) -> list[Path]:
        dropped = list(self._queue)
        self._queue.clear()
        return dropped

    def stop(self) -> None:
        self._queue.clear()
        self._reader.stop()
        self._timeout.stop()
        self._release_player()

    def _next(self) -> None:
        if self._current is None and self._queue:
            path = self._current = self._queue.pop()
            self._reader.submit(path, path.read_bytes)

    def _on_bytes(self, path, data, error) -> None:
        if path != self._current:
            return
        if error or not data:
            self._finish(path, None)
            return
        player = self._player = QMediaPlayer(self)
        sink = QVideoSink(player)
        player.setVideoSink(sink)
        sink.videoFrameChanged.connect(lambda frame, p=path: self._on_frame(p, frame))
        player.errorOccurred.connect(
            lambda *_, p=path: QTimer.singleShot(0, lambda: self._finish(p, None)))
        buffer = QBuffer(player)
        buffer.setData(QByteArray(data))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        player.setSourceDevice(buffer, QUrl.fromLocalFile(str(path)))
        self._timeout.start()
        player.play()

    def _on_frame(self, path: Path, frame) -> None:
        if path == self._current and frame.isValid():
            image = frame.toImage()
            if not image.isNull():  # finish outside the sink's own signal
                QTimer.singleShot(0, lambda: self._finish(path, image))

    def _finish(self, path: Path | None, image) -> None:
        if path is None or path != self._current:
            return
        duration = self._player.duration() if self._player else 0
        self._current = None
        self._timeout.stop()
        self._release_player()
        self.grabbed.emit(path, image, duration)
        QTimer.singleShot(0, self._next)

    def _release_player(self) -> None:
        if self._player is not None:
            self._player.stop()
            self._player.setSource(QUrl())
            self._player.deleteLater()
            self._player = None


class Thumbnails(QObject):
    """LRU cache of thumbnails, filled on demand."""

    changed = Signal(str)  # entry key

    def __init__(self) -> None:
        super().__init__()
        self._cache: OrderedDict[tuple[str, int], QPixmap] = OrderedDict()
        self._bytes = 0
        self._pending: set[tuple[str, int]] = set()
        self._video_sizes: dict[str, set[int]] = {}
        self.dims: dict[str, tuple[int, int]] = {}
        self.durations: dict[str, int] = {}
        self.failed: set[str] = set()
        self._stale: set[str] = set()  # changed while being read
        self._loader = Loader(workers=2)
        self._loader.done.connect(self._on_image)
        self._video = VideoFrames()
        self._video.grabbed.connect(self._on_video)

    def get(self, entry: Entry, side: int) -> QPixmap | None:
        size = next((s for s in SIZES if s >= side), SIZES[-1])
        wanted = (entry.key, size)
        pixmap = self._cache.get(wanted)
        if pixmap is not None:
            self._cache.move_to_end(wanted)
            return pixmap
        if entry.key not in self.failed and wanted not in self._pending:
            self._request(entry, wanted)
        for other in reversed(SIZES):  # meanwhile, any size already loaded
            if (entry.key, other) in self._cache:
                return self._cache[(entry.key, other)]
        return None

    def _request(self, entry: Entry, wanted: tuple[str, int]) -> None:
        path, size = entry.path, wanted[1]
        self._pending.add(wanted)
        if entry.kind == "image":
            self._loader.submit(wanted, lambda: decode_image(path.read_bytes(), size))
        else:
            self._video_sizes.setdefault(entry.key, set()).add(size)
            self._video.request(path)

    def cancel(self) -> None:
        for wanted in self._loader.cancel():
            self._pending.discard(wanted)
        for path in self._video.cancel():
            key = Entry(path).key
            for size in self._video_sizes.pop(key, set()):
                self._pending.discard((key, size))

    def forget(self, key: str) -> None:
        """The file changed or left: read it again next time."""

        for size in SIZES:
            pixmap = self._cache.pop((key, size), None)
            if pixmap is not None:
                self._bytes -= pixmap.width() * pixmap.height() * 4
        self.dims.pop(key, None)
        self.durations.pop(key, None)
        self.failed.discard(key)
        if any(pending == key for pending, _ in self._pending):
            self._stale.add(key)

    def _outdated(self, key: str) -> bool:
        if key not in self._stale:
            return False
        if not any(pending == key for pending, _ in self._pending):
            self._stale.discard(key)
        self.changed.emit(key)  # repaint asks again
        return True

    def clear(self) -> None:
        self.cancel()
        self._cache.clear()
        self._bytes = 0
        self.dims.clear()
        self.durations.clear()
        self.failed.clear()

    def stop(self) -> None:
        self._loader.stop()
        self._video.stop()

    def _store(self, wanted: tuple[str, int], pixmap: QPixmap) -> None:
        old = self._cache.pop(wanted, None)
        if old is not None:
            self._bytes -= old.width() * old.height() * 4
        self._cache[wanted] = pixmap
        self._bytes += pixmap.width() * pixmap.height() * 4
        while self._bytes > CACHE_BYTES and len(self._cache) > 1:
            _, old = self._cache.popitem(last=False)
            self._bytes -= old.width() * old.height() * 4

    def _on_image(self, wanted, result, error) -> None:
        self._pending.discard(wanted)
        if self._outdated(wanted[0]):
            return
        if error:
            self.failed.add(wanted[0])
        else:
            image, self.dims[wanted[0]] = result
            self._store(wanted, QPixmap.fromImage(image))
        self.changed.emit(wanted[0])

    def _on_video(self, path, image, duration: int) -> None:
        key = Entry(path).key
        sizes = self._video_sizes.pop(key, set())
        for size in sizes:
            self._pending.discard((key, size))
        if self._outdated(key):
            return
        if image is None:
            self.failed.add(key)
        else:
            self.dims[key] = (image.width(), image.height())
            self.durations[key] = duration
            for size in sizes:
                small = image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
                self._store((key, size), QPixmap.fromImage(small))
        self.changed.emit(key)
