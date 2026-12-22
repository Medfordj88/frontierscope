"""Selected KA24DE reference values from the 2000 KA Frontier EC manual."""

URL = "https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fec.pdf#page=85"
REFERENCES = {
    "Warm idle": [
        ("maf", "0.9 – 1.8 V", lambda x: 0.9 <= x <= 1.8),
        ("inj", "2.5 – 3.3 ms", lambda x: 2.5 <= x <= 3.3),
        ("timing", "About 20° BTDC", None),
        ("aac", "About 30%", None),
    ],
    "Warm, 2,000 rpm": [
        ("inj", "2.4 – 3.2 ms", lambda x: 2.4 <= x <= 3.2),
        ("timing", "Above 25° BTDC", lambda x: x > 25),
    ],
    "Warm, 2,500 rpm": [("maf", "1.9 – 2.3 V", lambda x: 1.9 <= x <= 2.3)],
    "Key on, engine off": [("volt", "11 – 14 V", lambda x: 11 <= x <= 14)],
}


def gate(mode, d):
    if d.get("mph") != 0:
        return "Requires a stationary vehicle and a speed reading."
    rpm = d.get("rpm")
    if rpm is None:
        return "RPM missing."
    if mode == "Key on, engine off":
        return "" if rpm == 0 else "Engine must be off."
    if d.get("cool", 0) <= 158:
        return "Requires coolant above 158 °F."
    # Application filters, not factory idle specifications.
    bounds = {
        "Warm idle": (450, 1100),
        "Warm, 2,000 rpm": (1900, 2100),
        "Warm, 2,500 rpm": (2400, 2600),
    }
    lo, hi = bounds[mode]
    return "" if lo <= rpm <= hi else "RPM outside the selected test window."
