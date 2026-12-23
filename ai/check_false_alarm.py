"""
How often would the AI stop the system by mistake?  (SIMULATED sessions, new random seed)
FAULT needs "tank_empty" with confidence >= 0.7 twice in a row while misting.
Run:  python ai/check_false_alarm.py
"""
import os

import numpy as np

from features import LABELS
from simulate import simulate_session
from train import forward

m = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "model.npz"))
rng = np.random.default_rng(2026)
full = false = empty = found = 0
for _ in range(300):
    rows = simulate_session(rng)
    prob = forward(m, (np.array([x for _, x in rows]) - m["mean"]) / m["std"])[1]
    says = (prob.argmax(1) == LABELS.index("tank_empty")) & (prob.max(1) >= 0.7)
    says &= np.array([x[6] != 0 for _, x in rows])          # dh is not 0 only while misting
    alarm = np.flatnonzero(says[1:] & says[:-1]) + 1
    truth = np.array([label == "tank_empty" for label, _ in rows])
    if truth.any():                                         # two truth rows in a row are needed
        if (truth[1:] & truth[:-1]).any():
            empty += 1
            found += bool(len(alarm) and (alarm >= np.flatnonzero(truth)[0] - 1).any())
    else:
        full += 1
        false += bool(len(alarm))
print(f"misting works:         {false} of {full} sessions (15 min each) had a false FAULT")
print(f"empty tank, open door: {found} of {empty} sessions were detected")
