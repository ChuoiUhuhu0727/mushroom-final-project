"""
SIMULATION on a laptop: what happens when a wire is pulled out?
  1. replay two REAL board recordings through the firmware code and compare every
     AI answer and state change with what the board logged (is the simulation right?)
  2. the DHT20 is unplugged while misting, then plugged in again
  3. the mist maker is unplugged before a misting (the humidity follows a simple made-up model)
Needs: pip install ziglang, and Node.js.   Run: python tools/sim_unplug.py
Writes evidence/simulated/dht20_unplugged.txt
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
HOST = os.path.join(ROOT, "esp32", "test_host")
SENSOR = re.compile(r"\[(\d+)\] \[Sensor\] t=([\d.]+) h=([\d.]+) tank=(\d+)%")
AI = re.compile(r"\[(\d+)\] \[AI\] (\w+) conf=([\d.]+)")
checked = []                              # one True or False per comparison
CONTROL = re.compile(r"\[(\d+)\] \[Control\] (\w+) -> (\w+) \((.*?)\)")


def read(*names):
    return "\n".join(open(os.path.join(ROOT, "evidence", n), encoding="utf8").read() for n in names)


def readings(text, start, end):
    """Sensor lines of a recording. Readings missing in the recording are filled in on a straight line."""
    seen = {int(m[1]) // 100 * 100: (float(m[2]), float(m[3]), int(m[4])) for m in SENSOR.finditer(text)
            if start <= int(m[1]) <= end}
    times, rows, filled = sorted(seen), [], 0
    for a, b in zip(times, times[1:] + [None]):
        rows.append((a, 1, *seen[a]))
        if b:
            n = round((b - a) / 2000)
            for i in range(1, n):
                h = seen[a][1] + (seen[b][1] - seen[a][1]) * i / n
                rows.append((a + 2000 * i, 1, seen[a][0], round(h, 2), seen[a][2]))
                filled += 1
    return rows, filled


def boot_reading(rows):
    """The recording of 24 Dec starts at 2.3 s; the board had already read once at 0.3 s. Two things in the
    recording show it: the 60 s limit came at 60.3 s, and mist=0.97 (29 of 30 samples) at 58.3 s."""
    return [(300, *rows[0][1:])] + rows


def compare(text, out, rows):
    """Every AI answer and state change on the board must appear in the simulation."""
    start, end, good = rows[0][0], rows[-1][0], True
    full = start + 29 * 2000              # before this the AI window holds readings from before the recording
    sim = {int(m[1]) // 100: m.groups()[1:] for m in AI.finditer(out)}
    for m in {m[1]: m for m in AI.finditer(text)}.values():    # the two files of 23 Dec overlap
        if full <= int(m[1]) <= end + 99:
            s = sim.get(int(m[1]) // 100)
            same = bool(s) and s[0] == m[2]
            good &= same
            checked.append(same)
            print(f"  {'same' if same else 'DIFFERENT'}  {int(m[1]) / 1000:6.1f} s  AI board {m[2]} {m[3]}, simulation {s}")
    states = [(int(m[1]), m.groups()[1:]) for m in CONTROL.finditer(out)]
    for ms, change in dict.fromkeys((int(m[1]), m.groups()[1:]) for m in CONTROL.finditer(text)):
        if start <= ms <= end + 99:
            near = [t for t, c in states if c == change and abs(t - ms) <= 600]
            good &= bool(near)
            checked.append(bool(near))
            print(f"  {'same' if near else 'DIFFERENT'}  {ms / 1000:6.1f} s  {change[0]} -> {change[1]} ({change[2]}), "
                  f"simulation at {near[0] / 1000 if near else None} s")
    return good


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        wasm = os.path.join(d, "sim.wasm")
        subprocess.run([sys.executable, "-m", "ziglang", "c++", "-target", "wasm32-wasi", "-std=c++17",
                        "-O1", "-Wall", "-o", wasm, os.path.join(HOST, "sim_unplug.cpp")], check=True)

        def run(rows, last_ai=0):
            text = "\n".join(" ".join(map(str, r)) for r in rows)
            return subprocess.run(["node", "--no-warnings", os.path.join(HOST, "run_wasm.mjs"), wasm, str(last_ai)],
                                  input=text, capture_output=True, text=True, check=True).stdout

        # ---- 1. replay ----
        ok = True
        day2 = read("2026-12-24_reassembled_check.txt")
        day2 = day2[day2.index("# restarted, full"):]
        runs = [("23 Dec", read("2026-12-23_tank_calibration.txt", "2026-12-23_ai_tank_empty_no_mist.txt"),
                 580000, 737000, 578300), ("24 Dec", day2, 2000, 129000, 0)]
        for title, text, start, end, last_ai in runs:
            rows, filled = readings(text, start, end)
            if title == "24 Dec":
                rows = boot_reading(rows)
            print(f"\nReplay of {title}: {len(rows)} readings, {filled} missing in the middle and filled in")
            ok &= compare(text, run(rows, last_ai), rows)
        print(f"\nREPLAY: {sum(checked)} of {len(checked)} answers and state changes are the same as on the board")

        # ---- 2. DHT20 unplugged ----
        good = boot_reading(readings(day2, 2000, 60000)[0])
        cut, back = 20000, 40000

        def unplug(until):
            return [r if not cut < r[0] < until else (r[0], 0, 0, 0, r[4]) for r in good]

        rows = unplug(back)
        out = run(rows)
        print("\n" + out)
        for fails in (1, 2, 3):
            print(f"{fails} failed reads in a row -> FAULT: {'(sensor)' in run(unplug(cut + 2000 * fails))}")

        # ---- 3. mist maker unplugged just before misting starts, water still in the cup ----
        print("\nMist maker unplugged, seconds from the start of misting to FAULT:")
        for fall in ("0", "0.01", "0.05", "0.2"):
            sec = subprocess.run(["node", "--no-warnings", os.path.join(HOST, "run_wasm.mjs"), wasm, "loop", fall],
                                 capture_output=True, text=True, check=True).stdout
            print(f"  humidity falls {fall} %/s: {sec} s")

        folder = os.path.join(ROOT, "evidence", "simulated")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "dht20_unplugged.txt"), "w", encoding="utf8", newline="\n") as fh:
            fh.write("# SIMULATED on a laptop by tools/sim_unplug.py. NOT a board recording.\n"
                     "# Code: the real fsm.h, ai_core.h and model.h of the firmware.\n"
                     "# Readings: real ones from 2026-12-24_reassembled_check.txt; those between 20 s and 40 s\n"
                     "# were replaced by failed reads, as if the DHT20 was unplugged and plugged in again.\n" + out)
    sys.exit(not ok)


if __name__ == "__main__":
    main()
