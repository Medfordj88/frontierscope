from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QComboBox, QVBoxLayout, QWidget

COLORS = ["#50e4be", "#62afff", "#ffbc65", "#c397ff"]
MUTED = "#93a5bc"
WHITE = "#f2f6fc"


def style(p, size, color=WHITE, bold=False):
    font = QFont("DejaVu Sans")
    font.setPixelSize(size)
    font.setBold(bold)
    p.setFont(font)
    p.setPen(QColor(color))


def panel(p, w, h):
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor("#293849"), 1))
    p.setBrush(QColor("#151f2b"))
    p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 11, 11)
    p.setBrush(Qt.NoBrush)


def clock(t):
    return f"{int(t) // 60:02}:{int(t) % 60:02}"


class Card(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(158, 116)
        self.setMaximumHeight(132)
        self.combo = QComboBox()
        self.combo.setObjectName("gauge")
        self.combo.currentIndexChanged.connect(self.update)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 0)
        layout.addWidget(self.combo)
        layout.addStretch()
        self.data = {}
        self.profile = {}

    def configure(self, profile, key):
        self.profile = profile
        self.combo.clear()
        for k, ch in profile.items():
            self.combo.addItem(ch.label, k)
        self.combo.setCurrentIndex(self.combo.findData(key))

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        panel(p, w, h)
        key = self.combo.currentData()
        if key not in self.profile:
            return
        ch = self.profile[key]
        x = self.data.get(key)
        s = ch.fmt(x)
        style(p, 34 if w > 205 else 26, WHITE, True)
        p.drawText(16, h - 37, s)
        dx = p.fontMetrics().horizontalAdvance(s)
        style(p, 12, MUTED)
        p.drawText(24 + dx, h - 38, ch.unit)
        ratio = 0 if x is None else (x - ch.low) / (ch.high - ch.low)
        for i in range(32):
            step = (w - 32) / 32
            p.fillRect(
                QRectF(16 + i * step, h - 21, step - 1.6, 5),
                QColor(COLORS[0] if ratio * 32 > i else "#314053"),
            )


class Scope(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(370, 224)
        self.profile = {}
        self.keys = []
        self.rows = []
        self.span = 30
        self.marker = None
        self.pointer = None
        self.setMouseTracking(True)

    def mouseMoveEvent(self, e):
        self.pointer = e.position().x()
        self.update()

    def leaveEvent(self, e):
        self.pointer = None
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        panel(p, w, h)
        left, right, top, bottom = 24, w - 24, 84, h - 36
        span = right - left
        style(p, 15, WHITE, True)
        p.drawText(20, 29, "Signal history")
        style(p, 11, MUTED)
        p.drawText(w - 145, 29, "Independent scales")
        for i in range(7):
            x = left + span * i / 6
            p.setPen(QColor("#2a3747"))
            p.drawLine(QPointF(x, top), QPointF(x, bottom))
            style(p, 10, MUTED)
            p.drawText(
                int(x) - 15,
                h - 15,
                f"{round(-self.span * (6 - i) / 6, 1):g}s" if i < 6 else "now",
            )
        for i in range(5):
            y = top + (bottom - top) * i / 4
            p.setPen(QColor("#2a3747"))
            p.drawLine(QPointF(left, y), QPointF(right, y))
        if not self.rows or not self.keys:
            style(p, 13, MUTED)
            p.drawText(
                self.rect(),
                Qt.AlignCenter,
                "Waiting for data" if not self.rows else "Select a channel to plot",
            )
            return
        end = self.rows[-1][0]
        start = end - self.span
        rows = [r for r in self.rows if r[0] >= start]
        if self.marker is not None and start <= self.marker <= end:
            x = left + (self.marker - start) / self.span * span
            p.setPen(QPen(QColor(COLORS[3]), 1.5, Qt.DashLine))
            p.drawLine(QPointF(x, top), QPointF(x, bottom))
        cursor = rows[-1]
        if self.pointer is not None:
            target = start + (self.pointer - left) / span * self.span
            cursor = min(rows, key=lambda r: abs(r[0] - target))
            x = left + (cursor[0] - start) / self.span * span
            p.setPen(QColor("#92a4ba"))
            p.drawLine(QPointF(x, top), QPointF(x, bottom))
            style(p, 11, MUTED)
            p.drawText(164, 29, f"{cursor[0] - end:.2f} s")
        for i, k in enumerate(self.keys):
            ch = self.profile[k]
            color = COLORS[i]
            xpos = int(left + span * i / len(self.keys))
            style(p, 11, color, True)
            p.drawText(xpos, 51, ch.label)
            style(p, 12)
            p.drawText(xpos, 69, ch.fmt(cursor[1].get(k)) + " " + ch.unit)
            values = [d[k] for _, d in rows if k in d]
            if not values:
                continue
            low, high = min(values), max(values)
            mid = (high + low) * 0.5
            rng = max((high - low) * 1.28, (ch.high - ch.low) * 0.08)
            path = QPainterPath()
            prev = None
            for t, d in rows:
                if k not in d:
                    prev = None
                    continue
                x = left + (t - start) / self.span * span
                y = (top + bottom) / 2 - (d[k] - mid) / rng * (bottom - top)
                if prev is None or t - prev > 1:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
                prev = t
            p.setPen(QPen(QColor(color), 2))
            p.drawPath(path)


CSS = """
QWidget {background:#0e151f;color:#ecf2fa;font:13px "DejaVu Sans";}
QLabel {background:transparent;}
QLabel#brand {font-size:21px;font-weight:700;}
QLabel#small {color:#98abc1;font-size:12px;}
QLabel#status {color:#52e3bf;font-weight:600;}
QLabel#title {font-size:19px;font-weight:600;}
QToolTip {color:white;background:#233244;}
QPushButton,QComboBox {background:#1d2b3b;border:1px solid #33465c;border-radius:6px;padding:8px 12px;}
QPushButton:hover,QComboBox:hover {background:#2b4057;}
QPushButton:disabled,QComboBox:disabled {color:#758497;background:#16202c;border-color:#263344;}
QPushButton#primary:enabled {background:#51e3be;color:#071d19;font-weight:700;border-color:#51e3be;}
QPushButton#primary:hover:enabled {background:#84f6d5;}
QPushButton#rec:enabled {color:#ff9390;border-color:#794953;}
QComboBox::drop-down {border:0;width:24px;}
QComboBox::down-arrow {image:url(arrow.svg);width:11px;height:7px;}
QComboBox {padding-right:26px;}
QComboBox#gauge {background:#151f2b;border:none;color:#b6c6d9;padding:6px;font-weight:600;font-size:12px;}
QComboBox#gauge:hover {background:#223149;}
QTabWidget::pane {border:0;border-top:1px solid #2a394c;}
QTabBar::tab {color:#98abc1;padding:10px 19px 11px 12px;border-bottom:2px solid transparent;font-weight:600;}
QTabBar::tab:selected {color:#50e4be;border-bottom:2px solid #50e4be;}
QTableWidget,QPlainTextEdit,QLineEdit {background:#151f2b;border:1px solid #293849;border-radius:9px;selection-background-color:#263e51;}
QHeaderView::section {background:#1c2939;color:#acc0d5;border:0;font-weight:600;font-size:12px;padding:8px;}
QTableWidget::item {border-bottom:1px solid #233143;padding:0 5px;}
QPlainTextEdit,QLineEdit {padding:10px;font:13px monospace;}
QSlider::groove:horizontal {height:5px;background:#314154;}
QSlider::sub-page:horizontal {background:#50e4be;}
QSlider::handle:horizontal {width:13px;background:#50e4be;border-radius:6px;margin:-4px 0;}
"""


class LinkLights(QWidget):
    """A recessed three-lamp indicator, with a text equivalent for every state."""

    colors = ("#ff575e", "#ffd544", "#49ee8e")

    def __init__(self):
        super().__init__()
        self.setFixedSize(219, 38)
        self.level = -1
        self.caption = ""
        self.show_state(0, "No adapter", "No USB serial port detected.")

    def show_state(self, level, caption, detail):
        if (level, caption, detail) == (self.level, self.caption, self.toolTip()):
            return
        self.level, self.caption = level, caption
        self.setAccessibleName("Vehicle connection: " + caption)
        self.setAccessibleDescription(detail)
        self.setToolTip(detail)
        self.update()

    def paintEvent(self, event):
        from PySide6.QtGui import QRadialGradient

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor("#314055"))
        p.setBrush(QColor("#080f18"))
        p.drawRoundedRect(QRectF(1, 3, 80, 32), 16, 16)
        for i, tint in enumerate(self.colors):
            center = QPointF(18 + 23 * i, 19)
            on = self.level == i
            color = QColor(tint)
            p.setPen(Qt.NoPen)
            if on:
                glow = QRadialGradient(center, 14)
                for r, alpha in ((0, 165), (0.5, 68), (1, 0)):
                    color.setAlpha(alpha)
                    glow.setColorAt(r, color)
                p.setBrush(glow)
                p.drawEllipse(center, 14, 14)
            bulb = QRadialGradient(center, 8, center - QPointF(2, 3))
            for r, shade in ((0, 165), (0.5, 100), (1, 66)):
                c = QColor(tint).lighter(shade)
                c.setAlpha(255 if on else 46)
                bulb.setColorAt(r, c)
            p.setBrush(bulb)
            p.drawEllipse(center, 7, 7)
        style(p, 12, self.colors[self.level], True)
        p.drawText(92, 23, self.caption)
