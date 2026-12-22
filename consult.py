"""Read-only Nissan DDL1 transport and generic channel profiles."""

from dataclasses import dataclass
from math import sin
from time import monotonic, sleep

import serial
from serial.tools import list_ports


@dataclass(frozen=True)
class Channel:
    label: str
    unit: str
    regs: tuple
    scale: float
    offset: float
    low: float
    high: float
    digits: int = 0

    def decode(self, raw):
        n = int.from_bytes(bytes(raw[i] for i in self.regs), "big")
        return round(n * self.scale + self.offset, 5)

    def fmt(self, n):
        return "—" if n is None else f"{n:,.{self.digits}f}"


ENGINE = "Engine"
AUTO = "Transmission"
# Engine IDs documented by ECUTalk. Never treat a TCM reply as engine data.
ADDRESSES = {ENGINE: (0xEF, 0xED), AUTO: (0xEA,)}
TIMINGS = {"Paced": "paced", "Sync + paced": "sync", "Burst (0.3)": "burst"}
FORMATS = {"Auto": None, "Standard": 22, "Late / Z32": 32}

PROFILES = {
    ENGINE: {
        "rpm": Channel("Engine speed", "rpm", (0, 1), 12.5, 0, 0, 6500),
        "mph": Channel("Road speed", "mph", (11,), 2 / 1.609344, 0, 0, 100, 1),
        "cool": Channel("Coolant", "°F", (8,), 1.8, -58, 30, 260, 1),
        "volt": Channel("Battery", "V", (12,), 0.08, 0, 9, 16, 2),
        "tps": Channel("Throttle sensor", "V", (13,), 0.02, 0, 0, 5, 2),
        "maf": Channel("Mass airflow", "V", (4, 5), 0.005, 0, 0, 5, 3),
        "o2": Channel("Oxygen sensor", "V", (9,), 0.01, 0, 0, 1.2, 2),
        "inj": Channel("Injection time", "ms", (20, 21), 0.01, 0, 0, 20, 2),
        "timing": Channel("Ignition timing", "° BTDC", (22,), -1, 110, -10, 60),
        "aac": Channel("Idle valve", "%", (23,), 0.5, 0, 0, 100, 1),
    },
    AUTO: {
        "rpm": Channel("Engine speed", "rpm", (6,), 32, 0, 0, 6500),
        "mph": Channel("Road speed", "mph", (14,), 1 / 1.609344, 0, 0, 100, 1),
        "gear": Channel("Gear register", "", (12,), 1, 1, 0, 4),
        "tcc": Channel("TCC solenoid", "raw", (17,), 1, 0, 0, 255),
        "tps": Channel("Throttle sensor", "V", (2,), 0.02, 0, 0, 5, 2),
        "fluid": Channel("ATF sensor", "V", (3,), 0.02, 0, 0, 5, 2),
        "volt": Channel("Battery", "V", (4,), 0.08, 0, 9, 16, 2),
        "throttle": Channel("Throttle", "%", (15,), 1 / 2.55, 0, 0, 100, 1),
        "line": Channel("Line pressure duty", "%", (16,), 0.64, 0, 0, 100, 1),
        "shift": Channel("Switch bank 2", "raw", (9,), 1, 0, 0, 255),
    },
}


def ports():
    return [
        (p.device, p.description)
        for p in list_ports.comports()
        if p.device.startswith(("/dev/ttyUSB", "/dev/ttyACM", "/dev/rfcomm"))
    ]


class ProtocolError(Exception):
    pass


class Cancelled(ProtocolError):
    pass


def describe_id(payload, layout="Auto"):
    """Decode only recognized lengths, leaving the original bytes in the trace."""
    length = len(payload)
    if FORMATS[layout] not in (None, length):
        raise ProtocolError(
            f"Expected {FORMATS[layout]} ID bytes, received {length}. Try Auto."
        )
    if length not in (22, 32):
        raise ProtocolError(f"Unknown {length}-byte ECU ID format")
    name = "Late / Z32" if length == 32 else "Standard"
    suffix = payload[-5:]
    result = f"{name} • {length} bytes"
    if suffix.isascii() and suffix.isalnum():
        result += " • 23710-" + suffix.decode("ascii")
    else:
        result += " • raw suffix " + suffix.hex(" ").upper()
    return result


class Interface:
    def __init__(self, port, module, trace=lambda s: None):
        self.module = module
        self.address = None
        self.trace = trace
        self.io = serial.Serial(
            port, 9600, timeout=0.08, write_timeout=0.5, exclusive=True
        )
        self.streaming = False

    def __enter__(self):
        return self

    def __exit__(self, typ, err, tb):
        try:
            if self.streaming:
                self.stop()
        except Exception as exc:
            if err is None:
                raise
            self.trace(f"Stop failed • {exc}")
        finally:
            self.io.close()

    def _send(self, data):
        self.trace("TX   " + data.hex(" ").upper())
        if self.io.write(data) != len(data):
            raise ProtocolError("Incomplete write")

    def _read(self, n, deadline):
        data = bytearray()
        while len(data) < n and monotonic() < deadline:
            chunk = self.io.read(n - len(data))
            if chunk:
                self.trace("RX   " + chunk.hex(" ").upper())
                data.extend(chunk)
        if len(data) != n:
            raise ProtocolError(f"Timeout • received {len(data)} of {n} bytes")
        return bytes(data)

    def _sync(self, cancel):
        """Optional idle-session DDL1 STOP. Accept only CF or silence."""
        self.io.reset_input_buffer()
        self.trace("Initial stream stop • expect CF or silence")
        self._send(b"\x30")
        deadline = monotonic() + 1
        while monotonic() < deadline:
            if cancel():
                raise Cancelled("Cancelled")
            rx = self.io.read(1)
            if not rx:
                continue
            self.trace("RX   " + rx.hex().upper())
            if rx != b"\xcf":
                raise ProtocolError(
                    "Unexpected response to initial stop; close any other diagnostic session"
                )
            sleep(0.100)
            return
        self.trace("Initial stop unanswered • continuing with address check")

    def _hello(self, addr, timing, cancel):
        if timing == "burst":
            self._send(bytes((255, 255, addr)))
            return
        # Inter-byte spacing is independent of the reply timeout. Timestamps
        # measure host requests. USB buffering can change timing on the wire.
        for gap in (0.280, 0.070):
            self._send(b"\xff")
            sleep(gap)
            if cancel():
                raise Cancelled("Cancelled")
        self._send(bytes([addr]))

    def initialize(self, address=None, cancel=lambda: False, *, timing="burst"):
        """Restrict requests to known addresses and stop at the first inverse."""
        self.address = None
        choices = ADDRESSES[self.module]
        if address is not None:
            if address not in choices:
                raise ValueError("Unsupported module address")
            choices = (address,)
        if timing not in TIMINGS.values() or (
            self.module != ENGINE and timing != "burst"
        ):
            raise ValueError("Unsupported timing for module")
        if timing == "sync":
            if cancel():
                raise Cancelled("Cancelled")
            self._sync(cancel)
        tries, window = (2, 0.55) if timing == "burst" else (1, 1.30)
        self.trace(f"Handshake • {timing} • {window:g} s response window")
        for addr in choices:
            for attempt in range(1, tries + 1):
                if cancel():
                    raise Cancelled("Cancelled")
                self.trace(
                    f"{self.module} • ID {addr:02X} • try {attempt}/{tries} • expect {addr ^ 255:02X}"
                )
                self.io.reset_input_buffer()
                self._hello(addr, timing, cancel)
                deadline = monotonic() + window
                while monotonic() < deadline:
                    if cancel():
                        raise Cancelled("Cancelled")
                    data = self.io.read(1)
                    if not data:
                        continue
                    self.trace("RX   " + data.hex().upper())
                    if data[0] != (addr ^ 255):
                        raise ProtocolError(
                            f"ID {addr:02X} • unexpected reply {data[0]:02X}, expected {addr ^ 255:02X}"
                        )
                    self.address = addr
                    self.trace(
                        f"Handshake OK • {self.module} ID {addr:02X} • RX {data[0]:02X} • {timing}"
                    )
                    return addr
                self.trace(f"ID {addr:02X} • no reply")
        tested = ", ".join(f"{x:02X}" for x in choices)
        raise ProtocolError(
            f"No DDL1 reply from {tested} • {timing} • check ignition, cable and clock"
        )

    def identify(self, layout="Auto"):
        """Optional engine-only D0 read. Monitoring never depends on D0."""
        if (
            self.module != ENGINE
            or self.address not in ADDRESSES[ENGINE]
            or self.streaming
        ):
            raise ProtocolError("Identification requires an idle engine connection")
        if layout not in FORMATS:
            raise ValueError("Invalid ID format")
        self._send(b"\xd0")
        if self._read(1, monotonic() + 0.6) != b"\x2f":
            raise ProtocolError("Unexpected D0 acknowledgement")
        self._start()
        payload = self._frame()
        self.stop()
        identity = describe_id(payload, layout)
        self.trace(f"ECU identification • {identity}")
        return identity

    def _start(self):
        self.streaming = True
        self._send(b"\xf0")

    def _frame(self, expected=None):
        deadline = monotonic() + 1
        marker, n = self._read(2, deadline)
        if marker != 255 or not 0 < n <= 64 or (expected is not None and n != expected):
            raise ProtocolError(f"Unexpected frame header {marker:02X} {n:02X}")
        return self._read(n, deadline)

    def stop(self):
        self.streaming = False
        self._send(b"\x30")
        deadline = monotonic() + 0.8
        # Only accept CF between frames, never in a sensor value.
        while True:
            marker = self._read(1, deadline)[0]
            if marker == 0xCF:
                return
            if marker != 255:
                raise ProtocolError("Stop not acknowledged")
            self._read(self._read(1, deadline)[0], deadline)

    def codes(self):
        self._send(b"\xd1")
        if self._read(1, monotonic() + 0.6) != b"\x2e":
            raise ProtocolError("D1 read unsupported")
        self._start()
        data = self._frame()
        self.stop()
        return data

    def monitor(self, basic=False):
        channels = PROFILES[self.module]
        keys = list(channels)[:1] if basic else list(channels)
        self.regs = []
        for k in keys:
            for reg in channels[k].regs:
                self._send(bytes([0x5A, reg]))
                ack, value = self._read(2, monotonic() + 0.55)
                if ack not in ((0xA5, 0x5A) if self.regs else (0xA5,)):
                    raise ProtocolError(f"Invalid register response {ack:02X}")
                if value == 0xFE:
                    self.trace(f"Unsupported register {reg:02X}")
                    continue
                if value != reg:
                    raise ProtocolError(f"Invalid register echo {value:02X}")
                self.regs.append(reg)
        self.accepted = {
            k: channels[k] for k in keys if set(channels[k].regs) <= set(self.regs)
        }
        if not self.accepted:
            raise ProtocolError("No supported channels")
        self._start()

    def sample(self):
        raw = dict(zip(self.regs, self._frame(len(self.regs))))
        return {k: ch.decode(raw) for k, ch in self.accepted.items()}


def describe(module, data):
    if module == AUTO or len(data) % 2 or not data:
        return "Uninterpreted response. Check the service manual for this module."
    if data == b"\x55\x00":
        return "Legacy 55 00 response • no stored faults reported in this D1 set."
    return "\n".join(
        f"Legacy pair   {a:02X}   •   counter byte   {b:02X}"
        for a, b in zip(data[::2], data[1::2])
    )


def demo(module, t):
    speed = 38 + 16 * sin(t * 0.26) + 3 * sin(t * 0.81)
    gear = 4 if speed > 43 else 3 if speed > 27 else 2
    throttle = 23 + 14 * sin(0.26 * t + 1.35) + 6 * sin(t * 0.8)
    rpm = (
        750
        + speed * (28 if gear == 4 else 44 if gear == 3 else 65)
        + throttle * 13
        + 45 * sin(2 * t)
    )
    d = {
        "rpm": rpm,
        "mph": speed,
        "cool": 189 + 4 * sin(0.18 * t),
        "volt": 14.08 + 0.13 * sin(t),
        "tps": 0.51 + throttle * 0.04,
        "maf": 1.1 + rpm / 2600 + throttle / 65,
        "o2": 0.46 + 0.36 * sin(5 * t),
        "inj": 2 + throttle * 0.11,
        "timing": 31 - throttle * 0.29 + 3 * sin(t),
        "aac": 28 + 4 * sin(t),
        "gear": gear,
        "tcc": 145 if gear == 4 and throttle < 27 else 0,
        "fluid": 1.72 + 0.1 * sin(0.2 * t),
        "throttle": throttle,
        "line": 32 + throttle * 0.65,
        "shift": {2: 2, 3: 0, 4: 1}[gear],
    }
    return {k: round(d[k], 4) for k in PROFILES[module]}
