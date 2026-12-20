"""Tema claro y oscuro (claro = colores de la app), formatos e iconos dibujados."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPalette, QPolygonF

# Los mismos que el catálogo (gui/catalog/colors.py).
TONES = {
    "favorite": "#d9ead3",
    "inactive": "#fff2cc",
    "deleted": "#f4cccc",
    "disabled": "#f4cccc",
    "archived": "#e8eaed",
    "changed": "#cfe2f3",
}
ACCENT = "#2563EB"


def apply_theme(app, dark: bool) -> None:
    colors = (
        dict(window="#1c1e21", base="#25282c", alt="#2b2f34", text="#e6e8eb", button="#2f3338", mid="#8b929a")
        if dark
        else dict(window="#F7F8FA", base="#FFFFFF", alt="#F1F3F6", text="#1F2933", button="#FFFFFF", mid="#6b7280")
    )
    app.setStyle("Fusion")
    palette = QPalette()
    roles = QPalette.ColorRole
    for role, name in (
        (roles.Window, "window"), (roles.Base, "base"), (roles.AlternateBase, "alt"), (roles.Text, "text"),
        (roles.WindowText, "text"), (roles.Button, "button"), (roles.ButtonText, "text"),
        (roles.ToolTipBase, "base"), (roles.ToolTipText, "text"), (roles.PlaceholderText, "mid"),
        (roles.Mid, "mid"),
    ):
        palette.setColor(role, QColor(colors[name]))
    palette.setColor(roles.Highlight, QColor(ACCENT))
    palette.setColor(roles.HighlightedText, QColor("#ffffff"))
    disabled = QPalette.ColorGroup.Disabled
    for role in (roles.Text, roles.WindowText, roles.ButtonText):
        palette.setColor(disabled, role, QColor("#9ca3af" if not dark else "#5f666e"))
    app.setPalette(palette)
    app.setFont(QFont("Segoe UI", 10))


def human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            text = f"{value:.0f}" if unit in ("B", "KB") else f"{value:.1f}".replace(".", ",")
            return f"{text} {unit}"
        value /= 1024
    return ""


def human_duration(ms: int | None) -> str:
    if not ms:
        return ""
    seconds = round(ms / 1000)
    return f"{seconds // 60}:{seconds % 60:02d}"


def draw_folder(painter: QPainter, rect: QRectF) -> None:
    side = min(rect.width(), rect.height()) * 0.72
    box = QRectF(rect.center().x() - side / 2, rect.center().y() - side * 0.36, side, side * 0.72)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#d9a441"))
    painter.drawRoundedRect(QRectF(box.left(), box.top() - side * 0.09, side * 0.42, side * 0.2), 4, 4)
    painter.setBrush(QColor("#f2c14e"))
    painter.drawRoundedRect(box, 5, 5)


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
