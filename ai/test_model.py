"""
Compile the board code to WebAssembly and test it on the laptop
(needs: pip install ziglang, and Node.js to run the .wasm file).
  1. the state machine rules (esp32/include/fsm.h)
  2. the same 60 s windows must give the same features and AI result in C++ and Python
Run:  python ai/test_model.py
"""
import os
import subprocess
import sys
import tempfile

import numpy as np

from features import WINDOW, extract
from train import forward

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
rng = np.random.default_rng(1)

# random windows: realistic slopes, noise and mist patterns, plus extreme values
windows = []
for i in range(1000):
    k = np.arange(WINDOW)
    wide = i % 10 == 0
    h = rng.uniform(0 if wide else 50, 100) + rng.normal(0, 0.15) * k + rng.normal(0, 0.2, WINDOW)
    t = rng.uniform(-10 if wide else 15, 60 if wide else 36) + rng.normal(0, 0.02) * k + rng.normal(0, 0.05, WINDOW)
    on, off = sorted(rng.integers(0, WINDOW + 1, 2))
    mist = ((k >= on) & (k < off)).astype(float) if i % 3 else (k >= on).astype(float)
    windows.append((t, h, mist))

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    host = os.path.join(ROOT, "esp32", "test_host")
    wasm = os.path.join(d, "test_core.wasm")
    subprocess.run([sys.executable, "-m", "ziglang", "c++", "-target", "wasm32-wasi",
                    "-std=c++17", "-O1", "-Wall", "-o", wasm,
                    os.path.join(host, "test_core.cpp")], check=True)
    run = ["node", "--no-warnings", os.path.join(host, "run_wasm.mjs"), wasm]
    fsm = subprocess.run(run + ["fsm"])
    text = "\n".join(" ".join(f"{v:.9g}" for row in zip(*w) for v in row) for w in windows)
    out = subprocess.run(run + ["ai"], input=text, capture_output=True, text=True, check=True).stdout

cpp = np.array([[float(v) for v in line.split()] for line in out.splitlines()])
m = np.load(os.path.join(ROOT, "ai", "model.npz"))
X = np.array([extract(*w) for w in windows])
prob = forward(m, (X - m["mean"]) / m["std"])[1]
assert cpp.shape == (len(windows), 12), cpp.shape
ex, ep = np.abs(cpp[:, :7] - X).max(), np.abs(cpp[:, 7:11] - prob).max()
same = np.mean(cpp[:, 11] == prob.argmax(1))
print(f"AI: {len(windows)} windows, largest feature difference {ex:.2g}, "
      f"largest probability difference {ep:.2g}, same class {same:.1%}")
print("classes seen:", np.bincount(prob.argmax(1), minlength=4))
ok = fsm.returncode == 0 and ex < 1e-2 and ep < 1e-2 and same > 0.998
print("PASS" if ok else "FAIL")
sys.exit(not ok)
