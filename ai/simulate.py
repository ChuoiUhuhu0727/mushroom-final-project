"""
Make SIMULATED training data: ai/data/sim.csv (column source = sim).

One session = 15 minutes in one random grow house. Physics: humidity moves
exponentially towards a balance value, mist adds water, the fan and an open door pull
towards the outside air. The DHT20 follows the real air with a delay.

The label is the truth inside the simulator (the real air, without sensor noise or
delay). The rules come from the three situations in our project idea:
  tank_empty : mist is on for >= 20 s but the air did not get more humid in the last
               20 s: the tank is empty, or the door is open
  need_mist  : at its present speed, without help, the humidity is below 80 % within
               60 s: a fast drop starts the mist earlier than a slow one
  need_vent  : above 90 % for the whole last minute, or without help above 92 % or
               30 C within 30 s
"""
import math
import os

import numpy as np

from features import PERIOD_S, WINDOW, extract, write_csv

SESSIONS = 900
STEPS = 450                       # 15 min
MIST_AHEAD_S, VENT_AHEAD_S = 60, 30
EFFECT_STEPS = 20 // PERIOD_S     # misting is judged over the last 20 s
MIN_EFFECT = 0.5                  # % humidity gained in that time


def simulate_session(rng):
    # balance inside, without mist and fan; more sessions near the upper limit
    h_bal = rng.uniform(86, 97) if rng.random() < 0.25 else rng.uniform(35, 99)
    h_out = rng.uniform(35, 90)           # outside air
    t_bal, t_out = rng.uniform(18, 36), rng.uniform(18, 32)
    tau_h, tau_t = math.exp(rng.uniform(math.log(100), math.log(1200))), rng.uniform(300, 1500)
    tau_fan, tau_door = rng.uniform(40, 200), rng.uniform(30, 120)
    tau_sensor = rng.uniform(3, 12)       # the DHT20 is slower than the air
    mist_rate = rng.uniform(8, 30) / 60   # % per second
    empty_from = rng.integers(0, STEPS) if rng.random() < 0.5 else STEPS
    door_from = rng.integers(0, STEPS) if rng.random() < 0.5 else STEPS
    door_to = door_from + rng.integers(30, 150)
    noise_h, noise_t = rng.uniform(0.03, 0.2), rng.uniform(0.02, 0.1)

    h, t = rng.uniform(65, 96), rng.uniform(20, 33)
    seen_h = h
    mist = fan = False
    since = rest = 0
    air, H, T, M, rows = [], [], [], [], []
    for step in range(STEPS):
        now = step * PERIOD_S
        pull = (1 / tau_fan if fan else 0) + (1 / tau_door if door_from <= step < door_to else 0)
        h += ((h_bal - h) / tau_h + (h_out - h) * pull) * PERIOD_S
        t += ((t_bal - t) / tau_t + (t_out - t) * pull / 2) * PERIOD_S
        if mist and step < empty_from:
            h += mist_rate * PERIOD_S
        h = min(h, 99.5)
        seen_h += (h - seen_h) * (1 - math.exp(-PERIOD_S / tau_sensor))
        air.append(h)
        H.append(seen_h + rng.normal(0, noise_h))
        T.append(t + rng.normal(0, noise_t))
        M.append(1.0 if mist else 0.0)

        if step >= WINDOW - 1 and step % 5 == 0:        # one example every 10 s, like AI task
            rate = 1 / tau_h + pull                     # where the air goes without help
            goal = (h_bal / tau_h + h_out * pull) / rate
            h_mist = h + (goal - h) * rate * MIST_AHEAD_S         # straight line
            h_vent = goal + (h - goal) * math.exp(-VENT_AHEAD_S * rate)
            t_vent = t_bal + (t - t_bal) * math.exp(-VENT_AHEAD_S / tau_t)
            if all(M[-EFFECT_STEPS - 1:]) and h - air[-EFFECT_STEPS - 1] < MIN_EFFECT:
                label = "tank_empty"
            elif min(h, h_mist) < 80:
                label = "need_mist"
            elif min(air[-WINDOW:]) > 90 or max(h, h_vent) > 92 or max(t, t_vent) > 30:
                label = "need_vent"
            else:
                label = "normal"
            rows.append((label, extract(T[-WINDOW:], H[-WINDOW:], M[-WINDOW:])))

        # controller like the firmware; random actions show the model other cases too
        held = now - since
        if mist:
            if seen_h >= 88 or held >= 60:
                mist, since, rest = False, now, now + 30
        elif fan:
            if (seen_h < 88 and t < 29) or held >= 120:
                fan, since = False, now
        elif now >= rest and (seen_h < 80 or (seen_h < 87 and rng.random() < 0.01)):
            mist, since = True, now
        elif (seen_h > 90 or t > 30) and rng.random() < 0.03:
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
