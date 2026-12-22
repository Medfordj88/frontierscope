import os
import sqlite3
import sys
from collections import deque
from datetime import datetime
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QSettings, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from consult import (
    ADDRESSES,
    AUTO,
    ENGINE,
    FORMATS,
    PROFILES,
    TIMINGS,
    Cancelled,
    Interface,
    ProtocolError,
    demo,
    describe,
    ports,
)
from history import History
from references import REFERENCES, URL, gate
from visuals import COLORS, CSS, Card, LinkLights, Scope, clock

ROOT = Path(__file__).resolve().parent
DATA = (
    Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    / "frontierscope"
)
DEMO = "Demo"
LIVE = "DDL1"
REPLAY = "Replay"


def label(s, kind="small"):
    obj = QLabel(s)
    obj.setObjectName(kind)
    return obj


def button(s, slot, kind=""):
    b = QPushButton(s)
    b.setObjectName(kind)
    b.clicked.connect(slot)
    return b


def combo(items):
    c = QComboBox()
    c.addItems(items)
    return c


def line(*items):
    l = QHBoxLayout()
    l.setSpacing(9)
    for obj in items:
        if obj is None:
            l.addStretch()
        else:
            l.addWidget(obj)
    return l


def table(headers):
    w = QTableWidget(0, len(headers))
    w.setHorizontalHeaderLabels(headers)
    w.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    w.horizontalHeader().setSectionResizeMode(len(headers) - 1, QHeaderView.Stretch)
    w.verticalHeader().hide()
    w.verticalHeader().setDefaultSectionSize(31)
    w.setShowGrid(False)
    w.setEditTriggers(QAbstractItemView.NoEditTriggers)
    w.setSelectionBehavior(QAbstractItemView.SelectRows)
    return w


def fill(w, rows):
    w.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, x in enumerate(row):
            w.setItem(i, j, QTableWidgetItem(str(x)))


class Reader(QThread):
    opened = Signal()
    responding = Signal(int)
    found = Signal(str)
    batch = Signal(list, list)
    report = Signal(str)
    failed = Signal(str)

    def __init__(self, port, module, job, address=None, layout="Auto", timing="paced"):
        super().__init__()
        self.port, self.module, self.job = port, module, job
        self.address, self.layout = address, layout
        self.timing = timing if module == ENGINE else "burst"

    def run(self):
        buf = []
        log = []
        start = monotonic()

        def trace(s):
            log.append(f"{monotonic() - start:08.3f}   {s}")
            if self.job == "find" or " • ID " in s or "Handshake OK" in s:
                flush()

        def flush():
            self.batch.emit(buf.copy(), log.copy())
            buf.clear()
            log.clear()

        trace(f"{self.port}   {self.module}   {self.job}   9600 8N1")
        try:
            with Interface(self.port, self.module, trace) as device:
                self.opened.emit()
                addr = device.initialize(
                    self.address, self.isInterruptionRequested, timing=self.timing
                )
                self.responding.emit(addr)
                if self.isInterruptionRequested():
                    raise Cancelled("Cancelled")
                if self.job == "find":
                    status = f"{self.module} ID {addr:02X} replied"
                    if self.module == ENGINE:
                        try:
                            status += "  /  " + device.identify(self.layout)
                        except ProtocolError as exc:
                            trace(f"Identification unavailable • {exc}")
                            status += "  /  ID read failed • try RPM only"
                    self.found.emit(status)
                elif self.job == "codes":
                    payload = device.codes()
                    self.report.emit(
                        f"{self.module}   /   D1   /   {datetime.now():%Y-%m-%d %H:%M:%S}\n\nPayload   {payload.hex(' ').upper()}\n\n{describe(self.module, payload)}"
                    )
                else:
                    device.monitor(self.job == "RPM only")
                    last = 0
                    while not self.isInterruptionRequested():
                        d = device.sample()
                        now = monotonic()
                        buf.append((now, d))
                        if now - last >= 0.08:
                            flush()
                            last = now
        except Cancelled:
            trace("Search stopped")
        except Exception as exc:
            trace("ERROR   " + str(exc))
            flush()
            self.failed.emit(str(exc))
        finally:
            trace("Port closed")
            flush()


class Window(QWidget):
    def __init__(self, folder=DATA):
        super().__init__()
        folder.mkdir(parents=True, exist_ok=True)
        self.folder = folder
        self.history = History(folder / "sessions.sqlite")
        self.settings = QSettings(str(folder / "display.ini"), QSettings.IniFormat)
        self.setWindowTitle("FrontierScope 0.4   •   2000 Frontier XE")
        self.setWindowIcon(QIcon(str(ROOT / "mark.svg")))
        self.resize(1160, 745)
        self.worker = self.recording = self.replay = None
        self.paused = False
        self.source = DEMO
        self.module = ENGINE
        self.rows = deque(maxlen=12000)
        self.layoutbox = layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 16, 22, 12)
        layout.setSpacing(11)
        logo = QLabel()
        logo.setPixmap(self.windowIcon().pixmap(38, 38))
        self.lights = LinkLights()
        self.inventory = None
        self.badge = label("", "small")
        self.rec = button("●   Record", self.record, "rec")
        self.stop = button("Stop", self.disconnect)
        self.trydemo = button("Demo", self.start_demo)
        layout.addLayout(
            line(
                logo,
                label("FrontierScope", "brand"),
                label("   2000 Frontier XE   /   KA24DE"),
                None,
                self.lights,
                self.badge,
                self.trydemo,
                self.stop,
                self.rec,
            )
        )
        self.modulebox = combo([ENGINE, AUTO])
        self.modulebox.currentTextChanged.connect(self.switch)
        self.address = QComboBox()
        self.address.setToolTip(
            "Auto tries EF, then ED on silence. Transmission uses EA only."
        )
        self.update_addresses()
        self.find_ecu = button("Find ECU", lambda: self.begin(job="find"))
        self.find_ecu.setToolTip(
            "Check the selected module and read the engine part number when supported."
        )
        self.port = QComboBox()
        self.port.setMinimumWidth(155)
        self.port.setMaximumWidth(215)
        self.refresh = button("Refresh", self.refresh_ports)
        self.port.currentIndexChanged.connect(self.port_status)
        self.usb_test = button("Check USB", self.check_usb)
        self.usb_test.setToolTip(
            "Open and close the chosen serial port without sending vehicle requests."
        )
        self.scan()
        self.detector = QTimer(self)
        self.detector.timeout.connect(self.scan)
        self.detector.start(750)
        self.mode = combo(["All channels", "RPM only"])
        self.connect = button("Connect", self.begin, "primary")
        layout.addLayout(
            line(
                self.modulebox,
                self.address,
                None,
                self.find_ecu,
                self.port,
                self.refresh,
                self.usb_test,
                self.mode,
                self.connect,
            )
        )
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.build_monitor()
        self.build_codes()
        self.build_history()
        self.build_trace()
        self.build_reference()
        self.foot = label("")
        self.foot.setWordWrap(True)
        layout.addWidget(self.foot)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(100)
        self.start_demo()

    def page(self, name):
        tab = QWidget()
        self.tabs.addTab(tab, name)
        l = QVBoxLayout(tab)
        l.setContentsMargins(0, 13, 0, 0)
        l.setSpacing(12)
        return l

    def build_monitor(self):
        l = self.page("Monitor")
        self.cards = [Card() for _ in range(4)]
        for c in self.cards:
            c.combo.activated.connect(self.remember)
        l.addLayout(line(*self.cards))
        self.plot = Scope()
        self.channels = table(["Plot", "Channel", "Value", "Unit"])
        self.channels.setSelectionMode(QAbstractItemView.NoSelection)
        self.channels.setMinimumWidth(330)
        self.channels.cellClicked.connect(self.toggle)
        area = line(self.plot, self.channels)
        area.setStretch(0, 7)
        area.setStretch(1, 4)
        l.addLayout(area, 1)
        self.span = combo(["10 s", "30 s", "60 s"])
        self.span.setCurrentIndex(1)
        self.span.currentTextChanged.connect(self.scale)
        self.play = button("Pause", self.pause)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.valueChanged.connect(self.seek)
        self.time = label("")
        self.info = label(
            "Select up to three channels to graph. Hover to inspect values."
        )
        l.addLayout(
            line(
                label("Window"),
                self.span,
                self.info,
                self.play,
                self.slider,
                None,
                self.time,
            )
        )

    def build_codes(self):
        l = self.page("Fault codes")
        self.read = button(
            "Read stored codes", lambda: self.begin(job="codes"), "primary"
        )
        l.addLayout(line(label("Stored faults   /   D1", "title"), None, self.read))
        hint = label(
            "Choose a module and cable above. Stop the monitor before reading codes. This request reads one legacy fault set. It cannot clear faults or rule out OBD-II codes."
        )
        hint.setWordWrap(True)
        l.addWidget(hint)
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        self.result.setPlaceholderText(
            "No scan yet. Demo data is never used for a fault scan."
        )
        l.addWidget(self.result)
        l.addWidget(
            label(
                "Raw pairs are preserved because code formats vary by module. Verify meanings in the matching service manual."
            )
        )

    def build_history(self):
        l = self.page("Recordings")
        l.addLayout(
            line(
                label("Session history", "title"),
                None,
                button("Add note", self.note),
                button("Compare two", self.compare),
                button("Export CSV", self.export),
                button("Replay", self.load, "primary"),
            )
        )
        self.sessions = table(
            ["ID", "Started", "Source", "Module", "Length", "Samples", "Note"]
        )
        self.sessions.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.sessions.cellDoubleClicked.connect(lambda *_: self.load())
        l.addWidget(self.sessions)
        l.addWidget(
            label(
                "Double-click to replay. Ctrl-click two recordings of the same module to compare minimum, mean and maximum values."
            )
        )
        self.refresh_history()
        self.tabs.currentChanged.connect(
            lambda i: self.refresh_history() if i == 2 else None
        )

    def build_trace(self):
        l = self.page("Serial log")
        l.addLayout(
            line(
                label("Connection trace", "title"),
                None,
                button("Copy log", self.copy_trace),
                button("Save log", self.save_trace),
                button(
                    "Open data folder",
                    lambda: QDesktopServices.openUrl(
                        QUrl.fromLocalFile(str(self.folder))
                    ),
                ),
            )
        )
        self.timing = combo(list(TIMINGS))
        self.timing.setToolTip(
            "Engine only. Paced waits 280 ms and 70 ms. Sync also sends a stream stop first. Burst uses v0.3 timing."
        )
        self.id_layout = combo(list(FORMATS))
        self.id_layout.setToolTip(
            "Find ECU only. Auto accepts 22-byte and 32-byte engine IDs. This setting does not change the handshake."
        )
        self.id_result = label(
            "Choose a port, then Find ECU to check the selected address."
        )
        self.id_result.setWordWrap(True)
        l.addLayout(
            line(
                label("Engine timing"),
                self.timing,
                label("ID format"),
                self.id_layout,
                self.id_result,
            )
        )
        self.trace = QPlainTextEdit()
        self.trace.setReadOnly(True)
        self.trace.document().setMaximumBlockCount(5000)
        self.trace.setPlaceholderText(
            "Connect a DDL1 interface to see elapsed seconds and transmitted / received bytes."
        )
        l.addWidget(self.trace)
        l.addWidget(
            label(
                "Auto tries EF then ED for Engine. Find ECU closes the port after the check. Use Connect for live readings."
            )
        )

    def build_reference(self):
        l = self.page("Reference")
        self.condition = combo(list(REFERENCES))
        l.addLayout(
            line(
                label("KA24DE   /   2000.5 reference", "title"),
                None,
                self.condition,
                button("Check sample", self.check_sample, "primary"),
            )
        )
        note = label(
            "Confirm that the 2000.5 manual applies to your truck. Warm tests assume neutral, no load and A/C off. The app cannot verify those conditions. Match them before comparing a live or recorded sample."
        )
        note.setWordWrap(True)
        l.addWidget(note)
        self.context = label("")
        self.context.setWordWrap(True)
        l.addWidget(self.context)
        self.ref = table(["Channel", "Manual reference", "Snapshot", "Comparison"])
        l.addWidget(self.ref)
        l.addLayout(
            line(
                label(
                    "EC 116–117   /   Values are diagnostic guides. An exception alone does not establish a fault."
                ),
                None,
                button("Online manual", lambda: QDesktopServices.openUrl(QUrl(URL))),
                button("Local PDF", self.pdf),
            )
        )
        self.condition.currentTextChanged.connect(self.clear_sample)
        self.clear_sample()

    def pdf(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open service manual", "", "PDF (*.pdf)"
        )
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def clear_sample(self):
        self.context.setText(
            "Select a test condition to compare a single engine sample."
        )
        fill(
            self.ref,
            [
                [PROFILES[ENGINE][k].label, r, "—", "—"]
                for k, r, _ in REFERENCES[self.condition.currentText()]
            ],
        )

    def check_sample(self):
        self.clear_sample()
        if (
            self.module != ENGINE
            or not self.rows
            or self.source == DEMO
            or (self.source == REPLAY and "DEMO" in self.replay_label)
        ):
            self.context.setText(
                "Use a live engine reading or a recorded DDL1 engine session. Simulated readings are excluded."
            )
            return
        mode = self.condition.currentText()
        d = self.rows[-1][1]
        reason = gate(mode, d)
        if reason:
            self.context.setText(reason)
            return
        self.context.setText(
            f"Snapshot   /   {self.badge.text()}   /   {self.time.text()}   /   {d['rpm']:.0f} rpm"
        )
        for i, (k, _, check) in enumerate(REFERENCES[mode]):
            if k not in d:
                continue
            ch = self.profile[k]
            self.ref.item(i, 2).setText(ch.fmt(d[k]) + " " + ch.unit)
            item = self.ref.item(i, 3)
            if not check:
                item.setText("Approximate only")
            elif check(d[k]):
                item.setText("Within reference")
            else:
                item.setText("Outside reference")
                item.setForeground(QColor(COLORS[2]))

    def refresh_ports(self):
        self.inventory = None
        self.scan()

    def scan(self):
        # Enumerate only. Do not open, initialize or transmit to newly added devices.
        if self.worker is not None:
            return
        try:
            found = sorted(ports())
        except OSError as exc:
            self.inventory = None
            self.port.clear()
            self.usb_test.setEnabled(False)
            self.lights.show_state(0, "Scan failed", str(exc))
            return
        if found == self.inventory:
            return
        old = self.port.currentData()
        self.inventory = found
        self.port.blockSignals(True)
        self.port.clear()
        self.port.addItem("Select USB port", None)
        for path, desc in found:
            self.port.addItem(path, path)
            self.port.setItemData(self.port.count() - 1, desc, Qt.ToolTipRole)
        if old and self.port.findData(old) > 0:
            self.port.setCurrentIndex(self.port.findData(old))
        self.port.blockSignals(False)
        self.port_status()

    def port_status(self):
        if self.worker is not None:
            return
        path = self.port.currentData()
        self.usb_test.setEnabled(bool(path) and not self.recording)
        usb = [p for p, _ in self.inventory or [] if not p.startswith("/dev/rfcomm")]
        if path:
            self.lights.show_state(
                1,
                "Port selected",
                f"{path} • {self.port.currentData(Qt.ToolTipRole)}. Click Check USB to test serial access.",
            )
        elif usb:
            self.lights.show_state(
                1,
                "USB detected" if len(usb) == 1 else "Select adapter",
                ", ".join(usb)
                + " • Select the adapter and click Check USB. A serial port alone cannot identify a CONSULT cable.",
            )
        else:
            self.lights.show_state(
                0,
                "No adapter",
                "No USB serial port detected. Monitoring for plug-in automatically.",
            )

    def check_usb(self):
        path = self.port.currentData()
        if not path or self.worker or self.recording:
            return
        try:
            with Interface(path, self.module):
                pass
        except OSError as exc:
            self.lights.show_state(0, "Port unavailable", str(exc))
            msg = f"{path} • {exc}"
        else:
            self.lights.show_state(
                1,
                "USB port OK",
                f"{path} opened at 9600 baud. No vehicle request sent.",
            )
            msg = f"{path} opened and closed successfully. No ECU request sent."
        self.trace.appendPlainText("USB check   " + msg)
        self.foot.setText(msg)

    def adapter_open(self):
        self.port_opened = True
        self.lights.show_state(
            1, "Adapter open", "Serial port open. Waiting for a valid DDL1 response."
        )

    def ecu_reply(self, addr):
        self.live_id = addr
        self.lights.show_state(
            2,
            f"ID {addr:02X} replied",
            self.module + " controller replied to the DDL1 handshake.",
        )

    def configure(self):
        self.clear_sample()
        profile = self.profile = PROFILES[self.module]
        self.plot.profile = profile
        keys = list(profile)
        for i, c in enumerate(self.cards):
            k = self.settings.value(self.module + str(i), keys[i])
            c.configure(profile, k if k in profile else keys[i])
        default = ["rpm", "mph", "tcc" if self.module == AUTO else "tps"]
        self.plot.keys = [
            k
            for k in self.settings.value(self.module + "plot", ",".join(default)).split(
                ","
            )
            if k in profile
        ][:3]
        fill(self.channels, [["", ch.label, "—", ch.unit] for ch in profile.values()])
        self.colors()
        self.rows.clear()
        self.render()

    def remember(self):
        for i, c in enumerate(self.cards):
            self.settings.setValue(self.module + str(i), c.combo.currentData())

    def colors(self):
        for i, k in enumerate(self.profile):
            item = self.channels.item(i, 0)
            active = k in self.plot.keys
            item.setText("●" if active else "○")
            item.setTextAlignment(Qt.AlignCenter)
            item.setForeground(
                QColor(COLORS[self.plot.keys.index(k)] if active else "#869ab2")
            )
        self.plot.update()

    def toggle(self, i, j):
        k = list(self.profile)[i]
        keys = self.plot.keys
        if k in keys:
            keys.remove(k)
        elif len(keys) < 3:
            keys.append(k)
        else:
            self.foot.setText(
                "Three channels selected. Click a colored dot to free a slot."
            )
            return
        self.settings.setValue(self.module + "plot", ",".join(keys))
        self.colors()
        self.hint()

    def scale(self, s):
        self.plot.span = int(s.split()[0])
        self.render()

    def hint(self):
        if self.source == DEMO:
            msg = "Simulated signals only. Select your USB port and click Connect to switch to the truck."
        elif self.source == REPLAY:
            msg = "Recorded values only. No device connected."
        elif self.source == LIVE:
            msg = f"DDL1 ID {self.live_id:02X} • Experimental profile. Confirm readings against the truck. Dashes indicate missing data."
        else:
            msg = "Disconnected. Select a port for the truck or choose Demo."
        if self.module == AUTO:
            msg += " TCC is a raw command, not proof of lockup."
        self.foot.setText(msg)

    def controls(self):
        busy = self.worker is not None
        playing = self.source == REPLAY
        for w in (
            self.port,
            self.refresh,
            self.connect,
            self.mode,
            self.read,
            self.find_ecu,
            self.address,
        ):
            w.setEnabled(not busy and not self.recording)
        self.usb_test.setEnabled(
            bool(self.port.currentData()) and not busy and not self.recording
        )
        self.id_layout.setEnabled(
            self.module == ENGINE and not busy and not self.recording
        )
        self.timing.setEnabled(self.id_layout.isEnabled())
        self.modulebox.setEnabled(not busy and not self.recording and not playing)
        self.trydemo.setEnabled(not busy and not self.recording and self.source != DEMO)
        self.stop.setEnabled(bool(busy or playing or self.source == DEMO))
        self.rec.setEnabled(bool(self.rows) and self.source in (LIVE, DEMO))
        self.rec.setText("■   Save session" if self.recording else "●   Record")
        self.slider.setVisible(playing)
        self.play.setVisible(playing)
        self.info.setVisible(not playing)
        self.badge.setText(
            {
                DEMO: "DEMO",
                LIVE: "LIVE",
                REPLAY: f"▶  {self.replay_label}" if playing else "",
                None: "IDLE",
                "wait": "CONNECTING",
                "find": "SEARCHING",
                "codes": "READING",
            }.get(self.source, "")
        )

    def update_addresses(self):
        self.address.clear()
        if self.module == ENGINE:
            self.address.addItem("Auto ID", None)
        for addr in ADDRESSES[self.module]:
            self.address.addItem(f"ID {addr:02X}", addr)

    def switch(self, s):
        self.module = s
        self.update_addresses()
        self.id_layout.setEnabled(self.module == ENGINE)
        self.timing.setEnabled(self.module == ENGINE)
        if self.source == DEMO:
            self.start_demo()
        else:
            self.configure()
            self.hint()

    def start_demo(self):
        self.source = DEMO
        self.replay = None
        self.origin = monotonic()
        self.configure()
        self.rows.extend(
            (self.origin + i / 10, demo(self.module, 32 + i / 10))
            for i in range(-300, 1)
        )
        self.tabs.setCurrentIndex(0)
        self.render()
        self.controls()
        self.hint()

    def begin(self, checked=False, job=None):
        if self.worker or self.recording:
            return
        if not self.port.currentData():
            self.scan()
            self.foot.setText(
                "Select a USB serial port first. If none appears, plug in the cable and click Refresh."
            )
            return
        self.replay = None
        self.source = job or "wait"
        self.discovery = ""
        if job == "find":
            self.tabs.setCurrentWidget(self.trace.parentWidget())
            self.id_result.setText("Searching…")
        elif job == "codes":
            self.result.setPlainText("Reading " + self.module + "…")
        else:
            self.tabs.setCurrentIndex(0)
        self.configure()
        self.failure = ""
        self.port_opened = False
        self.worker = Reader(
            self.port.currentData(),
            self.module,
            job or self.mode.currentText(),
            self.address.currentData(),
            self.id_layout.currentText(),
            TIMINGS[self.timing.currentText()],
        )
        self.worker.found.connect(self.discovered)
        self.worker.opened.connect(self.adapter_open)
        self.worker.responding.connect(self.ecu_reply)
        self.worker.batch.connect(self.receive)
        self.worker.report.connect(self.result.setPlainText)
        self.worker.failed.connect(self.failed)
        self.worker.finished.connect(self.finished)
        self.foot.setText("Waiting for " + self.module + " handshake…")
        self.controls()
        self.worker.start()

    def receive(self, rows, trace):
        if trace:
            self.trace.appendPlainText("\n".join(trace))
        if rows:
            if self.source == "wait":
                self.origin = rows[0][0]
                self.source = LIVE
                self.hint()
            self.append(rows)
            self.controls()

    def discovered(self, status):
        self.discovery = status
        self.id_result.setText(status)

    def failed(self, s):
        self.failure = s
        if self.source == "codes":
            self.result.setPlainText("Read failed • " + s)

    def finished(self):
        finding = self.worker.job == "find"
        if finding and not self.discovery:
            self.id_result.setText(self.failure or "Search stopped")
        self.worker.deleteLater()
        self.worker = None
        self.inventory = None
        self.scan()
        self.disconnect()
        if finding and self.discovery:
            self.foot.setText(self.discovery + "   /   Port closed")
        if self.failure:
            if not self.port_opened and self.port.currentData():
                self.lights.show_state(0, "Port unavailable", self.failure)
            self.foot.setText(self.failure + "   /   See Serial log.")

    def disconnect(self):
        if self.recording:
            self.record()
        if self.worker:
            self.worker.requestInterruption()
            self.foot.setText("Stopping interface…")
            return
        self.replay = None
        self.source = None
        self.clear_sample()
        self.rows.clear()
        self.render()
        self.controls()
        self.hint()

    def append(self, rows):
        self.rows.extend(rows)
        if self.recording:
            try:
                for t, d in rows:
                    if t >= self.recstart:
                        self.history.add(self.recording, t - self.recstart, d)
                if rows[-1][0] - self.lastcommit >= 1:
                    self.history.save()
                    self.lastcommit = rows[-1][0]
            except sqlite3.Error as e:
                self.storage_error(e)
        self.render()

    def render(self):
        d = self.rows[-1][1] if self.rows else {}
        for c in self.cards:
            c.data = d
            c.update()
        for i, (k, ch) in enumerate(self.profile.items()):
            self.channels.item(i, 2).setText(ch.fmt(d.get(k)))
        end = self.rows[-1][0] if self.rows else 0
        self.plot.rows = [r for r in self.rows if r[0] >= end - 61]
        self.plot.update()
        if not self.rows:
            self.time.setText("")
        elif self.source == REPLAY:
            self.time.setText(clock(self.pos) + " / " + clock(self.duration))
        elif self.recording:
            self.time.setText("●  Recording   " + clock(max(0, end - self.recstart)))
        else:
            self.time.setText(f"{len(d)} channels    /    " + clock(end - self.origin))

    def tick(self):
        now = monotonic()
        if self.source == DEMO:
            self.append([(now, demo(self.module, now - self.origin + 32))])
        elif self.source == REPLAY and not self.paused:
            self.pos = min(self.duration, now - self.origin)
            self.rows.extend(
                self.history.rows(
                    self.replay, self.rows[-1][0] + 1e-8 if self.rows else 0, self.pos
                )
            )
            self.slider.blockSignals(True)
            self.slider.setValue(round(self.pos * 1000))
            self.slider.blockSignals(False)
            self.render()
            if self.pos >= self.duration:
                self.pause()

    def storage_error(self, e):
        self.recording = None
        self.history.db.rollback()
        self.controls()
        self.foot.setText("Storage error • recording stopped • " + str(e))

    def record(self):
        try:
            if self.recording:
                self.history.save()
                self.recording = None
                self.refresh_history()
                self.foot.setText(
                    "Session saved locally. Open Recordings for replay or CSV export."
                )
            else:
                self.recording = self.history.start(self.source, self.module)
                self.recstart = self.lastcommit = self.rows[-1][0]
                self.history.add(self.recording, 0, self.rows[-1][1])
                self.history.save()
            self.controls()
            self.render()
        except sqlite3.Error as e:
            self.storage_error(e)

    def refresh_history(self):
        self.index = self.history.runs()
        fill(
            self.sessions,
            [
                [i, s.replace("T", "  "), src, m, clock(t), n, note]
                for i, s, src, m, t, n, note in self.index
            ],
        )

    def selected(self, n=1):
        selection = [
            self.index[i.row()] for i in self.sessions.selectionModel().selectedRows()
        ]
        if len(selection) != n:
            self.foot.setText(f"Select {n} recording(s) first.")
            return []
        return selection

    def load(self):
        if self.worker or self.recording:
            self.foot.setText("Stop monitoring or save the current recording first.")
            return
        sel = self.selected()
        if not sel:
            return
        self.replay, _, src, self.module, self.duration, _, _ = sel[0]
        self.replay_label = f"REPLAY  /  {src.upper()}  #{self.replay}"
        self.source = REPLAY
        self.modulebox.setCurrentText(self.module)
        self.configure()
        self.slider.setRange(0, round(self.duration * 1000))
        self.slider.setValue(0)
        self.paused = False
        self.play.setText("Pause")
        self.seek(0)
        self.controls()
        self.hint()
        self.tabs.setCurrentIndex(0)

    def seek(self, ms):
        self.pos = min(ms / 1000, self.duration)
        self.origin = monotonic() - self.pos
        self.rows.clear()
        self.rows.extend(
            self.history.rows(self.replay, max(self.pos - 61, 0), self.pos)
        )
        self.render()

    def pause(self):
        self.paused = not self.paused
        if not self.paused and self.pos >= self.duration:
            self.slider.setValue(0)
            self.seek(0)
        self.origin = monotonic() - self.pos
        self.play.setText("Play" if self.paused else "Pause")

    def note(self):
        sel = self.selected()
        if not sel:
            return
        s, ok = QInputDialog.getText(
            self, "Session note", "Repair, symptom or test conditions", text=sel[0][-1]
        )
        if ok:
            self.history.note(sel[0][0], s)
            self.refresh_history()

    def compare(self):
        sel = self.selected(2)
        if not sel:
            return
        a, b = sel
        if a[3] != b[3]:
            self.foot.setText("Choose two recordings of the same module.")
            return
        stats = [self.history.stats(r[0]) for r in sel]
        dialog = QWidget(self, Qt.Window)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.setWindowTitle(a[3] + "   /   Comparison")
        l = QVBoxLayout(dialog)
        l.addWidget(label("Minimum   /   Sample mean   /   Maximum", "title"))
        w = table(["Channel"] + [f"#{r[0]}   {r[2]}" for r in sel])
        fill(
            w,
            [
                [ch.label + "  " + ch.unit]
                + [
                    "   /   ".join(ch.fmt(v) for v in s[k]) if k in s else "—"
                    for s in stats
                ]
                for k, ch in PROFILES[a[3]].items()
            ],
        )
        l.addWidget(w)
        dialog.resize(780, 450)
        dialog.show()

    def export(self):
        sel = self.selected()
        if not sel:
            return
        run, _, _, module, *_ = sel[0]
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", f"Frontier-{module}-{run}.csv", "CSV (*.csv)"
        )
        if path:
            try:
                self.history.export(run, path, PROFILES[module])
            except OSError as e:
                QMessageBox.warning(self, "Export failed", str(e))

    def copy_trace(self):
        data = self.trace.toPlainText()
        if data:
            QApplication.clipboard().setText(data)
            self.foot.setText("Serial log copied.")
        else:
            self.foot.setText("No serial activity to copy yet.")

    def save_trace(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save connection log", "frontier-serial.txt", "Text (*.txt)"
        )
        if path:
            try:
                Path(path).write_text(self.trace.toPlainText())
            except OSError as e:
                QMessageBox.warning(self, "Save failed", str(e))

    def closeEvent(self, event):
        if self.worker:
            self.worker.requestInterruption()
            if not self.worker.wait(3000):
                event.ignore()
                self.foot.setText(
                    "Waiting for serial shutdown. Close again after the port is released."
                )
                return
        self.detector.stop()
        self.timer.stop()
        self.history.save()
        self.history.db.close()
        event.accept()


def application():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(CSS.replace("arrow.svg", (ROOT / "arrow.svg").as_posix()))
    return app


if __name__ == "__main__":
    app = application()
    window = Window()
    window.show()
    sys.exit(app.exec())
