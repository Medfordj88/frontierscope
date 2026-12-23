"""Active Tests tab. All test state is local to an offline example."""

from time import monotonic
from pathlib import Path
import csv
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QFileDialog,
    QHeaderView,
    QHBoxLayout,
    QPlainTextEdit,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QAbstractItemView,
)
from active import TESTS, IDLE, KEY, Run
from consult import Channel
from evidence import fixture, inspect
from lab import action, menu, row, text
from visuals import Scope


def grid(headers):
    box = QTableWidget(0, len(headers))
    box.setHorizontalHeaderLabels(headers)
    box.setEditTriggers(QAbstractItemView.NoEditTriggers)
    box.setSelectionBehavior(QAbstractItemView.SelectRows)
    box.verticalHeader().hide()
    box.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    box.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
    box.setShowGrid(False)
    box.setMinimumHeight(100)
    return box


def fill(box, rows):
    box.setRowCount(len(rows))
    for i, items in enumerate(rows):
        for j, value in enumerate(items):
            box.setItem(i, j, QTableWidgetItem(str(value)))


class ActiveTab(QWidget):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.run = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_run)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(8)
        self.view = menu(["Test simulator", "Capture evidence"])
        flag = text("OFFLINE   /   No commands sent to the truck")
        flag.setStyleSheet("color:#ffbc65;font-weight:700")
        row(layout, text("Active tests", "title"), self.view, None, flag)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)
        for build in (self.make_simulator, self.make_evidence):
            page = QWidget()
            self.pages.addWidget(page)
            box = QVBoxLayout(page)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(8)
            build(box)
        self.view.currentIndexChanged.connect(self.change_view)
        self.configure()

    def change_view(self, index):
        self.cancel()
        self.pages.setCurrentIndex(index)

    def make_simulator(self, layout):
        self.test = menu([t.name for t in TESTS])
        self.option = menu([])
        self.condition = menu([IDLE, KEY, "In gear / moving"])
        self.start = action("Run simulation", self.begin, "primary")
        self.abort = action("Cancel", self.cancel)
        row(
            layout, self.test, self.option, self.condition, None, self.start, self.abort
        )
        self.description = text("", wrap=True)
        layout.addWidget(self.description)
        body = QHBoxLayout()
        self.graph = Scope()
        self.graph.keys = ["signal"]
        self.graph.span = 12
        body.addWidget(self.graph, 5)
        side = QVBoxLayout()
        self.results = grid(["Example", "Before", "Test", "After", "Change"])
        side.addWidget(self.results, 3)
        side.addWidget(text("Simulated exchange   /   Hex"))
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(50)
        self.log.setPlaceholderText("The request and modeled reply will appear here.")
        self.log.setMinimumHeight(54)
        side.addWidget(self.log, 2)
        body.addLayout(side, 5)
        layout.addLayout(body, 1)
        self.status = text("", "", True)
        self.save = action("Export simulation", self.export)
        row(layout, self.status, self.save)
        self.test.currentIndexChanged.connect(self.configure)
        self.option.currentIndexChanged.connect(self.reset)
        self.condition.currentIndexChanged.connect(self.condition_changed)

    @property
    def selected(self):
        return TESTS[self.test.currentIndex()]

    def allowed(self):
        w = self.host
        if (
            w.worker
            or w.recording
            or w.lab.test
            or w.lab.server
            or w.source == "Replay"
        ):
            return "Stop monitoring, recording, replay or the virtual port first."
        if self.condition.currentText() != self.selected.condition:
            return "Requires simulated state • " + self.selected.condition
        return ""

    def refresh(self):
        running = self.run is not None and not self.run.done
        for box in (self.test, self.option):
            box.setEnabled(not running)
        self.start.setEnabled(not running and not self.allowed())
        self.abort.setEnabled(running)
        self.save.setEnabled(bool(self.run and self.run.done and self.run.rows))
        if self.run:
            self.status.setText(self.run.status)
        else:
            self.status.setText(self.allowed() or "Ready   •   Simulated data only")

    def configure(self):
        t = self.selected
        self.option.blockSignals(True)
        self.option.clear()
        self.option.addItems([k for k, _ in t.options])
        self.option.blockSignals(False)
        self.condition.setCurrentText(t.condition)
        kind = (
            f"Generic ID {t.code:02X}   /   ED probe echoed"
            if t.code is not None
            else "Sequence preview only"
        )
        self.description.setText(kind + "   •   " + t.detail)
        self.graph.profile = {
            "signal": Channel(
                t.signal,
                t.unit,
                (),
                1,
                0,
                0,
                max(1, t.base * 1.3),
                3 if t.unit == "ms" else 1,
            )
        }
        self.reset()

    def reset(self):
        self.cancel()
        self.run = None
        self.results.setRowCount(0)
        self.log.clear()
        self.graph.rows = []
        self.graph.update()
        self.refresh()

    def condition_changed(self):
        if self.run and not self.run.done:
            self.update_run()
        self.refresh()

    def begin(self):
        if self.allowed() or self.timer.isActive():
            return
        self.reset()
        self.run = Run(
            self.selected, self.option.currentText(), self.condition.currentText()
        )
        self.origin = monotonic()
        self.timer.start(100)
        self.update_run()

    def update_run(self):
        if not self.run:
            return
        if self.allowed():
            self.run.stop("Canceled   •   Operating conditions changed")
        else:
            self.run.advance(monotonic() - self.origin, self.condition.currentText())
        self.render()

    def render(self):
        run = self.run
        if run.done:
            self.timer.stop()
        self.graph.rows = run.rows
        self.graph.update()
        if self.results.rowCount() != len(run.results):
            fill(
                self.results,
                [
                    [name, f"{a:g}", f"{b:g}", f"{c:g}", f"{delta:+.3g}"]
                    for name, a, b, c, delta in run.results
                ],
            )
        messages = "\n".join(run.bench.log)
        if self.log.toPlainText() != messages:
            self.log.setPlainText(messages)
            self.log.verticalScrollBar().setValue(
                self.log.verticalScrollBar().maximum()
            )
        self.refresh()

    def cancel(self):
        if self.run and not self.run.done:
            self.run.stop()
            self.render()

    def export(self):
        if not self.run or not self.run.done:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export simulation", "Frontier-simulation.csv", "CSV (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as file:
                out = csv.writer(file)
                out.writerow(
                    [
                        "SIMULATION ONLY",
                        self.selected.name,
                        self.option.currentText(),
                        self.run.status,
                    ]
                )
                out.writerow(
                    ["Example", "Before", "Test", "After", "Change", self.selected.unit]
                )
                out.writerows(self.run.results)
                out.writerow(["Simulated exchange"])
                out.writerows([m] for m in self.run.bench.log)
                out.writerow(["Seconds", self.selected.signal, self.selected.unit])
                out.writerows([t, d["signal"]] for t, d in self.run.rows)
        except OSError as exc:
            self.status.setText(str(exc))

    def make_evidence(self, layout):
        self.summary = text("", "", True)
        row(
            layout,
            self.summary,
            action("4S021 probes", self.builtin),
            action("Open PCAPNG", self.open_capture, "primary"),
        )
        self.probes = grid(
            [
                "ID",
                "Generic meaning",
                "ID reply",
                "Data echo",
                "Start F0",
                "Stop 30 / CF",
            ]
        )
        self.probes.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents
        )
        layout.addWidget(self.probes, 1)
        layout.addWidget(
            text(
                "A data echo of 30 is separate from the following stop request. F0 means activation was requested. Neither proves physical movement. Dashes mean unseen.",
                wrap=True,
            )
        )
        self.builtin()

    def present(self, title, items):
        fill(self.probes, [item.cells() for item in items])
        echoes = sum(x.reply == x.code for x in items)
        self.summary.setText(
            f"{title}   •   {echoes} echoed   /   {len(items) - echoes} rejected   /   {sum(x.start for x in items)} starts"
        )

    def builtin(self):
        self.present("4S021   /   ED capture", fixture())

    def open_capture(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Inspect a local USBPcap recording", "", "Capture (*.pcapng)"
        )
        if not path:
            return
        try:
            if Path(path).stat().st_size > 32 * 1024 * 1024:
                raise ValueError("Export an interval under 32 MiB.")
            with open(path, "rb") as file:
                items = inspect(file)
            self.present("Local ED capture", items)
        except (ValueError, OSError) as exc:
            self.probes.setRowCount(0)
            self.summary.setText(str(exc))
