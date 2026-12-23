"""Passive, local inspection of interleaved FT232R USBPcap exchanges only."""

import struct
from collections import defaultdict
from dataclasses import dataclass, field, replace

# Reduced from the 4S021 session. Order and rejection codes are significant.
OBSERVED = (
    0x80,
    0x82,
    0x84,
    0x85,
    0x81,
    0x8F,
    0x89,
    0x88,
    0x8C,
    0x8B,
    0x8D,
    0x8E,
    0x90,
    0x95,
)
REJECTED = {0x85, 0x8F, 0x8E, 0x90, 0x95}
LABELS = {
    0x80: "Coolant input",
    0x81: "Fuel injection",
    0x82: "Ignition timing",
    0x84: "Idle valve",
    0x88: "Cylinder cutout",
    0x89: "Fuel pump relay",
    0x8B: "Clear learned mixture",
}


@dataclass(frozen=True)
class Finding:
    code: int
    reply: int
    value: int | None = None
    start: bool = False
    stop: bool = False

    def cells(self):
        return [
            f"{self.code:02X}",
            LABELS.get(self.code, "Unmapped"),
            "Echo" if self.reply == self.code else "FE rejected",
            f"{self.value:02X}" if self.value is not None else "—",
            "Seen" if self.start else "—",
            "Seen" if self.stop else "—",
        ]


def fixture():
    return [
        Finding(
            k,
            0xFE if k in REJECTED else k,
            None if k in REJECTED else 0x30,
            False,
            True,
        )
        for k in OBSERVED
    ]


def chunks(file):
    """Little endian PCAPNG enhanced packets, separate bus/device/interface."""
    interfaces = []
    section = 0
    while header := file.read(8):
        if len(header) != 8:
            raise ValueError("Incomplete capture header.")
        tag, size = struct.unpack("<II", header)
        if not 12 <= size <= 4194304 or size % 4:
            raise ValueError("Invalid block or unsupported PCAPNG format.")
        block = file.read(size - 8)
        if len(block) != size - 8 or block[-4:] != header[4:]:
            raise ValueError("Truncated or damaged capture block.")
        data = block[:-4]
        if tag == 0x0A0D0D0A:
            if data[:4] != bytes.fromhex("4d 3c 2b 1a"):
                raise ValueError("Expected little-endian PCAPNG.")
            section += 1
            interfaces.clear()
        elif tag == 1:
            interfaces.append(data[:2] == b"\xf9\x00")
        elif tag == 6 and len(data) >= 20 and section:
            idx, _, _, cap, length = struct.unpack_from("<5I", data)
            if idx >= len(interfaces) or not interfaces[idx]:
                continue
            if length != cap or cap > len(data) - 20:
                raise ValueError("Capture packet is incomplete.")
            usb = data[20 : 20 + cap]
            if cap < 27:
                continue
            head = int.from_bytes(usb[:2], "little")
            bus, dev, ep, kind, n = struct.unpack_from("<HHBBI", usb, 17)
            if kind != 3 or ep not in (2, 0x81) or not n:
                continue
            if head < 27 or head + n > cap:
                raise ValueError("Short USB payload.")
            body = usb[head : head + n]
            if ep == 0x81:
                # Each 64-byte IN packet begins with two FTDI status bytes.
                body = b"".join(body[j + 2 : j + 64] for j in range(0, n, 64))
            if body:
                yield (section, idx, bus, dev), ep == 2, body


@dataclass
class Stream:
    sent: bytes = b""
    ed: bool = False
    seq: list = field(default_factory=list)
    index: int = -1
    started: bool = False
    stopping: bool = False


def inspect(file):
    """Recognize strict byte-by-byte probes. Do not infer replies from payloads."""
    # Independent streams, retaining only handshakes and short command windows.
    states = defaultdict(Stream)
    findings = []
    for dev, tx, body in chunks(file):
        state = states[dev]
        if tx:
            state.sent = (state.sent + body)[-3:]
            if state.sent.startswith(b"\xff\xff"):
                state.started = state.stopping = False
                state.ed = False
                state.seq.clear()
                continue
        elif state.sent == b"\xff\xff\xed" and body == b"\x12":
            state.ed = True
            continue
        if not state.ed:
            continue
        seq = state.seq
        if state.started:
            if tx:
                state.stopping = body == b"\x30"
                if state.stopping:
                    continue
                state.started = False
            else:
                if state.stopping and body == b"\xcf":
                    findings[state.index] = replace(findings[state.index], stop=True)
                    state.started = state.stopping = False
                continue
        if tx and body == b"\x0a" and len(seq) != 4:
            seq[:] = [10]
            continue
        if not seq:
            continue
        if len(body) != 1 or tx != (len(seq) % 2 == 0):
            seq.clear()
            continue
        seq.append(body[0])
        if len(seq) == 4:
            if (
                seq[1] != 0xF5
                or not 0x80 <= seq[2] <= 0x9F
                or seq[3] not in (seq[2], 0xFE)
            ):
                seq.clear()
                continue
            findings.append(Finding(seq[2], seq[3]))
            state.index = len(findings) - 1
            if len(findings) > 4096:
                raise ValueError("Too many probes. Export a shorter interval.")
        if len(seq) < 6:
            continue
        i = state.index
        item = findings[i]
        if len(seq) == 6 and item.reply == item.code and seq[4] == seq[5]:
            findings[i] = Finding(item.code, item.reply, seq[4])
        elif len(seq) == 7 and seq[6] == 0xF0 and item.value is not None:
            findings[i] = replace(item, start=True)
            state.started = True
            state.stopping = False
            seq.clear()
        elif len(seq) in (6, 8) and seq[-2:] == [0x30, 0xCF]:
            findings[i] = Finding(item.code, item.reply, item.value, False, True)
            seq.clear()
        elif len(seq) >= 8:
            seq.clear()
    if not findings:
        raise ValueError(
            "No matching ED active-test exchanges. Use a USBPcap capture with the ED handshake."
        )
    return findings
