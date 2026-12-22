"""Offline non-CAN Mode 06 results, SAE J1979 §5.6 and 2000 KA EC-45.

Match both test ID and the complete component / limit byte. Never infer
the name of a nonstandard test from a similar test ID on another engine.
"""

from struct import unpack

# Values are hexadecimal on the factory GST screen. Bit 7 marks minimum limits.
TESTS = {
    (0x01, 0x01): "Catalyst",
    (0x05, 0x03): "EVAP small leak",
    (0x06, 0x83): "EVAP purge flow",
    (0x09, 0x04): "Front O₂",
    (0x0A, 0x84): "Front O₂",
    (0x0B, 0x04): "Front O₂",
    (0x0C, 0x04): "Front O₂",
    (0x0D, 0x04): "Front O₂",
    (0x19, 0x86): "Rear O₂",
    (0x1A, 0x86): "Rear O₂",
    (0x1B, 0x06): "Rear O₂",
    (0x1C, 0x06): "Rear O₂",
    (0x29, 0x08): "Front O₂ heater",
    (0x2A, 0x88): "Front O₂ heater",
    (0x2D, 0x0A): "Rear O₂ heater",
    (0x2E, 0x8A): "Rear O₂ heater",
    (0x31, 0x8C): "EGR flow",
    (0x32, 0x8C): "EGR flow",
    (0x33, 0x8C): "EGR flow",
    (0x34, 0x8C): "EGR flow",
    (0x35, 0x0C): "EGR flow",
    (0x36, 0x0C): "EGR backpressure valve",
    (0x37, 0x8C): "EGR backpressure valve",
}


def decode(text):
    """Return display rows for headerless seven-byte results only."""
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            payload = bytes.fromhex(line)
        except ValueError:
            payload = b""
        if len(payload) != 7 or payload[0] != 0x46 or payload[1] % 32 == 0:
            yield [
                str(number),
                "—",
                "—",
                "—",
                "—",
                "—",
                "Expected a 7-byte 46 result without headers",
            ]
            continue
        _, tid, cid, value, limit = unpack(">BBBHH", payload)
        name = TESTS.get((tid, cid))
        minimum = bool(cid & 0x80)
        inside = value >= limit if minimum else value <= limit
        yield [
            str(number),
            f"{tid:02X}",
            f"{cid:02X}",
            name or "Unmapped",
            str(value),
            f"{'Min' if minimum else 'Max'} {limit}",
            ("Within limit" if inside else "Outside limit") if name else "No KA match",
        ]
