"""Nominal tire geometry and local Monitor preferences. No vehicle I/O."""

from dataclasses import dataclass
import re

from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)
from PySide6.QtCore import Qt

STOCK = "215/65R15"
EXAMPLE = "205/70R15"
METRIC = re.compile(r"(?:P|LT)?([0-9]{3})/?([0-9]{2})R?([0-9]{2})(?:LT)?")
INCH = re.compile(
    r"([0-9]{2}(?:\.[0-9]{1,2})?)X([0-9]{1,2}(?:\.[0-9]{1,2})?)R([0-9]{2})(?:LT)?"
)


@dataclass(frozen=True)
class Tire:
    size: str
    mm: float

    @classmethod
    def parse(cls, text):
        name = "".join(text.upper().split()).replace("×", "X")
        if m := METRIC.fullmatch(name):
            width, aspect, rim = map(int, m.groups())
            if not (100 <= width <= 500 and 15 <= aspect <= 95 and 10 <= rim <= 30):
                raise ValueError("Check width, aspect ratio and rim diameter.")
            return cls(f"{width}/{aspect}R{rim}", rim * 25.4 + 2 * width * aspect / 100)
        if m := INCH.fullmatch(name):
            diameter, width, rim = map(float, m.groups())
            if not (10 <= rim <= 30 and rim < diameter <= 60 and 4 <= width <= 25):
                raise ValueError("Check overall diameter, width and rim diameter.")
            return cls(f"{diameter:g}x{width:g}R{rim:g}", diameter * 25.4)
        raise ValueError("Enter a full size like 205/70R15, 2057015 or 31x10.50R15.")


@dataclass(frozen=True)
class Correction:
    original: Tire
    current: Tire
    enabled: bool

    @property
    def ratio(self):
        return self.current.mm / self.original.mm

    @classmethod
    def load(cls, settings):
        try:
            return cls(
                Tire.parse(settings.value("tires/original", STOCK, type=str)),
                Tire.parse(settings.value("tires/current", EXAMPLE, type=str)),
                settings.value("tires/enabled", "off", type=str) == "on",
            )
        except (ValueError, TypeError, AttributeError):
            return cls(Tire.parse(STOCK), Tire.parse(EXAMPLE), False)

    def save(self, settings):
        settings.setValue("tires/original", self.original.size)
        settings.setValue("tires/current", self.current.size)
        settings.setValue("tires/enabled", "on" if self.enabled else "off")
        settings.sync()

    def display(self, sample):
        if not self.enabled or "mph" not in sample:
            return sample
        return dict(sample, tire_mph=sample["mph"] * self.ratio)


class TireDialog(QDialog):
    def __init__(self, parent, setting):
        super().__init__(parent)
        self.setWindowTitle("FrontierScope   /   Tire size")
        self.setMinimumWidth(520)
        self.setting = setting
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)
        title = QLabel("Tire size   /   Monitor")
        title.setObjectName("title")
        header = QHBoxLayout()
        header.addWidget(title)
        header.addStretch()
        header.addWidget(QLabel("Currently on" if setting.enabled else "Currently off"))
        layout.addLayout(header)
        tip = QLabel(
            "Use the size the speed signal was calibrated for as the original. Your Frontier’s door sticker lists P215/65R15."
        )
        tip.setWordWrap(True)
        layout.addWidget(tip)
        form = QGridLayout()
        form.setHorizontalSpacing(16)
        self.original = QLineEdit(setting.original.size)
        self.current = QLineEdit(setting.current.size)
        self.diameters = []
        for col, (caption, field) in enumerate(
            (("Original tire", self.original), ("Current tire", self.current))
        ):
            field.setMaxLength(32)
            field.setAccessibleName(caption)
            form.addWidget(QLabel(caption), 0, col)
            form.addWidget(field, 1, col)
            diameter = QLabel()
            diameter.setObjectName("small")
            self.diameters.append(diameter)
            form.addWidget(diameter, 2, col)
            field.textChanged.connect(self.preview)
        layout.addLayout(form)
        examples = QLabel("Examples   •   205/70R15     2057015     31x10.50R15")
        examples.setObjectName("small")
        layout.addWidget(examples)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setObjectName("status")
        layout.addWidget(self.summary)
        grid = QGridLayout()
        grid.setVerticalSpacing(7)
        self.speeds = (30, 45, 60, 70)
        self.values = []
        for col, heading in enumerate(("ECU speed", "Tire estimate", "Difference")):
            label = QLabel(heading)
            label.setObjectName("small")
            grid.addWidget(label, 0, col, Qt.AlignRight)
        for i, speed in enumerate(self.speeds, 1):
            row = [QLabel(f"{speed} mph"), QLabel(), QLabel()]
            self.values.append(row)
            for col, field in enumerate(row):
                grid.addWidget(field, i, col, Qt.AlignRight)
        layout.addLayout(grid)
        note = QLabel(
            "Estimated from nominal diameters. Applies to Monitor and replay using the sizes above. Dashboard, ECU, transmission analysis and saved samples stay unchanged."
        )
        note.setWordWrap(True)
        note.setObjectName("small")
        layout.addWidget(note)
        buttons = QHBoxLayout()
        cancel = QPushButton("Cancel")
        self.disable = QPushButton(
            "Save sizes only" if not setting.enabled else "Save && turn off"
        )
        self.apply = QPushButton("Save && apply")
        self.apply.setObjectName("primary")
        self.apply.setDefault(True)
        cancel.clicked.connect(self.reject)
        self.disable.clicked.connect(lambda: self.finish(False))
        self.apply.clicked.connect(lambda: self.finish(True))
        buttons.addWidget(cancel)
        buttons.addStretch()
        buttons.addWidget(self.disable)
        buttons.addWidget(self.apply)
        layout.addLayout(buttons)
        self.preview()
        self.current.setFocus()
        self.current.selectAll()

    def preview(self):
        sizes = []
        message = ""
        for field, out in zip((self.original, self.current), self.diameters):
            try:
                tire = Tire.parse(field.text())
                sizes.append(tire)
                out.setText(f"{tire.size}   •   {tire.mm / 25.4:.2f} in")
            except ValueError as err:
                message = str(err)
                out.setText("Check tire size")
        self.disable.setEnabled(not message)
        self.apply.setEnabled(not message)
        if message:
            self.summary.setText(message)
            for _, speed, delta in self.values:
                speed.setText("—")
                delta.setText("—")
            return
        factor = Correction(*sizes, True).ratio
        self.summary.setText(
            f"Speed correction   {(factor - 1) * 100:+.2f}%     •     {factor:.5f} × ECU speed"
        )
        for speed, (_, estimate, delta) in zip(self.speeds, self.values):
            estimate.setText(f"{speed * factor:.1f} mph")
            delta.setText(f"{speed * (factor - 1):+.1f} mph")

    def finish(self, enabled):
        if not self.apply.isEnabled():
            return
        self.setting = Correction(
            Tire.parse(self.original.text()), Tire.parse(self.current.text()), enabled
        )
        self.accept()
