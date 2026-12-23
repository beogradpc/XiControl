"""A layout that places its widgets left to right and wraps to a new row when the space runs out."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout


class FlowLayout(QLayout):
    """Lays children out left-to-right, wrapping to new rows (like CSS flex-wrap). Every child keeps its
    natural size, so button texts are never cut off."""

    def __init__(self, parent=None, spacing=14):
        super().__init__(parent)
        self._items = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def set_spacing(self, spacing: int):
        self._spacing = spacing
        self.invalidate()

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect, test):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = r.x(), r.y(), 0
        for it in self._items:
            if it.widget() is not None and it.widget().isHidden():
                continue
            hint = it.sizeHint()
            nx = x + hint.width() + self._spacing
            if nx - self._spacing > r.right() + 1 and line_h > 0:
                x = r.x()
                y += line_h + self._spacing
                nx = x + hint.width() + self._spacing
                line_h = 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x = nx
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()


class TileGrid(QLayout):
    """A grid of equally wide tiles that always fills the row: as many columns as fit at the tiles'
    minimum width, and the spare width shared out among them (up to `stretch` times the minimum). All
    grids of the same width get the same columns, so the groups of the home screen line up."""

    def __init__(self, parent=None, spacing=14, min_width=232, stretch=1.5):
        super().__init__(parent)
        self._items = []
        self._spacing = spacing
        self._min_width = min_width
        self._stretch = stretch
        self.setContentsMargins(0, 0, 0, 0)

    def set_metrics(self, spacing: int, min_width: int):
        self._spacing, self._min_width = spacing, min_width
        self.invalidate()

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        m = self.contentsMargins()
        height = max((it.minimumSize().height() for it in self._visible()), default=0)
        return QSize(self._min_width + m.left() + m.right(), height + m.top() + m.bottom())

    def _visible(self):
        return [it for it in self._items if it.widget() is None or not it.widget().isHidden()]

    def columns(self, width: int) -> tuple[int, int]:
        """(number of columns, width of one tile) for a row this wide."""
        cols = max(1, (width + self._spacing) // (self._min_width + self._spacing))
        each = (width - (cols - 1) * self._spacing) // cols
        return cols, max(self._min_width, min(each, int(self._min_width * self._stretch)))

    def _do_layout(self, rect, test):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        items = self._visible()
        if not items:
            return 0
        cols, each = self.columns(r.width())
        y, line_h = r.y(), 0
        for i, it in enumerate(items):
            col = i % cols
            if col == 0 and i:
                y += line_h + self._spacing
                line_h = 0
            h = it.sizeHint().height()
            if not test:
                it.setGeometry(QRect(QPoint(r.x() + col * (each + self._spacing), y), QSize(each, h)))
            line_h = max(line_h, h)
        return y + line_h - rect.y() + m.bottom()
