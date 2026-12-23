"""Home screen: room filter chips, pinned actions and a grid of device tiles with a quick power button and a
right-click menu."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QLinearGradient, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu,
                               QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from xc.catalog import CATEGORY_ORDER, classify
from xc.order import fold, natural_key, room_id, status_rank

from . import theme
from .flow import FlowLayout, TileGrid
from .icons import DeviceIcon
from .theme import LinkMark, PowerButton, repolish


TILE_SIZES = {"small": (228, 60), "medium": (236, 160), "large": (300, 226)}
TILE_SIZE_NAMES = {"small": "Small - the name only", "medium": "Medium - the main readings",
                   "large": "Large - all readings"}
GROUP_NAMES = {"room": "Rooms", "type": "Kind of device", "none": "No groups"}
SORT_NAMES = {"name": "Name", "status": "What is on first", "type": "Kind of device"}
LOW_BATTERY = 15          # percent: at or below this a tile shows a warning mark
PINNED, NO_ROOM = "\x00pinned", "\x7fno-room"   # group ids that can't be the name of a room


class StatusDot(QWidget):
    """The small coloured dot in front of a tile's status line."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._colour = "fill2"
        self.setFixedSize(8, 8)

    def set_colour(self, name: str):
        if name != self._colour:
            self._colour = name
            self.update()

    def colour(self) -> str:
        return self._colour

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(theme.qc(self._colour))
        p.drawEllipse(QRectF(0.5, 0.5, 7, 7))
        p.end()


class DeviceTile(QFrame):
    """One device on the home screen. Three sizes: small (icon and name), medium (status and the main
    readings in one line) and large (status and up to six readings with their names). A tile is as high
    as its size says and at least as wide; the grid may make it wider to fill the row."""
    clicked = Signal(str)
    power = Signal(str, bool)
    menu_requested = Signal(str, QPoint)   # did, global position

    def __init__(self, info: dict, size: str = "medium", parent=None, kind=None):
        super().__init__(parent)
        self.setObjectName("Tile")
        self.did = str(info["did"])
        self.size_name = size if size in TILE_SIZES else "medium"
        self.W, self.H = TILE_SIZES[self.size_name]
        self.setMinimumWidth(self.W)
        self.setFixedHeight(self.H)
        self.resize(self.W, self.H)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        small, large = self.size_name == "small", self.size_name == "large"
        self.kind = kind or classify(info.get("model", ""), info.get("urn", ""))
        self.icon = DeviceIcon(self.kind.icon, 36 if small else 44)
        self.icon.setToolTip(self.kind.label)
        self.star = QLabel("★")
        self.star.setObjectName("Star")
        self.star.setToolTip("Pinned to the top of the home screen")
        self.star.hide()
        self.badge = QLabel("⬆")
        self.badge.setObjectName("Badge")
        self.badge.hide()
        self.warn = QLabel("!")
        self.warn.setObjectName("BadgeWarn")
        self.warn.setAlignment(Qt.AlignCenter)
        self.warn.setFixedSize(18, 18)
        self.warn.hide()
        self.pwr = PowerButton(28 if small else 34)
        self.pwr.hide()
        self.pwr.toggled_by_user.connect(lambda on: self.power.emit(self.did, on))
        self.room = QLabel("")               # the room, on tiles that aren't under their room's heading
        self.room.setObjectName("TileRoom")
        self.room.hide()
        self.name = QLabel(info.get("name") or info.get("model") or self.did)
        self.name.setObjectName("TileName")
        self.link = LinkMark(14 if small else 15)   # local network or Mi cloud - in front of the name
        self.dot = StatusDot()
        self.status = QLabel("…")
        self.status.setObjectName("TileStatus")
        self.metrics = QLabel("")            # medium: the main readings in one line
        self.metrics.setObjectName("TileMetrics")
        self.cells: list[tuple[QLabel, QLabel]] = []   # large: (value, name) per reading
        self._on_look = False
        self._offline = False
        self._status_text = "…"
        self._readings: list[tuple[str, str, str]] = []
        self._room_text = ""
        if small:
            lay = QHBoxLayout(self)
            lay.setContentsMargins(12, 8, 12, 8)
            lay.setSpacing(10)
            lay.addWidget(self.icon)
            names = QHBoxLayout()
            names.setSpacing(5)
            names.addWidget(self.link)
            names.addWidget(self.name, 1)
            lay.addLayout(names, 1)
            lay.addWidget(self.star)
            lay.addWidget(self.warn)
            lay.addWidget(self.badge)
            lay.addWidget(self.pwr)
            self.status.hide()
            self.dot.hide()
            self.metrics.hide()
        else:
            lay = QVBoxLayout(self)
            lay.setContentsMargins(16, 14, 14, 13)
            lay.setSpacing(2)
            top = QHBoxLayout()
            top.setSpacing(6)
            top.addWidget(self.icon)
            marks = QHBoxLayout()
            marks.setSpacing(4)
            marks.addWidget(self.star)
            marks.addWidget(self.warn)
            marks.addWidget(self.badge)
            top.addLayout(marks)
            top.setAlignment(marks, Qt.AlignTop)
            top.addStretch(1)
            top.addWidget(self.room, 0, Qt.AlignTop)
            top.addWidget(self.pwr, 0, Qt.AlignTop)
            lay.addLayout(top)
            lay.addStretch(1)
            names = QHBoxLayout()
            names.setSpacing(5)
            names.addWidget(self.link)
            names.addWidget(self.name, 1)
            lay.addLayout(names)
            row = QHBoxLayout()
            row.setSpacing(6)
            row.addWidget(self.dot, 0, Qt.AlignVCenter)
            row.addWidget(self.status, 1)
            lay.addLayout(row)
            if large:
                self.metrics.hide()
                grid = QGridLayout()
                grid.setContentsMargins(0, 8, 0, 0)
                grid.setHorizontalSpacing(10)
                grid.setVerticalSpacing(5)
                for i in range(6):
                    cell = QVBoxLayout()
                    cell.setSpacing(0)
                    value = QLabel("")
                    value.setObjectName("TileValue")
                    label = QLabel("")
                    label.setObjectName("TileLabel")
                    cell.addWidget(value)
                    cell.addWidget(label)
                    grid.addLayout(cell, i // 2, i % 2)
                    self.cells.append((value, label))
                grid.setColumnStretch(0, 1)
                grid.setColumnStretch(1, 1)
                lay.addLayout(grid)
            else:
                lay.addSpacing(4)
                lay.addWidget(self.metrics)
        self._fx = QGraphicsOpacityEffect(self)
        self._fx.setEnabled(False)
        self.setGraphicsEffect(self._fx)
        self._full_name = self.name.text()
        self._fit()
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda pos: self.menu_requested.emit(self.did, self.mapToGlobal(pos)))

    def sizeHint(self):
        return QSize(self.W, self.H)

    def minimumSizeHint(self):
        return QSize(TILE_SIZES[self.size_name][0], self.H)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.width() != self.W:
            self.W = self.width()
            self._fit()

    # -- what the tile shows --------------------------------------------------------------------------
    def set_kind(self, kind):
        """The kind of device became known better (its description was downloaded)."""
        self.kind = kind
        self.icon.set_icon(kind.icon)
        self.icon.setToolTip(kind.label)

    def set_pinned(self, on: bool):
        self.star.setVisible(bool(on))
        self._fit()

    def set_room(self, text: str):
        """The room as a small tag in the tile's corner ("" hides it) - for tiles outside their room's group."""
        self._room_text = text or ""
        self.room.setVisible(bool(self._room_text) and self.size_name != "small")
        self._fit()

    def set_update(self, text: str | None):
        """text: 'Firmware update available: …' or None."""
        self.badge.setVisible(bool(text))
        self.badge.setToolTip(text or "")
        self._fit()

    def _fit(self):
        """Cuts the texts to the tile's present width - with "…", never clipped."""
        small = self.size_name == "small"
        if small:   # the name shares its row with the icon, the marks and the power button
            width = self.W - 24 - 36 - 10
            for w, need in ((self.pwr, 38), (self.badge, 28), (self.warn, 28), (self.star, 24)):
                if not w.isHidden():
                    width -= need
        else:
            width = self.W - 32
        link = 0 if self.link.isHidden() else self.link.width() + 5   # the sign stands in front of the name
        fm = self.name.fontMetrics()
        self.name.setText(fm.elidedText(self._full_name, Qt.ElideRight, max(40, width - link)))
        if small:
            tip = "\n".join(f"{label}: {value}" for _sign, label, value in self._readings)
            self.name.setToolTip("\n".join(x for x in (self._full_name, self._room_text, self._status_text, tip)
                                           if x and x != "…"))
            return
        self.name.setToolTip(self._full_name)
        if self._room_text:      # in the top row, between the icon with its marks and the power button
            free = self.W - 30 - 44 - 14
            for w, need in ((self.pwr, 40), (self.badge, 24), (self.warn, 22), (self.star, 20)):
                if not w.isHidden():
                    free -= need
            self.room.setText(self.room.fontMetrics().elidedText(self._room_text, Qt.ElideRight, max(30, free)))
            self.room.setToolTip(self._room_text)
        fm = self.status.fontMetrics()
        self.status.setText(fm.elidedText(self._status_text, Qt.ElideRight, width - 14))
        if self.size_name == "medium":
            fm = self.metrics.fontMetrics()
            line = ""
            for sign, _label, value in self._readings[:4]:   # as many whole readings as fit - none cut in half
                longer = (line + "   " if line else "") + f"{sign} {value}".strip()
                if line and fm.horizontalAdvance(longer) > width:
                    break
                line = longer
            self.metrics.setText(fm.elidedText(line, Qt.ElideRight, width))
        else:
            for i, (value, label) in enumerate(self.cells):
                if i < len(self._readings):
                    sign, name, val = self._readings[i]
                    value.setText(f"{sign} {val}".strip())
                    label.setText(label.fontMetrics().elidedText(name, Qt.ElideRight, (width - 10) // 2))
                else:
                    value.setText("")
                    label.setText("")

    def update_state(self, st, has_power: bool, is_on, link: tuple[str, str] = ("", "")):
        """link: ("local" | "cloud" | "", explanation) - how the device is reached right now."""
        self.link.set_kind(*link)
        readings = st.summary.metric_values(st.values) if st.summary is not None else []
        # the battery is among the readings of a medium or large tile, so the status line leaves it out
        with_battery = self.size_name == "small" or not readings
        if st.online is False:
            text, cls, dot = "Offline", "TileStatusBad", "bad"
        elif st.needs_cloud:
            text, cls, dot = "Sign in to Mi account to control", "TileStatusWarn", "warn"
        elif st.setup_needed:
            text, cls, dot = "Needs setup - open to fix", "TileStatusWarn", "warn"
        elif st.summary is not None and st.online:
            text, cls = st.summary.status_text(st.values, battery=with_battery) or "Online", "TileStatus"
            dot = "accent" if is_on or (is_on is None and st.online) else "muted"
        elif st.online:
            text, cls, dot = "Online", "TileStatus", "accent"
        else:
            text, cls, dot = "Connecting…", "TileStatus", "fill2"
        self._status_text, self._readings = text, readings
        self.status.setToolTip(st.error or text)
        repolish(self.status, cls)
        self.dot.set_colour(dot)
        self.metrics.setToolTip("\n".join(f"{label}: {value}" for _sign, label, value in readings))
        low = battery_level(st)
        low = low if low is not None and low <= LOW_BATTERY and st.online is not False else None
        self.warn.setVisible(low is not None)
        self.warn.setToolTip(f"Battery low: {low} %" if low is not None else "")
        self.pwr.setVisible(has_power)
        self.pwr.setEnabled(st.online is not False)
        self.pwr.set_state(is_on if st.online else None)
        self._fit()
        offline = st.online is False
        # the icon is in the accent colour for everything that is reachable and not switched off; the card
        # itself is tinted only for a device that really is switched on, as the group's heading counts them
        self.icon.set_on(bool(is_on or (is_on is None and st.online)), dim=offline)
        on_look = bool(is_on) and bool(st.online)
        if (on_look, offline) != (self._on_look, self._offline):
            self._on_look, self._offline = on_look, offline
            self.update()
        self._fx.setOpacity(0.6)
        self._fx.setEnabled(offline)

    # -- the card ----------------------------------------------------------------------------------------
    def is_lit(self) -> bool:
        """Is the card drawn as switched on (tinted, with an accent border)?"""
        return self._on_look and not self._offline

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        radius = 14.0 if self.size_name == "small" else 18.0
        card, border = theme.qc("card"), theme.qc("border")
        hover = self.underMouse()
        if self.is_lit():                            # a device that is on: a hint of the accent colour
            tint = theme.qc("accent_soft")
            grad = QLinearGradient(r.topLeft(), r.bottomRight())
            grad.setColorAt(0.0, _mix(card, tint, 0.85))
            grad.setColorAt(0.7, card)
            p.setBrush(grad)
            border = _mix(border, theme.qc("accent"), 0.55)
        else:
            p.setBrush(card)
        if hover:
            border = theme.qc("accent")
        p.setPen(QPen(border, 1.5 if hover else 1.0))
        p.drawRoundedRect(r, radius, radius)
        p.end()

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit(self.did)
        super().mouseReleaseEvent(e)


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t))


def battery_level(st):
    """The device's battery in percent, or None if it has none (or it isn't known yet)."""
    summ = st.summary
    value = None
    prop = getattr(summ, "battery", None)
    if prop is not None:
        value = st.values.get((prop.siid, prop.piid))
    elif summ is not None and "battery" in st.values:
        value = st.values.get("battery")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value)


class GroupHeader(QWidget):
    """The heading of a group of tiles: its name, how many devices it has and how many are on, and a
    link that switches all of them off."""
    all_off = Signal(str)       # group id

    def __init__(self, gid: str, title: str, parent=None):
        super().__init__(parent)
        self.gid, self.title_text = gid, title
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 14, 2, 8)
        lay.setSpacing(10)
        self.title = QLabel(title)
        self.title.setObjectName("GroupHead")
        lay.addWidget(self.title)
        self.count = QLabel("")
        self.count.setObjectName("GroupCount")
        lay.addWidget(self.count)
        lay.addStretch(1)
        self.off_btn = QPushButton("Turn all off")
        self.off_btn.setObjectName("Link")
        self.off_btn.setCursor(Qt.PointingHandCursor)
        self.off_btn.setToolTip("Switch off everything in this group that is on")
        self.off_btn.clicked.connect(lambda: self.all_off.emit(self.gid))
        self.off_btn.hide()
        lay.addWidget(self.off_btn)

    def set_counts(self, shown: int, on: int, offline: int):
        parts = [f"{shown} device{'s' if shown != 1 else ''}"]
        if on:
            parts.append(f"{on} on")
        if offline:
            parts.append(f"{offline} offline")
        self.count.setText("  ·  ".join(parts))
        self.off_btn.setVisible(on > 0)
        self.off_btn.setText("Turn off" if on == 1 else f"Turn all {on} off")


class BellButton(QPushButton):
    """The notifications button: a bell with the number of unread notifications on it."""

    def __init__(self, parent=None):
        super().__init__("🔔", parent)
        self.setObjectName("IconBtn")
        self.count = 0

    def set_count(self, n: int):
        self.count = max(0, int(n))
        self.setToolTip(f"Notifications - {self.count} new" if self.count else "Notifications")
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.count:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        text = str(self.count) if self.count < 100 else "99+"
        f = QFont(self.font())
        f.setPointSizeF(7.5)
        f.setBold(True)
        p.setFont(f)
        w = max(16, p.fontMetrics().horizontalAdvance(text) + 8)
        r = QRectF(self.width() - w - 1, 1, w, 16)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#E5484D"))
        p.drawRoundedRect(r, 8, 8)
        p.setPen(QColor("white"))
        p.drawText(r, Qt.AlignCenter, text)
        p.end()


class HomePage(QWidget):
    open_device = Signal(str)
    power = Signal(str, bool)

    def __init__(self, main):
        super().__init__()
        self.setObjectName("Page")
        self.main = main
        self.room = None
        self.tiles: dict[str, DeviceTile] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # header
        head = QWidget()
        hl = QHBoxLayout(head)
        hl.setContentsMargins(36, 26, 28, 6)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.home_btn = QPushButton("My Home")
        self.home_btn.setObjectName("HomeTitle")
        self.home_btn.setCursor(Qt.PointingHandCursor)
        self.home_btn.setToolTip("Click to choose a home - right-click to edit it (name, rooms)")
        self.home_btn.clicked.connect(self._home_menu)
        self.home_btn.setContextMenuPolicy(Qt.CustomContextMenu)
        self.home_btn.customContextMenuRequested.connect(self._home_edit_menu)
        col.addWidget(self.home_btn, 0, Qt.AlignLeft)
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("Muted")
        col.addWidget(self.subtitle)
        hl.addLayout(col, 1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search devices…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(220)
        self.search.setToolTip("Filter by name, room, model or kind of device (Ctrl+F)")
        self.search.textChanged.connect(self._apply_filter)
        hl.addWidget(self.search, 0, Qt.AlignTop)
        self.online_only = QPushButton("Online only")
        self.online_only.setObjectName("Chip")
        self.online_only.setCheckable(True)
        self.online_only.setCursor(Qt.PointingHandCursor)
        self.online_only.setToolTip("Hide devices that are offline")
        self.online_only.setChecked(bool(main.cfg.data.get("online_only")))
        self.online_only.toggled.connect(self._online_only_toggled)
        hl.addWidget(self.online_only, 0, Qt.AlignTop)
        self.bell = BellButton()
        self.bell.setCursor(Qt.PointingHandCursor)
        self.bell.set_count(0)
        self.bell.clicked.connect(main.open_notifications)
        hl.addWidget(self.bell, 0, Qt.AlignTop)
        self.sort_btn = QPushButton("⇅")
        self.sort_btn.setObjectName("IconBtn")
        self.sort_btn.setToolTip("Group and sort the devices")
        self.sort_btn.setCursor(Qt.PointingHandCursor)
        self.sort_menu = QMenu(self)
        self._build_sort_menu()
        self.sort_btn.setMenu(self.sort_menu)
        hl.addWidget(self.sort_btn, 0, Qt.AlignTop)
        self.size_btn = QPushButton("▦")
        self.size_btn.setObjectName("IconBtn")
        self.size_btn.setToolTip("Tile size")
        self.size_btn.setCursor(Qt.PointingHandCursor)
        self.size_menu = QMenu(self)
        for key, text in TILE_SIZE_NAMES.items():
            act = self.size_menu.addAction(text, lambda k=key: main.set_tile_size(k))
            act.setCheckable(True)
            act.setData(key)
        self.size_btn.setMenu(self.size_menu)
        hl.addWidget(self.size_btn, 0, Qt.AlignTop)
        self.refresh_btn = QPushButton("⟳")
        self.refresh_btn.setObjectName("IconBtn")
        self.refresh_btn.setToolTip("Refresh all devices now (F5)")
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.clicked.connect(main.refresh_all)
        hl.addWidget(self.refresh_btn, 0, Qt.AlignTop)
        QShortcut(QKeySequence.Refresh, self, activated=main.refresh_all)
        QShortcut(QKeySequence.Find, self, activated=self.focus_search)
        self.actions_btn = QPushButton("⚡")
        self.actions_btn.setObjectName("IconBtn")
        self.actions_btn.setToolTip("Actions and scenes - several commands with one click")
        self.actions_btn.setCursor(Qt.PointingHandCursor)
        self.actions_btn.clicked.connect(main.open_actions)
        hl.addWidget(self.actions_btn, 0, Qt.AlignTop)
        self.add_btn = QPushButton("+")
        self.add_btn.setObjectName("IconBtn")
        self.add_btn.setToolTip("Add devices")
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_menu = QMenu(self)
        self.add_btn.setMenu(self.add_menu)
        hl.addWidget(self.add_btn, 0, Qt.AlignTop)
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("IconBtn")
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.clicked.connect(main.toggle_theme)
        hl.addWidget(self.theme_btn, 0, Qt.AlignTop)
        gear = QPushButton("⚙")
        gear.setObjectName("IconBtn")
        gear.setToolTip("Settings")
        gear.setCursor(Qt.PointingHandCursor)
        gear.clicked.connect(main.settings)
        hl.addWidget(gear, 0, Qt.AlignTop)
        root.addWidget(head)

        # pinned actions
        self.actions_bar = QWidget()
        self.actions_flow = FlowLayout(self.actions_bar, spacing=8)
        self.actions_flow.setContentsMargins(36, 6, 28, 2)
        root.addWidget(self.actions_bar)

        # room chips
        self.chips_area = QScrollArea()
        self.chips_area.setWidgetResizable(True)
        self.chips_area.setFixedHeight(54)
        self.chips_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.chips_host = QWidget()
        self.chips_host.setObjectName("Scroll")
        self.chips_lay = QHBoxLayout(self.chips_host)
        self.chips_lay.setContentsMargins(36, 8, 28, 8)
        self.chips_lay.setSpacing(8)
        self.chips_area.setWidget(self.chips_host)
        root.addWidget(self.chips_area)

        # tiles: one heading and one grid per group
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid_host.setObjectName("Scroll")
        outer = QVBoxLayout(self.grid_host)
        outer.setContentsMargins(36, 2, 28, 28)
        outer.setSpacing(0)
        self.groups_lay = QVBoxLayout()
        self.groups_lay.setSpacing(0)
        outer.addLayout(self.groups_lay)
        self.no_match = QWidget()
        nl = QVBoxLayout(self.no_match)
        nl.setContentsMargins(0, 60, 0, 20)
        nl.setSpacing(10)
        self.no_match_text = QLabel("No devices match")
        self.no_match_text.setObjectName("Muted")
        self.no_match_text.setAlignment(Qt.AlignCenter)
        nl.addWidget(self.no_match_text)
        clear = QPushButton("Show all devices")
        clear.setObjectName("Link")
        clear.setCursor(Qt.PointingHandCursor)
        clear.clicked.connect(self.clear_filters)
        nl.addWidget(clear, 0, Qt.AlignCenter)
        self.no_match.hide()
        outer.addWidget(self.no_match)
        outer.addStretch(1)
        self.area.setWidget(self.grid_host)
        root.addWidget(self.area, 1)
        self.groups: list[dict] = []        # in the order shown: {"id", "title", "head", "grid", "dids"}
        self._kinds: dict = {}              # did -> Kind
        self._room_names: dict = {}         # room id -> the room's name as shown
        self._tidy = QTimer(self)           # devices changed state: counts, and the order if it depends on it
        self._tidy.setSingleShot(True)
        self._tidy.setInterval(350)
        self._tidy.timeout.connect(self.tidy)
        self._save_later = QTimer(self)
        self._save_later.setSingleShot(True)
        self._save_later.setInterval(3000)
        self._save_later.timeout.connect(main.cfg.save)
        main.hub.spec_ready.connect(self._spec_ready)

        self.empty = main.build_welcome()
        root.addWidget(self.empty, 1)

    # -- building ---------------------------------------------------------------------------
    def set_menu(self, signed_in: bool):
        m = self.add_menu
        m.clear()
        m.addAction("Sync devices from Mi account" if signed_in else "Sign in to Mi account…", self.main.account_clicked)
        m.addAction("Add a new camera with a QR code…", self.main.pair_camera)
        m.addAction("Scan local network…", self.main.scan)
        m.addAction("Add device by IP and token…", self.main.add_device)
        m.addSeparator()
        from .camera_view import open_recording_file
        m.addAction("Open camera recording…", lambda: open_recording_file(self.window()))
        m.addAction("Manage devices…", self.main.manage_devices)
        m.addAction("Firmware updates…", self.main.show_firmware_list)

    def rebuild(self):
        dark = theme.MODE == "dark"
        self.theme_btn.setText("☀" if dark else "☾")
        self.theme_btn.setToolTip("Switch to light mode" if dark else "Switch to dark mode")
        self._update_home_title()
        devices = self.home_devices()
        spellings = {}                       # rooms that differ only in capitals or accents are one room
        for d in devices:
            r = " ".join(str(d.get("room") or "").split())
            if r:
                seen = spellings.setdefault(room_id(r), {})
                seen[r] = seen.get(r, 0) + 1
        self._room_names = {rid: max(seen, key=seen.get) for rid, seen in spellings.items()}   # the usual spelling
        rooms = sorted(self._room_names.values(), key=natural_key)
        if self.room is not None:
            self.room = next((r for r in rooms if room_id(r) == room_id(self.room)), None)
        # chips
        while self.chips_lay.count():
            it = self.chips_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if rooms:
            for name in [None] + rooms:
                b = QPushButton(name or "All devices")
                b.setObjectName("Chip")
                b.setCheckable(True)
                b.setChecked(name == self.room)
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _=False, n=name: self.set_room(n))
                self.chips_lay.addWidget(b)
        self.chips_lay.addStretch(1)
        self.chips_area.setVisible(bool(rooms))
        # tiles
        self._clear_groups()
        for tile in self.tiles.values():
            tile.deleteLater()
        self.tiles.clear()
        self._kinds.clear()
        size = self.main.tile_size()
        for act in self.size_menu.actions():
            act.setChecked(act.data() == size)
        self._sync_sort_menu()
        for d in devices:
            did = str(d["did"])
            kind = self._kinds[did] = classify(d.get("model", ""), d.get("urn", ""))
            tile = DeviceTile(d, size, self.grid_host, kind)
            tile.clicked.connect(self.open_device)
            tile.power.connect(self.power)
            tile.menu_requested.connect(self.main.tile_menu)
            tile.set_pinned(bool(d.get("pinned")))
            self.tiles[did] = tile
            self._refresh_one(did)
        has = bool(devices)
        self.area.setVisible(has)
        self.empty.setVisible(not has)
        self.search.setVisible(len(devices) > 8)
        self.online_only.setVisible(len(devices) > 8)
        self.sort_btn.setVisible(len(devices) > 1)
        self.add_btn.setVisible(True)
        self.arrange()
        self.rebuild_actions()
        self.update_subtitle()

    # -- groups and order -----------------------------------------------------------------------------
    def group_by(self) -> str:
        v = self.main.cfg.data.get("group_by", "room")
        return v if v in GROUP_NAMES else "room"

    def sort_by(self) -> str:
        v = self.main.cfg.data.get("sort_by", "name")
        return v if v in SORT_NAMES else "name"

    def offline_last(self) -> bool:
        return bool(self.main.cfg.data.get("offline_last"))

    def _build_sort_menu(self):
        m = self.sort_menu
        self._sort_actions = []
        for title, names, key in (("Group by", GROUP_NAMES, "group_by"), ("Sort by", SORT_NAMES, "sort_by")):
            m.addSection(title)
            for value, text in names.items():
                act = m.addAction(text, lambda k=key, v=value: self.set_order(k, v))
                act.setCheckable(True)
                self._sort_actions.append((act, key, value))
        m.addSeparator()
        self._offline_last_act = m.addAction("Offline devices last")
        self._offline_last_act.setCheckable(True)
        self._offline_last_act.triggered.connect(lambda on: self.set_order("offline_last", bool(on)))

    def _sync_sort_menu(self):
        now = {"group_by": self.group_by(), "sort_by": self.sort_by()}
        for act, key, value in self._sort_actions:
            act.setChecked(now[key] == value)
        self._offline_last_act.setChecked(self.offline_last())

    def set_order(self, key: str, value):
        """key: "group_by", "sort_by" or "offline_last" - kept in the settings."""
        self.main.cfg.data[key] = value
        self.main.cfg.save()
        self._sync_sort_menu()
        self.arrange()

    def _group_of(self, d: dict) -> tuple[str, str, tuple]:
        """(id, title, sort key) of the group this device's tile belongs to."""
        if d.get("pinned"):
            return PINNED, "Pinned", (0,)
        mode = self.group_by()
        if mode == "room":
            r = self._room_name(d)
            return (room_id(r), r, (1, natural_key(r))) if r else (NO_ROOM, "No room", (2,))
        if mode == "type":
            kind = self._kinds[str(d["did"])]
            return kind.key, kind.plural, (1, CATEGORY_ORDER[kind.key])
        return "all", "All devices", (1,)

    def _room_name(self, d: dict) -> str:
        """The device's room, in the spelling most of that room's devices use."""
        return self._room_names.get(room_id(d.get("room")), " ".join(str(d.get("room") or "").split()))

    def _order_key(self, d: dict) -> tuple:
        did = str(d["did"])
        st = self.main.hub.state(did)
        name = natural_key(d.get("name") or d.get("model") or did)
        key = [1 if self.offline_last() and st.online is False else 0]
        mode = self.sort_by()
        if mode == "status":
            key.append(status_rank(st.online, self.main.hub.is_on(did)))
        elif mode == "type":
            key.append(CATEGORY_ORDER[self._kinds[did].key])
        return (*key, name, did)

    def _plan(self) -> list[tuple[str, str, list[str]]]:
        """The groups in the order they are shown, each with its devices in order: (id, title, dids)."""
        groups = {}
        for d in self.home_devices():
            if str(d["did"]) not in self.tiles:
                continue
            gid, title, key = self._group_of(d)
            groups.setdefault(gid, (key, title, []))[2].append(d)
        return [(gid, title, [str(d["did"]) for d in sorted(devs, key=self._order_key)])
                for gid, (key, title, devs) in sorted(groups.items(), key=lambda kv: kv[1][0])]

    def _clear_groups(self):
        for g in self.groups:
            grid = g["grid"]
            while grid.count():
                grid.takeAt(0)
            self.groups_lay.removeItem(grid)
            grid.deleteLater()
            self.groups_lay.removeWidget(g["head"])
            g["head"].deleteLater()
        self.groups = []

    def arrange(self):
        """Puts the tiles under their groups' headings, in order."""
        self._clear_groups()
        size = self.main.tile_size()
        spacing = 10 if size == "small" else 14
        plan = self._plan()
        by_room = self.group_by() == "room"
        for gid, title, dids in plan:
            head = GroupHeader(gid, title, self.grid_host)
            head.all_off.connect(self.group_off)
            grid = TileGrid(spacing=spacing, min_width=TILE_SIZES[size][0])
            self.groups_lay.addWidget(head)
            self.groups_lay.addLayout(grid)
            for did in dids:
                tile = self.tiles[did]
                grid.addWidget(tile)
                tile.set_room("" if by_room and gid != PINNED else self._room_name(self.main.cfg.device(did) or {}))
            self.groups.append({"id": gid, "title": title, "head": head, "grid": grid, "dids": dids})
        self._apply_filter()

    def tidy(self):
        """After devices changed state: the order, if it depends on what is on or offline, and the counts."""
        if not self.tiles:
            return
        plan = [(gid, dids) for gid, _title, dids in self._plan()]
        if plan != [(g["id"], g["dids"]) for g in self.groups]:
            self.arrange()
        else:
            self._update_groups()
        self.update_subtitle()

    def _update_groups(self):
        """Each heading's counts; a group with no tile to show is hidden with its heading."""
        hub = self.main.hub
        single = len(self.groups) == 1 and self.groups[0]["id"] != PINNED
        any_shown = False
        for g in self.groups:
            shown = [d for d in g["dids"] if not self.tiles[d].isHidden()]
            on = sum(1 for d in shown if hub.has_power(d) and hub.is_on(d) and hub.state(d).online is not False)
            offline = sum(1 for d in shown if hub.state(d).online is False)
            g["head"].set_counts(len(shown), on, offline)
            # one group of everything needs no heading - unless a room chip made it the only one
            g["head"].setVisible(bool(shown) and not (single and g["id"] in ("all", NO_ROOM)))
            g["grid"].invalidate()
            any_shown = any_shown or bool(shown)
        self.no_match.setVisible(bool(self.tiles) and not any_shown)
        if not any_shown:
            text = self.search.text().strip()
            self.no_match_text.setText(f'No devices match "{text}"' if text else "No devices to show here")
        self.groups_lay.invalidate()
        self.grid_host.updateGeometry()

    def group_off(self, gid: str):
        """Switches off everything that is on among the tiles shown in this group."""
        hub = self.main.hub
        g = next((x for x in self.groups if x["id"] == gid), None)
        if g is None:
            return
        dids = [d for d in g["dids"] if not self.tiles[d].isHidden() and hub.has_power(d) and hub.is_on(d)
                and hub.state(d).online is not False]
        if not dids:
            return
        names = [(self.main.cfg.device(d) or {}).get("name") or d for d in dids]
        if len(dids) > 1:
            listed = ", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")
            if QMessageBox.question(self.window(), "Turn all off",
                                    f"Switch off {len(dids)} devices in {g['title']}?\n\n{listed}") != QMessageBox.Yes:
                return
        for d in dids:
            self.main.quick_power(d, False)

    def _spec_ready(self, did):
        """A device's description arrived: its kind is now known for certain, so the icon and the group follow."""
        did = str(did)
        info = self.main.cfg.device(did)
        spec = self.main.hub.state(did).spec
        urn = getattr(spec, "type", "") or ""
        if not info or not urn or info.get("urn") == urn:
            return
        info["urn"] = urn
        self._save_later.start()
        tile = self.tiles.get(did)
        if tile is None:
            return
        kind = classify(info.get("model", ""), urn)
        if kind != self._kinds.get(did):
            self._kinds[did] = kind
            tile.set_kind(kind)
            self._tidy.start()

    def focus_search(self):
        if self.search.isVisible():
            self.search.setFocus(Qt.ShortcutFocusReason)
            self.search.selectAll()

    def clear_filters(self):
        self.search.clear()
        self.online_only.setChecked(False)
        self.set_room(None)

    def rebuild_actions(self):
        """The pinned actions as buttons above the tiles."""
        while self.actions_flow.count():
            it = self.actions_flow.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        pinned = [a for a in self.main.cfg.data.get("actions") or [] if a.get("pinned")]
        for a in pinned:
            b = QPushButton(f"▶ {a.get('name') or 'Action'}")
            b.setObjectName("Chip")
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(" · ".join(s.get("label", "") for s in a.get("steps") or []))
            b.clicked.connect(lambda _=False, x=a: self.main.run_user_action(x))
            self.actions_flow.addWidget(b)
        self.actions_bar.setVisible(bool(pinned))

    # -- homes -------------------------------------------------------------------------------------------
    def home_devices(self) -> list[dict]:
        """The devices of the chosen home (all of them when no home is chosen)."""
        hid = self.main.current_home_id()
        devices = self.main.cfg.devices
        return devices if hid is None else [d for d in devices if str(d.get("home_id") or "") == hid]

    def _update_home_title(self):
        homes = self.main.homes()
        home = self.main.current_home()
        if home is not None:
            text = home["name"]
        elif len(homes) > 1:
            text = "All homes"
        elif homes:
            text = homes[0]["name"]
        else:
            text = "My Home"
        self.home_btn.setText(f"{text} ▾" if len(homes) > 1 else text)

    def _home_menu(self):
        m = self.build_home_menu()
        m.exec(self.home_btn.mapToGlobal(self.home_btn.rect().bottomLeft()))
        m.deleteLater()

    def build_home_menu(self) -> QMenu:
        """Left click on the home's name: choose which home is shown."""
        homes = self.main.homes()
        m = QMenu(self)
        if len(homes) > 1:
            a = m.addAction("All homes", lambda: self.main.set_home(None))
            a.setCheckable(True)
            a.setChecked(self.main.current_home_id() is None)
        for h in homes:
            n = sum(1 for d in self.main.cfg.devices if str(d.get("home_id") or "") == h["id"])
            a = m.addAction(f"{h['name']}   ({n})", lambda hid=h["id"]: self.main.set_home(hid))
            a.setCheckable(True)
            a.setChecked(self.main.current_home_id() == h["id"])
        if not homes:
            a = m.addAction("Sign in to see the homes of your Mi account" if not self.main.signed_in else
                            "Loading the homes of your Mi account…")
            a.setEnabled(False)
        m.addSeparator()
        m.addAction("Edit this home…" if self.main.current_home() else "Edit a home…",
                    lambda: self._home_edit_menu(self.home_btn.rect().bottomLeft()))
        return m

    def _home_edit_menu(self, pos):
        m = self.build_home_edit_menu()
        m.exec(self.home_btn.mapToGlobal(pos))
        m.deleteLater()

    def build_home_edit_menu(self) -> QMenu:
        """Right click on the home's name: rename the home, add / rename / delete rooms."""
        m = QMenu(self)
        home = self.main.current_home()
        homes = [home] if home else self.main.homes()
        if not homes:
            a = m.addAction("Sign in to your Mi account to edit your homes")
            a.setEnabled(False)
        for h in homes:
            target = m if len(homes) == 1 else m.addMenu(h["name"])
            if len(homes) == 1:
                title = target.addAction(h["name"])
                title.setEnabled(False)
            target.addAction("Rename home…", lambda h=h: self.main.rename_home(h))
            target.addAction("Add room…", lambda h=h: self.main.add_room(h))
            rooms = h.get("rooms") or []
            if rooms:
                ren = target.addMenu("Rename room")
                dele = target.addMenu("Delete room")
                for r in rooms:
                    ren.addAction(r["name"] or "(no name)", lambda h=h, r=r: self.main.rename_room(h, r))
                    dele.addAction(r["name"] or "(no name)", lambda h=h, r=r: self.main.delete_room(h, r))
        m.addSeparator()
        m.addAction("Reload homes from the Mi account", self.main.load_homes)
        return m

    def _wanted(self, d: dict) -> bool:
        """Should this device's tile be shown with the current room, search text and 'online only'?"""
        hid = self.main.current_home_id()
        if hid is not None and str(d.get("home_id") or "") != hid:
            return False
        if self.room is not None and room_id(d.get("room")) != room_id(self.room):
            return False
        text = fold(self.search.text())
        if text:
            kind = self._kinds.get(str(d.get("did")))
            hay = fold(" ".join((d.get("name") or "", d.get("room") or "", d.get("model") or "",
                                 kind.label if kind else "", kind.plural if kind else "")))
            if not all(word in hay for word in text.split()):
                return False
        if self.online_only.isChecked() and self.main.hub.state(d["did"]).online is False:
            return False
        return True

    def _apply_filter(self, *_):
        for did, tile in self.tiles.items():
            tile.setVisible(self._wanted(self.main.cfg.device(did) or {"did": did}))
        self._update_groups()

    def _online_only_toggled(self, on):
        self.main.cfg.data["online_only"] = bool(on)
        self._apply_filter()

    def set_room(self, room):
        self.room = room
        for i in range(self.chips_lay.count()):
            w = self.chips_lay.itemAt(i).widget()
            if isinstance(w, QPushButton):
                w.setChecked((w.text() == "All devices" and room is None) or w.text() == room)
        self._apply_filter()

    def _refresh_one(self, did):
        tile = self.tiles[str(did)]
        hub = self.main.hub
        link_info = getattr(self.main, "link_info", None)
        tile.update_state(hub.state(did), hub.has_power(did), hub.is_on(did),
                          link_info(did) if link_info else ("", ""))
        tile.set_update(self.main.update_text(did))

    def refresh_tile(self, did):
        tile = self.tiles.get(str(did))
        if tile is None:
            return
        self._refresh_one(did)
        if self.online_only.isChecked():
            want = self._wanted(self.main.cfg.device(did) or {"did": did})
            if want != (not tile.isHidden()):
                tile.setVisible(want)
        self._tidy.start()          # the counts of the headings, and the order where it depends on the state
        self.update_subtitle()

    def set_pinned(self, did, on: bool):
        tile = self.tiles.get(str(did))
        if tile is not None:
            tile.set_pinned(on)
            self.arrange()

    def update_subtitle(self):
        devices = self.home_devices()
        n = len(devices)
        online = sum(1 for d in devices if self.main.hub.state(d["did"]).online)
        on = sum(1 for d in devices if self.main.hub.is_on(d["did"]))
        if not n:
            self.subtitle.setText("No devices yet")
            return
        offline = sum(1 for d in devices if self.main.hub.state(d["did"]).online is False)
        parts = [f"{n} device{'s' if n != 1 else ''}", f"{online} online"]
        if offline:
            parts.append(f"{offline} offline")
        if on:
            parts.append(f"{on} switched on")
        states = [self.main.hub.state(d["did"]) for d in devices]
        local = sum(1 for st in states if st.online and st.transport == "local")
        cloud = sum(1 for st in states if st.online and st.transport == "cloud")
        if local or cloud:
            parts.append(f"{local} local, {cloud} cloud")
        self.subtitle.setText("  ·  ".join(parts))
        self.subtitle.setToolTip("The sign in front of a device's name: a green house = reached over your local "
                                 "network, a blue cloud = through the Mi cloud.\nRight-click a device → Connection "
                                 "to choose; Settings → Connection chooses for all devices at once.")
