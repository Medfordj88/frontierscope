"""Offline engine recording import and drive review. No serial connection."""

import csv
import hashlib
import math
from collections import deque, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from statistics import median

import stationary
from consult import ENGINE, PROFILES
from drivetrain import RATIOS, SWITCH_KEYS, expected_rpm

PROFILE = PROFILES[ENGINE]
HEADERS = {f"{c.label} [{c.unit}]": k for k, c in PROFILE.items()}
REQUIRED = ("rpm", "mph", "cool", "tps")
GAP = 0.25
DEMO_SOURCE = "Demo drive"


def read_engine(file):
    reader = csv.reader(file, strict=True)
    header = next(reader, [])
    if header[:4] != ["session", "source", "module", "seconds"] or len(header) < 5:
        raise ValueError("Choose a FrontierScope engine recording CSV.")
    if len(set(header)) != len(header) or any(h not in HEADERS for h in header[4:]):
        raise ValueError("Unknown or repeated channel in CSV header.")
    keys = [HEADERS[h] for h in header[4:]]
    identity = None
    previous = -1
    for row in reader:
        error = f"CSV line {reader.line_num} • "
        if len(row) != len(header) or row[2] != ENGINE or not row[0].isdigit():
            raise ValueError(error + "Expected a complete engine record.")
        if identity is None:
            identity = row[:3]
        if row[:3] != identity:
            raise ValueError(error + "Only one session and source per file.")
        try:
            t = float(row[3])
            data = {k: float(v) for k, v in zip(keys, row[4:]) if v.strip()}
        except ValueError:
            raise ValueError(error + "Expected numbers or blank cells.") from None
        if not (0 <= t <= 2147483 and t >= previous) or (previous < 0 and t != 0):
            raise ValueError(
                error
                + "Elapsed time must start at zero and increase within the replay range."
            )
        previous = t
        if not data:
            raise ValueError(error + "No readings.")
        for k, value in data.items():
            ch = PROFILE[k]
            limit = (256 ** len(ch.regs) - 1) * ch.scale + ch.offset
            lo, hi = sorted((ch.offset, limit))
            if not lo - 1e-5 <= value <= hi + 1e-5:
                raise ValueError(error + "Outside register range for " + ch.label)
            if ch.unit == "raw":
                if not value.is_integer() or not 0 <= value <= 255:
                    raise ValueError(error + "Expected a whole byte.")
                data[k] = int(value)
        yield row[1], t, data
    if identity is None:
        raise ValueError("No samples found.")


def store_run(history, source, rows, note):
    cur = history.db.execute(
        "INSERT INTO runs(stamp,source,module,note) VALUES(?,?,?,?)",
        (datetime.now().isoformat(timespec="seconds"), source, ENGINE, note),
    )
    for t, d in rows:
        history.add(cur.lastrowid, t, d)
    return cur.lastrowid


def import_csv(history, path):
    with open(path, "rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    db = history.db
    with db, open(path, encoding="utf-8-sig", newline="") as file:
        db.execute(
            "CREATE TABLE IF NOT EXISTS imports(digest TEXT PRIMARY KEY, run INTEGER)"
        )
        found = db.execute(
            "SELECT run FROM imports JOIN runs ON id=run WHERE digest=?", (digest,)
        ).fetchone()
        if found:
            return found[0], False
        records = read_engine(file)
        source, t, data = next(records)

        def rows():
            yield t, data
            for _, t2, d in records:
                yield t2, d

        original = source.removeprefix("CSV / ")
        if "demo" in original.lower():
            original = "Demo"
        elif original not in ("DDL1", "Capture 4S021"):
            original = "Unknown"
        run = store_run(
            history, "CSV / " + original, rows(), "Imported • time shown is import time"
        )
        db.execute("INSERT OR REPLACE INTO imports VALUES(?,?)", (digest, run))
    return run, True


def demo_rows():
    ref = expected_rpm(50, RATIOS[3])
    for i in range(601):
        t = i / 20
        # Two gentle drops and two rises. One correlated and one unrelated bit.
        inside = max(min(t - 5, 12 - t), min(t - 19, 26 - t))
        fraction = min(1, max(0, inside * 2))
        yield (
            t,
            dict(
                rpm=round(ref + 240 * (1 - fraction) + 8 * math.sin(5 * t)),
                mph=50,
                cool=181,
                tps=1.08,
                raw13=0,
                raw1e=0,
                raw1f=2 * int(t >= 15),
                raw21=4 * int(fraction > 0.5),
            ),
        )


def demo_run(history, parked=False):
    source = "Demo parked" if parked else DEMO_SOURCE
    with history.db:
        old = history.db.execute(
            "SELECT id FROM runs WHERE source=?", (source,)
        ).fetchone()
        if old:
            return old[0]
        return store_run(
            history,
            source,
            stationary.demo_rows() if parked else demo_rows(),
            "Synthetic example • simulated bits and RPM",
        )


@dataclass
class Event:
    time: float
    direction: str
    reference: str
    speed: float
    before: float
    after: float
    changes: dict

    def cells(self):
        bits = ", ".join(
            f"{name} {1 - state}→{state}" for name, state in self.changes.items()
        )
        return [
            f"{self.time:.2f}",
            self.direction,
            self.reference,
            f"{self.speed:.1f}",
            f"{self.before:.0f}",
            f"{self.after:.0f}",
            bits or "—",
        ]


def stable_changes(a, b):
    changes = {}
    for k in SWITCH_KEYS:
        if not all(k in d for d in a + b):
            continue
        for bit in range(8):
            first, last = ({(int(d[k]) >> bit) & 1 for d in group} for group in (a, b))
            if len(first) == len(last) == 1 and first != last:
                changes[f"{k[-2:].upper()}.{bit}"] = min(last)
    return changes


def detect(window):
    # Reject speed and throttle excursions anywhere, including during the step.
    end = window[-1][0]
    for k, limit in (("mph", 2), ("tps", 0.10)):
        vals = [d[k] for _, d in window]
        if max(vals) - min(vals) > limit + 1e-8:
            return None
    groups = [
        [d for t, d in window if t <= end - 2],
        [d for t, d in window if t >= end - 1],
    ]
    first = [t for t, _ in window if t <= end - 2]
    last = [t for t, _ in window if t >= end - 1]
    if (
        min(map(len, groups)) < 4
        or first[-1] - first[0] < 0.75
        or last[-1] - last[0] < 0.75
    ):
        return None
    speeds = []
    rpms = []
    for group in groups:
        vals = [d["rpm"] for d in group]
        if max(vals) - min(vals) > 85:
            return None
        rpms.append(median(vals))
        speeds.append(median(d["mph"] for d in group))
    before, after = rpms
    if abs(after - before) < 120:
        return None
    # Keep the marker away from outliers in either steady plateau.
    for name, ratio in zip(("3rd", "OD"), RATIOS[2:]):
        offsets = [
            rpm / expected_rpm(speed, ratio) - 1 for rpm, speed in zip(rpms, speeds)
        ]
        near, far = sorted(offsets)
        if abs(near) > 0.04 or not 0.06 <= far <= 0.22 or far - near < 0.055:
            continue
        mid = (before + after) / 2
        time = next(
            t
            for t, d in window
            if t >= end - 2 and (d["rpm"] <= mid if after < before else d["rpm"] >= mid)
        )
        return Event(
            time,
            "Toward" if after < before else "Away",
            name,
            sum(speeds) / 2,
            before,
            after,
            stable_changes(*groups),
        )
    return None


@dataclass
class Review:
    stats: dict = field(default_factory=dict)
    events: list = field(default_factory=list)
    samples: int = 0
    duration: float = 0
    gaps: int = 0
    longest: float = 0
    windows: int = 0
    parked: stationary.Stationary = field(default_factory=stationary.Stationary)

    def explanation(self):
        missing = [PROFILE[k].label for k in REQUIRED if k not in self.stats]
        if missing:
            return "Missing for event search • " + ", ".join(missing)
        if self.stats["mph"][2] == 0:
            return "Stationary recording. No road-speed events to evaluate."
        if not self.windows:
            return "No continuous 3 s window met the speed, coolant, throttle and sampling requirements."
        if not self.events:
            return "No qualifying RPM steps found. Converter operation remains unknown."
        return "Toward and Away describe RPM relative to a calculated gear reference. Shifts, grade and load can mimic lockup changes."

    def rankings(self):
        votes = defaultdict(list)
        for event in self.events:
            for name, state in event.changes.items():
                votes[name].append(state if event.direction == "Toward" else 1 - state)
        rows = []
        for name, states in votes.items():
            ones = sum(states)
            zeros = len(states) - ones
            rows.append([name, len(states), len(self.events), ones, zeros])
        return sorted(rows, key=lambda x: (-abs(x[3] - x[4]), -x[1], x[0]))

    def channels(self):
        result = []
        for k, ch in PROFILE.items():
            if k in self.stats:
                lo, avg, hi, n = self.stats[k]
                result.append(
                    [
                        ch.label,
                        ch.unit,
                        f"{lo:,.1f}" if k == "rpm" else ch.fmt(lo),
                        f"{avg:,.3f}",
                        f"{hi:,.1f}" if k == "rpm" else ch.fmt(hi),
                        n,
                        self.samples - n,
                    ]
                )
        return result


def analyze(rows):
    r = Review()
    window = deque()
    next_check = 0
    for t, d in rows:
        r.parked.feed(t, d)
        gap = t - r.duration
        if r.samples:
            r.longest = max(r.longest, gap)
            r.gaps += int(gap > GAP)
        r.duration = t
        r.samples += 1
        for k, v in d.items():
            lo, mean, hi, n = r.stats.get(k, (v, v, v, 0))
            r.stats[k] = (min(lo, v), mean + (v - mean) / (n + 1), max(hi, v), n + 1)
        if gap > GAP:
            window.clear()
        if not (
            d.get("mph", 0) >= 35
            and d.get("cool", 0) > 158
            and 0.55 <= d.get("tps", 0) <= 2.5
            and d.get("rpm", 0) >= 600
        ):
            window.clear()
            continue
        window.append((t, d))
        while window[0][0] < t - 3:
            window.popleft()
        if t < next_check or t - window[0][0] < 2.8:
            continue
        r.windows += 1
        next_check = t + 0.20
        event = detect(window)
        if event:
            r.events.append(event)
            next_check = t + 2
    r.parked.finish()
    return r
