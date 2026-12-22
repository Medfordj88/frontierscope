import csv
import json
import sqlite3
from datetime import datetime


class History:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY,stamp TEXT,source TEXT,module TEXT,note TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS samples(run INTEGER,t REAL,payload TEXT);
        CREATE INDEX IF NOT EXISTS byrun ON samples(run,t);
        """)

    def start(self, source, module):
        with self.db:
            return self.db.execute(
                "INSERT INTO runs(stamp,source,module) VALUES(?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), source, module),
            ).lastrowid

    def add(self, run, t, d):
        self.db.execute("INSERT INTO samples VALUES(?,?,?)", (run, t, json.dumps(d)))

    def save(self):
        self.db.commit()

    def note(self, run, note):
        with self.db:
            self.db.execute("UPDATE runs SET note=? WHERE id=?", (note, run))

    def runs(self):
        return self.db.execute("""SELECT id, stamp, source, module, max(t),count(*),note
          FROM runs JOIN samples ON run=id GROUP BY id ORDER BY id DESC""").fetchall()

    def rows(self, run, start=0, end=1e12):
        for t, d in self.db.execute(
            "SELECT t,payload FROM samples WHERE run=? AND t BETWEEN ? AND ? ORDER BY t",
            (run, start, end),
        ):
            yield t, json.loads(d)

    def export(self, run, path, profile):
        source, module = self.db.execute(
            "SELECT source,module FROM runs WHERE id=?", (run,)
        ).fetchone()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(
                ["session", "source", "module", "seconds"]
                + [f"{ch.label} [{ch.unit}]" for ch in profile.values()]
            )
            for t, d in self.rows(run):
                w.writerow(
                    [run, source, module, round(t, 4)] + [d.get(k, "") for k in profile]
                )

    def stats(self, run):
        result = {}
        for _, d in self.rows(run):
            for k, x in d.items():
                lo, hi, total, n = result.get(k, (x, x, 0, 0))
                result[k] = (min(lo, x), max(hi, x), total + x, n + 1)
        return {k: (lo, total / n, hi) for k, (lo, hi, total, n) in result.items()}
