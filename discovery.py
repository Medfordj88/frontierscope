"""Read-only signal identification using repeated, labeled sample windows."""

import csv
from statistics import mean
from time import monotonic

from consult import ENGINE, PROFILES, ROAD, TRANS, Interface
from virtual_ecu import VirtualECU

RAW = tuple(k for k in PROFILES[ENGINE] if k.startswith("raw"))
HEADERS = ("Signal", "OFF mean", "ON mean", "Separation", "Direction", "Windows")


def window(rows):
    """Use only recent, contiguous raw data. Do not carry a value across gaps."""
    if not rows:
        raise ValueError("Waiting for readings.")
    end = rows[-1][0]
    result = []
    for t, data in reversed(rows):
        if end - t > 0.5 or (result and result[-1][0] - t > 0.15):
            break
        result.append((t, data))
    if len(result) < 5 or end - result[-1][0] < 0.24:
        raise ValueError("Wait for half a second of continuous readings.")
    available = [k for k in RAW if all(k in d for _, d in result)]
    if not available:
        raise ValueError("No raw data. Use RL4R01A, Switch bytes or Extra bytes.")
    return {k: tuple(int(d[k]) for _, d in result) for k in available}


def rank(marks, bits=True):
    """Each labeled window has equal weight. No identity is inferred."""
    if {state for _, state, _ in marks} != {0, 1}:
        return []
    results = []
    for k in RAW:
        if not all(k in readings for _, _, readings in marks):
            continue
        for bit in range(8) if bits else [None]:
            groups = [[], []]
            for _, state, readings in marks:
                values = readings[k]
                n = mean((v >> bit) & 1 for v in values) if bits else mean(values)
                groups[state].append(n)
            a, b = map(mean, groups)
            if abs(b - a) < 1e-9:
                continue
            signal = k[-2:].upper() + (f".{bit}" if bits else "")
            delta = abs(b - a)

            def fmt(value):
                return f"{value:.1%}" if bits else f"{value:.2f}"

            results.append(
                (
                    delta,
                    (
                        signal,
                        fmt(a),
                        fmt(b),
                        fmt(delta),
                        "Rises" if b > a else "Falls",
                        f"{len(groups[0])} off / {len(groups[1])} on",
                    ),
                )
            )
    return [row for _, row in sorted(results, key=lambda x: (-x[0], x[1][0]))]


def export(path, source, event, marks):
    # The event is selected from a fixed list in the UI.
    with open(path, "w", encoding="utf-8", newline="") as handle:
        out = csv.writer(handle)
        out.writerow(("Source", "Event", "Mode", *HEADERS))
        for bits in (True, False):
            for row in rank(marks, bits):
                out.writerow((source, event, "Bit" if bits else "Byte", *row))
        if not (rank(marks, True) or rank(marks, False)):
            out.writerow((source, event, "No ranked differences"))
        out.writerow([])
        out.writerow(
            (
                "Window end (seconds)",
                "State",
                "Register",
                "Sample count",
                "Values (hex, oldest first)",
            )
        )
        for t, state, readings in marks:
            for key, values in readings.items():
                out.writerow(
                    (
                        f"{t:.4f}",
                        "ON" if state else "OFF",
                        key[3:].upper(),
                        len(values),
                        bytes(reversed(values)).hex(" ").upper(),
                    )
                )


def indoor_test(log, cancel=lambda: False):
    """Use the actual serial transport over a private PTY, with synthetic labels."""
    marks = []
    start = monotonic()
    with VirtualECU(log) as sim, Interface(sim.path, ENGINE, frontier=True) as device:
        device.initialize(cancel=cancel)
        log(device.identify())
        # Two streams let the simulator show the change in requested addresses.
        device.monitor(mode=ROAD, cancel=cancel)
        device.sample()
        device.stop()
        device.monitor(mode=TRANS, cancel=cancel)
        for i, state in enumerate((0, 1, 0, 1)):
            if cancel():
                return []
            sim.set_byte(0x13, state << 5)
            sim.set_byte(0x21, i // 2)
            log(f"Synthetic switch • {'ON' if state else 'OFF'}")
            rows = []
            # Drain queued replies before collecting a steady window.
            device.sample()
            device.sample()
            while not rows or rows[-1][0] - rows[0][0] < 0.38:
                if cancel():
                    return []
                sample = device.sample()
                rows.append((monotonic() - start, sample))
            marks.append((rows[-1][0], state, window(rows)))
    return marks
