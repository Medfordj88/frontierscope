"""Offline CONSULT bench. No serial port, I/O callback, or physical backend."""

from dataclasses import dataclass
from statistics import median
from math import sin
from evidence import LABELS


# CALIBRATION NOTE: examples only. Generic Issue 7 section 4, EC-64 and EC-66.
# The 4S021 recording shows probes only. Never infer an effect from an echo.
@dataclass(frozen=True)
class Test:
    name: str
    code: int | None
    options: tuple
    condition: str
    signal: str
    unit: str
    base: float
    detail: str


IDLE = "Warm idle • neutral • A/C off"
KEY = "Key on • engine off"
CYLINDERS = tuple((f"Cylinder {n + 1}", 1 << n) for n in range(4))
SWITCH = (("On", 1), ("Off", 0))
TESTS = (
    Test(
        "Power balance",
        0x88,
        (("All four cylinders", 0),) + CYLINDERS,
        IDLE,
        "Engine speed",
        "rpm",
        850,
        "Compare the RPM drop with each injector cut individually. The example gives cylinder 3 a smaller contribution.",
    ),
    Test(
        "Idle air valve",
        0x84,
        (("+1 point", 2), ("+2 points", 4), ("−1 point", 254)),
        IDLE,
        "Idle valve",
        "%",
        20,
        "Illustrates an offset in valve duty. The generic format uses half-point increments.",
    ),
    Test(
        "Ignition retard",
        0x82,
        (("Retard 2°", 254), ("Retard 4°", 252)),
        IDLE,
        "Timing",
        "° BTDC",
        15,
        "A temporary timing offset in the model. No permanent timing adjustment.",
    ),
    Test(
        "Fuel injection",
        0x81,
        (("103%", 103), ("97%", 97)),
        IDLE,
        "Pulse width",
        "ms",
        3.4,
        "Apply a percentage of the example injector pulse width.",
    ),
    Test(
        "Coolant input",
        0x80,
        (("60 °C", 110), ("80 °C", 130), ("90 °C", 140)),
        IDLE,
        "Coolant input",
        "°C",
        75,
        "Substitute the temperature seen by the virtual controller. Physical temperature stays unchanged.",
    ),
    Test(
        "Fuel pump relay",
        0x89,
        (("On", 0), ("Off", 1)),
        KEY,
        "Relay request",
        "",
        0,
        "Generic relay encoding is inverted. The plot shows a request, never fuel pressure.",
    ),
    Test(
        "Clear learned mixture",
        0x8B,
        (("Clear model memory", 0),),
        KEY,
        "Learned value",
        "%",
        106,
        "Reset a disposable virtual value. Stopping an ECU test cannot undo a real memory reset.",
    ),
    Test(
        "EGR solenoid",
        None,
        SWITCH,
        KEY,
        "Valve request",
        "",
        0,
        "Preview the on/off sequence. No confirmed ED command ID.",
    ),
    Test(
        "EVAP purge",
        None,
        (("20%", 20), ("40%", 40)),
        IDLE,
        "Purge request",
        "%",
        0,
        "Preview purge duty. No confirmed ED command ID.",
    ),
    Test(
        "EVAP vent",
        None,
        SWITCH,
        KEY,
        "Vent request",
        "",
        0,
        "Preview the on/off sequence. No confirmed ED command ID.",
    ),
    Test(
        "Vacuum bypass",
        None,
        SWITCH,
        KEY,
        "Bypass request",
        "",
        0,
        "Preview the on/off sequence. No confirmed ED command ID.",
    ),
    Test(
        "MAP / BARO",
        None,
        (("BARO", 1), ("MAP", 0)),
        KEY,
        "BARO request",
        "",
        0,
        "Preview MAP (0) or BARO (1). No confirmed ED command ID.",
    ),
    Test(
        "Tank fuel temperature",
        None,
        (("20 °C", 20), ("40 °C", 40)),
        KEY,
        "Tank input",
        "°C",
        25,
        "Preview the virtual temperature input. No confirmed ED command ID.",
    ),
)


def encode(test, value):
    if (
        test not in TESTS
        or test.code not in LABELS
        or type(value) is not int
        or value not in dict(test.options).values()
    ):
        raise ValueError("No supported generic encoding.")
    if test.code == 0x88 and value == 0:
        raise ValueError("The four-cylinder sweep requires separate commands.")
    return bytes((10, test.code, value, 240))


class Bench:
    """Private command interpreter. F0 behavior is modeled, not captured."""

    def __init__(self):
        self.active = None
        self.learned = 106
        self.log = []

    def exchange(self, request):
        if request == b"\x30":
            self.active = None
            self.log.append("STOP   30  →  CF")
            return
        if (
            self.active is not None
            or len(request) != 4
            or request[0] != 10
            or request[3] != 240
        ):
            raise ValueError("Invalid virtual request or busy.")
        _, code, value, _ = request
        test = next((t for t in TESTS if t.code == code), None)
        if test is None or encode(test, value) != request:
            raise ValueError("Unsupported test.")
        self.log.append(
            f"MODEL   {request.hex(' ').upper()}   •   echo F5 {code:02X} {value:02X}"
        )
        self.active = (test, value)
        if code == 0x8B:
            self.learned = 100

    def value(self, test):
        if test.code == 0x8B:
            return self.learned
        if not self.active:
            return test.base
        current, v = self.active
        if current != test:
            raise ValueError("Unexpected model channel.")
        signed = v if v < 128 else v - 256
        if test.code == 0x88:
            return test.base - {1: 116, 2: 109, 4: 18, 8: 112}[v]
        if test.code == 0x84:
            return test.base + signed / 2
        if test.code == 0x81:
            return test.base * v / 100
        if test.code == 0x82:
            return test.base + signed
        if test.code == 0x80:
            return v - 50
        if test.code == 0x89:
            return 1 - v
        raise ValueError("Unknown model channel.")


class Run:
    """One isolated example, sampled every 100 ms. No hardware control."""

    def __init__(self, test, choice, condition):
        if (
            test not in TESTS
            or choice not in dict(test.options)
            or condition != test.condition
        ):
            raise ValueError("Select the required simulated operating state.")
        self.test = test
        self.condition = condition
        self.plan = (
            CYLINDERS
            if test.code == 0x88 and choice == "All four cylinders"
            else ((choice, dict(test.options)[choice]),)
        )
        self.bench = Bench()
        self.rows = []
        self.results = []
        self.done = False
        self.status = "Ready"

    def stop(self, reason="Canceled"):
        if self.bench.active is not None:
            self.bench.exchange(b"\x30")
        self.done = True
        self.status = reason

    def advance(self, elapsed, condition):
        if self.done:
            return
        if condition != self.condition:
            self.stop("Canceled • simulated conditions changed")
            return
        if elapsed > len(self.rows) / 10 + 1.0:
            self.stop("Canceled • simulation timed out")
            return
        try:
            while len(self.rows) <= round(elapsed * 10) and not self.done:
                self.step()
        except Exception:
            self.stop("Canceled • simulation error")
            raise

    def step(self):
        n = len(self.rows)
        index, tick = divmod(n, 30)
        name, value = self.plan[index]
        test = self.test
        if tick == 8:
            if test.code is None:
                self.bench.log.append("PREVIEW   •   No command generated")
            else:
                self.bench.exchange(encode(test, value))
        if tick == 21 and self.bench.active is not None:
            self.bench.exchange(b"\x30")
        phase = "Baseline" if tick < 8 else "Test" if tick < 21 else "Recovery"
        self.status = f"{name}   /   {phase}"
        if test.code is None:
            sample = value if 8 <= tick < 21 else test.base
        else:
            sample = self.bench.value(test)
        if test.code == 0x88:
            sample += round(3 * sin(n * 1.7))
        self.rows.append((n / 10, {"signal": sample}))
        if tick == 29:
            cycle = self.rows[-30:]

            def level(start, end):
                return median(d["signal"] for _, d in cycle[start:end])

            base, held, rest = level(2, 8), level(13, 21), level(25, 30)
            self.results.append((name, base, held, rest, held - base))
            if len(self.plan) == index + 1:
                msg = "Simulation complete"
                if len(self.plan) > 1:
                    lowest = max(self.results, key=lambda r: r[-1])
                    msg += f"   •   Smallest example RPM drop   •   {lowest[0]}"
                self.stop(msg)
