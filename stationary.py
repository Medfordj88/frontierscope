"""Read-only, bounded-memory comparison of complete parked RPM cycles."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from drivetrain import SWITCH_KEYS

# Generic CONSULT hints only. No TCC output is mapped here.
HINTS = {
    "13.0": "Possible throttle switch",
    "13.1": "Possible starter input",
    "13.2": "Possible park / neutral input",
    "13.3": "Possible steering input",
    "13.4": "Possible A/C request",
    "1E.6": "Possible fuel pump relay",
    "1E.7": "Possible A/C relay",
    "1F.0": "Possible EGR control",
    "21.7": "Possible mixture monitor",
}
HEADERS = ["Bit", "1 → 0 → 1", "0 → 1 → 0", "Other", "Missing", "Interpretation"]


@dataclass
class Hold:
    high: bool
    start: float
    end: float
    # AND/OR differ wherever a bit has changed within this hold.
    masks: dict = field(default_factory=lambda: {k: (255, 0) for k in SWITCH_KEYS})

    def add(self, t, data):
        self.end = t
        for key, (every, any_set) in list(self.masks.items()):
            if key not in data:
                del self.masks[key]
            else:
                value = int(data[key])
                self.masks[key] = (every & value, any_set | value)


class Stationary:
    """EC-412 suggests a pattern, not a register or a confirmed clutch state."""

    def __init__(self):
        self.cycles = 0
        self.holds = [0, 0]
        self.counts = defaultdict(Counter)
        self.first = {}
        self.active = self.last = None
        self.sequence = []

    def feed(self, t, d):
        gap = self.last is not None and t - self.last > 0.25
        self.last = t
        rpm = d.get("rpm", 0)
        valid = d.get("mph") == 0 and d.get("cool", 0) > 158 and 600 <= rpm <= 2400
        high = (rpm >= 1900) if valid and (rpm <= 1050 or 1900 <= rpm <= 2100) else None
        if self.active and (gap or high != self.active.high):
            self.finish()
        if gap or not valid:
            self.sequence.clear()
        if high is not None:
            if not self.active:
                self.active = Hold(high, t, t)
            self.active.add(t, d)

    def finish(self):
        hold, self.active = self.active, None
        if not hold or hold.end - hold.start < 1 - 1e-8:
            return
        self.holds[int(hold.high)] += 1
        seq = self.sequence
        if seq and hold.start - seq[-1].end > 5:
            seq.clear()
        if seq and seq[-1].high == hold.high:
            # Two distinct sustained high holds without a return to idle.
            seq.clear()
        if not seq and hold.high:
            return
        seq.append(hold)
        if len(seq) < 3:
            return
        self.cycles += 1
        for key in SWITCH_KEYS:
            if any(key not in h.masks for h in seq):
                continue
            for i in range(8):
                name = f"{key[-2:].upper()}.{i}"
                mask = 1 << i
                levels = []
                for h in seq:
                    lo, hi = h.masks[key]
                    levels.append(None if (lo ^ hi) & mask else int(bool(lo & mask)))
                if levels in ([1, 0, 1], [0, 1, 0]):
                    self.counts[name][levels[0]] += 1
                    self.first.setdefault(name, seq[1].start)
                else:
                    self.counts[name]["other"] += 1
        self.sequence = [hold]

    def rows(self):
        out = []
        for name, votes in self.counts.items():
            if not (votes[0] or votes[1]):
                continue
            if votes[0] and votes[1]:
                hint = "Mixed polarity"
            elif name in HINTS:
                hint = HINTS[name]
            elif max(votes[0], votes[1]) < self.cycles:
                hint = "Incomplete match"
            else:
                hint = "Repeated pattern" if self.cycles >= 2 else "Single match"
            out.append(
                [
                    name,
                    votes[1],
                    votes[0],
                    votes["other"],
                    self.cycles - sum(votes.values()),
                    hint,
                ]
            )
        return sorted(
            out, key=lambda r: (-abs(r[1] - r[2]), r[3] + r[4], r[0] in HINTS, r[0])
        )

    def summary(self, stats):
        missing = [
            title
            for k, title in (("rpm", "RPM"), ("mph", "speed"), ("cool", "coolant"))
            if k not in stats
        ]
        if not any(k in stats for k in SWITCH_KEYS):
            missing.append("switch bytes")
        if missing:
            return (
                "Missing " + ", ".join(missing) + ". Use a Transmission ED recording."
            )
        msg = f"{self.cycles} complete cycles   •   {self.holds[0]} idle holds   •   {self.holds[1]} holds near 2,000 rpm"
        if not self.cycles:
            return msg + ". Need warm, stationary idle → 2,000 rpm → idle."
        if not self.counts:
            return msg + ". No switch byte covers all three holds in any cycle."
        if not self.first:
            return msg + ". No stable reversing bits."
        return msg + ". Both polarities shown. No bit is verified as TCC."


def demo_rows():
    """Synthetic illustration with a throttle lookalike and an unstable bit."""
    for i in range(421):
        t = i / 20
        high = int(t // 3) % 2 == 1 and t < 21
        yield (
            t,
            dict(
                rpm=2000 if high else 850,
                mph=0,
                cool=180,
                tps=0.9 if high else 0.48,
                raw13=4 + int(not high),
                raw1e=64,
                raw1f=1,
                raw21=(32 if not high else 0) | (i % 2),
            ),
        )
