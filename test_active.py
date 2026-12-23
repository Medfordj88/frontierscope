"""Isolated 4S021 model, PTY interoperability and synthetic USBPcap fixtures."""

import io
import struct
import unittest

import serial

from active import TESTS, Bench, Run, encode
from evidence import fixture, inspect, OBSERVED, REJECTED
from virtual_ecu import Engine, VirtualECU


def block(tag, body):
    body += bytes(-len(body) % 4)
    size = len(body) + 12
    return struct.pack("<II", tag, size) + body + struct.pack("<I", size)


def packet(tx, b, dev=2):
    payload = (b"" if tx else b"\x01\x60") + bytes([b])
    usb = (
        struct.pack("<H", 27)
        + bytes(15)
        + struct.pack("<HHBBI", 2, dev, 2 if tx else 0x81, 3, len(payload))
        + payload
    )
    return block(6, bytes(12) + struct.pack("<II", len(usb), len(usb)) + usb)


def pcap(trace):
    start = block(0x0A0D0D0A, bytes.fromhex("4d3c2b1a") + bytes(12)) + block(
        1, bytes([249]) + bytes(7)
    )
    return io.BytesIO(start + b"".join(packet(*event) for event in trace))


CONNECT = [(1, 255), (0, 0), (1, 255), (0, 0), (1, 237), (0, 18)]


def probe(code, accepted):
    return (
        [(1, 10), (0, 245), (1, code), (0, code if accepted else 254)]
        + ([(1, 48), (0, 48)] if accepted else [])
        + [(1, 48), (0, 207)]
    )


class Evidence(unittest.TestCase):
    def test_all_probes(self):
        trace = CONNECT + [(1, 90), (0, 165), (1, 10), (0, 254), (1, 48), (0, 207)]
        for k in OBSERVED:
            trace += probe(k, k not in REJECTED)
        self.assertEqual(inspect(pcap(trace)), fixture())
        self.assertEqual(sum(f.reply == f.code for f in fixture()), 9)

    def test_start_and_no_stop(self):
        f = inspect(pcap(CONNECT + probe(136, True)[:4] + [(1, 4), (0, 4), (1, 240)]))[
            0
        ]
        self.assertTrue(f.start)
        self.assertFalse(f.stop)
        self.assertEqual(f.value, 4)

    def test_start_then_stop(self):
        trace = (
            CONNECT
            + probe(0x84, True)[:4]
            + [(1, 10), (0, 10), (1, 240), (1, 48), (0, 207)]
        )
        item = inspect(pcap(trace))[0]
        self.assertEqual(item.value, 10)
        self.assertTrue(item.start and item.stop)

    def test_cross_device_and_corruption(self):
        for data in (
            io.BytesIO(b"bad"),
            pcap(probe(136, True)),
            pcap(CONNECT + [(1, 10), (0, 245, 3), (1, 136), (0, 136)]),
            io.BytesIO(pcap(CONNECT + probe(136, True)).getvalue()[:-1]),
        ):
            with self.assertRaises(ValueError):
                inspect(data)


class Commands(unittest.TestCase):
    def test_vectors(self):
        for i, code, val in [
            (0, 136, 1),
            (1, 132, 2),
            (2, 130, 254),
            (3, 129, 103),
            (4, 128, 110),
            (5, 137, 0),
            (6, 139, 0),
        ]:
            self.assertEqual(encode(TESTS[i], val), bytes([10, code, val, 240]))
        for i, val in [(0, 0), (0, 3), (0, 16), (0, True), (7, 1), (2, 1)]:
            with self.assertRaises(ValueError):
                encode(TESTS[i], val)

    def test_full_cycle(self):
        for t in TESTS:
            for choice, _ in t.options:
                r = Run(t, choice, t.condition)
                for n in range(122):
                    r.advance(n / 10, t.condition)
                self.assertTrue(r.done)
                self.assertEqual(len(r.results), len(r.plan))
                self.assertIsNone(r.bench.active)
                if t.code is None:
                    self.assertTrue(all("PREVIEW" in m for m in r.bench.log))
                if len(r.plan) == 4:
                    self.assertIn("Cylinder 3", r.status)
                    self.assertEqual(sum(x.startswith("STOP") for x in r.bench.log), 4)
                if t.code == 139:
                    self.assertEqual(r.bench.learned, 100)

    def test_abort(self):
        t = TESTS[0]
        with self.assertRaises(ValueError):
            Run(t, t.options[0][0], "Moving")
        for reason in ("timeout", "conditions", "manual"):
            r = Run(t, t.options[0][0], t.condition)
            r.advance(0.8, t.condition)
            self.assertTrue(r.bench.active)
            if reason == "timeout":
                r.advance(4, t.condition)
            elif reason == "conditions":
                r.advance(1, "Moving")
            else:
                r.stop()
            self.assertIsNone(r.bench.active)
            self.assertTrue(r.done)
            self.assertEqual(r.results, [])

    def test_unknown_and_overlapping(self):
        bench = Bench()
        with self.assertRaises(ValueError):
            bench.exchange(bytes.fromhex("0a 8d 04 f0"))
        cmd = encode(TESTS[0], 4)
        bench.exchange(cmd)
        with self.assertRaises(ValueError):
            bench.exchange(cmd)
        bench.exchange(b"0")
        self.assertEqual(bench.value(TESTS[0]), 850)

    def test_model_matches_staged_capture(self):
        log = []
        sim = Engine(log.append, capture_tests=True)
        sim.feed(bytes.fromhex("ff ff ed"))
        before = sim.values.copy()
        for code in OBSERVED:
            events = probe(code, code not in REJECTED)
            for i in range(0, len(events), 2):
                self.assertEqual(
                    sim.feed(bytes([events[i][1]])), bytes([events[i + 1][1]])
                )
            self.assertIsNone(sim.model.active)
            self.assertEqual(sim.model.learned, 106)
        self.assertEqual(before, sim.values)
        self.assertFalse(any("Client test request" in s for s in log))

    def test_virtual_link_and_release(self):
        log = []
        with (
            VirtualECU(log.append, capture_tests=True) as sim,
            serial.Serial(sim.path, 9600, timeout=0.8) as client,
        ):
            client.write(bytes.fromhex("ff ff ed"))
            self.assertEqual(client.read(3), bytes.fromhex("00 00 12"))
            client.write(encode(TESTS[0], 1))
            self.assertEqual(client.read(3), bytes.fromhex("f5 88 01"))
            self.assertEqual(sim.engine.model.value(TESTS[0]), 734)
            client.write(b"0")
            self.assertEqual(client.read(1), b"\xcf")
            self.assertEqual(sim.engine.model.value(TESTS[0]), 850)
            self.assertTrue(any("Client test request" in s for s in log))
        self.assertFalse(sim.thread.is_alive())

    def test_unknown_preview_and_multicommand(self):
        sim = Engine(lambda _: None, capture_tests=True)
        sim.feed(bytes.fromhex("ff ff ed"))
        self.assertEqual(
            sim.feed(bytes.fromhex("0a 8c 01 f0 30")), bytes.fromhex("f5 8c 01 fe cf")
        )
        self.assertIsNone(sim.model.active)
        self.assertEqual(
            sim.feed(bytes.fromhex("0a 88 01 0a 84 02 f0 30")),
            bytes.fromhex("f5 88 01 fe cf"),
        )
        self.assertIsNone(sim.model.active)
