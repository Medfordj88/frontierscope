"""Read the documented CONSULT C9 window on the 4S021. No flash operations."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import mkdtemp
from time import monotonic

from consult import ENGINE, Cancelled, Interface, ProtocolError

HALF = 0x8000
PART = "23710-4S021"
LIMIT = "A C9 address capture cannot establish physical chip size, flash layout or restore compatibility."


class BackupInterface(Interface):
    def check_target(self):
        if not (
            self.frontier
            and self.module == ENGINE
            and self.address == 0xED
            and self.id_payload
            and len(self.id_payload) == 32
            and self.id_payload.endswith(b"4S021")
        ):
            raise ProtocolError(
                "Expected Engine ED and a 32-byte 4S021 ID. No C9 read attempted."
            )

    def block(self, start, count):
        self.check_target()
        if self.streaming or count not in (1, 8) or not 0 <= start <= 65536 - count:
            raise ValueError("Invalid C9 range or active stream")
        try:
            for address in range(start, start + count):
                # Wait for an inverse command acknowledgment before sending data.
                self._send(b"\xc9")
                ack = self._read(1, monotonic() + 0.65)[0]
                if ack != 0x36:
                    raise ProtocolError(f"C9 not acknowledged (RX {ack:02X})")
                pair = address.to_bytes(2, "big")
                self._send(pair)
                if self._read(2, monotonic() + 0.65) != pair:
                    raise ProtocolError("Address echo mismatch")
            self._start()
            result = self._frame(expected=count)
            self.stop()
            return result
        except ProtocolError as exc:
            raise ProtocolError(f"C9 at {address:04X} • {exc}. Stopped.") from exc


def check_cancel(cancel):
    if cancel():
        raise Cancelled("Stopped by user")


def probe(device, width, cancel):
    """Sample the two ends of the upper range twice. Never change opcodes."""
    device.check_target()
    if width not in (1, 8):
        raise ValueError("Invalid block size")
    result = []
    for base in (HALF, 65536 - 8):
        copies = []
        for _ in range(2):
            data = bytearray()
            for offset in range(0, 8, width):
                check_cancel(cancel)
                data.extend(device.block(base + offset, width))
            if len(data) != 8:
                raise ProtocolError("Short C9 sample")
            copies.append(data)
        if copies[0] != copies[1]:
            raise ProtocolError(f"Sample changed at {base:04X}. No download started.")
        result.append(bytes(copies[0]))
    return tuple(result)


def file_info(data):
    return {"bytes": len(data), "sha256": sha256(data).hexdigest()}


def publish(path, data):
    # Use a fresh private directory. Never present a short or unverified .bin.
    temp = path.with_suffix(".tmp")
    with temp.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if temp.read_bytes() != data:
        raise OSError("Local file verification failed")
    temp.replace(path)


def capture(device, root, *, full, width, simulation, cancel, progress):
    """Upper range first, two independent passes per range. Preserve interruptions."""
    device.check_target()
    if width not in (1, 8):
        raise ValueError("Invalid block size")
    check_cancel(cancel)
    root = Path(root).expanduser()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    now = datetime.now(timezone.utc)
    source = "SIMULATION" if simulation else "ED"
    folder = Path(mkdtemp(prefix=f"{source}-4S021-{now:%Y%m%d-%H%M%SZ}-", dir=root))
    meta = dict(
        source=source,
        id_suffix="4S021",
        inferred_part_number=PART,
        identity=device.id_payload.hex(),
        started_utc=now.isoformat(),
        command="C9",
        requested="0000-FFFF" if full else "8000-FFFF",
        block_bytes=width,
        status="incomplete",
        files={},
        ranges={},
        full_physical_image_confirmed=False,
        limit=LIMIT,
    )

    def report():
        temp = folder / "manifest.tmp"
        temp.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
        temp.replace(folder / "manifest.json")

    def save(name, data):
        if simulation:
            name = "SIMULATION-" + name
        publish(folder / name, data)
        meta["files"][name] = file_info(data)

    done = 0
    total = HALF * (4 if full else 2)
    saved = {}
    progress(folder, 0, total, "Checking C9 support")
    report()
    try:
        samples = probe(device, width, cancel)
        for start in (HALF, 0) if full else (HALF,):
            span = f"{start:04X}-{start + HALF - 1:04X}"
            record = meta["ranges"][span] = {"status": "reading"}
            copies = []
            for number in (1, 2):
                label = f"{span}   /   Pass {number} of 2"
                path = folder / f"{span}-pass{number}.part"
                progress(folder, done, total, label)
                last = monotonic()
                with path.open("xb") as out:
                    for addr in range(start, start + HALF, width):
                        check_cancel(cancel)
                        data = device.block(addr, width)
                        if len(data) != width:
                            raise ProtocolError(f"Short C9 read at {addr:04X}")
                        out.write(data)
                        done += width
                        if monotonic() - last >= 0.25:
                            out.flush()
                            progress(folder, done, total, f"{label}   /   {addr:04X}")
                            last = monotonic()
                    out.flush()
                    os.fsync(out.fileno())
                data = path.read_bytes()
                if len(data) != HALF:
                    raise OSError("Incomplete local pass")
                copies.append(data)
                meta["files"][path.name] = file_info(data)
                report()
                progress(folder, done, total, label)
            check_cancel(cancel)
            first, second = copies
            differences = sum(a != b for a, b in zip(first, second))
            record["different_bytes"] = differences
            if differences:
                record["status"] = "passes differ"
            elif len(set(first)) == 1:
                record["status"] = "constant response"
            elif first[: HALF // 2] == first[HALF // 2 :]:
                record["status"] = "repeated halves"
            elif start == HALF and (first[:8], first[-8:]) != samples:
                record["status"] = "probe mismatch"
            else:
                record["status"] = "two matching reads"
                saved[start] = first
                save(f"C9-{span}.bin", first)
                for number in (1, 2):
                    name = f"{span}-pass{number}.part"
                    (folder / name).unlink()
                    del meta["files"][name]
            report()
        check_cancel(cancel)
        if full and len(saved) == 2 and saved[0] == saved[HALF]:
            meta["status"] = "identical upper and lower ranges • possible mirror"
        elif full and len(saved) == 2:
            save("C9-0000-FFFF.bin", saved[0] + saved[HALF])
            meta["status"] = "64 KiB captured twice • matching C9 data"
        elif not full and HALF in saved:
            meta["status"] = "32 KiB captured twice • matching upper range"
        else:
            meta["status"] = "No combined image • " + ", ".join(
                k + " " + v["status"] for k, v in meta["ranges"].items()
            )
        return folder, meta
    except Exception as exc:
        meta["status"] = "interrupted"
        meta["error"] = str(exc)
        raise
    finally:
        meta["ended_utc"] = datetime.now(timezone.utc).isoformat()
        for tmp in folder.glob("*.part"):
            meta["files"][tmp.name] = file_info(tmp.read_bytes())
        report()
