"""Local C9 acquisition page, isolated from recording and live monitoring."""

from contextlib import nullcontext
from pathlib import Path
from random import Random
from time import monotonic
from PySide6.QtCore import QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QFileDialog,
    QProgressBar,
    QPlainTextEdit,
)
from consult import Cancelled, ENGINE
from rom_backup import BackupInterface, capture, probe
from virtual_ecu import VirtualECU
from lab import action, menu, row, text


class BackupJob(QThread):
    job = "backup"
    opened = Signal()
    responding = Signal(int)
    found = Signal(str)
    message = Signal(str)
    progress = Signal(str, int, int, str)
    result = Signal(str)

    def __init__(self, port, root, full, width, kind):
        super().__init__()
        if kind not in ("check", "read", "simulation"):
            raise ValueError("Unexpected backup mode")
        self.port = port
        self.root = root
        self.full = full
        self.width = width
        self.kind = kind

    def run(self):
        simulated = self.kind == "simulation"
        cancel = self.isInterruptionRequested
        try:
            # A simulation always opens a newly created PTY and ignores USB.
            rom = Random(4021).randbytes(65536) if simulated else None
            with (
                VirtualECU(lambda _: None, rom=rom) if simulated else nullcontext()
            ) as sim:
                port = sim.path if simulated else self.port
                with BackupInterface(port, ENGINE, frontier=True) as device:
                    if not simulated:
                        self.opened.emit()
                    addr = device.initialize(0xED, cancel)
                    if not simulated:
                        self.responding.emit(addr)
                    if cancel():
                        raise Cancelled("Stopped before identification")
                    identity = device.identify()
                    self.message.emit(identity)
                    if not simulated:
                        self.found.emit(identity)
                    device.check_target()
                    if self.kind == "check":
                        samples = probe(device, self.width, cancel)
                        note = "C9 sample reads matched at 8000 and FFF8. Coverage beyond these samples is unknown."
                        if len(set(b"".join(samples))) == 1:
                            note = (
                                "Both samples were constant. Data quality is uncertain."
                            )
                    else:

                        def progress(folder, n, total, label):
                            self.progress.emit(str(folder), n, total, label)

                        folder, meta = capture(
                            device,
                            self.root,
                            full=self.full,
                            width=self.width,
                            simulation=simulated,
                            cancel=cancel,
                            progress=progress,
                        )
                        for name, info in meta["files"].items():
                            self.message.emit(
                                f"{name}   •   {info['bytes']:,} bytes\nSHA-256   {info['sha256']}"
                            )
                        note = meta["status"]
                        if simulated:
                            name = (
                                "C9-0000-FFFF.bin" if self.full else "C9-8000-FFFF.bin"
                            )
                            if (folder / ("SIMULATION-" + name)).read_bytes() != (
                                rom if self.full else rom[32768:]
                            ):
                                raise ValueError("Test output differs from the fixture")
                            note = "SIMULATION   /   " + note + "   •   Fixture matched"
            self.result.emit(note)
        except Cancelled as exc:
            self.result.emit(f"Canceled   •   {exc}")
        except Exception as exc:
            self.result.emit(f"Read stopped   •   {exc}")


class BackupTab(QWidget):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.root = host.folder / "backups"
        self.latest = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(10)
        self.offline = action("Test offline", lambda: self.start("simulation"))
        row(
            layout,
            text("ECU backup   /   4S021", "title"),
            text("READ ONLY   •   Engine ED", "status"),
            None,
            self.offline,
        )
        layout.addWidget(
            text(
                "Use the 14-pin adapter with the truck parked, ignition on, engine off and stable battery power. Check read first. The physical flash size is unknown. The lower half may include volatile data.",
                wrap=True,
            )
        )
        self.span = menu(["Full C9 range  •  64 KiB", "Upper range  •  32 KiB"])
        self.block = menu(["8 bytes", "1 byte • slow"])
        self.check = action("Check read", lambda: self.start("check"))
        self.download = action("Download", lambda: self.start("read"), "primary")
        self.cancel = action("Cancel", host.disconnect)
        row(layout, self.span, self.block, None, self.check, self.download, self.cancel)
        self.where = text("", wrap=True)
        self.browse = action("Choose folder", self.choose)
        self.open = action("Open result", self.show_folder)
        self.open.setEnabled(False)
        row(layout, self.where, None, self.browse, self.open)
        self.show_target()
        self.stage = text(
            "Ready   •   Select a USB port or try the offline test.", "", True
        )
        layout.addWidget(self.stage)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setStyleSheet(
            "QProgressBar {border:1px solid #304359;border-radius:5px;text-align:center;min-height:20px;} QProgressBar::chunk {background:#197e74;border-radius:4px;}"
        )
        layout.addWidget(self.bar)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText(
            "Check read compares two small samples. Download repeats each range twice. Test offline uses generated data and never opens the truck port."
        )
        layout.addWidget(self.log, 1)
        layout.addWidget(
            text(
                "Only matching, nonconstant ranges without identical halves get .bin files. Keep the manifest with each download. A matching C9 range does not establish a restorable firmware image.",
                wrap=True,
            )
        )
        self.last_stage = ""

    def show_target(self):
        self.where.setText("Destination   •   " + str(self.root))

    def choose(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "Save ECU captures",
            str(self.root if self.root.exists() else self.root.parent),
        )
        if folder:
            self.root = Path(folder)
            self.show_target()

    def show_folder(self):
        if self.latest:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.latest)))

    def available(self):
        w = self.host
        return not (
            w.worker
            or w.recording
            or w.lab.test
            or w.lab.server
            or w.source == "Replay"
        )

    def refresh(self):
        w = self.host
        ready = self.available()
        for b in (self.block, self.span, self.browse, self.offline):
            b.setEnabled(ready)
        hardware = (
            ready
            and w.module == ENGINE
            and w.is_frontier()
            and bool(w.port.currentData())
            and w.address.currentData() == 0xED
        )
        for b in (self.check, self.download):
            b.setEnabled(hardware)
            b.setToolTip(
                "Select the engine, Frontier timing, ID ED and USB port. Stop other sessions first."
                if not hardware
                else ""
            )
        self.cancel.setEnabled(bool(w.worker and w.worker.job == "backup"))

    def progress(self, folder, amount, total, stage):
        if not self.latest:
            self.latest = Path(folder)
            self.open.setEnabled(True)
            self.log.appendPlainText("Folder   •   " + folder)
        self.bar.setMaximum(total)
        self.bar.setValue(amount)
        label = stage.split("   /   ")[:2]
        if label != self.last_stage:
            self.log.appendPlainText("   /   ".join(label))
            self.last_stage = label
        timing = ""
        if amount >= 64:
            secs = int((monotonic() - self.started) * (total - amount) / amount)
            timing = f"   •   ~{secs // 60}m {secs % 60:02d}s left"
        self.stage.setText(
            f"{stage}   •   {amount:,} / {total:,} bytes including verification{timing}"
        )

    def finish(self, note):
        self.stage.setText(note)
        self.log.appendPlainText(note)

    def start(self, kind):
        w = self.host
        self.refresh()
        if not self.available() or (
            kind != "simulation" and not self.download.isEnabled()
        ):
            return
        simulation = kind == "simulation"
        port = None if simulation else w.port.currentData()
        task = BackupJob(
            port,
            self.root,
            self.span.currentIndex() == 0,
            8 if self.block.currentIndex() == 0 else 1,
            kind,
        )
        self.latest = None
        self.open.setEnabled(False)
        self.last_stage = ""
        self.started = monotonic()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.log.setPlainText(
            "SIMULATION   •   Private virtual port"
            if simulation
            else f"Engine ED   •   {port}   •   {kind}"
        )
        self.stage.setText("Waiting for Engine ED identification…")
        w.source = "backup"
        w.rows.clear()
        w.clear_sample()
        w.render()
        w.failure = ""
        w.port_opened = False
        w.worker = task
        task.opened.connect(w.adapter_open)
        task.responding.connect(w.ecu_reply)
        task.found.connect(w.discovered)
        task.message.connect(self.log.appendPlainText)
        task.progress.connect(self.progress)
        task.result.connect(self.finish)
        task.finished.connect(w.finished)
        w.controls()
        w.foot.setText(
            "Simulation only. No physical adapter in use."
            if simulation
            else "Read only. Keep the ignition and adapter connected until the transfer stops."
        )
        task.start()
