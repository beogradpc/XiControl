"""The device pictures of the home screen: simple line icons drawn by the app itself (no image files, no
fonts), one for each kind of device that xc.catalog.classify() tells apart. They take the colours of the
theme, so they look the same on every Windows version and in light and dark mode."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import theme

# Every icon is drawn on a 24 x 24 grid: a function that returns (outline path, [filled dots as (x, y, r)]).


def _rrect(path: QPainterPath, x, y, w, h, r):
    path.addRoundedRect(QRectF(x, y, w, h), r, r)


def _line(path: QPainterPath, x1, y1, x2, y2):
    path.moveTo(x1, y1)
    path.lineTo(x2, y2)


def _circle(path: QPainterPath, cx, cy, r):
    path.addEllipse(QPointF(cx, cy), r, r)


def _arc(path: QPainterPath, cx, cy, r, start, sweep):
    rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)
    path.arcMoveTo(rect, start)
    path.arcTo(rect, start, sweep)


def _light():
    p = QPainterPath()
    rect = QRectF(6, 3, 12, 12)
    p.arcMoveTo(rect, -50)
    p.arcTo(rect, -50, 280)
    p.lineTo(9.6, 16.6)
    p.lineTo(14.4, 16.6)
    p.closeSubpath()
    _line(p, 9.8, 19, 14.2, 19)
    _line(p, 11, 21.3, 13, 21.3)
    return p, []


def _plug():
    p = QPainterPath()
    _circle(p, 12, 12, 8.6)
    return p, [(8.8, 12, 1.35), (15.2, 12, 1.35)]


def _strip():
    p = QPainterPath()
    _rrect(p, 2.6, 7.6, 18.8, 8.8, 4.4)
    return p, [(7.3, 12, 1.2), (12, 12, 1.2), (16.7, 12, 1.2)]


def _switch():
    p = QPainterPath()
    _rrect(p, 4.6, 3.4, 14.8, 17.2, 3.2)
    _rrect(p, 9.6, 7.4, 4.8, 9.2, 2.4)
    return p, [(12, 10, 1.1)]


def _purifier():
    p = QPainterPath()
    _rrect(p, 6.4, 3, 11.2, 18, 3.4)
    _circle(p, 12, 7.6, 1.9)
    for y in (12.4, 15, 17.6):
        _line(p, 9.6, y, 14.4, y)
    return p, []


def _fan():
    p = QPainterPath()
    _circle(p, 12, 12, 8.7)
    for a in (90, 210, 330):
        rad, bend = math.radians(a), math.radians(a + 55)
        p.moveTo(12, 12)
        p.quadTo(12 + 4.4 * math.cos(bend), 12 - 4.4 * math.sin(bend),
                 12 + 6.2 * math.cos(rad), 12 - 6.2 * math.sin(rad))
    return p, [(12, 12, 1.3)]


def _drop(p: QPainterPath, cx, top, bottom, half):
    r = half
    cy = bottom - r
    p.moveTo(cx, top)
    p.cubicTo(cx - half * 0.55, top + (cy - top) * 0.45, cx - half, cy - r * 0.55, cx - half, cy)
    p.cubicTo(cx - half, cy + r * 0.55, cx - r * 0.55, bottom, cx, bottom)
    p.cubicTo(cx + r * 0.55, bottom, cx + half, cy + r * 0.55, cx + half, cy)
    p.cubicTo(cx + half, cy - r * 0.55, cx + half * 0.55, top + (cy - top) * 0.45, cx, top)


def _humidifier():
    p = QPainterPath()
    _rrect(p, 6, 11.4, 12, 9.4, 3)
    for x, top in ((8.8, 5.2), (12, 3.4), (15.2, 5.2)):
        _line(p, x, 8.4, x, top)
    return p, []


def _water():
    p = QPainterPath()
    _drop(p, 12, 3.2, 20.8, 6.2)
    _arc(p, 12, 14.6, 3.2, 200, 70)
    return p, []


def _heater():
    p = QPainterPath()
    _rrect(p, 3.8, 5, 16.4, 12.6, 2.6)
    for x in (8.2, 12, 15.8):
        _line(p, x, 8.4, x, 14.2)
    _line(p, 7, 17.6, 7, 20.4)
    _line(p, 17, 17.6, 17, 20.4)
    return p, []


def _ac():
    p = QPainterPath()
    _rrect(p, 2.8, 4.6, 18.4, 8.4, 2.6)
    _line(p, 6.4, 9.8, 17.6, 9.8)
    _line(p, 8, 16, 7, 19.6)
    _line(p, 12, 16, 12, 20.2)
    _line(p, 16, 16, 17, 19.6)
    return p, []


def _vacuum():
    p = QPainterPath()
    _circle(p, 12, 12, 8.7)
    _line(p, 4.6, 8.4, 19.4, 8.4)
    _circle(p, 12, 14, 2.4)
    return p, []


def _camera():
    p = QPainterPath()
    _circle(p, 12, 10, 6.8)
    _circle(p, 12, 10, 2.6)
    _line(p, 12, 16.8, 12, 20.2)
    _line(p, 8.4, 20.4, 15.6, 20.4)
    return p, []


def _doorbell():
    p = QPainterPath()
    p.moveTo(5.4, 16.6)
    p.lineTo(7.4, 14.2)
    p.lineTo(7.4, 10.4)
    rect = QRectF(7.4, 5.2, 9.2, 9.6)
    p.arcTo(rect, 180, -180)
    p.lineTo(16.6, 14.2)
    p.lineTo(18.6, 16.6)
    p.closeSubpath()
    _arc(p, 12, 17.6, 2.2, 200, 140)
    _line(p, 12, 3.2, 12, 5)
    return p, []


def _sensor():
    p = QPainterPath()
    p.moveTo(10, 13.9)
    p.lineTo(10, 5.4)
    p.arcTo(QRectF(10, 3.4, 4, 4), 180, -180)
    p.lineTo(14, 13.9)
    p.arcTo(QRectF(8.2, 13.2, 7.6, 7.6), 58, -296)
    _line(p, 12, 9.4, 12, 15.4)
    return p, [(12, 17, 1.6)]


def _door():
    p = QPainterPath()
    _rrect(p, 6.6, 3.2, 10.8, 17.6, 1.6)
    _line(p, 4, 20.8, 20, 20.8)
    return p, [(14.4, 12.4, 1.1)]


def _motion():
    p = QPainterPath()
    for r in (5, 9.4, 13.8):
        _arc(p, 5.4, 18.6, r, 8, 74)
    return p, [(5.8, 18.2, 1.7)]


def _plant():
    p = QPainterPath()
    _line(p, 12, 20.8, 12, 11)
    p.moveTo(12, 14.2)
    p.quadTo(6.2, 14.4, 5.2, 8.6)
    p.quadTo(11, 8.4, 12, 14.2)
    p.moveTo(12, 11.4)
    p.quadTo(17.8, 11.2, 18.8, 5.2)
    p.quadTo(13, 5.6, 12, 11.4)
    return p, []


def _gateway():
    p = QPainterPath()
    _rrect(p, 4, 13.4, 16, 7, 2.6)
    _line(p, 12, 13.4, 12, 9.6)
    _arc(p, 12, 9.6, 3.2, 25, 130)
    _arc(p, 12, 9.6, 6.4, 32, 116)
    return p, [(8, 16.9, 1.1)]


def _curtain():
    p = QPainterPath()
    _line(p, 3.2, 4.2, 20.8, 4.2)
    p.moveTo(5, 4.4)
    p.lineTo(5, 20.4)
    p.lineTo(9, 20.4)
    p.cubicTo(8.4, 14.6, 9.8, 9.4, 11, 4.4)
    p.moveTo(19, 4.4)
    p.lineTo(19, 20.4)
    p.lineTo(15, 20.4)
    p.cubicTo(15.6, 14.6, 14.2, 9.4, 13, 4.4)
    return p, []


def _lock():
    p = QPainterPath()
    _rrect(p, 5.4, 10.4, 13.2, 10.2, 2.6)
    p.moveTo(8.4, 10.4)
    p.lineTo(8.4, 7.6)
    p.arcTo(QRectF(8.4, 4, 7.2, 7.2), 180, -180)
    p.lineTo(15.6, 10.4)
    _line(p, 12, 15.4, 12, 17.4)
    return p, [(12, 14.8, 1.2)]


def _speaker():
    p = QPainterPath()
    _rrect(p, 6.4, 3, 11.2, 18, 3)
    _circle(p, 12, 14.4, 3)
    return p, [(12, 7.2, 1.1)]


def _tv():
    p = QPainterPath()
    _rrect(p, 2.8, 4.4, 18.4, 12.2, 2.2)
    _line(p, 12, 16.6, 12, 19.8)
    _line(p, 8.2, 20, 15.8, 20)
    return p, []


def _kitchen():
    p = QPainterPath()
    _rrect(p, 5.4, 9.6, 13.2, 10.2, 3)
    _line(p, 3.8, 9.6, 20.2, 9.6)
    _line(p, 10.2, 6.6, 13.8, 6.6)
    _line(p, 12, 6.6, 12, 9.6)
    _line(p, 2.8, 12.8, 5.4, 12.8)
    _line(p, 18.6, 12.8, 21.2, 12.8)
    return p, []


def _appliance():
    p = QPainterPath()
    _rrect(p, 4.4, 3, 15.2, 18, 2.6)
    _line(p, 4.4, 7.6, 19.6, 7.6)
    _circle(p, 12, 13.8, 3.9)
    return p, [(7.6, 5.3, 0.9)]


def _pet():
    p = QPainterPath()
    p.moveTo(12, 12.2)
    p.cubicTo(9.2, 12.2, 6.8, 15.6, 8, 17.8)
    p.cubicTo(9.1, 19.8, 10.8, 18.8, 12, 18.8)
    p.cubicTo(13.2, 18.8, 14.9, 19.8, 16, 17.8)
    p.cubicTo(17.2, 15.6, 14.8, 12.2, 12, 12.2)
    return p, [(6.9, 10.6, 1.5), (10.1, 6.8, 1.5), (13.9, 6.8, 1.5), (17.1, 10.6, 1.5)]


def _remote():
    p = QPainterPath()
    _rrect(p, 7.4, 2.6, 9.2, 18.8, 3)
    _circle(p, 12, 7.4, 1.9)
    return p, [(10.3, 12.4, 0.9), (13.7, 12.4, 0.9), (10.3, 15.8, 0.9), (13.7, 15.8, 0.9)]


def _other():
    p = QPainterPath()
    p.moveTo(12, 3)
    for x, y in ((19.8, 7.4), (19.8, 16.6), (12, 21), (4.2, 16.6), (4.2, 7.4)):
        p.lineTo(x, y)
    p.closeSubpath()
    p.moveTo(4.2, 7.4)
    p.lineTo(12, 11.8)
    p.lineTo(19.8, 7.4)
    _line(p, 12, 11.8, 12, 21)
    return p, []


ICONS = {
    "light": _light, "plug": _plug, "strip": _strip, "switch": _switch, "purifier": _purifier, "fan": _fan,
    "humidifier": _humidifier, "water": _water, "heater": _heater, "ac": _ac, "vacuum": _vacuum,
    "camera": _camera, "doorbell": _doorbell, "sensor": _sensor, "door": _door, "motion": _motion,
    "plant": _plant, "gateway": _gateway, "curtain": _curtain, "lock": _lock, "speaker": _speaker, "tv": _tv,
    "kitchen": _kitchen, "appliance": _appliance, "pet": _pet, "remote": _remote, "other": _other,
    # categories whose picture has another name
    "air": _purifier, "climate": _heater,
}
_CACHE: dict[str, tuple[QPainterPath, list]] = {}


def icon_shape(name: str) -> tuple[QPainterPath, list]:
    if name not in _CACHE:
        _CACHE[name] = ICONS.get(name, _other)()
    return _CACHE[name]


def paint_icon(p: QPainter, name: str, rect: QRectF, color: QColor, width: float = 1.7):
    """Draws the icon `name` into `rect` (kept square, centred)."""
    path, dots = icon_shape(name)
    side = min(rect.width(), rect.height())
    scale = side / 24.0
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(rect.x() + (rect.width() - side) / 2, rect.y() + (rect.height() - side) / 2)
    p.scale(scale, scale)
    pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    for x, y, r in dots:
        p.drawEllipse(QPointF(x, y), r, r)
    p.restore()


class DeviceIcon(QWidget):
    """A device's picture on a soft rounded square: tinted with the accent colour while the device is on
    (or simply reachable, for devices without a switch), grey otherwise."""

    def __init__(self, name: str = "other", size: int = 44, parent=None):
        super().__init__(parent)
        self._name = name if name in ICONS else "other"
        self._size = size
        self._on = False
        self._dim = False
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def sizeHint(self):
        return QSize(self._size, self._size)

    def icon_name(self) -> str:
        return self._name

    def set_icon(self, name: str):
        name = name if name in ICONS else "other"
        if name != self._name:
            self._name = name
            self.update()

    def is_on(self) -> bool:
        return self._on

    def set_on(self, on: bool, dim: bool = False):
        """dim: the device is offline - the picture fades."""
        on, dim = bool(on), bool(dim)
        if (on, dim) != (self._on, self._dim):
            self._on, self._dim = on, dim
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = float(self._size)
        bg = theme.qc("accent_soft" if self._on else "fill")
        fg = theme.qc("accent") if self._on else theme.qc("text")
        if not self._on:
            fg.setAlphaF(0.42 if self._dim else 0.72)
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        radius = s * 0.3
        p.drawRoundedRect(QRectF(0, 0, s, s), radius, radius)
        inset = s * 0.19
        paint_icon(p, self._name, QRectF(inset, inset, s - 2 * inset, s - 2 * inset), fg,
                   width=1.7 if s < 60 else 1.5)
        p.end()
