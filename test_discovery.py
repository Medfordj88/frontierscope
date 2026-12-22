import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from consult import ENGINE, EXTRA, Interface, SURVEY
from virtual_ecu import Engine, VirtualECU, check_pair
from discovery import rank, window, export
from truck_run import ACCEPTED, ID_FRAME


class Simulator(unittest.TestCase):
    def setUp(self):
        self.lines = []
        self.engine = Engine(self.lines.append)

    def test_init_split_and_id(self):
        feed = self.engine.feed
        self.assertEqual(feed(bytes.fromhex("ff ff ea")), bytes(2))
        self.assertFalse(feed(bytes.fromhex("5a 13 f0")))
        self.assertEqual(feed(b"\xff"), bytes(1))
        self.assertEqual(
            feed(bytes.fromhex("ff ed d0 f0")), bytes.fromhex("00 12 2f") + ID_FRAME
        )
        self.assertEqual(feed(b"0"), b"\xcf")

    def test_diff(self):
        feed = self.engine.feed
        feed(bytes.fromhex("ff ff ed 5a 00 5a 01 f0 30"))
        self.assertEqual(
            feed(bytes.fromhex("5a 13 5a 13 f0")), bytes.fromhex("a513a513ff020000")
        )
        self.assertTrue(any(s.endswith("13 13") for s in self.lines))
        self.assertTrue(any("Removed" in s and s.endswith("00 01") for s in self.lines))

    def test_no_active_test_or_erase(self):
        feed = self.engine.feed
        feed(bytes.fromhex("ff ff ed"))
        initial = self.engine.values.copy()
        for request in ["0a 80 5a 13 f0", "c1", "d1", "c9"]:
            self.assertEqual(feed(bytes.fromhex(request)), b"\xfe")
            self.assertFalse(self.engine.streaming)
            feed(b"0")
        self.assertEqual(initial, self.engine.values)

    def test_windows_open_requires_verified_pair(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from virtual_ecu import windows_pair

        def query(name, buf, size):
            buf.value = {"COM3": r"\Device\VCP0", "COM8": r"\Device\com0com10"}.get(
                name, ""
            )
            return len(buf.value)

        api = SimpleNamespace(kernel32=SimpleNamespace(QueryDosDeviceW=query))
        with (
            patch("ctypes.windll", api, create=True),
            patch("virtual_ecu.serial.Serial") as open_port,
        ):
            for port in ["COM3", "COM999"]:
                with self.assertRaises(ValueError):
                    windows_pair(port)
            open_port.assert_not_called()
            windows_pair("COM8")
            open_port.assert_called_once_with(
                r"\\.\COM8", 9600, timeout=0.01, write_timeout=0.25
            )

    def test_windows_device_guard(self):
        virtual = r"\Device\com0com12"
        check_pair("COM9", virtual)
        check_pair("CNCA0", virtual)
        for name, target in [
            ("COM3", r"\Device\VCP0"),
            ("COM1", r"\Device\Serial0"),
            ("COM2", ""),
            ("COM7", virtual + "USB"),
            ("../COM3", virtual),
        ]:
            with self.assertRaises(ValueError):
                check_pair(name, target)
        with self.assertRaises(ValueError):
            VirtualECU(pair="/dev/ttyUSB0")

    def test_virtual_survey_stream_and_release(self):
        with (
            VirtualECU(self.lines.append) as sim,
            Interface(sim.path, ENGINE, frontier=True) as ecu,
        ):
            self.assertTrue(sim.path.startswith("/dev/pts/"))
            with self.assertRaises(ValueError):
                sim.set_byte(0xFF, 45)
            with self.assertRaises(ValueError):
                sim.set_byte(0x13, 256)
            ecu.initialize()
            self.assertIn("4S021", ecu.identify())
            checked = dict(ecu.survey())
            self.assertEqual(list(checked), list(SURVEY))
            self.assertEqual(bytes(r for r in checked if checked[r]), ACCEPTED)
            sim.set_byte(0x2A, 0xFE)
            ecu.monitor(mode=EXTRA)
            self.assertEqual(0xFE, ecu.sample()["raw2a"])
            sim.set_byte(0x2A, 0x44)
            self.assertIn(0x44, [ecu.sample()["raw2a"] for _ in range(4)])
        self.assertFalse(sim.thread.is_alive())
        self.assertFalse(os.path.exists(sim.path))
        sim.close()


class Finder(unittest.TestCase):
    def test_window_quality(self):
        for rows in [
            [],
            [(0, {"raw13": 2})],
            [(n / 20, {}) for n in range(20)],
            [(n / 20, {"raw13": 2}) for n in range(10)] + [(1, {"raw13": 1})],
        ]:
            with self.assertRaises(ValueError):
                window(rows)
        rows = [(i / 20, {"raw13": i}) for i in range(40)]
        self.assertEqual(window(rows)["raw13"][0], 39)
        self.assertLessEqual(len(window(rows)["raw13"]), 11)

    def test_equal_weight_inverted_and_flat(self):
        marks = [
            (0, 0, {"raw13": [2, 2], "raw1e": [99]}),
            (1, 1, {"raw13": [1] * 24, "raw1e": [99]}),
            (2, 1, {"raw13": [0], "raw1e": [99]}),
        ]
        self.assertEqual(
            rank(marks),
            [
                ("13.1", "100.0%", "0.0%", "100.0%", "Falls", "1 off / 2 on"),
                ("13.0", "0.0%", "50.0%", "50.0%", "Rises", "1 off / 2 on"),
            ],
        )
        self.assertEqual(rank(marks, False)[0][3], "1.50")
        self.assertFalse(rank(marks[:1]))
        marks.append((3, 0, {"raw1e": [99]}))
        self.assertFalse(rank(marks))

    def test_export(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "output.csv"
            export(
                path,
                "SIMULATED",
                "Virtual switch",
                [(1, 0, {"raw13": [0, 1]}), (2, 1, {"raw13": [32, 32]})],
            )
            data = path.read_text()
            self.assertIn("SIMULATED,Virtual switch,Bit,13.5", data)
            self.assertIn("SIMULATED,Virtual switch,Byte,13", data)
            self.assertIn("1.0000,OFF,13,2,01 00", data)
