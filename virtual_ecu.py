"""Indoor DDL1 engine simulator. Only virtual endpoints, never a USB bridge."""

import argparse
import os
import re
import threading
from time import monotonic

import serial

from active import Bench
from evidence import OBSERVED, REJECTED
from truck_run import ACCEPTED, ID_FRAME

# The 40 checks test register heads. Three accepted two-byte values also
# require the low byte. All live values below are artificial.
SUPPORTED = tuple(sorted(set(ACCEPTED) | {1, 5, 0x15}))
BASE = dict.fromkeys(SUPPORTED, 0)
BASE.update(
    {
        1: 68,
        4: 1,
        5: 36,
        8: 125,
        9: 20,
        12: 165,
        13: 24,
        17: 70,
        20: 1,
        21: 74,
        22: 90,
        23: 40,
        26: 100,
        28: 100,
    }
)


class Engine:
    """Parse the captured ED subset incrementally, including split USB reads."""

    def __init__(self, log, *, capture_tests=False, rom=None):
        if rom is not None and (len(rom) != 65536 or capture_tests):
            raise ValueError("Use a separate 64 KiB virtual memory fixture")
        self.rom = rom
        self.model = Bench() if capture_tests else None
        self.log = log
        self.values = BASE.copy()
        self.previous = ()
        self.sync = 0
        self.connected = False
        self.reset()

    def reset(self):
        self.memory_addresses = []
        self.address_bytes = None
        self.activation = bytearray()
        if self.model and self.model.active:
            self.model.exchange(b"\x30")
            self.log("Simulation released")
            self.model.log.clear()
        self.regs = []
        self.pending = False
        self.identity = False
        self.streaming = False
        self.reject = False

    def frame(self):
        if self.memory_addresses:
            return bytes([255, len(self.memory_addresses)]) + bytes(
                self.rom[i] for i in self.memory_addresses
            )
        if self.identity:
            return ID_FRAME
        values = self.values.copy()
        if self.model and self.model.active:
            test, data = self.model.active
            if test.code == 0x88:
                values[0], values[1] = divmod(round(self.model.value(test) / 12.5), 256)
            elif test.code == 0x80:
                values[8] = data
            elif test.code == 0x82:
                values[22] = 110 - round(self.model.value(test))
            elif test.code == 0x84:
                values[23] = round(2 * self.model.value(test))
            elif test.code == 0x81:
                values[20], values[21] = divmod(
                    round(self.model.value(test) * 100), 256
                )
            elif test.code == 0x8B:
                values[28] = 100
        return bytes([255, len(self.regs)] + [values[r] for r in self.regs])

    def active_byte(self, b, answer):
        """Opt-in virtual endpoint. Echo a staged ID and value before F0."""
        buf = self.activation
        if len(buf) == 1:
            if b in OBSERVED and b not in REJECTED:
                buf.append(b)
                answer.append(b)
                self.log(f"Test ID {b:02X}  •  echoed by model")
            else:
                self.log(f"Test ID {b:02X}  •  rejected by model")
                answer.append(0xFE)
                buf.clear()
                self.reject = True
            return
        if len(buf) == 2:
            buf.append(b)
            answer.append(b)
            self.log(f"Test value {b:02X}  •  staged only")
            return
        if b == 0x30:
            self.log("Test probe canceled before F0")
            self.reset()
            answer.append(0xCF)
        elif b == 0xF0:
            request = bytes(buf) + b"\xf0"
            self.log("Client test request  •  " + request.hex(" ").upper())
            buf.clear()
            try:
                self.model.exchange(request)
            except ValueError:
                self.log("No model for this request")
                self.reject = True
                answer.append(0xFE)
            else:
                self.log("Simulation only  •  " + self.model.log.pop())
        else:
            self.log(f"Unmodeled test sequence  •  {buf.hex(' ').upper()} {b:02X}")
            self.reject = True
            buf.clear()
            answer.append(0xFE)

    def feed(self, data):
        answer = bytearray()
        for b in data:
            # Address bytes are data, even for FF, 30, 0A and F0.
            if self.address_bytes is not None:
                self.address_bytes.append(b)
                answer.append(b)
                if len(self.address_bytes) == 2:
                    self.memory_addresses.append(
                        int.from_bytes(self.address_bytes, "big")
                    )
                    self.address_bytes = None
                continue
            if self.activation and not (b == 255 and len(self.activation) != 2):
                self.active_byte(b, answer)
                continue
            if b == 255:
                self.reset()
                self.connected = False
                self.sync = min(2, self.sync + 1)
                answer.append(0)
                continue
            sync, self.sync = self.sync, 0
            if sync == 2:
                self.connected = b == 0xED
                if self.connected:
                    self.log("ED connected  •  simulated engine")
                    answer.append(0x12)
                continue
            if not self.connected:
                continue
            if self.pending:
                self.pending = False
                accepted = b in self.values and len(self.regs) < 64
                if accepted:
                    self.regs.append(b)
                self.log(
                    f"Read {b:02X}  •  {'accepted' if accepted else 'unsupported'}"
                )
                answer.append(b if accepted else 0xFE)
            elif b == 0x30:
                self.reset()
                answer.append(0xCF)
            elif self.reject or self.streaming:
                continue
            elif (
                b == 10
                and self.model
                and not self.regs
                and not self.identity
                and not self.model.active
            ):
                self.activation.append(b)
                answer.append(0xF5)
            elif (
                b == 0xC9
                and self.rom is not None
                and not self.identity
                and not self.regs
                and len(self.memory_addresses) < 8
            ):
                self.address_bytes = bytearray()
                answer.append(0x36)
            elif self.memory_addresses:
                if b == 0xF0:
                    self.streaming = True
                    answer.extend(self.frame())
                else:
                    self.reject = True
                    answer.append(0xFE)
            elif b == 0xD0 and not self.regs:
                self.identity = True
                answer.append(0x2F)
            elif b == 0x5A and not self.identity:
                self.pending = True
                answer.append(0xA5)
            elif b == 0xF0 and (self.identity or self.regs):
                self.streaming = True
                if self.identity:
                    self.log("ID  •  32-byte 4S021 fixture")
                else:
                    current = tuple(self.regs)
                    self.log("Stream  •  " + bytes(current).hex(" ").upper())
                    if self.previous:
                        for label, group in (
                            ("Added", set(current) - set(self.previous)),
                            ("Removed", set(self.previous) - set(current)),
                        ):
                            if group:
                                self.log(
                                    label
                                    + "  •  "
                                    + bytes(sorted(group)).hex(" ").upper()
                                )
                    self.previous = current
                answer.extend(self.frame())
            else:
                self.log(f"Ignored command {b:02X}  •  read simulation only")
                self.reject = True
                answer.append(0xFE)
        return bytes(answer)


def check_pair(name, target):
    if not (
        re.fullmatch(r"COM[1-9][0-9]*|CNC[AB][0-9]+", name, re.I)
        and re.fullmatch(r"\\Device\\com0com[0-9]+", target, re.I)
    ):
        raise ValueError("Only a verified local com0com endpoint is allowed")


def windows_pair(name):
    import ctypes

    target = ctypes.create_unicode_buffer(4096)
    if not ctypes.windll.kernel32.QueryDosDeviceW(name, target, len(target)):
        raise ValueError("Cannot verify virtual device name")
    check_pair(name, target.value)
    return serial.Serial("\\\\.\\" + name, 9600, timeout=0.01, write_timeout=0.25)


class VirtualECU:
    def __init__(self, log=print, pair=None, *, capture_tests=False, rom=None):
        self.engine = Engine(log, capture_tests=capture_tests, rom=rom)
        self.halt = threading.Event()
        self.error = None
        self.link = None
        if pair is None:
            import pty
            import tty

            self.master, self.slave = pty.openpty()
            try:
                tty.setraw(self.slave)
                os.set_blocking(self.master, False)
                self.path = os.ttyname(self.slave)
            except BaseException:
                os.close(self.master)
                os.close(self.slave)
                raise
        else:
            if os.name != "nt":
                raise ValueError("The pair option is for Windows com0com only")
            self.link = windows_pair(pair.upper())
            self.path = pair.upper()
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        if self.halt.is_set():
            return
        self.halt.set()
        self.thread.join()
        self.engine.reset()
        if self.link is None:
            os.close(self.master)
            os.close(self.slave)
        else:
            self.link.close()

    def set_byte(self, reg, value):
        if reg not in SUPPORTED or not 0 <= value <= 255:
            raise ValueError("Use a supported address and a byte from 00 to FF")
        previous = self.engine.values[reg]
        self.engine.values[reg] = value
        if previous != value:
            self.engine.log(f"Simulated {reg:02X}  •  {previous:02X} → {value:02X}")

    def serve(self):
        next_frame = 0
        try:
            while not self.halt.is_set():
                if self.link is None:
                    import select

                    readable = select.select([self.master], [], [], 0.008)[0]
                    data = os.read(self.master, 256) if readable else b""
                else:
                    data = self.link.read(max(1, min(256, self.link.in_waiting)))
                reply = self.engine.feed(data)
                now = monotonic()
                if self.engine.streaming and not reply and now >= next_frame:
                    reply = self.engine.frame()
                if not reply:
                    continue
                if self.link is None:
                    if not select.select([], [self.master], [], 0.1)[1]:
                        self.engine.reset()
                        self.engine.log("Stream stopped • client stopped reading")
                        continue
                    written = os.write(self.master, reply)
                else:
                    written = self.link.write(reply)
                if written != len(reply):
                    raise OSError("Short virtual serial write")
                next_frame = now + max(0.025, len(reply) / 960)
        except Exception as exc:
            self.error = str(exc)
            self.engine.log("Simulator stopped • " + self.error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pair", help="Windows only, emulator side of a com0com pair")
    parser.add_argument(
        "--capture-tests",
        action="store_true",
        help="Log active-test requests on the isolated virtual pair",
    )
    args = parser.parse_args()
    if os.name == "nt" and not args.pair:
        parser.error("Specify --pair with a verified virtual com0com endpoint")
    try:
        with VirtualECU(pair=args.pair, capture_tests=args.capture_tests) as sim:
            print("SIMULATION ONLY •", sim.path)
            print(
                "Use the other end of the pair on Windows or the displayed PTY on Linux."
            )
            print("Set a byte in hex, e.g. 13 20. Type reset or quit.")
            while not sim.error:
                command = input().strip().lower()
                if command == "quit":
                    return
                if command == "reset":
                    sim.engine.values = BASE.copy()
                    continue
                try:
                    reg, val = bytes.fromhex(command)
                    sim.set_byte(reg, val)
                    print(f"SIM  {reg:02X} = {val:02X}")
                except ValueError:
                    print(
                        "Expected register and value. Supported hex addresses:",
                        bytes(SUPPORTED).hex(" "),
                    )
    except (EOFError, KeyboardInterrupt):
        pass
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
