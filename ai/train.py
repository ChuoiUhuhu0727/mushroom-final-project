"""
Train the 7 -> 16 -> 4 network with plain numpy.   python ai/train.py
Reads every ai/data/*.csv. Train/test split is by SESSION: neighbouring rows are
almost copies, so a random row split would give a falsely high accuracy.
Writes ai/model.npz and ai/data/report.txt.
"""
import csv
import glob
import os

import numpy as np

from features import FEATURES, LABELS

HERE = os.path.dirname(os.path.abspath(__file__))
HIDDEN, EPOCHS, BATCH, LR = 16, 60, 256, 3e-3


def load():
    X, y, source, session = [], [], [], []
    for path in sorted(glob.glob(os.path.join(HERE, "data", "*.csv"))):
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                if "label" not in r:
                    break                          # not a training file
                X.append([float(r[k]) for k in FEATURES])
                y.append(LABELS.index(r["label"]))
                source.append(r["source"])
                session.append(r["session"])
    return np.array(X), np.array(y), np.array(source), np.array(session)


def forward(p, X):
    a = np.maximum(0, X @ p["W1"] + p["b1"])
    z = a @ p["W2"] + p["b2"]
    e = np.exp(z - z.max(axis=1, keepdims=True))
    return a, e / e.sum(axis=1, keepdims=True)


def train(X, y, rng):
    p = {"W1": rng.normal(0, np.sqrt(2 / X.shape[1]), (X.shape[1], HIDDEN)), "b1": np.zeros(HIDDEN),
         "W2": rng.normal(0, np.sqrt(2 / HIDDEN), (HIDDEN, len(LABELS))), "b2": np.zeros(len(LABELS))}
    m, v = ({k: np.zeros_like(w) for k, w in p.items()} for _ in range(2))
    # rare classes count more, but only by the square root, to limit false alarms
    weight = np.sqrt(len(y) / (len(LABELS) * np.maximum(1, np.bincount(y, minlength=len(LABELS)))))
    step = 0
    for epoch in range(EPOCHS):
        lr = LR * (1 - epoch / EPOCHS) + 1e-4
        order = rng.permutation(len(y))
        for i in range(0, len(y), BATCH):
            idx = order[i:i + BATCH]
            a, prob = forward(p, X[idx])
            d2 = prob.copy()
            d2[np.arange(len(idx)), y[idx]] -= 1          # softmax + cross-entropy
            d2 *= weight[y[idx]][:, None] / len(idx)
            d1 = (d2 @ p["W2"].T) * (a > 0)
            g = {"W2": a.T @ d2, "b2": d2.sum(0), "W1": X[idx].T @ d1, "b1": d1.sum(0)}
            step += 1
            for k in p:                                   # Adam
                m[k] = 0.9 * m[k] + 0.1 * g[k]
                v[k] = 0.999 * v[k] + 0.001 * g[k] ** 2
                p[k] -= lr * (m[k] / (1 - 0.9 ** step)) / (np.sqrt(v[k] / (1 - 0.999 ** step)) + 1e-8)
    return p


def report(name, prob, y):
    pred = prob.argmax(1)
    cm = np.zeros((4, 4), int)
    np.add.at(cm, (y, pred), 1)
    out = [f"== {name}: {len(y)} examples, accuracy {np.mean(pred == y):.3f}",
           "   rows = truth, columns = prediction", " " * 12 + "".join(f"{n:>11}" for n in LABELS)]
    for i, n in enumerate(LABELS):
        out.append(f"{n:<12}" + "".join(f"{c:>11}" for c in cm[i])
                   + f"   recall {cm[i, i] / max(1, cm[i].sum()):.3f}"
                   + f"   precision {cm[i, i] / max(1, cm[:, i].sum()):.3f}")
    act = prob.max(1) >= 0.7                      # the firmware ignores weaker results
    out.append(f"   with confidence >= 0.7: {act.mean():.3f} of examples, accuracy {np.mean((pred == y)[act]):.3f}")
    return "\n".join(out)


def main():
    rng = np.random.default_rng(318)
    X, y, source, session = load()
    test = np.zeros(len(y), bool)
    for s in ("sim", "real"):
        names = np.unique(session[source == s])
        if len(names) >= 2:
            chosen = rng.choice(names, max(1, len(names) // 5), replace=False)
            test |= np.isin(session, chosen) & (source == s)
    mean, std = X[~test].mean(0), X[~test].std(0) + 1e-6
    p = train((X[~test] - mean) / std, y[~test], rng)

    lines = [f"train {np.sum(~test)} examples, test {np.sum(test)} examples, split by session"]
    for s, title in (("sim", "SIMULATED test sessions"), ("real", "REAL test sessions")):
        k = test & (source == s)
        if k.any():
            lines.append(report(title, forward(p, (X[k] - mean) / std)[1], y[k]))
        else:
            lines.append(f"== {title}: NO DATA YET. The accuracy on the real grow house is unknown.")
    # honest comparison: the simple threshold rule, which sees only the current values
    k = test & (source == "sim")
    rule = np.where(X[k, 0] < 80, 1, np.where((X[k, 0] > 92) | (X[k, 3] > 30), 2, 0))
    lines.append(f"== if-else on current values, same simulated test: accuracy {np.mean(rule == y[k]):.3f}, "
                 f"tank_empty recall {np.mean(rule[y[k] == 3] == 3):.3f}")
    text = "\n".join(lines)
    print(text)
    with open(os.path.join(HERE, "data", "report.txt"), "w") as f:
        f.write(text + "\n")
    np.savez(os.path.join(HERE, "model.npz"), mean=mean, std=std,
             data=" + ".join(sorted(set(source[~test]))), **p)


if __name__ == "__main__":
    main()
