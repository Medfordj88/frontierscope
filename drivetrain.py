"""Read-only analysis for the 2000 KA regular-cab automatic. No serial I/O."""

from math import pi

# Nissan AT-122 and PD-71. Tire diameter uses the original P215/65R15
# calibration because the input speed is ECU-reported, not GPS speed.
RATIOS = (2.785, 1.545, 1.0, 0.694)
AXLE = 35 / 9
DIAMETER = 15 + 2 * 215 * 0.65 / 25.4
SWITCH_KEYS = ("raw13", "raw1e", "raw1f", "raw21")


def expected_rpm(mph, ratio):
    return mph * 5280 * 12 * AXLE * ratio / (60 * pi * DIAMETER)


def gear_estimate(sample):
    """Nearest forward ratio only. Cannot distinguish slip, coast or shifts."""
    rpm, speed = sample.get("rpm", 0), sample.get("mph", 0)
    if speed < 15 or rpm < 600:
        return None
    error, gear = min(
        (abs(rpm / expected_rpm(speed, ratio) - 1), i)
        for i, ratio in enumerate(RATIOS, 1)
    )
    return gear if error <= 0.08 else None


def bit_changes(rows):
    """Count observed transitions per bit, skipping missing channel gaps."""
    counts = {k: [0] * 8 for k in SWITCH_KEYS}
    previous = {}
    for _, sample in rows:
        for k in SWITCH_KEYS:
            if k in previous and k in sample:
                diff = int(sample[k]) ^ int(previous[k])
                while diff:
                    bit = diff.bit_length() - 1
                    counts[k][bit] += 1
                    diff ^= 1 << bit
        previous = sample
    return counts


def compare_bands(rows):
    """Compare stable bits across warm, stationary RPM bands. EC-86.

    Analyze both polarities. Match only bytes present throughout both bands,
    skipping short passages and rejecting bits that chatter during a dwell.
    This is correlation only. Other outputs can switch at the same time.
    """
    bands = [[], []]
    current = []
    last_band = last_time = None
    for t, d in rows:
        rpm = d.get("rpm", 0)
        band = None
        if d.get("mph") == 0 and d.get("cool", 0) > 158:
            if 600 <= rpm <= 1050:
                band = 0
            elif 1900 <= rpm <= 2100:
                band = 1
        if band is None or band != last_band or t - last_time > 0.25:
            current = []
        if band is not None:
            if not current:
                bands[band].append(current)
            current.append((t, d))
        last_time, last_band = t, band
    samples = [
        [d for run in runs if run[-1][0] - run[0][0] >= 1 for _, d in run]
        for runs in bands
    ]
    if not all(samples):
        return None
    matches = []
    for key in SWITCH_KEYS:
        if not all(key in d for group in samples for d in group):
            continue
        low, high = ({int(d[key]) for d in group} for group in samples)
        for bit in range(8):
            a, b = ({(v >> bit) & 1 for v in vals} for vals in (low, high))
            if len(a) == len(b) == 1 and a != b:
                matches.append(f"{key[-2:].upper()}.{bit} ({min(a)}→{min(b)})")
    return matches
