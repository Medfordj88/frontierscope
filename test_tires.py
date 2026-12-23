import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtCore import QSettings
from tires import Correction, Tire, STOCK


class Tires(unittest.TestCase):
    def test_sidewall(self):
        stock = Tire.parse("P215/65R15")
        self.assertEqual(stock.mm, 660.5)
        for size in ("2057015", "205/70 R15", "205/70r15", "P205/70R15"):
            self.assertEqual(Tire.parse(size), Tire("205/70R15", 668))
        self.assertEqual(Tire.parse("LT265/75R16").mm, 803.9)
        self.assertAlmostEqual(Tire.parse("31 × 10.50 R15LT").mm, 787.4)

    def test_bad_inputs(self):
        for value in (
            "",
            "205",
            "15",
            "205/0R15",
            "20570",
            "205/70R99",
            "31x0R15",
            "15x10R16",
            "nan",
            "205;70;15",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Tire.parse(value)

    def test_correction_is_display_only(self):
        orig = Tire.parse(STOCK)
        other = Tire.parse("2057015")
        c = Correction(orig, other, True)
        data = {"mph": 60}
        self.assertAlmostEqual(c.display(data)["tire_mph"], 60.68130204390613)
        self.assertEqual(data, {"mph": 60})
        self.assertEqual(c.display({"mph": 0})["tire_mph"], 0)
        self.assertEqual(c.display({}), {})
        self.assertEqual(Correction(orig, orig, True).ratio, 1)
        self.assertAlmostEqual(Correction(other, orig, True).ratio, 1 / c.ratio)
        self.assertIs(Correction(orig, other, False).display(data), data)

    def test_store_and_restore(self):
        with TemporaryDirectory() as folder:
            path = str(Path(folder) / "display.ini")
            s = QSettings(path, QSettings.IniFormat)
            self.assertFalse(Correction.load(s).enabled)
            for enabled in (True, False):
                c = Correction(
                    Tire.parse("235/75R15"), Tire.parse("31x10.5R15"), enabled
                )
                c.save(s)
                self.assertEqual(
                    Correction.load(QSettings(path, QSettings.IniFormat)), c
                )
            s.setValue("tires/enabled", "on")
            s.setValue("tires/current", "oops")
            self.assertFalse(Correction.load(s).enabled)
