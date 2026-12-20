"""Light and dark palettes and the few drawn icons."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPalette, QPolygonF

ACCENT = "#2563EB"  # same blue as the Tk app
MUTED = "#8b929a"

_LIGHT = {"window": "#F7F8FA", "base": "#FFFFFF", "alt": "#F1F3F6", "text": "#1F2933", "off": "#9ca3af"}
_DARK = {"window": "#1c1e21", "base": "#25282c", "alt": "#2b2f34", "text": "#e6e8eb", "off": "#5f666e"}


def apply_theme(app, dark: bool) -> None:
    colors = _DARK if dark else _LIGHT
    role = QPalette.ColorRole
    palette = QPalette()
    for target, value in (
        (role.Window, colors["window"]), (role.Button, colors["base"]), (role.Base, colors["base"]),
        (role.AlternateBase, colors["alt"]), (role.ToolTipBase, colors["base"]),
        (role.Text, colors["text"]), (role.WindowText, colors["text"]), (role.ButtonText, colors["text"]),
        (role.ToolTipText, colors["text"]), (role.PlaceholderText, MUTED), (role.Mid, MUTED),
        (role.Highlight, ACCENT), (role.HighlightedText, "#ffffff"),
    ):
        palette.setColor(target, QColor(value))
    for target in (role.Text, role.WindowText, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, target, QColor(colors["off"]))
    app.setStyle("Fusion")
    app.setPalette(palette)
    app.setFont(QFont("Segoe UI", 10))


def draw_folder(painter: QPainter, rect: QRectF) -> None:
    side = min(rect.width(), rect.height()) * 0.72
    body = QRectF(rect.center().x() - side / 2, rect.center().y() - side * 0.36, side, side * 0.72)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#d9a441"))
    painter.drawRoundedRect(QRectF(body.left(), body.top() - side * 0.09, side * 0.42, side * 0.2), 4, 4)
    painter.setBrush(QColor("#f2c14e"))
    painter.drawRoundedRect(body, 5, 5)


def draw_play(painter: QPainter, center: QPointF, radius: float) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 140))
    painter.drawEllipse(center, radius, radius)
    painter.setBrush(QColor("#ffffff"))
    painter.drawPolygon(QPolygonF([
        center + QPointF(-radius * 0.3, -radius * 0.45),
        center + QPointF(radius * 0.5, 0),
        center + QPointF(-radius * 0.3, radius * 0.45),
    ]))


def draw_badge(painter: QPainter, rect: QRectF, text: str, right: bool) -> None:
    """Dark label at a bottom corner of a tile."""

    metrics = painter.fontMetrics()
    if not right:  # a long name must not cover the duration
        text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, int(rect.width() * 0.6))
    width = metrics.horizontalAdvance(text) + 10
    x = rect.right() - width - 4 if right else rect.left() + 4
    box = QRectF(x, rect.bottom() - 22, width, 18)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 160))
    painter.drawRoundedRect(box, 4, 4)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
