"""Window -> 7 features. MUST stay identical to extractFeatures() in esp32/include/ai_core.h."""
import numpy as np

PERIOD_S = 2                      # one sample every 2 s
WINDOW = 30                       # 30 samples = the last 60 s
LABELS = ["normal", "need_mist", "need_vent", "tank_empty"]
FEATURES = ["h", "h_mean", "h_slope", "t", "t_slope", "mist_ratio", "dh_since_mist"]


def slope_per_min(y):
    """Least-squares slope, less sensitive to noise than (last - first)."""
    x = (np.arange(WINDOW) - (WINDOW - 1) / 2) * (PERIOD_S / 60)
    return float(x @ y / (x @ x))


def extract(t, h, mist):
    """t, h, mist: the last 30 samples, oldest first."""
    t, h, mist = (np.asarray(a, dtype=float) for a in (t, h, mist))
    dh = 0.0
    if mist[-1]:                  # misting now: humidity change since it started
        i = WINDOW - 1
        while i > 0 and mist[i - 1]:
            i -= 1
        dh = h[-1] - h[i]
    return [h[-1], h.mean(), slope_per_min(h), t[-1], slope_per_min(t), mist.mean(), dh]


def write_csv(path, rows):
    """rows: (source, session, label name, features)"""
    import csv
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "session", "label"] + FEATURES)
        for source, session, label, x in rows:
            w.writerow([source, session, label] + [f"{v:.4f}" for v in x])
