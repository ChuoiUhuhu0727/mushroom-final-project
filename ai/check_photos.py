"""
How often is the photo AI (pi/vision.py) right?
Run:  python ai/check_photos.py <folder with mushroom photos> <folder with other photos>
"""
import glob
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pi"))
from vision import MushroomDetector

detector, times = MushroomDetector(), []
for folder, want in ((sys.argv[1], True), (sys.argv[2], False)):
    files, right = sorted(glob.glob(os.path.join(folder, "*.jpg"))), 0
    for f in files:
        with open(f, "rb") as fh:
            r = detector.check(fh.read())
        times.append(r["ms"])
        right += r["mushroom"] == want
        if r["mushroom"] != want:
            print(f"  wrong: {os.path.basename(f)}, score {r['score']:.2f}")
    print(f"{'mushroom' if want else 'other'} photos: {right} of {len(files)} right")
print(f"time per photo: {sorted(times)[len(times) // 2]} ms (median, this computer)")
