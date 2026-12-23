"""
Make SIMULATED training data: ai/data/sim.csv (column source = sim).

One session = 15 minutes in one random grow house. Physics: humidity moves
exponentially towards a balance value, mist adds water, the fan pulls towards the
outside air. The label is the truth inside the simulator, not a threshold on the
measured values:
  tank_empty : mist has been on for >= 20 s, but no water comes out
  need_mist  : without help the humidity is below 80 % within the next 30 s
  need_vent  : without help humidity > 92 % or temperature > 30 C within 30 s
"""
import math
import os

import numpy as np

from features import PERIOD_S, WINDOW, extract, write_csv

SESSIONS = 400
STEPS = 450                       # 15 min
HORIZON_S = 30


def simulate_session(rng):
    h_bal = rng.uniform(35, 99)           # balance inside, without mist and fan
    h_out = rng.uniform(35, 90)           # outside air
    t_bal, t_out = rng.uniform(18, 36), rng.uniform(18, 32)
    tau_h, tau_t = math.exp(rng.uniform(math.log(150), math.log(1200))), rng.uniform(300, 1500)
    tau_fan = rng.uniform(40, 200)
    mist_rate = rng.uniform(5, 25) / 60   # % per second
    empty_from = rng.integers(0, STEPS) if rng.random() < 0.45 else STEPS
    noise_h, noise_t = rng.uniform(0.05, 0.3), rng.uniform(0.02, 0.1)

    h, t = rng.uniform(65, 96), rng.uniform(20, 33)
    mist = fan = False
    since = rest = 0
    H, T, M, rows = [], [], [], []
    for step in range(STEPS):
        now = step * PERIOD_S
        # small steps of the physics
        h += (h_bal - h) / tau_h * PERIOD_S + ((h_out - h) / tau_fan * PERIOD_S if fan else 0)
        t += (t_bal - t) / tau_t * PERIOD_S + ((t_out - t) / (2 * tau_fan) * PERIOD_S if fan else 0)
        has_water = step < empty_from
        if mist and has_water:
            h += mist_rate * PERIOD_S
        h = min(h, 99.5)
        H.append(h + rng.normal(0, noise_h))
        T.append(t + rng.normal(0, noise_t))
        M.append(1.0 if mist else 0.0)

        if step >= WINDOW - 1 and step % 5 == 0:        # one example every 10 s, like AI task
            h_next = h_bal + (h - h_bal) * math.exp(-HORIZON_S / tau_h)
            t_next = t_bal + (t - t_bal) * math.exp(-HORIZON_S / tau_t)
            if mist and not has_water and now - max(since, empty_from * PERIOD_S) >= 20:
                label = "tank_empty"
            elif min(h, h_next) < 80:
                label = "need_mist"
            elif max(h, h_next) > 92 or max(t, t_next) > 30:
                label = "need_vent"
            else:
                label = "normal"
            rows.append((label, extract(T[-WINDOW:], H[-WINDOW:], M[-WINDOW:])))

        # controller like the firmware; random actions show the model other cases too
        held = now - since
        if mist:
            if h >= 88 or held >= 60:
                mist, since, rest = False, now, now + 30
        elif fan:
            if (h < 88 and t < 29) or held >= 120:
                fan, since = False, now
        elif now >= rest and (h < 80 or (h < 87 and rng.random() < 0.01)):
            mist, since = True, now
        elif h > 92 or t > 30:
            if rng.random() < 0.1:
                fan, since = True, now
    return rows


def main():
    rng = np.random.default_rng(318)
    rows = [("sim", f"sim{i:03d}", label, x)
            for i in range(SESSIONS) for label, x in simulate_session(rng)]
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "sim.csv")
    write_csv(path, rows)
    counts = {}
    for r in rows:
        counts[r[2]] = counts.get(r[2], 0) + 1
    print(f"{len(rows)} SIMULATED examples from {SESSIONS} sessions: {counts}")


if __name__ == "__main__":
    main()
