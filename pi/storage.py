"""SQLite storage. Only logger_task writes; the web server and analytics read."""
import sqlite3
import time

COLUMNS = ("seq", "up", "t", "h", "tank", "state", "mode", "mist", "fan",
           "ai", "conf", "fault")

SCHEMA = """
CREATE TABLE IF NOT EXISTS telemetry (
    id INTEGER PRIMARY KEY, ts REAL NOT NULL,
    seq INTEGER, up INTEGER, t REAL, h REAL, tank REAL, state TEXT, mode TEXT,
    mist INTEGER, fan INTEGER, ai TEXT, conf REAL, fault TEXT);
CREATE INDEX IF NOT EXISTS telemetry_ts ON telemetry(ts);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, ts REAL NOT NULL, type TEXT NOT NULL, text TEXT NOT NULL);
"""


class Storage:
    def __init__(self, path):
        self.path = path
        with self._open() as db:
            db.execute("PRAGMA journal_mode=WAL")   # readers do not block the writer
            db.executescript(SCHEMA)
        db.close()
        self._writer = None

    def _open(self):
        return sqlite3.connect(self.path, timeout=5)

    # ---- writing: call from logger_task only ----
    def _write(self, sql, values):
        if self._writer is None:                    # opened by the thread that uses it
            self._writer = self._open()
        with self._writer:                          # commit, or roll back on error
            self._writer.execute(sql, values)

    def add_telemetry(self, ts, msg):
        marks = ",".join("?" * (len(COLUMNS) + 1))
        self._write(f"INSERT INTO telemetry (ts,{','.join(COLUMNS)}) VALUES ({marks})",
                    [ts] + [msg.get(c) for c in COLUMNS])

    def add_event(self, ts, kind, text):
        self._write("INSERT INTO events (ts,type,text) VALUES (?,?,?)", (ts, kind, text))

    # ---- reading: every call uses its own connection, safe from any thread ----
    def _read(self, sql, values=()):
        db = self._open()
        try:
            return db.execute(sql, values).fetchall()
        finally:
            db.close()

    def count(self):
        return self._read("SELECT COUNT(*) FROM telemetry")[0][0]

    def history(self, minutes, max_points=600):
        """Averages over equal time slots, so a long history stays small."""
        slot = max(1.0, minutes * 60 / max_points)
        rows = self._read(
            "SELECT MAX(ts), AVG(t), AVG(h), AVG(tank), MAX(mist), MAX(fan) FROM telemetry "
            "WHERE ts >= ? GROUP BY CAST(ts / ? AS INTEGER) ORDER BY 1",
            (time.time() - minutes * 60, slot))
        return [{"ts": r[0], "t": r[1], "h": r[2], "tank": r[3], "mist": r[4], "fan": r[5]}
                for r in rows]

    def stats(self, seconds=3600):
        r = self._read("SELECT COUNT(*),MIN(t),MAX(t),AVG(t),MIN(h),MAX(h),AVG(h) "
                       "FROM telemetry WHERE ts >= ?", (time.time() - seconds,))[0]
        return {"samples": r[0], "t": {"min": r[1], "max": r[2], "avg": r[3]},
                "h": {"min": r[4], "max": r[5], "avg": r[6]}}

    def last_mistings(self, limit=100):
        rows = self._read("SELECT ts FROM events WHERE type='misting' "
                          "ORDER BY id DESC LIMIT ?", (limit,))
        return [r[0] for r in reversed(rows)]
