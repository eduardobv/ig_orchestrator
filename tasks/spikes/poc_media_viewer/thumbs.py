"""Miniaturas en memoria (no se guardan) y lectura en hilos cancelable."""

from __future__ import annotations

import io
import threading
from collections import OrderedDict, deque

from PIL import Image, ImageOps
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtMultimedia import QMediaPlayer, QVideoSink

from data_source import DataSource, Entry, key

BUCKETS = (128, 256, 384, 512)
CACHE_LIMIT = 300 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 200_000_000


def decode_image(data: bytes, max_side: int | None) -> tuple[QImage, tuple[int, int]]:
    with Image.open(io.BytesIO(data)) as img:
        original = img.size
        if max_side:
            img.draft("RGB", (max_side, max_side))
        img = ImageOps.exif_transpose(img)
        if (img.width > img.height) != (original[0] > original[1]):
            original = original[::-1]
        if max_side:
            img.thumbnail((max_side, max_side), Image.Resampling.BILINEAR, reducing_gap=2.0)
        rgb = img.convert("RGBA")
        qimage = QImage(rgb.tobytes(), rgb.width, rgb.height, rgb.width * 4, QImage.Format.Format_RGBA8888)
        return qimage.copy(), original


class ImageLoader(QObject):
    """Cola LIFO: lo último pedido (lo visible) se lee primero; ``cancel`` vacía lo pendiente."""

    done = Signal(object, object, object)  # tag, resultado, error

    def __init__(self, workers: int = 2) -> None:
        super().__init__()
        self._jobs: deque = deque()
        self._cond = threading.Condition()
        for _ in range(workers):
            threading.Thread(target=self._run, daemon=True).start()

    def submit(self, tag, func) -> None:
        with self._cond:
            self._jobs.append((tag, func))
            self._cond.notify()

    def cancel(self) -> list:
        with self._cond:
            tags = [tag for tag, _ in self._jobs]
            self._jobs.clear()
        return tags

    def _run(self) -> None:
        while True:
            with self._cond:
                while not self._jobs:
                    self._cond.wait()
                tag, func = self._jobs.pop()
            try:
                self.done.emit(tag, func(), None)
            except Exception as exc:  # noqa: BLE001 - un fichero malo no detiene el visor
                self.done.emit(tag, None, exc)


class VideoGrabber(QObject):
    """Primer fotograma y duración, de uno en uno. El vídeo se lee a memoria: no bloquea el fichero."""

    grabbed = Signal(object, object, int)  # path, QImage | None, duración ms

    def __init__(self, source: DataSource) -> None:
        super().__init__()
        self.source = source
        self.queue: deque[str] = deque()
        self.busy: str | None = None
        self.reader = ImageLoader(workers=1)
        self.reader.done.connect(self._on_bytes)
        self.timeout = QTimer(self, singleShot=True, interval=5000)
        self.timeout.timeout.connect(lambda: self._finish(None))
        self.player: QMediaPlayer | None = None
        self.buffer: QBuffer | None = None

    def request(self, path: str) -> None:
        if path != self.busy and path not in self.queue:
            self.queue.append(path)
        self._next()

    def cancel(self) -> list[str]:
        dropped = list(self.queue)
        self.queue.clear()
        return dropped

    def _next(self) -> None:
        if self.busy or not self.queue:
            return
        self.busy = path = self.queue.pop()
        self.reader.submit(path, lambda: self.source.read_bytes(path))

    def _on_bytes(self, path, data, error) -> None:
        if path != self.busy:
            return
        if error or not data:
            self._finish(None)
            return
        self.player = QMediaPlayer(self)
        self.sink = QVideoSink(self.player)
        self.got_frame = False
        self.sink.videoFrameChanged.connect(lambda frame, p=path: self._on_frame(frame, p))
        self.player.setVideoSink(self.sink)
        self.player.errorOccurred.connect(lambda *_: QTimer.singleShot(0, lambda: self._finish(None, path)))
        self.buffer = QBuffer(self.player)
        self.buffer.setData(QByteArray(data))
        self.buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.player.setSourceDevice(self.buffer, QUrl.fromLocalFile(path))
        self.timeout.start()
        self.player.play()

    def _on_frame(self, frame, path: str) -> None:
        if path == self.busy and not self.got_frame and frame.isValid():
            image = frame.toImage()
            if not image.isNull():
                self.got_frame = True
                QTimer.singleShot(0, lambda: self._finish(image, path))

    def _finish(self, image, path=None) -> None:
        if self.busy is None or (path is not None and path != self.busy):
            return
        path, self.busy = self.busy, None
        self.timeout.stop()
        duration = 0
        if self.player is not None:
            duration = self.player.duration()
            self.player.stop()
            self.player.setSource(QUrl())
            self.player.deleteLater()
            self.player = self.buffer = None
        self.grabbed.emit(path, image, duration)
        QTimer.singleShot(0, self._next)


class Thumbnails(QObject):
    changed = Signal(str)  # key de la ruta

    def __init__(self, source: DataSource) -> None:
        super().__init__()
        self.source = source
        self.cache: OrderedDict[tuple[str, int], QPixmap] = OrderedDict()
        self.bytes = 0
        self.info: dict[str, tuple] = {}  # key -> (dims, duración)
        self.failed: set[str] = set()
        self.pending: set[tuple[str, int]] = set()
        self.wanted: dict[str, set[int]] = {}
        self.loader = ImageLoader()
        self.loader.done.connect(self._on_image)
        self.video = VideoGrabber(source)
        self.video.grabbed.connect(self._on_video)

    def get(self, entry: Entry, side: int) -> QPixmap | None:
        bucket = next((b for b in BUCKETS if b >= side), BUCKETS[-1])
        path_key = key(entry.path)
        info = self.info.get(path_key)
        if info:
            entry.dims, entry.duration = info
        pix = self.cache.get((path_key, bucket))
        if pix is not None:
            self.cache.move_to_end((path_key, bucket))
            return pix
        if path_key not in self.failed and not entry.virtual and (path_key, bucket) not in self.pending:
            self.pending.add((path_key, bucket))
            path = entry.path
            if entry.kind == "image":
                self.loader.submit((path_key, bucket), lambda: decode_image(self.source.read_bytes(path), bucket))
            elif entry.kind == "video":
                self.wanted.setdefault(path_key, set()).add(bucket)
                self.video.request(path)
        for other in BUCKETS[::-1]:  # mientras llega, cualquier tamaño ya cargado
            if (path_key, other) in self.cache:
                return self.cache[(path_key, other)]
        return None

    def cancel(self) -> None:
        for tag in self.loader.cancel():
            self.pending.discard(tag)
        for path in self.video.cancel():
            for bucket in self.wanted.pop(key(path), set()):
                self.pending.discard((key(path), bucket))

    def clear(self) -> None:
        self.cancel()
        self.cache.clear()
        self.info.clear()
        self.failed.clear()
        self.pending.clear()
        self.wanted.clear()
        self.bytes = 0

    def _store(self, cache_key, pix: QPixmap) -> None:
        old = self.cache.pop(cache_key, None)
        if old is not None:
            self.bytes -= old.width() * old.height() * 4
        self.cache[cache_key] = pix
        self.bytes += pix.width() * pix.height() * 4
        while self.bytes > CACHE_LIMIT and len(self.cache) > 1:
            _, old = self.cache.popitem(last=False)
            self.bytes -= old.width() * old.height() * 4

    def _on_image(self, tag, result, error) -> None:
        self.pending.discard(tag)
        if error:
            self.failed.add(tag[0])
        else:
            image, dims = result
            self.info[tag[0]] = (dims, None)
            self._store(tag, QPixmap.fromImage(image))
        self.changed.emit(tag[0])

    def _on_video(self, path: str, image, duration: int) -> None:
        path_key = key(path)
        buckets = self.wanted.pop(path_key, set())
        for bucket in buckets:
            self.pending.discard((path_key, bucket))
        if image is None:
            self.failed.add(path_key)
        else:
            self.info[path_key] = ((image.width(), image.height()), duration)
            from PySide6.QtCore import Qt

            for bucket in buckets:
                small = image.scaled(bucket, bucket, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
                self._store((path_key, bucket), QPixmap.fromImage(small))
        self.changed.emit(path_key)
