"""
Turn REAL telemetry from the gateway database into training data (source = real).

  python ai/from_db.py pi/greenhouse.db --session day1
  python ai/from_db.py pi/greenhouse.db --session empty1 --start "2026-12-24 14:00" --end "2026-12-24 14:20" --empty

One session = one continuous recording. Give each recording its own name.
--empty : misting could not work during this recording: you removed the water, or you
          opened the door. Labels follow the same rules as simulate.py, but use what the
          humidity really did in the next minute.
Never use it on data from fake_esp32.py: that is not real data.
"""
import argparse
import os
import sqlite3
import time

from features import PERIOD_S, WINDOW, extract, write_csv

p = argparse.ArgumentParser()
p.add_argument("db")
p.add_argument("--session", required=True)
p.add_argument("--start")
p.add_argument("--end")
p.add_argument("--empty", action="store_true")
a = p.parse_args()


def ts(text, default):
    return time.mktime(time.strptime(text, "%Y-%m-%d %H:%M")) if text else default


db = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
data = db.execute("SELECT ts,t,h,mist FROM telemetry WHERE ts BETWEEN ? AND ? "
                  "AND t IS NOT NULL AND h IS NOT NULL ORDER BY ts",
                  (ts(a.start, 0), ts(a.end, 1e12))).fetchall()
rows = []
ahead, vent = 60 // PERIOD_S, 30 // PERIOD_S
for i in range(WINDOW - 1, len(data) - ahead, 5):
    part = data[i - WINDOW + 1:i + ahead + 1]
    if part[-1][0] - part[0][0] > (len(part) - 1) * PERIOD_S * 1.25:
        continue                                  # a gap in the recording
    win, future = part[:WINDOW], part[WINDOW:]
    mist = [r[3] for r in win]
    if a.empty and all(mist[-10:]):
        label = "tank_empty"
    elif min(r[2] for r in [win[-1]] + future) < 80:
        label = "need_mist"
    elif (min(r[2] for r in win) > 90 or max(r[2] for r in [win[-1]] + future[:vent]) > 92
          or max(r[1] for r in [win[-1]] + future[:vent]) > 30):
        label = "need_vent"
    else:
        label = "normal"
    rows.append(("real", a.session, label, extract([r[1] for r in win], [r[2] for r in win], mist)))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", f"real_{a.session}.csv")
write_csv(out, rows)
print(f"{len(rows)} real examples -> {out}")
