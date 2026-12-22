"""De-identified DDL1 data from the 2000 KA24DE capture.

Only ECU bytes are retained. No USB headers, machine details or absolute times.
The two 00 01 0B groups were identical throughout. The high RPM and speed
bytes were always zero, so only the changing low byte is stored per frame.
Playback interpolates frame times over the observed USB completion interval.
"""

from consult import ENGINE, PROFILES

ID_FRAME = bytes.fromhex(
    "ff 20 20 20 12 95 00 00 00 1f 81 80 c0 01 14 54 04 02 e5 07 00 20 00 00 00 00 00 1a 58 34 53 30 32 31"
)
ACCEPTED = bytes.fromhex(
    "00 04 08 09 0b 0c 0d 11 14 16 17 1a 1c 35 33 2a 10 29 3a 38 13 1e 1f 21"
)
DURATION = 106.643064 - 97.427398
RPM_LOW = bytes.fromhex("""
46 46 46 46 46 46 46 46 46 46 45 45 45 46 46 46 46 46 46 46 45 45 45 45 45 45 45 46 46 46
46 46 46 45 45 45 45 45 45 45 46 46 46 46 46 46 46 45 45 45 45 45 45 45 46 46 46 46 46 46
45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45
45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 46 46 46 46 45 45 45 45 45 45 45 45 45
45 45 45 45 45 45 45 45 45 45 45 45 45 45 46 46 46 46 46 46 46 45 45 45 45 45 45 45 46 46
46 46 46 46 45 45 45 45 45 45 45 46 46 46 45 45 45 45 45 45 45 45 45 45 46 46 46 46 46 46
46 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 45 46 46 46 46 46 46 46 46 46 46 46 46
46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46 46
46 46 46 46 46 46 46 46 45 45 45 45 45 45 45 46 46 46 46 46 46 45 45 45 45 45 45 45 46 46
46 46 46 46 46 45 45 45 45 45 45 46 46 46 46 46 46 46 45 45 45 46 46 46 46 46 46 46 46 46
46 46 46 46 46 46 46 46 46 46 46 46 45 45 45 45 45 45 45 45 45 45 46 46 46 46 46 46 45 45
45 45 44 44 44 42 42 42 42 43 43 43 47 47 47 50 50 50 58 58 5c 5c 60 60 60 68 68 70 70 76
76 7d 83 83 89 89 8e 92 92 95 98 98 9a 9a 99 99 99 99 95 95 91 8e 8e 8b 8b 88 88 85 82 82
82 82 7f 7f 7e 7e 7c 7c 7c 7a 7a 79 79 76 76 76 76 74 74 72 72 72 70 70 70 70 6c 6c 68 68
65 65 65 62 62 5e 5e 5e 5a 5a 5a 56 56 54 54 54 56 56 56 57 57 58 58 58 57 57 57 56 56 56
56 56 56 56 56 57 57 57 57 57 57 57 57 58 58 58 58 58 59 59 59 59 59 59 59 59 59 59 59 5a
5a 59 59 59 5a 5a 5a 5a 5a 5a 5a 5a 5a 5a 5b 5b 5b 5b 5b 5b 5b 5b 5b 5b 5c 5c 5c 5c 5c 5c
5c 5c 5c 5c 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d 5d
5d 5d 5c 5c 5c 5c 5c 5c 5c 5c 5c 5c 5b 5b 5b 5b 5b 5b 5b 5b 5b 5b 5b 5b 5b 5a 5a 5b 5b 5b
5a 5a 5a 5a 5a 59 59 59 5a 5a 5b 5b 5b 5c 5c 5e 5e 5e 61 61 64 64 67 67 67 6c 6c 71 71 77
77 7c 82 82 88 88 8e 94 94 99 9f 9f a4 a8 ad ad b3 b7 bb bf bf c3 c7 ca cd d1 d4 d7 d7 da
dd e0 e2 e4 e8 eb ec ee f2 f5 f7 fb fc fc fc fe fe fd fc fd fc fa f8 f6 f4 f2 f2 f0 ee ec
ed eb e9 e7 e8 e6 e4 e3 e3 e1 e1 df dd de dc da d8 d8 d7 d5 d3 d3 d1 d1 d0 ce ce cd cb ca
ca ca c8 c6 c4 c3 c1 c1 bf bc bb ba ba b7 b5 b4 b4 b2 b0 ae ae ac aa a8 a8 a6 a4 a4 a2 a0
a0 9d 9c 9c 9a 97 97 95 93 93 91 91 8e 8b 8b 8a 8a 87 84 84 82 82 80 80 7d 7d 7a 7a 77 77
75 75 72 72 6f 6f 6b 6b 69 69 69 66 66 62 62 5f 5f 5f 5b 5b 5b 58 58 55 55 55 57 57 57 59
59 5a 5a 5a 5b 5b 5b 5b 5b 5d 5d 5e 5e 5e 5e 5e 5f 5f 5f 61 61 62 62 62 62 62 63 63 64 64
64 65 65 65 65 66 66 67 67 67 68 68 68 68 68 68 69 69 69 6a 6a 69 69 6a 6a 6a 6a 6b 6b 6b
6b 6b 6b 6b 6b 6b 6c 6c 6b 6b 6b 6b 6b 6c 6c 6b 6b 6b 6b 6a 6a 6a 6a 6a 69 69 69 69 68 68
68 68 68 68 68 67 67 67 67 67 67 67 66 66 65 65 65 65 65 65 65 64 64 64 64 64 63 63 63 63
""")


def frames():
    for value in RPM_LOW:
        yield b"\xff\x06" + bytes((0, value, 0)) * 2


def samples():
    for i, frame in enumerate(frames()):
        data = dict(zip((0, 1, 11), frame[2:5]))
        yield (
            i * DURATION / (len(RPM_LOW) - 1),
            {k: PROFILES[ENGINE][k].decode(data) for k in ("rpm", "mph")},
        )
