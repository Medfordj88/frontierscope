"""Linux integration tests. No vehicle or USB hardware required."""

import csv
import os
import pty
import select
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from time import monotonic, sleep
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from contextlib import redirect_stdout
from io import StringIO

import truck_run
from app import LIVE, REPLAY, Window, application
from consult import (
    AUTO,
    ENGINE,
    PROFILES,
    ROAD,
    SURVEY,
    Cancelled,
    Interface,
    ProtocolError,
    describe,
)
from drivetrain import compare_bands, bit_changes, gear_estimate
from consult import EXTRA, TRANS
from probe import main as probe
from references import gate


@contextmanager
def ecu(steps):
    master, slave = pty.openpty()
    errors = []

    def serve():
        try:
            for expect, answer in steps:
                want = bytes.fromhex(expect)
                got = b""
                while len(got) < len(want):
                    if not select.select([master], [], [], 3)[0]:
                        raise TimeoutError(expect)
                    got += os.read(master, len(want) - len(got))
                if want != got:
                    raise AssertionError((want, got))
                if answer:
                    os.write(master, bytes.fromhex(answer))
        except Exception as e:
            errors.append(e)

    th = threading.Thread(target=serve, daemon=True)
    th.start()
    try:
        yield os.ttyname(slave)
        th.join(4)
        if errors:
            raise errors[0]
        if th.is_alive():
            raise TimeoutError("simulator")
    finally:
        os.close(slave)
        os.close(master)


INIT = ("ffffef", "10")
RPM = [INIT, ("5a00", "a500"), ("5a01", "a501")]
STOP = ("30", "cf")


ED = ("ffffed", "12")
FALLBACK = [("ffffef", "")] * 2 + [ED]


def identification(length=32):
    payload = bytes(length - 5) + b"4L618"
    return [("d0", "2f"), ("f0", f"ff{length:02x}" + payload.hex()), STOP]


HELLO = [("ff", "00"), ("ff", "00"), ("ed", "12")]
TRUCK_ID = [("d0", "2f"), ("f0", truck_run.ID_FRAME.hex() * 2), STOP]
SPEED = [step for r in ("00", "01", "0b") * 2 for step in [("5a", "a5"), (r, r)]]
REG_CHECK = [
    step
    for r in SURVEY
    for step in [
        ("5a", "a5"),
        (f"{r:02x}", f"{r:02x}" if r in truck_run.ACCEPTED else "fe"),
        STOP,
    ]
]


def selection(registers):
    return [step for r in registers.split() for step in [("5a", "a5"), (r, r)]]


class Drivetrain(unittest.TestCase):
    def test_estimates(self):
        for gear, rpm in enumerate([6730, 3734, 2417, 1677], 1):
            self.assertEqual(gear_estimate({"rpm": rpm, "mph": 48}), gear)
        for rpm, speed in [(853, 0), (850, 7), (0, 48), (3000, 48)]:
            self.assertIsNone(gear_estimate({"rpm": rpm, "mph": speed}))

    def test_bit_order_and_gaps(self):
        rows = [
            (0, {"raw13": 0}),
            (1, {"raw13": 129}),
            (2, {"raw13": 1}),
            (3, {}),
            (4, {"raw13": 0}),
        ]
        self.assertEqual(bit_changes(rows)["raw13"], [1, 0, 0, 0, 0, 0, 0, 2])

    def test_band_comparison(self):
        rows = [
            (
                i / 10,
                dict(
                    mph=0,
                    cool=170,
                    rpm=850 if i < 15 else 2000,
                    raw1e=2 if i < 15 else 4,
                ),
            )
            for i in range(30)
        ]
        self.assertEqual(compare_bands(rows), ["1E.1 (1→0)", "1E.2 (0→1)"])
        rows[4][1]["raw1e"] = 0
        self.assertEqual(compare_bands(rows), ["1E.2 (0→1)"])
        del rows[3][1]["raw1e"]
        self.assertEqual(compare_bands(rows), [])
        self.assertIsNone(compare_bands(rows[:20]))
        self.assertIsNone(compare_bands([(t, dict(d, mph=5)) for t, d in rows]))
        self.assertIsNone(compare_bands([(t, dict(d, cool=100)) for t, d in rows]))

    def test_extra_capture(self):
        steps = (
            HELLO
            + selection("00 01 0d 11 1a 1c 35 33 38 10 29 2a 3a")
            + [("f0", "ff0d0044180102030405060708090a"), STOP]
        )
        with ecu(steps) as port, Interface(port, ENGINE, frontier=True) as dev:
            dev.initialize()
            dev.monitor(mode=EXTRA)
            data = dev.sample()
            self.assertEqual(data["raw35"], 4)
            self.assertEqual(data["raw3a"], 10)
            self.assertEqual(len(data), 12)

    def test_no_legacy_transmission_capture(self):
        with ecu([INIT]) as port, Interface(port, ENGINE) as dev:
            dev.initialize()
            with self.assertRaises(ProtocolError):
                dev.monitor(mode=TRANS)


class Frontier(unittest.TestCase):
    def test_truck_stream(self):
        frames = b"".join(truck_run.frames())
        self.assertEqual(len(frames), 7200)
        steps = HELLO + TRUCK_ID + SPEED + [("f0", frames.hex()), STOP]
        with ecu(steps) as port, Interface(port, ENGINE, frontier=True) as dev:
            self.assertFalse(dev.io.dtr)
            self.assertFalse(dev.io.rts)
            with patch.object(dev.io, "write", wraps=dev.io.write) as write:
                times = []

                def sent(data):
                    times.append(monotonic())
                    return dev.io.write(data)

                with patch.object(dev, "_send", side_effect=sent):
                    self.assertEqual(dev.initialize(), 0xED)
                self.assertEqual(
                    [x.args[0] for x in write.call_args_list],
                    [b"\xff", b"\xff", b"\xed"],
                )
                self.assertGreaterEqual(
                    min(times[1] - times[0], times[2] - times[1]), 0.309
                )
                self.assertIn("23710-4S021", dev.identify())
                dev.monitor(mode=ROAD)
                self.assertEqual(
                    [x.args[0].hex() for x in write.call_args_list[-13:-1]],
                    [s[0] for s in SPEED],
                )
            values = [dev.sample() for _ in range(900)]
        self.assertEqual(values, [row for t, row in truck_run.samples()])
        rpm = [v["rpm"] for v in values]
        self.assertEqual((min(rpm), max(rpm)), (825, 3175))
        self.assertTrue(all(v["mph"] == 0 for v in values))

    def test_bare_ack_on_default_cli(self):
        with ecu([ED]) as port, redirect_stdout(StringIO()) as log:
            self.assertEqual(probe([port, "--handshake-only"]), 0)
        self.assertIn("ED • RX 12", log.getvalue())

    def test_invalid_replies(self):
        for steps in [[("ff", "12")], [("ffffed", "00000012")], [("ffffed", "10")]]:
            with (
                self.subTest(steps=steps),
                ecu(steps) as port,
                Interface(port, ENGINE, frontier=True) as dev,
            ):
                with self.assertRaises(ProtocolError):
                    dev.initialize()
                self.assertIsNone(dev.address)

    def test_bad_duplicate(self):
        with (
            ecu(HELLO + SPEED + [("f0", "ff06001200001300"), STOP]) as port,
            Interface(port, ENGINE, frontier=True) as dev,
        ):
            dev.initialize()
            dev.monitor(mode=ROAD)
            with self.assertRaisesRegex(ProtocolError, "duplicate"):
                dev.sample()

    def test_unexpected_register_ack(self):
        with (
            ecu(HELLO + [("5a", "5a")]) as port,
            Interface(port, ENGINE, frontier=True) as dev,
        ):
            dev.initialize()
            with self.assertRaisesRegex(ProtocolError, "Expected A5"):
                dev.monitor(mode=ROAD)
            self.assertFalse(dev.streaming)

    def test_default_cli_samples(self):
        with (
            ecu(HELLO + TRUCK_ID + SPEED + [("f0", "ff06004600004600"), STOP]) as port,
            redirect_stdout(StringIO()) as log,
        ):
            self.assertEqual(probe([port, "--samples", "1"]), 0)
        self.assertIn("875.0 rpm", log.getvalue())


class Protocol(unittest.TestCase):
    def test_pacing(self):
        sends = []
        with ecu([INIT]) as port, Interface(port, ENGINE) as d:
            write = d.io.write

            def stamped(data):
                sends.append((monotonic(), data))
                return write(data)

            d.io.write = stamped
            self.assertEqual(d.initialize(timing="paced"), 0xEF)
            self.assertEqual([pkt for _, pkt in sends], [b"\xff", b"\xff", b"\xef"])
            self.assertGreaterEqual(sends[1][0] - sends[0][0], 0.279)
            self.assertGreaterEqual(sends[2][0] - sends[1][0], 0.069)

    def test_sync_responds_or_silent(self):
        for reply in ("cf", ""):
            with (
                self.subTest(reply=reply),
                ecu([("30", reply), ED]) as port,
                Interface(port, ENGINE) as d,
            ):
                self.assertEqual(d.initialize(0xED, timing="sync"), 0xED)

    def test_sync_invalid_reply(self):
        with ecu([("30", "10")]) as port, Interface(port, ENGINE) as d:
            with self.assertRaisesRegex(ProtocolError, "initial stop"):
                d.initialize(timing="sync")
            self.assertIsNone(d.address)

    def test_paced_cancel(self):
        with ecu([("ff", "")]) as port, Interface(port, ENGINE) as d:
            calls = iter([False, True])
            with self.assertRaises(Cancelled):
                d.initialize(cancel=lambda: next(calls), timing="paced")

    def test_paced_wrong_module(self):
        with ecu([]) as port, Interface(port, AUTO) as d:
            with self.assertRaises(ValueError):
                d.initialize(timing="sync")

    def test_auto_ed_live(self):
        with (
            ecu(FALLBACK + RPM[1:] + [("f0", "ff020040"), STOP]) as port,
            Interface(port, ENGINE) as d,
        ):
            self.assertEqual(d.initialize(), 0xED)
            d.monitor(True)
            self.assertEqual(d.sample(), {"rpm": 800})

    def test_legacy_and_late_are_independent_of_address(self):
        for handshake in (INIT, ED):
            for length in (22, 32):
                with (
                    self.subTest(handshake=handshake, length=length),
                    ecu([handshake] + identification(length)) as port,
                    Interface(port, ENGINE) as d,
                ):
                    d.initialize(int(handshake[0][-2:], 16))
                    result = d.identify()
                    self.assertIn("23710-4L618", result)
                    self.assertIn(f"{length} bytes", result)

    def test_forced_format_mismatch_stops_stream(self):
        with ecu([INIT] + identification(22)) as port, Interface(port, ENGINE) as d:
            d.initialize()
            with self.assertRaisesRegex(ProtocolError, "Expected 32"):
                d.identify("Late / Z32")
            self.assertFalse(d.streaming)

    def test_forced_ed_fault_request(self):
        with (
            ecu([ED, ("d1", "2e"), ("f0", "ff025500"), STOP]) as port,
            Interface(port, ENGINE) as d,
        ):
            d.initialize(0xED)
            self.assertEqual(d.codes(), b"\x55\x00")

    def test_no_cross_module_requests(self):
        with ecu([]) as port, Interface(port, AUTO) as d:
            with self.assertRaises(ValueError):
                d.initialize(0xED)
            with self.assertRaises(ProtocolError):
                d.identify()

    def test_bad_handshakes(self):
        for answer in ("ffffef", "12", "00", "15"):
            with (
                self.subTest(answer=answer),
                ecu([("ffffef", answer)]) as port,
                Interface(port, ENGINE) as d,
            ):
                with self.assertRaisesRegex(ProtocolError, "unexpected reply"):
                    d.initialize()
                self.assertIsNone(d.address)

    def test_cancel_before_fallback(self):
        with ecu([("ffffef", "")]) as port, Interface(port, ENGINE) as d:
            calls = iter([False, True])
            with self.assertRaises(Cancelled):
                d.initialize(cancel=lambda: next(calls))

    def test_cli_id(self):
        output = StringIO()
        with ecu([ED] + identification()) as port, redirect_stdout(output):
            self.assertEqual(probe([port, "--address", "ED"]), 0)
        self.assertIn("Late / Z32", output.getvalue())

    def test_cli_handshake_only(self):
        with ecu([INIT]) as port, redirect_stdout(StringIO()):
            self.assertEqual(probe([port, "--handshake-only", "--timing", "paced"]), 0)

    def test_cli_partial_success(self):
        with ecu([ED, ("d0", "00")]) as port, redirect_stdout(StringIO()):
            self.assertEqual(probe([port, "--address", "ED"]), 2)

    def test_rpm(self):
        with (
            ecu(RPM + [("f0", "ff020040ff0200cfff020050"), STOP]) as port,
            Interface(port, ENGINE) as d,
        ):
            d.initialize()
            d.monitor(True)
            self.assertEqual(d.sample(), {"rpm": 800})

    def test_engine(self):
        regs = [0, 1, 11, 8, 12, 13, 4, 5, 9, 20, 21, 22, 23]
        steps = (
            [INIT]
            + [(f"5a{r:02x}", f"a5{r:02x}" if r != 9 else "a5fe") for r in regs]
            + [("f0", "ff0c 0040 00 82 af 14 00c8 012c 5a 3c"), STOP]
        )
        with ecu(steps) as port, Interface(port, ENGINE) as d:
            d.initialize()
            d.monitor()
            self.assertEqual(
                d.sample(),
                {
                    "rpm": 800,
                    "mph": 0,
                    "cool": 176,
                    "volt": 14,
                    "tps": 0.4,
                    "maf": 1,
                    "inj": 3,
                    "timing": 20,
                    "aac": 30,
                },
            )

    def test_transmission(self):
        regs = [6, 14, 12, 17, 2, 3, 4, 15, 16, 9]
        steps = (
            [("ffffea", "15")]
            + [(f"5a{r:02x}", f"a5{r:02x}") for r in regs]
            + [("f0", "ff0a 19 00 03 7f 14 32 af 00 32 01"), STOP]
        )
        with ecu(steps) as port, Interface(port, AUTO) as d:
            d.initialize()
            d.monitor()
            data = d.sample()
            self.assertEqual(
                (data["rpm"], data["gear"], data["tcc"], data["fluid"]),
                (800, 4, 127, 1),
            )

    def test_d1(self):
        with (
            ecu([INIT, ("d1", "2e"), ("f0", "ff025500"), STOP]) as port,
            Interface(port, ENGINE) as d,
        ):
            d.initialize()
            self.assertIn("no stored", describe(ENGINE, d.codes()))
        self.assertNotIn("no stored", describe(AUTO, b"\x55\x00"))

    def test_no_response(self):
        with (
            ecu([("ffffef", "")] * 2 + [("ffffed", "")] * 2) as port,
            Interface(port, ENGINE) as d,
        ):
            with self.assertRaisesRegex(ProtocolError, "No DDL1"):
                d.initialize()

    def test_bad_header(self):
        with ecu(RPM + [("f0", "ff01"), STOP]) as port, Interface(port, ENGINE) as d:
            d.initialize()
            d.monitor(True)
            with self.assertRaises(ProtocolError):
                d.sample()

    def test_bad_echo(self):
        with ecu([INIT, ("5a00", "a501")]) as port, Interface(port, ENGINE) as d:
            d.initialize()
            with self.assertRaises(ProtocolError):
                d.monitor(True)

    def test_gate(self):
        self.assertTrue(gate("Warm idle", {"rpm": 800, "mph": 0}))
        self.assertTrue(gate("Warm idle", {"rpm": 800, "mph": 4, "cool": 180}))
        self.assertFalse(gate("Warm idle", {"rpm": 800, "mph": 0, "cool": 180}))


class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = application()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = Window(Path(self.tmp.name))
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.close()
        self.tmp.cleanup()

    def wait_for(self, test):
        start = monotonic()
        while not test():
            self.app.processEvents()
            sleep(0.01)
            if monotonic() - start > 6:
                self.fail(self.w.foot.text())

    def test_backup_page_identifies_checks_and_cancels(self):
        from virtual_ecu import VirtualECU
        from random import Random

        w = self.w
        b = w.backup
        w.tabs.setCurrentWidget(b)
        self.assertFalse(b.download.isEnabled())
        with (
            VirtualECU(lambda _: None, rom=Random(11).randbytes(65536)) as sim,
            patch("app.ports", return_value=[(sim.path, "FT232R")]),
        ):
            w.refresh_ports()
            w.port.setCurrentIndex(1)
            self.assertTrue(b.check.isEnabled())
            w.modulebox.setCurrentIndex(1)
            self.assertFalse(b.check.isEnabled())
            w.modulebox.setCurrentIndex(0)
            self.assertTrue(b.download.isEnabled())
            b.check.click()
            self.assertFalse(w.connect.isEnabled())
            self.wait_for(lambda: w.worker is None)
            self.assertIn("matched", b.stage.text())
            self.assertFalse(b.root.exists())
            b.download.click()
            self.wait_for(lambda: b.latest is not None)
            b.cancel.click()
            self.wait_for(lambda: w.worker is None)
            self.assertIn("Canceled", b.stage.text())
            self.assertFalse(list(b.latest.glob("*.bin")))
            self.assertTrue(b.check.isEnabled())

    def test_review_jump_and_export(self):
        from app import DriveReview

        w = self.w
        w.tabs.setCurrentIndex(2)
        path = Path(self.tmp.name) / "report.csv"

        def select(dialog):
            self.assertEqual(dialog.events.rowCount(), 4)
            self.assertTrue(dialog.jump_button.isEnabled())
            dialog.export_report()
            dialog.open_event()

        with (
            patch.object(DriveReview, "exec", select),
            patch("app.QFileDialog.getSaveFileName", return_value=(str(path), "")),
            patch("app.Interface", side_effect=AssertionError("Real interface opened")),
        ):
            w.review_session("demo")
        report = path.read_text()
        self.assertIn("Demo drive", report)
        self.assertIn("21.2", report)
        self.assertTrue(w.paused)
        self.assertIn("DEMO", w.replay_label)
        self.assertIs(w.tabs.currentWidget(), w.trans_page)
        self.assertEqual(w.trans_trace.currentText(), "Byte 21 • bit 2")
        self.assertAlmostEqual(w.pos, w.trans_plot.marker + 2)
        w.tabs.setCurrentWidget(w.lab)
        w.lab.on.click()
        self.assertIn("DEMO", w.lab.source_name)
        w.disconnect()
        self.assertIsNone(w.trans_plot.marker)

    def test_review_import_older_session(self):
        from app import DriveReview

        w = self.w
        w.tabs.setCurrentIndex(2)
        path = Path(self.tmp.name) / "legacy.csv"
        path.write_text(
            "session,source,module,seconds,Engine speed [rpm],Road speed [mph],Register 13 [raw]\n1,DDL1,Engine,0,850,0,\n"
        )

        def check(dialog):
            self.assertEqual(dialog.pages.currentIndex(), 2)
            self.assertFalse(dialog.jump_button.isEnabled())

        with (
            patch.object(DriveReview, "exec", check),
            patch("app.QFileDialog.getOpenFileName", return_value=(str(path), "")),
        ):
            w.review_session("import")
            w.review_session("import")
            self.assertIn("Already imported", w.foot.text())
            self.assertEqual(len(w.index), 1)
            w.review_session()
            path.write_text("garbage")
            w.review_session("import")
            self.assertIn("Could not read", w.foot.text())
            self.assertEqual(len(w.index), 1)

    def test_tire_dialog_and_restart(self):
        from tires import TireDialog

        w = self.w
        self.assertTrue(w.tire_button.isVisible())
        with patch("app.Interface", side_effect=AssertionError("No vehicle I/O")):

            def change(d):
                d.current.setText("bad")
                self.assertFalse(d.apply.isEnabled())
                self.assertEqual(d.values[2][1].text(), "—")
                d.original.setText("P215/65R15")
                d.current.setText("2057015")
                self.assertEqual(d.values[2][1].text(), "60.7 mph")
                d.apply.click()
                return d.result()

            with patch.object(TireDialog, "exec", change):
                w.tire_button.click()
            self.assertIn("+1.14%", w.tire_button.text())
            self.assertEqual(w.cards[1].combo.currentData(), "tire_mph")
            self.assertIn("mph", w.profile)
            self.assertIn("tire_mph", w.plot.keys)
            self.assertNotIn("tire_mph", PROFILES[ENGINE])
            self.assertNotIn("tire_mph", w.rows[-1][1])
            self.assertAlmostEqual(
                w.plot.rows[-1][1]["tire_mph"], w.rows[-1][1]["mph"] * 668 / 660.5
            )
            with patch.object(TireDialog, "exec", return_value=0):
                w.tire_button.click()
            self.assertTrue(w.tires.enabled)
            other = Window(Path(self.tmp.name))
            try:
                self.assertEqual(other.tires, w.tires)
                self.assertIn("tire_mph", other.plot.keys)

                def disable(d):
                    d.original.setText("235/75R15")
                    d.current.setText("31x10.50R15")
                    d.disable.click()
                    return d.result()

                with patch.object(TireDialog, "exec", disable):
                    other.edit_tires()
                self.assertFalse(other.tires.enabled)
                self.assertEqual(other.tires.current.size, "31x10.5R15")
                self.assertEqual(other.tires.original.size, "235/75R15")
                self.assertNotIn("tire_mph", other.profile)
                self.assertEqual(other.cards[1].combo.currentData(), "mph")
            finally:
                other.close()

    def test_tire_record_and_replay(self):
        from tires import Tire, Correction

        w = self.w
        w.record()
        run = w.recording
        c = Correction(Tire.parse("215/65R15"), Tire.parse("31x10.5R15"), True)
        w.set_tires(c)
        self.assertEqual(run, w.recording)
        w.append([(w.recstart + 1, dict(mph=60, rpm=2000))])
        w.record()
        self.assertEqual(list(w.history.rows(run))[-1][1], dict(mph=60, rpm=2000))
        w.sessions.selectRow(0)
        w.load()
        w.pause()
        w.slider.setValue(1000)
        w.toggle(list(w.profile).index("tire_mph"), 0)
        w.toggle(list(w.profile).index("tire_mph"), 0)
        self.assertAlmostEqual(w.plot.rows[-1][1]["tire_mph"], 60 * c.ratio)
        w.tabs.setCurrentWidget(w.trans_page)
        self.assertFalse(w.tire_button.isVisible())
        self.assertEqual(w.trans_plot.rows[-1][1], dict(mph=60, rpm=2000))
        w.tabs.setCurrentIndex(0)
        w.set_tires(Correction(c.current, c.original, True))
        self.assertTrue(w.paused)
        self.assertEqual(w.pos, 1)
        self.assertAlmostEqual(w.plot.rows[-1][1]["tire_mph"], 60 / c.ratio)
        w.stop.click()
        w.modulebox.setCurrentIndex(w.modulebox.findData(AUTO))
        self.assertNotIn("tire_mph", w.profile)
        self.assertFalse(w.tire_button.isVisible())

    def test_active_cycle_and_csv(self):
        w = self.w
        panel = w.active
        w.tabs.setCurrentWidget(panel)
        path = Path(self.tmp.name) / "sim.csv"
        with (
            patch("serial.Serial", side_effect=AssertionError("Hardware access")),
            patch("app.Interface", side_effect=AssertionError("Interface opened")),
        ):
            panel.start.click()
            self.assertFalse(w.rec.isEnabled())
            self.assertFalse(w.connect.isVisible())
            for i in range(121):
                panel.run.advance(i / 10, panel.condition.currentText())
            panel.render()
            self.assertFalse(panel.timer.isActive())
            self.assertEqual(panel.results.rowCount(), 4)
            self.assertIn("Cylinder 3", panel.status.text())
            with patch(
                "active_tab.QFileDialog.getSaveFileName", return_value=(str(path), "")
            ):
                panel.save.click()
            self.assertIn("SIMULATION ONLY", path.read_text())
            self.assertEqual(w.history.runs(), [])
            panel.view.setCurrentIndex(1)
            self.assertEqual(panel.probes.rowCount(), 14)
            self.assertIn("9 echoed", panel.summary.text())

    def test_active_interlocks(self):
        w = self.w
        b = w.active
        w.tabs.setCurrentWidget(b)
        b.start.click()
        b.run.advance(0.8, b.condition.currentText())
        b.condition.setCurrentIndex(2)
        self.assertTrue(b.run.done)
        self.assertFalse(b.start.isEnabled())
        self.assertIsNone(b.run.bench.active)
        b.test.setCurrentIndex(5)
        self.assertTrue(b.start.isEnabled())
        b.start.click()
        b.run.advance(0.8, b.condition.currentText())
        w.tabs.setCurrentIndex(0)
        self.assertTrue(b.run.done)
        self.assertFalse(b.timer.isActive())
        self.assertTrue(w.connect.isVisible())
        self.assertIsNone(b.run.bench.active)
        w.record()
        w.tabs.setCurrentWidget(b)
        self.assertFalse(b.start.isEnabled())
        w.record()
        self.assertTrue(b.start.isEnabled())

    def test_discovery_indoor(self):
        w = self.w
        lab = w.lab
        w.tabs.setCurrentWidget(lab)
        with patch(
            "app.Interface", side_effect=AssertionError("Unexpected real port access")
        ):
            lab.try_it.click()
            self.assertFalse(w.find_ecu.isEnabled())
            self.wait_for(lambda: lab.test is None)
            self.assertIn("SIMULATED", lab.status.text())
            self.assertEqual(lab.results.item(0, 0).text(), "13.5")
            self.assertEqual(lab.results.rowCount(), 1)
            self.assertIn("Added", lab.log.toPlainText())
            self.assertEqual(len(w.history.runs()), 0)
            self.assertLess(w.lights.level, 2)
            self.assertTrue(w.find_ecu.isEnabled())
            self.assertEqual(lab.reset.text(), "Exit demo")
            self.assertTrue(lab.start.isEnabled())
            self.assertFalse(lab.on.isEnabled())
            self.assertIn("Exit demo", lab.guide.text())
            lab.mode.setCurrentIndex(1)
            self.assertEqual(lab.results.item(0, 0).text(), "13")
            lab.reset.click()
            self.assertEqual(lab.results.rowCount(), 0)
            self.assertFalse(lab.export.isEnabled())

    def test_discovery_external(self):
        w = self.w
        lab = w.lab
        w.tabs.setCurrentWidget(lab)
        lab.view.setCurrentIndex(1)
        lab.serve.click()
        server = lab.server
        self.assertFalse(w.find_ecu.isEnabled())
        self.assertFalse(lab.try_it.isEnabled())
        self.assertLess(w.lights.level, 2)
        lab.address.setCurrentText("1F")
        lab.buttons[0].click()
        self.assertEqual(server.engine.values[31], 128)
        lab.serve.click()
        self.assertIsNone(lab.server)
        self.assertFalse(server.thread.is_alive())
        self.assertTrue(lab.try_it.isEnabled())

    def test_discovery_replay(self):
        w = self.w
        lab = w.lab
        for _ in range(2):
            run = w.history.start(LIVE, ENGINE)
            for i in range(61):
                w.history.add(run, i / 20, dict(raw1f=8 if i < 30 else 0, raw13=1))
            w.history.save()
        w.refresh_history()
        w.sessions.selectRow(0)
        w.load()
        w.pause()
        w.tabs.setCurrentWidget(lab)
        self.assertTrue(w.slider.isVisible())
        w.slider.setValue(1000)
        lab.off.click()
        lab.on.click()
        self.assertEqual(len(lab.marks), 1)
        w.slider.setValue(2550)
        lab.on.click()
        self.assertEqual(lab.results.item(0, 0).text(), "1F.3")
        self.assertEqual(lab.results.item(0, 4).text(), "Falls")
        w.sessions.clearSelection()
        w.sessions.selectRow(1)
        w.load()
        w.pause()
        w.tabs.setCurrentWidget(lab)
        w.slider.setValue(1700)
        lab.on.click()
        self.assertEqual(len(lab.marks), 2)
        self.assertIn("different session", lab.note.text())
        lab.undo.click()
        self.assertFalse(lab.results.rowCount())

    def test_marks_need_raw_bytes(self):
        w = self.w
        lab = w.lab
        w.tabs.setCurrentWidget(lab)
        w.source = LIVE
        w.rows.clear()
        w.rows.append((monotonic(), {"rpm": 0, "mph": 0}))
        lab.refresh()
        self.assertFalse(lab.off.isEnabled())
        self.assertFalse(lab.on.isEnabled())
        self.assertIn("Start ED capture", lab.guide.text())
        self.assertIn("No raw bytes", lab.guide.text())

    def test_discovery_flat_marks_and_feedback(self):
        w = self.w
        lab = w.lab
        w.tabs.setCurrentWidget(lab)
        w.source = LIVE
        w.origin = monotonic() - 4
        w.live_id = 0xED
        w.rows.clear()
        lab.event.setCurrentText("Brake pedal")

        def feed():
            end = monotonic()
            w.rows.extend(
                (end - i / 40, {"raw13": 5, "raw1e": 64}) for i in range(22, -1, -1)
            )
            lab.refresh()

        feed()
        self.assertEqual(lab.off.objectName(), lab.on.objectName())
        lab.off.click()
        self.assertIn("Brake pedal OFF", lab.receipt.text())
        self.assertIn("Mark ON", lab.note.text())
        lab.on.click()
        self.assertIn("skipped", lab.note.text())
        self.assertEqual(len(lab.marks), 1)
        w.rows.clear()
        # Move the first mark back, then give the second one fresh samples.
        t, state, raw = lab.marks[0]
        lab.marks[0] = (t - 1, state, raw)
        feed()
        lab.on.click()
        self.assertIn("Brake pedal ON", lab.receipt.text())
        self.assertEqual(lab.tally.text(), "1 OFF   /   1 ON")
        self.assertIn("Both states recorded", lab.note.text())
        self.assertEqual(lab.results.rowCount(), 0)
        lab.undo.click()
        self.assertIn("Brake pedal OFF", lab.receipt.text())
        lab.reset.click()
        self.assertEqual(lab.receipt.text(), "")
        self.assertTrue(lab.event.isEnabled())

    def test_discovery_uses_live_reader(self):
        from virtual_ecu import VirtualECU

        w = self.w
        lab = w.lab
        with (
            VirtualECU(lambda _: None) as sim,
            patch("app.ports", return_value=[(sim.path, "Test")]),
        ):
            w.scan()
            w.port.setCurrentIndex(1)
            w.tabs.setCurrentWidget(lab)
            lab.start.click()
            # Wait for a full, fresh window of each value. Row counts depend on
            # how quickly Qt drains batches on the machine running the test.
            from discovery import window

            def ready(value):
                if w.source != LIVE or not w.rows or monotonic() - w.rows[-1][0] > 0.25:
                    return False
                try:
                    readings = window(w.rows)
                except ValueError:
                    return False
                return set(readings.get("raw1e", ())) == {value}

            self.wait_for(lambda: ready(0))
            lab.off.click()
            self.assertEqual(len(lab.marks), 1, lab.note.text())
            sim.set_byte(0x1E, 4)
            self.wait_for(
                lambda: ready(4) and w.rows[-1][0] - w.origin - lab.marks[0][0] >= 0.6
            )
            lab.on.click()
            self.assertEqual(len(lab.marks), 2, lab.note.text())
            self.assertEqual(lab.results.item(0, 0).text(), "1E.2")
            w.stop.click()
            self.wait_for(lambda: w.worker is None)
            self.assertEqual(lab.results.rowCount(), 1)
            self.assertTrue(lab.export.isEnabled())

    def test_mode6_offline(self):
        w = self.w
        with patch(
            "app.Interface", side_effect=AssertionError("Unexpected serial access")
        ):
            w.obd_text.setPlainText(
                "46 01 01 00 10 00 20\n460683000f0010\n460984000f0010\n460000000000\nNO DATA\n46068300100010"
            )
            table = w.obd_results
            self.assertEqual(table.rowCount(), 6)
            self.assertEqual(table.item(0, 3).text(), "Catalyst")
            self.assertEqual(table.item(0, 4).text(), "16")
            self.assertEqual(table.item(0, 6).text(), "Within limit")
            self.assertEqual(table.item(1, 5).text(), "Min 16")
            self.assertEqual(table.item(1, 6).text(), "Outside limit")
            self.assertEqual(table.item(2, 6).text(), "No KA match")
            self.assertIn("Expected", table.item(3, 6).text())
            self.assertIn("Expected", table.item(4, 6).text())
            self.assertEqual(table.item(5, 6).text(), "Within limit")
            w.obd_text.clear()
            self.assertEqual(table.rowCount(), 0)

    def test_offline_run(self):
        w = self.w
        with patch("app.Interface", side_effect=AssertionError("Replay touched USB")):
            for _ in range(2):
                w.truck_replay()
                self.assertEqual(w.source, REPLAY)
                self.assertEqual(len(w.index), 1)
                self.assertEqual(w.index[0][5], 900)
                w.seek(9216)
                self.assertEqual(len(w.rows), 900)
                self.assertEqual(w.plot.keys, ["rpm", "mph"])
                self.assertEqual(w.history.stats(w.replay)["rpm"][2], 3175)
                self.assertLess(w.lights.level, 2)
                self.assertTrue(w.cards[2].isHidden())
            w.start_demo()
            self.assertFalse(w.cards[2].isHidden())

    def test_replay_exact_end(self):
        w = self.w
        run = w.history.start(LIVE, ENGINE)
        w.history.add(run, 0, {"rpm": 850})
        w.history.add(run, 29.5294, {"rpm": 862.5})
        w.history.save()
        w.refresh_history()
        w.sessions.selectRow(0)
        w.load()
        w.tabs.setCurrentWidget(w.trans_page)
        w.play.click()
        w.slider.setValue(w.slider.maximum())
        self.assertEqual(w.trans_plot.rows[-1], (29.5294, {"rpm": 862.5}))

    def test_drivetrain_replay(self):
        w = self.w
        run = w.history.start(LIVE, ENGINE)
        for i in range(30):
            low = i < 15
            w.history.add(
                run,
                i / 10,
                dict(
                    rpm=850 if low else 2000,
                    mph=0,
                    cool=170,
                    tps=0.48,
                    raw13=0,
                    raw1e=2 if low else 0,
                    raw1f=0,
                    raw21=1,
                ),
            )
        w.history.save()
        w.refresh_history()
        w.sessions.selectRow(0)
        w.load()
        w.tabs.setCurrentWidget(w.trans_page)
        self.assertTrue(w.slider.isVisible())
        self.assertFalse(w.connect.isVisible())
        self.assertFalse(w.trans_start.isEnabled())
        w.play.click()
        w.slider.setValue(2900)
        self.assertIn("1E.1 (1→0)", w.band_status.text())
        w.bits.cellClicked.emit(1, 7)
        self.assertEqual(w.trans_trace.currentText(), "Byte 1E • bit 1")
        self.assertEqual(w.trans_plot.rows[-1][1]["bit"], 0)
        w.slider.setValue(900)
        self.assertEqual(w.trans_plot.rows[-1][1]["bit"], 1)
        self.assertNotIn("1E.1", w.band_status.text())
        w.tabs.setCurrentIndex(0)
        self.assertTrue(w.connect.isVisible())
        self.assertTrue(w.slider.isVisible())
        w.stop.click()
        self.assertEqual(w.modulebox.currentData(), ENGINE)

    def test_drivetrain_tab(self):
        w = self.w
        steps = (
            HELLO
            + TRUCK_ID
            + selection("00 01 0b 0d 08 13 1e 1f 21")
            + [("f0", "ff09004400187d80021008"), STOP]
        )
        with ecu(steps) as port, patch("app.ports", return_value=[(port, "FTDI")]):
            w.scan()
            w.port.setCurrentIndex(1)
            w.modulebox.setCurrentIndex(w.modulebox.findData(AUTO))
            w.tabs.setCurrentWidget(w.trans_page)
            w.trans_start.click()
            self.wait_for(lambda: w.source == LIVE)
            self.assertEqual(w.module, ENGINE)
            self.assertEqual(w.live_id, 0xED)
            self.assertEqual(w.bits.item(0, 9).text(), "80")
            self.assertEqual(w.bits.item(0, 1).text(), "1")
            w.trans_trace.setCurrentIndex(8)
            self.assertEqual(w.trans_plot.rows[-1][1]["bit"], 1)
            self.assertIn("—", w.gear_label.text())
            self.wait_for(lambda: w.worker is None)
            self.assertEqual(w.bits.item(0, 9).text(), "—")

    def test_frontier_live_session(self):
        w = self.w
        with (
            ecu(HELLO + TRUCK_ID + SPEED + [("f0", "ff06004600004600"), STOP]) as port,
            patch("app.ports", return_value=[(port, "FTDI")]),
        ):
            w.scan()
            w.port.setCurrentIndex(1)
            w.connect.click()
            self.wait_for(lambda: w.source == LIVE)
            self.assertEqual(w.lights.level, 2)
            self.assertIn("4S021", w.id_result.text())
            self.assertEqual(w.rows[-1][1], {"rpm": 875, "mph": 0})
            self.assertTrue(w.cards[2].isHidden())
            self.wait_for(lambda: w.worker is None)
            self.assertIn("Timeout", w.foot.text())
            self.assertEqual(w.lights.level, 1)
            self.assertFalse(w.rows)

    def test_frontier_survey(self):
        w = self.w
        self.assertTrue(w.is_frontier())
        self.assertEqual(w.address.currentData(), 0xED)
        self.assertEqual(w.mode.currentText(), ROAD)
        with (
            ecu(HELLO + TRUCK_ID + REG_CHECK) as port,
            patch("app.ports", return_value=[(port, "Test")]),
        ):
            w.scan()
            w.port.setCurrentIndex(1)
            w.survey_button.click()
            self.wait_for(lambda: w.worker is None)
            self.assertIn("4S021", w.id_result.text())
            self.assertEqual(len(w.checked_regs), 40)
            self.assertEqual(sum(w.checked_regs.values()), 24)
            self.assertEqual(w.registers.item(2, 2).text(), "Unsupported")
            self.assertEqual(w.lights.level, 1)

    def test_find_ecu(self):
        w = self.w
        with (
            ecu([("ffffef", ""), ED] + identification()) as port,
            patch("app.ports", return_value=[(port, "Test")]),
        ):
            w.timing.setCurrentText("Paced")
            w.scan()
            w.port.setCurrentIndex(1)
            w.find_ecu.click()
            self.wait_for(lambda: w.worker is None)
            self.assertEqual(w.tabs.currentIndex(), 3)
            self.assertIn("ID ED replied", w.id_result.text())
            self.assertIn("23710-4L618", w.id_result.text())
            self.assertIn("Late / Z32", w.trace.toPlainText())
            self.assertEqual(w.lights.level, 1)
            self.assertFalse(w.rows)

    def test_find_transmission_handshake_only(self):
        w = self.w
        with (
            ecu([("ffffea", "15")]) as port,
            patch("app.ports", return_value=[(port, "Test")]),
        ):
            w.scan()
            w.port.setCurrentIndex(1)
            w.modulebox.setCurrentIndex(w.modulebox.findData(AUTO))
            self.assertEqual(w.address.currentData(), 0xEA)
            self.assertFalse(w.id_layout.isEnabled())
            w.find_ecu.click()
            self.wait_for(lambda: w.worker is None)
            self.assertIn("ID EA replied", w.id_result.text())
            self.assertNotIn("TX   D0", w.trace.toPlainText())

    def test_gui_optional_identity_failure(self):
        w = self.w
        with (
            ecu([ED, ("d0", "ee")]) as port,
            patch("app.ports", return_value=[(port, "Test")]),
        ):
            w.scan()
            w.port.setCurrentIndex(1)
            w.address.setCurrentText("ID ED")
            w.find_ecu.click()
            self.wait_for(lambda: w.worker is None)
            self.assertIn("ID ED replied", w.id_result.text())
            self.assertIn("ID read failed", w.id_result.text())
            self.assertTrue(w.connect.isEnabled())

    def test_prefill_one_ft232_never_opens_port(self):
        w = self.w
        entry = ("/dev/ttyUSB0", "FT232R USB UART - FT232R USB UART")
        with (
            patch("app.ports", return_value=[entry]) as listing,
            patch("app.Interface") as interface,
            patch("serial.Serial") as port,
        ):
            w.refresh_ports()
            self.assertEqual(w.port.currentData(), entry[0])
            self.assertEqual(w.lights.level, 1)
            listing.return_value = []
            w.scan()
            listing.return_value = [entry, ("/dev/ttyUSB1", "FT232R USB UART")]
            w.scan()
            self.assertIsNone(w.port.currentData())
            interface.assert_not_called()
            port.assert_not_called()

    def test_replace_indoor_only_on_explicit_capture(self):
        w = self.w
        lab = w.lab
        w.tabs.setCurrentWidget(lab)
        lab.source_id = "simulation"
        lab.marks = [(0, 0, {"raw13": (0,) * 10})]
        lab.refresh()
        with patch.object(w, "begin") as begin, patch("app.ports", return_value=[]):
            w.refresh_ports()
            lab.start.click()
            self.assertTrue(lab.marks)
            begin.assert_not_called()
            w.port.addItem("virtual", "virtual")
            w.port.setCurrentIndex(1)
            lab.start.click()
            begin.assert_called_once()
            self.assertFalse(lab.marks)
            self.assertIsNone(lab.source_id)

    def test_parked_review_export_and_replay(self):
        from app import DriveReview

        w = self.w
        w.tabs.setCurrentIndex(2)
        path = Path(self.tmp.name) / "parked.csv"

        def select(dialog):
            self.assertEqual(dialog.pages.currentIndex(), 3)
            self.assertIn("3 complete cycles", dialog.explanation.text())
            self.assertIn("SIMULATION", dialog.help.text())
            self.assertEqual(dialog.parked.rowCount(), 2)
            for i in range(2):
                if dialog.parked.item(i, 0).text() == "21.5":
                    dialog.parked.selectRow(i)
            dialog.export_report()
            dialog.jump_button.click()

        with (
            patch.object(DriveReview, "exec", select),
            patch("app.QFileDialog.getSaveFileName", return_value=(str(path), "")),
            patch("app.Interface", side_effect=AssertionError("No vehicle I/O")),
        ):
            w.review_session("parked")
        self.assertIn("TCC patterns", path.read_text())
        self.assertIn("Demo parked", path.read_text())
        self.assertEqual(w.trans_trace.currentText(), "Byte 21 • bit 5")
        self.assertTrue(w.paused)
        self.assertEqual(w.trans_plot.marker, 3)
        self.assertLess(w.lights.level, 2)

    def test_signal_guide(self):
        with patch("app.QDesktopServices.openUrl", return_value=True) as op:
            self.w.signal_guide()
            path = Path(op.call_args[0][0].toLocalFile())
            self.assertTrue(path.is_file())
            self.assertIn("TCC SOL/V", path.read_text())

    def test_hotplug(self):
        w = self.w
        with (
            patch("app.ports", return_value=[]) as listing,
            patch("app.Interface") as interface,
        ):
            w.refresh.click()
            self.assertEqual(w.lights.level, 0)
            listing.return_value = [("/dev/ttyUSB1", "Serial")]
            self.wait_for(lambda: w.lights.level == 1)
            self.assertEqual(w.port.currentIndex(), 0)
            w.port.setCurrentIndex(1)
            listing.return_value.append(("/dev/ttyUSB0", "Other"))
            w.scan()
            self.assertEqual(w.port.currentData(), "/dev/ttyUSB1")
            interface.assert_not_called()
            listing.return_value = []
            w.scan()
            self.assertEqual(w.lights.level, 0)
            self.assertFalse(w.usb_test.isEnabled())

    def test_usb_only(self):
        w = self.w
        master, slave = pty.openpty()
        try:
            with patch("app.ports", return_value=[(os.ttyname(slave), "Serial")]):
                w.scan()
                w.port.setCurrentIndex(1)
                w.usb_test.click()
                self.assertEqual(w.lights.caption, "USB port OK")
                self.assertEqual(w.lights.level, 1)
                self.assertFalse(select.select([master], [], [], 0.05)[0])
                self.assertIsNone(w.worker)
                w.connect.click()
                self.wait_for(lambda: w.lights.caption == "Adapter open")
                self.wait_for(lambda: w.worker is None)
                self.assertEqual(w.lights.level, 1)
                self.assertIn("No DDL1", w.foot.text())
        finally:
            os.close(master)
            os.close(slave)

    def test_unavailable(self):
        w = self.w
        with (
            patch("app.ports", return_value=[("/dev/ttyUSB9976", "Serial")]),
            patch("app.Interface", side_effect=PermissionError("Denied")),
        ):
            w.scan()
            w.port.setCurrentIndex(1)
            w.usb_test.click()
            self.assertEqual(w.lights.level, 0)
            self.assertIn("Denied", w.foot.text())
            w.connect.click()
            self.wait_for(lambda: w.worker is None)
            self.assertEqual(w.lights.level, 0)

    def test_demo_record_and_replay(self):
        w = self.w
        w.modulebox.setCurrentIndex(w.modulebox.findData(AUTO))
        self.assertIn("tcc", w.plot.keys)
        w.rec.click()
        # A timer tick just after Record can put the third sample before 100 ms.
        # Wait until 100 ms is inside the recording, away from the end clamp.
        self.wait_for(
            lambda: (
                len(list(w.history.rows(w.recording))) >= 3
                and w.rows[-1][0] - w.recstart > 0.15
            )
        )
        w.rec.click()
        run = w.index[0][0]
        w.sessions.selectRow(0)
        w.load()
        self.assertEqual(w.source, REPLAY)
        self.assertNotEqual(w.lights.level, 2)
        self.assertFalse(w.rec.isEnabled())
        w.play.click()
        w.slider.setValue(100)
        self.assertAlmostEqual(w.pos, 0.1)
        self.assertTrue(w.rows)
        path = Path(self.tmp.name) / "test.csv"
        w.history.export(run, path, PROFILES[AUTO])
        with path.open() as f:
            records = list(csv.reader(f))
        self.assertEqual(records[1][1:3], ["Demo", AUTO])
        self.assertIn("gear", w.history.stats(run))
        w.stop.click()
        self.assertFalse(w.rows)

    def test_connection_loss(self):
        w = self.w
        w.timing.setCurrentText("Paced")
        with (
            ecu(RPM + [("f0", "ff020040"), STOP]) as port,
            patch("app.ports", return_value=[]),
        ):
            w.port.addItem(port, port)
            w.port.setCurrentIndex(w.port.count() - 1)
            w.mode.setCurrentIndex(1)
            w.connect.click()
            self.wait_for(lambda: w.source == LIVE)
            self.assertEqual(w.lights.level, 2)
            self.assertEqual(w.rows[-1][1], {"rpm": 800})
            self.wait_for(lambda: w.worker is None)
            self.assertFalse(w.rows)
            self.assertEqual(w.lights.level, 0)
            self.assertIn("Timeout", w.foot.text())

    def test_read_codes(self):
        w = self.w
        w.timing.setCurrentText("Paced")
        with ecu([INIT, ("d1", "2e"), ("f0", "ff0413000803"), STOP]) as port:
            w.port.addItem(port, port)
            w.port.setCurrentIndex(w.port.count() - 1)
            w.read.click()
            self.wait_for(lambda: w.worker is None)
            self.assertIn("13 00 08 03", w.result.toPlainText())

    def test_reference(self):
        w = self.w
        w.check_sample()
        self.assertIn("excluded", w.context.text())
        w.source = LIVE
        w.rows.append(
            (monotonic(), {"mph": 0, "cool": 180, "rpm": 800, "maf": 1.5, "inj": 5})
        )
        w.check_sample()
        self.assertEqual(w.ref.item(0, 3).text(), "Within reference")
        self.assertEqual(w.ref.item(1, 3).text(), "Outside reference")


if __name__ == "__main__":
    unittest.main()
