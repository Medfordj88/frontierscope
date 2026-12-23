import tempfile
import unittest
from io import StringIO
from pathlib import Path

from consult import PROFILES, ENGINE
from history import History
from review import analyze, demo_rows, demo_run, import_csv, read_engine
from drivetrain import expected_rpm

HEADER = "session,source,module,seconds,Engine speed [rpm],Road speed [mph],Register 13 [raw]\n"
START = "1,DDL1,Engine,0,850,0,\n"


class Import(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "engine.csv"
        self.h = History(":memory:")
        self.addCleanup(self.h.db.close)

    def test_legacy_import_missing_and_duplicate(self):
        self.path.write_text(
            HEADER + START + "1,DDL1,Engine,0.1,862.5,0,0\n", encoding="utf-8-sig"
        )
        run, fresh = import_csv(self.h, self.path)
        self.assertTrue(fresh)
        self.assertEqual(import_csv(self.h, self.path), (run, False))
        self.assertEqual(len(self.h.runs()), 1)
        rows = list(self.h.rows(run))
        self.assertNotIn("raw13", rows[0][1])
        self.assertEqual(rows[1][1]["raw13"], 0)
        self.assertEqual(analyze(rows).channels()[-1][-1], 1)

    def test_bad_rows_rollback(self):
        for row in [
            "1,DDL1,Engine,0.05,850,0,256",
            "2,DDL1,Engine,2,850,0,0",
            "1,Demo,Engine,2,850,0,0",
            "1,DDL1,Engine,2,nan,0,0",
            "1,DDL1,Engine,2,800,0,1.5",
            "1,DDL1,Engine,2,800,0,",
            "1,DDL1,Engine,inf,850,0,0",
            "1,DDL1,Engine,9999999,850,0,0",
            "1,DDL1,Engine,2,,,",
            "1,DDL1,Transmission,4,700,1,0",
        ]:
            self.path.write_text(HEADER + START + "1,DDL1,Engine,3,850,0,2\n" + row)
            with self.subTest(row=row), self.assertRaises(ValueError):
                import_csv(self.h, self.path)
            self.assertEqual(
                self.h.db.execute("SELECT count(*) FROM runs").fetchone()[0], 0
            )
            self.assertEqual(
                self.h.db.execute("SELECT count(*) FROM samples").fetchone()[0], 0
            )

    def test_invalid_schema(self):
        for file in [
            "",
            HEADER,
            HEADER.replace("Register 13 [raw]", "Road speed [mph]") + START,
            HEADER.replace("mph", "km/h") + START,
            HEADER + START.replace("Engine,0", "Engine,1"),
        ]:
            with self.assertRaises(ValueError):
                list(read_engine(StringIO(file)))

    def test_demo_reimport(self):
        run = demo_run(self.h)
        self.assertEqual(run, demo_run(self.h))
        self.h.export(run, self.path, PROFILES[ENGINE])
        imported, _ = import_csv(self.h, self.path)
        self.assertIn("Demo", self.h.runs()[0][2])
        self.assertEqual(list(self.h.rows(run)), list(self.h.rows(imported)))


class Drive(unittest.TestCase):
    def test_demo_events(self):
        r = analyze(demo_rows())
        self.assertEqual([e.direction for e in r.events], ["Toward", "Away"] * 2)
        self.assertEqual(r.rankings(), [["21.2", 4, 4, 4, 0]])
        for e, t in zip(r.events, [5.25, 11.75, 19.25, 25.75]):
            self.assertAlmostEqual(e.time, t, delta=0.1)
            self.assertEqual(e.reference, "OD")

    def test_missing_and_chattering_bits(self):
        def samples():
            for i, (t, d) in enumerate(demo_rows()):
                d["raw13"] = 255 - d["raw21"]
                d["raw1e"] = d["raw21"] + (i % 2)
                del d["raw21"]
                yield t, d

        r = analyze(samples())
        self.assertEqual(r.rankings(), [["13.2", 4, 4, 0, 4], ["1E.2", 4, 4, 4, 0]])

    def test_idle_and_missing_channels(self):
        r = analyze((t, dict(d, mph=0)) for t, d in demo_rows())
        self.assertFalse(r.events)
        self.assertIn("Stationary", r.explanation())
        r = analyze([(0, {"rpm": 800, "mph": 45})])
        self.assertIn("Throttle", r.explanation())

    def test_step_across_gap(self):
        r = analyze((t, d) for t, d in demo_rows() if t < 5 or 5.5 <= t < 10)
        self.assertEqual(r.gaps, 1)
        self.assertFalse(r.events)
        self.assertAlmostEqual(r.longest, 0.55)

    def test_changes_in_load_or_data(self):
        for edit in (dict(mph=54), dict(tps=1.23), dict(cool=155), dict(rpm=0)):
            with self.subTest(edit=edit):
                self.assertFalse(
                    analyze(
                        (t, dict(d, **edit) if 5 <= t <= 5.5 else d)
                        for t, d in demo_rows()
                        if t < 10
                    ).events
                )

    def test_third_gear_and_large_shift(self):
        third = expected_rpm(50, 1)
        r = analyze(
            (t, dict(d, rpm=third + (300 if t < 5 else 0)))
            for t, d in demo_rows()
            if t < 10
        )
        self.assertEqual([e.reference for e in r.events], ["3rd"])
        r = analyze(
            (t, dict(d, rpm=third if t < 5 else third * 0.694))
            for t, d in demo_rows()
            if t < 10
        )
        self.assertFalse(r.events)
