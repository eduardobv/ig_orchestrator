"""Vista grande: foto con zoom, vídeo con sonido y tira de vecinos."""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QModelIndex, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QCheckBox, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QListView,
                               QPushButton, QSlider, QStackedWidget, QVBoxLayout, QWidget)

from center import EntryModel, TileDelegate
from data_source import DataSource, Entry
from style import human_duration, human_size
from thumbs import ImageLoader, Thumbnails, decode_image


class ImageView(QGraphicsView):
    """Ajustada a la ventana; la rueda hace zoom, arrastrar desplaza, doble clic alterna 1:1."""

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

    def set_pixmap(self, pix: QPixmap) -> None:
        self.item.setPixmap(pix)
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


class Viewer(QWidget):
    closed = Signal(str)  # ruta del último elemento visto
    delete_requested = Signal(object)
    undo_requested = Signal()
    fullscreen_requested = Signal()

    def __init__(self, source: DataSource, thumbs: Thumbnails, model: EntryModel) -> None:
        super().__init__()
        self.source, self.model = source, model
        self.entry: Entry | None = None
        self.position = 0
        self.loader = ImageLoader(workers=1)
        self.loader.done.connect(self._on_loaded)

        self.title = QLabel()
        self.image = ImageView()
        self.video = QVideoWidget()
        self.message = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.pages = QStackedWidget()
        for page in (self.image, self.video, self.message):
            self.pages.addWidget(page)

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.video)
        self.buffer: QBuffer | None = None

        self.play_button = self._button("⏸", self.toggle_play)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.time = QLabel("0:00 / 0:00")
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(70)
        self.volume.setFixedWidth(110)
        self.loop = QCheckBox("Repetir")
        self.loop.setChecked(True)
        self.audio.setVolume(0.7)
        self.volume.valueChanged.connect(lambda v: self.audio.setVolume(v / 100))
        self.loop.toggled.connect(self._apply_loop)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.player.positionChanged.connect(self._on_position)
        self.player.durationChanged.connect(lambda d: self.seek.setRange(0, d))
        self.player.playingChanged.connect(lambda on: self.play_button.setText("⏸" if on else "▶"))
        self.controls = QWidget()
        row = QHBoxLayout(self.controls)
        row.setContentsMargins(0, 0, 0, 0)
        for widget in (self.play_button, self.seek, self.time, QLabel("🔊"), self.volume, self.loop):
            row.addWidget(widget)

        self.strip_delegate = TileDelegate(thumbs, self)
        self.strip_delegate.side, self.strip_delegate.show_names = 84, False
        self.strip = QListView()
        self.strip.setModel(model)
        self.strip.setItemDelegate(self.strip_delegate)
        self.strip.setFlow(QListView.Flow.LeftToRight)
        self.strip.setUniformItemSizes(True)
        self.strip.setLayoutMode(QListView.LayoutMode.Batched)
        self.strip.setHorizontalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.strip.setFixedHeight(118)
        self.strip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.strip.clicked.connect(lambda i: self.show_row(i.row()))

        top = QHBoxLayout()
        top.addWidget(self._button("← Volver (Esc)", self.close_viewer))
        top.addWidget(self.title, 1)
        for text, slot in (
            ("‹", lambda: self.step(-1)), ("›", lambda: self.step(1)), ("Ajustar", self.image.fit),
            ("Tamaño real", self.image.actual_size), ("Pantalla completa (F)", self.fullscreen_requested.emit),
            ("Tira", lambda: self.strip.setVisible(not self.strip.isVisible())),
            ("Eliminar (Supr)", self.delete_current),
        ):
            top.addWidget(self._button(text, slot))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addLayout(top)
        layout.addWidget(self.pages, 1)
        layout.addWidget(self.controls)
        layout.addWidget(self.strip)

        for keys, slot in (
            (Qt.Key.Key_Left, lambda: self.step(-1)), (Qt.Key.Key_Right, lambda: self.step(1)),
            (Qt.Key.Key_Delete, self.delete_current), (Qt.Key.Key_Space, self.toggle_play),
            (QKeySequence.StandardKey.Undo, self.undo_requested.emit), (Qt.Key.Key_Escape, self.close_viewer),
            (Qt.Key.Key_F, self.fullscreen_requested.emit),
        ):
            shortcut = QShortcut(QKeySequence(keys), self, activated=slot)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)

    def _button(self, text, slot) -> QPushButton:
        button = QPushButton(text)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(lambda _=False: slot())
        return button

    # ------------------------------------------------------------------ navegación
    def media_rows(self) -> list[int]:
        return [i for i, e in enumerate(self.model.rows) if not e.is_dir]

    def show_row(self, row: int) -> None:
        if not 0 <= row < len(self.model.rows):
            return
        self.release()
        self.position = row
        self.entry = entry = self.model.rows[row]
        files = self.media_rows()
        number = files.index(row) + 1 if row in files else 0
        self.title.setText(f"  {number} / {len(files)}   {entry.name}   ·   {human_size(entry.size)}")
        index: QModelIndex = self.model.index(row, 0)
        self.strip.setCurrentIndex(index)
        self.strip.scrollTo(index, QListView.ScrollHint.PositionAtCenter)
        self.controls.setVisible(entry.kind == "video")
        if entry.kind not in ("image", "video") or entry.virtual:
            self._message(f"Sin vista para .{entry.ext}")
            return
        self._message("Cargando…")
        path, is_image = entry.path, entry.kind == "image"

        def load():
            data = self.source.read_bytes(path)
            return decode_image(data, None) if is_image else data

        self.loader.cancel()
        self.loader.submit((path, is_image), load)

    def _on_loaded(self, tag, result, error) -> None:
        path, is_image = tag
        if self.entry is None or self.entry.path != path:
            return
        if error:
            self._message(f"No se pudo leer: {error}")
        elif is_image:
            self.pages.setCurrentWidget(self.image)
            self.image.set_pixmap(QPixmap.fromImage(result[0]))
        else:
            self.pages.setCurrentWidget(self.video)
            self.buffer = QBuffer(self)
            self.buffer.setData(QByteArray(result))
            self.buffer.open(QIODevice.OpenModeFlag.ReadOnly)
            self.player.setSourceDevice(self.buffer, QUrl.fromLocalFile(path))
            self._apply_loop()
            self.player.play()

    def _message(self, text: str) -> None:
        self.message.setText(text)
        self.pages.setCurrentWidget(self.message)

    def step(self, delta: int) -> None:
        files = self.media_rows()
        if files and self.position in files:
            self.show_row(files[max(0, min(len(files) - 1, files.index(self.position) + delta))])

    def reshow(self) -> None:
        """Tras eliminar o deshacer: el elemento que ocupa ahora la misma posición."""
        files = self.media_rows()
        if not files:
            self.close_viewer()
            return
        self.show_row(next((r for r in files if r >= self.position), files[-1]))

    def delete_current(self) -> None:
        if self.entry is not None:
            self.delete_requested.emit(self.entry)

    def toggle_play(self) -> None:
        if self.entry is not None and self.entry.kind == "video":
            self.player.pause() if self.player.isPlaying() else self.player.play()

    def _apply_loop(self) -> None:
        self.player.setLoops(QMediaPlayer.Loops.Infinite if self.loop.isChecked() else 1)

    def _on_position(self, position: int) -> None:
        if not self.seek.isSliderDown():
            self.seek.setValue(position)
        self.time.setText(f"{human_duration(position) or '0:00'} / {human_duration(self.player.duration()) or '0:00'}")

    def release(self) -> None:
        self.player.stop()
        self.player.setSource(QUrl())
        if self.buffer is not None:
            self.buffer.close()
            self.buffer.deleteLater()
            self.buffer = None
        self.image.item.setPixmap(QPixmap())

    def close_viewer(self) -> None:
        path = self.entry.path if self.entry else ""
        self.release()
        self.entry = None
        self.closed.emit(path)
