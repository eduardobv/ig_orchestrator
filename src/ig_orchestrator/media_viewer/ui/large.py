"""Large view: photo with zoom, video with sound and a strip of neighbours."""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt, QUrl, Signal
from PySide6.QtGui import QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QCheckBox, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QListView,
                               QPushButton, QSlider, QStackedWidget, QVBoxLayout, QWidget)

from ig_orchestrator.media_viewer.files import Entry
from ig_orchestrator.media_viewer.texts import t
from ig_orchestrator.media_viewer.ui.center import EntryModel, TileDelegate
from ig_orchestrator.media_viewer.ui.loading import Loader, Thumbnails, decode_image
from ig_orchestrator.media_viewer.view import human_duration, human_size


class ImageView(QGraphicsView):
    """Fitted to the window; wheel zooms, drag pans, double click toggles 1:1."""

    def __init__(self) -> None:
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.item = self.scene().addPixmap(QPixmap())
        self.item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(Qt.GlobalColor.black)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.fitted = True

    def show_pixmap(self, pixmap: QPixmap) -> None:
        self.item.setPixmap(pixmap)
        self.scene().setSceneRect(self.item.boundingRect())
        self.fit()

    def fit(self) -> None:
        self.fitted = True
        self.resetTransform()
        if not self.item.pixmap().isNull():
            self.fitInView(self.item, Qt.AspectRatioMode.KeepAspectRatio)

    def actual_size(self) -> None:
        self.fitted = False
        self.resetTransform()
        self.centerOn(self.item)

    def wheelEvent(self, event) -> None:
        factor = 1.2 if event.angleDelta().y() > 0 else 1 / 1.2
        if 0.03 < self.transform().m11() * factor < 16:
            self.fitted = False
            self.scale(factor, factor)

    def mouseDoubleClickEvent(self, event) -> None:
        self.actual_size() if self.fitted else self.fit()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.fitted:
            self.fit()


class LargeView(QWidget):
    closed = Signal()
    fullscreen_requested = Signal()
    delete_requested = Signal(object)  # Entry
    undo_requested = Signal()

    def __init__(self, thumbs: Thumbnails, model: EntryModel) -> None:
        super().__init__()
        self.model = model
        self.entry: Entry | None = None
        self.row = 0
        self._loader = Loader()
        self._loader.done.connect(self._on_loaded)
        self._buffer: QBuffer | None = None

        self.title = QLabel()
        self.image = ImageView()
        self.video = QVideoWidget()
        self.message = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.pages = QStackedWidget()
        for page in (self.image, self.video, self.message):
            self.pages.addWidget(page)

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.7)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.video)
        self.controls = self._build_controls()

        self.strip = QListView()
        self.strip.setModel(model)
        delegate = TileDelegate(thumbs, self)
        delegate.side, delegate.show_names = 84, False
        self.strip.setItemDelegate(delegate)
        self.strip.setFlow(QListView.Flow.LeftToRight)
        self.strip.setWrapping(False)
        self.strip.setUniformItemSizes(True)
        self.strip.setHorizontalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.strip.setFixedHeight(118)
        self.strip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.strip.clicked.connect(lambda index: self.show_row(index.row()))

        top = QHBoxLayout()
        top.addWidget(self._button(t("viewer.large.back"), self.close_view))
        top.addWidget(self.title, 1)
        for text, slot in (
            ("‹", lambda: self.step(-1)), ("›", lambda: self.step(1)),
            (t("viewer.large.fit"), self.image.fit),
            (t("viewer.large.actual"), self.image.actual_size),
            (t("viewer.large.fullscreen"), self.fullscreen_requested.emit),
            (t("viewer.large.strip"), lambda: self.strip.setVisible(not self.strip.isVisible())),
        ):
            top.addWidget(self._button(text, slot))
        self.delete_button = self._button(t("viewer.large.delete"), self.delete_current)
        top.addWidget(self.delete_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addLayout(top)
        layout.addWidget(self.pages, 1)
        layout.addWidget(self.controls)
        layout.addWidget(self.strip)

        for keys, slot in (
            (Qt.Key.Key_Left, lambda: self.step(-1)), (Qt.Key.Key_Right, lambda: self.step(1)),
            (Qt.Key.Key_Space, self.toggle_play), (Qt.Key.Key_Escape, self.close_view),
            (Qt.Key.Key_F, self.fullscreen_requested.emit),
            (Qt.Key.Key_Delete, self.delete_current),
            (QKeySequence.StandardKey.Undo, self.undo_requested.emit),
        ):
            shortcut = QShortcut(QKeySequence(keys), self, activated=slot)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)

    def _build_controls(self) -> QWidget:
        controls = QWidget()
        self.play_button = self._button("⏸", self.toggle_play)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.time = QLabel("0:00 / 0:00")
        volume = QSlider(Qt.Orientation.Horizontal)
        volume.setRange(0, 100)
        volume.setValue(70)
        volume.setFixedWidth(110)
        volume.valueChanged.connect(lambda value: self.audio.setVolume(value / 100))
        self.loop = QCheckBox(t("viewer.large.loop"))
        self.loop.setChecked(True)
        self.loop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.loop.toggled.connect(lambda _: self._apply_loop())
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.player.positionChanged.connect(self._on_position)
        self.player.durationChanged.connect(lambda duration: self.seek.setRange(0, duration))
        self.player.playingChanged.connect(
            lambda playing: self.play_button.setText("⏸" if playing else "▶"))
        row = QHBoxLayout(controls)
        row.setContentsMargins(0, 0, 0, 0)
        for widget in (self.play_button, self.seek, self.time, QLabel("🔊"), volume, self.loop):
            row.addWidget(widget)
        return controls

    def _button(self, text: str, slot) -> QPushButton:
        button = QPushButton(text)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(lambda _=False: slot())
        return button

    def delete_current(self) -> None:
        if self.entry is not None:
            self.delete_requested.emit(self.entry)

    def notice(self, text: str) -> None:
        if self.entry is not None:
            self._update_title()
            self.title.setText(f"{self.title.text()}      {text}")

    def _file_rows(self) -> list[int]:
        return [row for row, entry in enumerate(self.model.rows) if not entry.is_dir]

    def show_row(self, row: int) -> None:
        if not 0 <= row < len(self.model.rows):
            return
        self.release()
        self.row = row
        self.entry = entry = self.model.rows[row]
        self._update_title()
        index = self.model.index(row, 0)
        self.strip.setCurrentIndex(index)
        self.strip.scrollTo(index, QListView.ScrollHint.PositionAtCenter)
        self.controls.setVisible(entry.kind == "video")
        if entry.kind not in ("image", "video"):
            self._say(t("viewer.large.no_view", extension=entry.extension or "?"))
            return
        self._say(t("viewer.large.loading"))
        path, is_image = entry.path, entry.kind == "image"

        def load():
            data = path.read_bytes()
            return decode_image(data) if is_image else data

        self._loader.cancel()
        self._loader.submit((entry.key, is_image), load)

    def _update_title(self) -> None:
        files = self._file_rows()
        number = files.index(self.row) + 1 if self.row in files else 0
        self.title.setText(
            f"  {number} / {len(files)}   {self.entry.name}   ·   {human_size(self.entry.size)}")

    def sync(self) -> None:
        """The folder changed on disk: stay on the same file, or on its neighbour."""

        if self.entry is None:
            return
        files = self._file_rows()
        if not files:
            self.close_view()
            return
        row = self.model.row_of(self.entry.key)
        if row >= 0 and self.model.rows[row].signature == self.entry.signature:
            self.row = row
            self._update_title()
            self.strip.setCurrentIndex(self.model.index(row, 0))
            return
        if row < 0:
            row = next((r for r in files if r >= self.row), files[-1])
        self.show_row(row)

    def _on_loaded(self, tag, result, error) -> None:
        key, is_image = tag
        if self.entry is None or self.entry.key != key:
            return
        if error:
            self._say(t("viewer.large.unreadable", error=error))
        elif is_image:
            self.pages.setCurrentWidget(self.image)
            self.image.show_pixmap(QPixmap.fromImage(result[0]))
        else:
            self.pages.setCurrentWidget(self.video)
            self._buffer = QBuffer(self)
            self._buffer.setData(QByteArray(result))
            self._buffer.open(QIODevice.OpenModeFlag.ReadOnly)
            self.player.setSourceDevice(self._buffer, QUrl.fromLocalFile(str(self.entry.path)))
            self._apply_loop()
            self.player.play()

    def _say(self, text: str) -> None:
        self.message.setText(text)
        self.pages.setCurrentWidget(self.message)

    def step(self, delta: int) -> None:
        files = self._file_rows()
        if files and self.row in files:
            self.show_row(files[max(0, min(len(files) - 1, files.index(self.row) + delta))])

    def toggle_play(self) -> None:
        if self.entry is not None and self.entry.kind == "video":
            self.player.pause() if self.player.isPlaying() else self.player.play()

    def _apply_loop(self) -> None:
        self.player.setLoops(QMediaPlayer.Loops.Infinite if self.loop.isChecked() else 1)

    def _on_position(self, position: int) -> None:
        if not self.seek.isSliderDown():
            self.seek.setValue(position)
        now = human_duration(position) or "0:00"
        self.time.setText(f"{now} / {human_duration(self.player.duration()) or '0:00'}")

    def release(self) -> None:
        self.player.stop()
        self.player.setSource(QUrl())
        if self._buffer is not None:
            self._buffer.close()
            self._buffer.deleteLater()
            self._buffer = None
        self.image.item.setPixmap(QPixmap())

    def close_view(self) -> None:
        self.release()
        self.closed.emit()

    def stop(self) -> None:
        self.release()
        self._loader.stop()
