"""Discovery workspace. Synthetic traffic stays separate from the vehicle reader."""

from queue import Empty, Full, Queue
from time import monotonic

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import discovery
from consult import ENGINE, EXTRA, TRANS
from virtual_ecu import SUPPORTED, VirtualECU


class IndoorTest(QThread):
    message = Signal(str)

    def run(self):
        self.marks = []
        self.failure = ""
        try:
            self.marks = discovery.indoor_test(
                self.message.emit, self.isInterruptionRequested
            )
            if not self.marks or discovery.rank(self.marks)[0][0] != "13.5":
                self.failure = "Simulated pattern did not match."
        except Exception as exc:
            self.failure = str(exc) or type(exc).__name__


def row(layout, *items):
    bar = QHBoxLayout()
    for item in items:
        if item is None:
            bar.addStretch()
        else:
            bar.addWidget(item)
    layout.addLayout(bar)


def text(value, style="small", wrap=False):
    widget = QLabel(value)
    widget.setObjectName(style)
    widget.setWordWrap(wrap)
    return widget


def action(caption, slot, style=""):
    b = QPushButton(caption)
    b.setObjectName(style)
    b.clicked.connect(slot)
    return b


def menu(items):
    box = QComboBox()
    box.addItems(items)
    return box


class Discovery(QWidget):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.marks = []
        self.source_id = None
        self.source_name = ""
        self.server = None
        self.test = None
        self.messages = Queue(maxsize=500)
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.poll)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(10)
        self.view = menu(["Signal finder", "Virtual ECU"])
        self.status = text("", "status")
        self.try_it = action("Run indoor test", self.indoor, "primary")
        row(
            layout,
            text("Discovery", "title"),
            self.view,
            None,
            self.status,
            self.try_it,
        )
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self.view.currentIndexChanged.connect(self.pages.setCurrentIndex)
        self.finder()
        self.virtual_panel()
        self.view.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def panel(self):
        page = QWidget()
        self.pages.addWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(10)
        return layout

    def finder(self):
        layout = self.panel()
        self.stream = menu(
            ["Switch bytes + RPM / speed", "Extra bytes + RPM / throttle"]
        )
        self.start = action("Start ED capture", self.capture)
        self.event = menu(
            [
                "A/C switch",
                "Headlights",
                "Brake pedal",
                "Park / neutral",
                "Other switch",
                "Low / high",
            ]
        )
        self.off = action("Mark OFF", lambda: self.mark(0))
        self.on = action("Mark ON", lambda: self.mark(1))
        for button in (self.off, self.on):
            button.setStyleSheet(
                "QPushButton:pressed {background:#51e3be;color:#071d19;}"
            )
            button.setToolTip(
                "Capture the preceding half second once. Hold the input steady before clicking."
            )
        self.undo = action("Undo", self.undo_mark)
        self.reset = action("Reset marks", self.clear)
        self.export = action("Export CSV", self.save)
        self.mode = menu(["Rank bits", "Compare bytes"])
        self.mode.currentIndexChanged.connect(self.update_table)
        row(layout, self.stream, self.start, None, self.mode, self.export)
        self.guide = text("", wrap=True)
        layout.addWidget(self.guide)
        self.tally = text("", "status")
        row(
            layout,
            self.event,
            self.off,
            self.on,
            self.undo,
            self.reset,
            None,
            self.tally,
        )
        self.receipt = text("", "status", True)
        layout.addWidget(self.receipt)
        self.note = text("", "", True)
        layout.addWidget(self.note)
        self.results = QTableWidget(0, len(discovery.HEADERS))
        self.results.setHorizontalHeaderLabels(discovery.HEADERS)
        self.results.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.results.verticalHeader().hide()
        self.results.setEditTriggers(QTableWidget.NoEditTriggers)
        self.results.setSelectionBehavior(QTableWidget.SelectRows)
        self.results.setShowGrid(False)
        layout.addWidget(self.results, 1)
        self.update_table()

    def virtual_panel(self):
        layout = self.panel()
        self.endpoint = text("Virtual port closed")
        self.endpoint.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.serve = action("Start virtual port", self.toggle_server, "primary")
        row(
            layout,
            text("Indoor simulator   /   ED", "title"),
            self.endpoint,
            None,
            self.serve,
        )
        layout.addWidget(
            text(
                "Synthetic data only. Connect a client to the virtual path. This log shows stream addresses and active-test probes. Look for ‘Client test request’ to distinguish F0 starts from canceled probes.",
                wrap=True,
            )
        )
        self.address = menu([f"{r:02X}" for r in SUPPORTED])
        self.address.setCurrentText("13")
        self.address.currentIndexChanged.connect(self.show_byte)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 255)
        self.slider.valueChanged.connect(self.change_byte)
        self.value = text("00 hex   /   0", "status")
        self.value.setMinimumWidth(118)
        self.buttons = []
        for bit in reversed(range(8)):
            b = action(
                str(bit),
                lambda checked=False, i=bit: self.slider.setValue(
                    self.slider.value() ^ (1 << i)
                ),
            )
            self.buttons.append(b)
        row(
            layout,
            text("Byte"),
            self.address,
            self.slider,
            self.value,
            text("Flip bit"),
            *self.buttons,
        )
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.document().setMaximumBlockCount(2000)
        self.log.setPlaceholderText(
            "Run the indoor test to see two different register requests, or start a port for another application."
        )
        layout.addWidget(self.log, 1)
        row(
            layout,
            text(
                "Ordered addresses are hexadecimal. Added and removed show changes between streams."
            ),
            None,
            action("Clear log", self.log.clear),
            action("Copy log", self.copy_log),
        )

    def copy_log(self):
        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(self.log.toPlainText())

    def refresh(self):
        w = self.host
        replay = w.source == "Replay"
        live = w.source == "DDL1"
        idle = not (w.worker or w.recording or self.test or replay)
        simulated = self.source_id == "simulation"
        self.start.setEnabled(
            bool(idle and not self.server and (not self.marks or simulated))
        )
        self.reset.setText("Exit demo" if simulated else "Reset marks")
        self.start.setToolTip(
            "Replaces the simulated example with a new session."
            if simulated
            else "Reset old marks and stop any previous session before starting a new capture."
        )
        self.stream.setEnabled(self.start.isEnabled())
        self.try_it.setEnabled(bool(idle and not self.server and not self.marks))
        self.try_it.setToolTip(
            "Reset existing marks and stop any live session or replay first."
        )
        self.serve.setEnabled(bool(self.server or (idle and not self.test)))
        for control in [self.address, self.slider, *self.buttons]:
            control.setEnabled(bool(self.server))
        good = (
            w.module == ENGINE and (live or replay) and not (self.test or self.server)
        )
        has_raw = bool(w.rows and any(k in w.rows[-1][1] for k in discovery.RAW))
        for button in (self.off, self.on):
            button.setEnabled(bool(good and has_raw))
        if simulated:
            for button in (self.off, self.on):
                button.setEnabled(False)
            guide = "Click Exit demo to clear the example, or Start ED capture to replace it with live readings."
        elif good and not has_raw:
            guide = (
                "No raw bytes in this recording. Replay a Switch bytes, RL4R01A or Extra bytes session."
                if replay
                else "No raw bytes in this stream. Save any recording, click Stop, then use Start ED capture here."
            )
        elif good:
            guide = (
                "Pause and move the timeline to each state before marking."
                if replay
                else "Hold each state for two seconds while parked. Each click marks the previous half second."
            )
        elif w.source == "wait":
            guide = "Waiting for data from the ECU…"
        elif self.marks:
            guide = "Export your marks before resetting or closing the app."
        elif w.worker or self.server or w.recording:
            guide = "Finish the current session before starting a new capture."
        else:
            guide = "Select the USB port and click Start ED capture, or replay a recording with raw bytes."
        self.guide.setText(guide)
        self.reset.setEnabled(bool(self.marks and not self.test))
        self.undo.setEnabled(bool(self.marks and self.source_id != "simulation"))
        self.guide.setVisible(True)
        self.event.setEnabled(not self.marks and not self.test)
        self.event.setVisible(self.source_id != "simulation")
        self.export.setEnabled(bool(self.marks))
        if self.test:
            status = "SIMULATION   /   Running…"
        elif self.server and self.view.currentIndex() == 1:
            status = "SIMULATION   /   Virtual port open"
        elif self.marks:
            status = self.source_name
        elif self.server:
            status = "Stop virtual port to capture"
        elif good:
            status = "Recorded session" if replay else "Engine stream"
        else:
            status = "Ready   /   No marks"
        self.status.setText(status)

    def capture(self):
        w = self.host
        if self.server or self.test or w.worker or w.recording or w.source == "Replay":
            return
        if self.marks and self.source_id != "simulation":
            self.note.setText("Export or reset the current marks first.")
            return
        if not w.port.currentData():
            self.note.setText(
                "Choose your USB port above first. For an offline demonstration use Run indoor test."
            )
            return
        if self.source_id == "simulation":
            self.clear()
        w.modulebox.setCurrentText(ENGINE)
        w.timing.setCurrentIndex(0)
        w.id_layout.setCurrentText("Auto")
        w.mode.setCurrentText(TRANS if self.stream.currentIndex() == 0 else EXTRA)
        w.begin()
        w.tabs.setCurrentWidget(self)
        self.update_table()

    def mark(self, state):
        w = self.host
        if (
            self.test
            or self.server
            or w.module != ENGINE
            or w.source not in ("DDL1", "Replay")
        ):
            return
        self.receipt.clear()
        replay = w.source == "Replay"
        identity = ("replay", w.replay) if replay else ("live", w.origin)
        if self.marks and self.source_id != identity:
            self.note.setText(
                "These marks belong to a different session. Export or reset them before switching sources."
            )
            return
        try:
            if not replay and w.rows and monotonic() - w.rows[-1][0] > 0.35:
                raise ValueError("No recent samples. Wait for the live stream.")
            readings = discovery.window(w.rows)
            t = w.rows[-1][0] - (0 if replay else w.origin)
            if any(abs(t - old) < 0.5 for old, _, _ in self.marks):
                raise ValueError(
                    "Pick another point at least half a second away. Overlapping windows are excluded."
                )
        except ValueError as exc:
            self.note.setText("Mark skipped. " + str(exc))
            return
        self.source_id = identity
        self.source_name = (
            w.replay_label
            if replay
            else "ED capture"
            if w.live_id == 0xED
            else "Engine capture"
        )
        self.marks.append((t, state, readings))
        self.update_table()
        self.refresh()

    def undo_mark(self):
        if self.marks:
            self.marks.pop()
        if not self.marks:
            self.clear()
        else:
            self.update_table()
            self.refresh()

    def clear(self):
        self.marks = []
        self.source_id = None
        self.source_name = ""
        self.update_table()
        self.refresh()

    def update_table(self):
        bits = self.mode.currentIndex() == 0
        result = discovery.rank(self.marks, bits)
        self.results.setRowCount(len(result))
        for i, fields in enumerate(result):
            for j, v in enumerate(fields):
                self.results.setItem(i, j, QTableWidgetItem(v))
        n = sum(m[1] for m in self.marks)
        self.tally.setText(f"{len(self.marks) - n} OFF   /   {n} ON")
        self.receipt.clear()
        if self.marks and self.source_id != "simulation":
            t, state, values = self.marks[-1]
            samples = len(next(iter(values.values())))
            label = "ON" if state else "OFF"
            self.receipt.setText(
                f"Last mark   •   {self.event.currentText()} {label}   •   {t:.2f} s   •   "
                f"{samples} samples per register   •   {len(values)} registers"
            )
        self.export.setEnabled(bool(self.marks))
        if self.source_id == "simulation":
            msg = "Indoor test passed. The example toggled byte 13, bit 5. Mark buttons need a live or recorded stream."
        elif not self.marks:
            msg = "Mark both OFF and ON to compare readings. Export CSV before resetting or closing."
        elif not n or n == len(self.marks):
            msg = (
                "Click Mark OFF after releasing the input."
                if n
                else "Click Mark ON after applying the input."
            )
        elif not result:
            msg = "Both states recorded. No difference in the shared readings. Try another input or stream."
        elif bits:
            msg = "Only differences appear below. Separation compares how often a bit was set in each state. A match still needs confirmation."
        else:
            msg = "Byte means are raw counts from 0 to 255. Separation measures change in counts. Repeated marks have equal weight."
        self.note.setText(msg)

    def save(self):
        source = self.source_name
        event = (
            "Virtual switch"
            if self.source_id == "simulation"
            else self.event.currentText()
        )
        filename = (
            "Frontier-simulated.csv"
            if self.source_id == "simulation"
            else "Frontier-discovery.csv"
        )
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save discovery results",
            str(self.host.folder / filename),
            "CSV (*.csv)",
        )
        if path:
            try:
                discovery.export(path, source, event, self.marks)
                self.note.setText("Saved " + path)
            except OSError as exc:
                self.note.setText("Export failed • " + str(exc))

    def indoor(self):
        if not self.try_it.isEnabled():
            return
        self.view.setCurrentIndex(0)
        self.log.clear()
        self.test = IndoorTest(self)
        self.test.message.connect(self.log.appendPlainText)
        self.test.finished.connect(self.done)
        self.note.setText("Reading a virtual engine over a private serial pair…")
        self.host.controls()
        self.test.start()

    def done(self):
        test = self.test
        self.test = None
        test.deleteLater()
        if test.failure:
            self.note.setText("Indoor test failed • " + test.failure)
        else:
            self.marks = test.marks
            self.source_id = "simulation"
            self.source_name = "SIMULATED   /   Virtual switch"
            self.mode.setCurrentIndex(0)
            self.update_table()
        self.host.controls()

    def enqueue(self, message):
        try:
            self.messages.put_nowait(message)
        except Full:
            pass

    def poll(self):
        for _ in range(500):
            try:
                self.log.appendPlainText(self.messages.get_nowait())
            except Empty:
                break
        if self.server and self.server.error:
            self.stop_server()

    def toggle_server(self):
        if self.server:
            self.stop_server()
            return
        try:
            self.server = VirtualECU(self.enqueue, capture_tests=True)
        except (OSError, ImportError) as exc:
            self.log.appendPlainText("Virtual port unavailable • " + str(exc))
            return
        self.log.clear()
        self.endpoint.setText(self.server.path)
        self.serve.setText("Stop virtual port")
        self.show_byte()
        self.timer.start()
        self.host.controls()

    def show_byte(self):
        if self.server:
            value = self.server.engine.values[int(self.address.currentText(), 16)]
            self.slider.setValue(value)
            self.change_byte(value)

    def change_byte(self, value):
        if self.server:
            self.server.set_byte(int(self.address.currentText(), 16), value)
            self.value.setText(f"{value:02X} hex   /   {value}")
            for i, b in enumerate(self.buttons):
                b.setStyleSheet(
                    "color:#51e3be;border-color:#51e3be" if value & (128 >> i) else ""
                )

    def stop_server(self):
        self.timer.stop()
        if self.server:
            self.server.close()
            self.server = None
        self.poll()
        self.endpoint.setText("Virtual port closed")
        self.serve.setText("Start virtual port")
        self.host.controls()

    def shutdown(self):
        self.stop_server()
        if self.test:
            self.test.requestInterruption()
            return self.test.wait(3000)
        return True
