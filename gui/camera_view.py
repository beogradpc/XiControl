"""Video window for cameras: a live stream (RTSP from go2rtc, or HLS from the Mi cloud) or a recorded
event, played with Qt Multimedia (FFmpeg).

A camera can have several ways to deliver live video ("sources"). They are tried best-first; when one
fails before the first picture arrives, the next one is tried automatically. The address of a source
comes from a callable run off the UI thread, so it can be fetched again on every reconnect (go2rtc may
restart, Mi cloud addresses expire, battery cameras must be woken)."""
from __future__ import annotations

import os
from datetime import datetime
import time
from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton,
                               QSlider, QVBoxLayout, QWidget)

from xc.cloud import CloudAuthError, friendly
from xc.device import NeedsSignIn

from .workers import run_task

FIRST_PICTURE_SECONDS = 40   # waking a battery camera + connecting, or the Mi cloud preparing HLS
# failures that trying again doesn't fix - the user has to do something first (install, sign in)
NEEDS_THE_USER = (FileNotFoundError, PermissionError, NeedsSignIn, CloudAuthError)


@dataclass
class Source:
    label: str                                   # shown in the window, e.g. "Mi cloud (WebRTC)"
    provider: Callable[[], str]                  # returns the address to play; may block; may raise
    note: str = ""                               # small print, e.g. "10-20 s behind"
    detail: Callable[[], str | None] | None = None   # better explanation after a failed start
    closed: Callable[[], None] | None = None     # the window stopped using this source


def open_recording_file(parent):
    path, _ = QFileDialog.getOpenFileName(parent, "Open a camera recording", "",
        "Video files (*.mp4 *.m4v *.mov *.mkv *.avi *.ts *.mts *.m2ts *.webm);;All files (*)")
    if path:
        url = QUrl.fromLocalFile(path).toString()
        CameraWindow(os.path.basename(path), [Source("Local file", lambda: url)], parent, live=False).show()


def timestamp(ms):
    minutes, seconds = divmod(max(0, ms) // 1000, 60)
    return f"{minutes}:{seconds:02d}"


class CameraWindow(QWidget):
    def __init__(self, title: str, sources: list[Source], parent=None, live: bool = True):
        super().__init__(parent, Qt.Window)  # separate window, owned by the main window
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(f"{title} - {'live view' if live else 'recording'}")
        self.resize(960, 600)
        self.title = title
        self.sources = list(sources)
        self.live = live
        self.index = 0
        self._retries = 0            # reconnects of a source that already showed a picture
        self._had_picture = False    # this source showed a picture since it was (re)started
        self._attempt = 0            # guards against answers of an older connection attempt
        self._closing = False
        self._receiving = False
        self._last_frame = 0.0
        self._tried: set[int] = set()     # sources tried since the last picture (fallback round)
        self._touched: set[int] = set()   # sources ever started (their `closed` is called at the end)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
            from PySide6.QtMultimediaWidgets import QVideoWidget
        except ImportError as exc:
            lay.addWidget(QLabel(f"Video playback is not available: {exc}"))
            return
        self.video = QVideoWidget()
        self.video.setStyleSheet("background:black;")
        lay.addWidget(self.video, 1)

        bar = QWidget()
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(10, 6, 10, 6)
        self.status = QLabel("Connecting…")
        self.status.setObjectName("Muted")
        self.status.setWordWrap(True)
        bl.addWidget(self.status, 1)
        self.picker = QComboBox()
        self.picker.setToolTip("How the video reaches this PC")
        for s in self.sources:
            self.picker.addItem(s.label)
        self.picker.setVisible(len(self.sources) > 1)
        self.picker.activated.connect(self._picked)
        bl.addWidget(self.picker)
        self.mute_btn = QPushButton("🔇 Sound off")
        self.mute_btn.setCheckable(True)
        self.mute_btn.toggled.connect(self._mute)
        self.snap_btn = QPushButton("📷 Snapshot")
        self.snap_btn.clicked.connect(self.snapshot)
        full = QPushButton("⛶ Full screen")
        full.clicked.connect(self.toggle_full)
        again = QPushButton("⟳ Reconnect" if live else "⟳ Play again")
        again.clicked.connect(lambda: self.connect_stream(reset=True))
        for b in (self.mute_btn, self.snap_btn, full, again):
            b.setCursor(Qt.PointingHandCursor)
            bl.addWidget(b)
        lay.addWidget(bar)
        self.bar = bar

        if not live:
            self.transport = QWidget()
            row = QHBoxLayout(self.transport)
            row.setContentsMargins(10, 2, 10, 6)
            self.pause_btn = QPushButton("Pause")
            self.pause_btn.setEnabled(False)
            self.pause_btn.clicked.connect(self.toggle_pause)
            self.timeline = QSlider(Qt.Horizontal)
            self.timeline.setAccessibleName("Recording position")
            self.timeline.setRange(0, 0)
            self.timeline.setEnabled(False)
            self.timeline.setTracking(False)
            self.timeline.valueChanged.connect(self._seek)
            self.clock = QLabel("0:00 / –")
            for widget in (self.pause_btn, self.timeline, self.clock):
                row.addWidget(widget, 1 if widget is self.timeline else 0)
            lay.addWidget(self.transport)
        self.audio = QAudioOutput(self)
        self.audio.setMuted(True)  # camera sound only when asked for
        self.player = None
        self.video.videoSink().videoFrameChanged.connect(self._frame)
        self.QMediaPlayer = QMediaPlayer
        self._retry_timer = QTimer(self)
        self._retry_timer.setSingleShot(True)
        self._retry_timer.timeout.connect(self.connect_stream)
        self._watchdog = QTimer(self)      # no picture at all within FIRST_PICTURE_SECONDS
        self._watchdog.setSingleShot(True)
        self._watchdog.timeout.connect(self._check_picture)
        self.connect_stream()

    # -- connection ---------------------------------------------------------------------------
    @property
    def source(self) -> Source:
        return self.sources[self.index]

    def connect_stream(self, reset=False):
        if self._closing or not self.sources:
            return
        if reset:
            self._retries = 0
            self._tried.clear()
        self._attempt += 1
        attempt = self._attempt
        self._had_picture = False
        self._receiving = False
        self._retry_timer.stop()
        if self.player is not None:
            self.player.setVideoOutput(None)
            self.player.setAudioOutput(None)
            self.player.stop()
            self.player.deleteLater()
        self.player = self.QMediaPlayer(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoOutput(self.video)
        self.player.errorOccurred.connect(lambda err, msg: attempt == self._attempt and self._error(err, msg))
        self.player.mediaStatusChanged.connect(lambda st: attempt == self._attempt and self._status(st))
        if not self.live:
            for signal in (self.player.durationChanged, self.player.positionChanged,
                           self.player.seekableChanged, self.player.playbackStateChanged):
                signal.connect(lambda _value: attempt == self._attempt and self._update_transport())
            self._update_transport()
        self._tried.add(self.index)
        self._touched.add(self.index)
        self.picker.setCurrentIndex(self.index)
        what = f"Connecting · {self.source.label}…" if self.live else "Loading the recording…"
        self.status.setText(what if not self._retries else f"Reconnecting (attempt {self._retries + 1})…")
        self._watchdog.start(FIRST_PICTURE_SECONDS * 1000)
        run_task(self.source.provider,
                 on_done=lambda url: attempt == self._attempt and self._play(url),
                 on_error=lambda exc: attempt == self._attempt and self._failed(friendly(exc), exc),
                 owner=self)

    def _play(self, url):
        if self._closing:
            return
        self._receiving = True
        self.player.setSource(QUrl(url))
        self.player.play()

    def _leave_source(self, index):
        if index in self._touched:
            self._touched.remove(index)
            closed = self.sources[index].closed
            if closed is not None:
                closed()

    def _picked(self, index):
        if index != self.index:
            self._leave_source(self.index)
            self.index = index
            self._tried = set()
            self.connect_stream(reset=True)

    def _frame(self, frame):
        if self._closing or not self._receiving or not frame.isValid():
            return
        self._last_frame = time.monotonic()
        if self._had_picture:
            return
        self._had_picture = True
        self._retries = 0
        self._tried = {self.index}
        if self.live:
            self._watchdog.start(15000)
        else:
            self._watchdog.stop()
            self._update_transport()
        note = f" · {self.source.note}" if self.source.note else ""
        self.status.setText(("● Live" if self.live else "▶ Playing") + f" · {self.source.label}{note}")

    def _check_picture(self):
        if self._had_picture and self.live:
            remaining = 15 - (time.monotonic() - self._last_frame)
            if remaining > 0:
                self._watchdog.start(max(1, round(remaining * 1000)))
                return
        self._failed("The live picture stopped updating" if self._had_picture else "No picture arrived")

    def _error(self, _err, msg):
        self._failed(msg or "The stream stopped")

    def _status(self, st):
        P = self.QMediaPlayer.MediaStatus
        if st == P.EndOfMedia and not self.live:
            self._watchdog.stop()
            self.status.setText("Finished")
        elif st in (P.EndOfMedia, P.InvalidMedia):
            self._failed("The stream stopped")

    def _failed(self, text: str, exc=None):
        """The current source failed: before its first picture -> try the next source; after it ->
        reconnect the same one."""
        if self._closing or self._retry_timer.isActive():
            return
        self._attempt += 1   # invalidate late provider results and decoder notifications
        self._receiving = False
        self._watchdog.stop()
        self.player.stop()
        if not self.live:
            self._update_transport()
        detail = None
        if self.source.detail is not None:
            try:
                detail = self.source.detail()
            except Exception:  # noqa: BLE001
                detail = None
        text = detail or text
        if not self.live:
            self.status.setText(f"⚠ {text}")
            return
        if isinstance(exc, NEEDS_THE_USER) and len(self.sources) == 1:
            self.status.setText(f"⚠ {text}")
            return
        if not self._had_picture:
            nxt = next((i for i in range(len(self.sources)) if i not in self._tried), None)
            if nxt is not None:
                self.status.setText(f"⚠ {self.source.label}: {text}  ·  trying {self.sources[nxt].label}…")
                self._leave_source(self.index)
                self.index = nxt
                self._retry_timer.start(1500)
                return
            # every way failed: start over with the best one, slower and slower
            if self.index:
                self._leave_source(self.index)
            self.index = 0
            self._tried = set()
        self._retries += 1
        delay = min(60, 5 * self._retries)
        self.status.setText(f"⚠ {text}  ·  retrying in {delay} s")
        self._retry_timer.start(delay * 1000)

    # -- controls -----------------------------------------------------------------------------
    def _update_transport(self):
        duration = self.player.duration()
        pos = self.player.position()
        paused = self.player.playbackState() == self.QMediaPlayer.PlaybackState.PausedState
        finished = self.player.mediaStatus() == self.QMediaPlayer.MediaStatus.EndOfMedia
        self.pause_btn.setEnabled(self._receiving and self._had_picture)
        self.pause_btn.setText("Replay" if finished else "Resume" if paused else "Pause")
        self.timeline.setEnabled(self._receiving and duration > 0 and self.player.isSeekable())
        self.timeline.blockSignals(True)
        self.timeline.setRange(0, duration)
        if not self.timeline.isSliderDown():
            self.timeline.setValue(pos)
        self.timeline.blockSignals(False)
        self.clock.setText(f"{timestamp(pos)} / {timestamp(duration) if duration else '–'}")

    def _seek(self, position):
        if self.timeline.isEnabled():
            self.player.setPosition(position)

    def toggle_pause(self):
        if self.live or not self.pause_btn.isEnabled():
            return
        if self.player.playbackState() == self.QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.status.setText("Paused")
        else:
            if self.player.mediaStatus() == self.QMediaPlayer.MediaStatus.EndOfMedia:
                self.player.setPosition(0)
            self.player.play()
            self.status.setText("▶ Playing · " + self.source.label)

    def _mute(self, sound_on):
        self.audio.setMuted(not sound_on)
        self.mute_btn.setText("🔊 Sound on" if sound_on else "🔇 Sound off")

    def snapshot(self):
        frame = self.video.videoSink().videoFrame()
        img = frame.toImage() if frame.isValid() else None
        if img is None or img.isNull():
            self.status.setText("⚠ No picture yet")
            return
        folder = os.path.join(QStandardPaths.writableLocation(QStandardPaths.PicturesLocation), "XiControl")
        safe = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in self.title).strip() or "camera"
        path = os.path.join(folder, f"{safe[:90]} {datetime.now():%Y-%m-%d %H-%M-%S-%f}.png")
        try:
            os.makedirs(folder, exist_ok=True)
            if not img.save(path):
                raise OSError("The image could not be written.")
        except OSError as exc:
            self.status.setText(f"Could not save the snapshot. {exc}")
            return
        self.status.setText(f"Saved {path}")

    def toggle_full(self):
        if self.isFullScreen():
            self.showNormal()
            self.bar.show()
            if not self.live:
                self.transport.show()
        else:
            self.bar.hide()
            if not self.live:
                self.transport.hide()
            self.showFullScreen()

    def mouseDoubleClickEvent(self, e):
        self.toggle_full()
        super().mouseDoubleClickEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.isFullScreen():
            self.toggle_full()
            return
        if e.key() == Qt.Key_Space and not self.live and hasattr(self, "pause_btn"):
            self.toggle_pause()
            return
        if e.key() == Qt.Key_F11:
            self.toggle_full()
            return
        super().keyPressEvent(e)

    def closeEvent(self, e):
        self._closing = True
        self._attempt += 1
        if getattr(self, "player", None) is not None:
            self._retry_timer.stop()
            self._watchdog.stop()
            self.player.stop()
            for i in tuple(self._touched):
                self._leave_source(i)
        super().closeEvent(e)
