"""Run from the project folder:  python -m unittest discover -s pi/tests -v"""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gateway import parse_telemetry
from predictor import find_period, predict_next
from storage import Storage
from web import check_command


def times(intervals, start=1000.0):
    out = [start]
    for x in intervals:
        out.append(out[-1] + x)
    return out


class Predictor(unittest.TestCase):
    def test_period_3(self):
        intervals = [5, 5, 40] * 4
        self.assertEqual(find_period(intervals)[0], 3)
        ts = times(intervals)
        self.assertAlmostEqual(predict_next(ts)[0], ts[-1] + 5)

    def test_long_gap_is_predicted(self):
        ts = times([5, 5, 40] * 3 + [5, 5])
        self.assertAlmostEqual(predict_next(ts)[0], ts[-1] + 40)

    def test_regular_with_jitter(self):
        ts = times([120, 123, 118, 121, 119, 122])
        when, method = predict_next(ts)
        self.assertEqual(method, "period of 1 intervals")
        self.assertAlmostEqual(when - ts[-1], 120, delta=5)

    def test_no_pattern(self):
        self.assertEqual(predict_next(times([10, 200, 45, 90, 300]))[1], "moving average")


class Contract(unittest.TestCase):
    def test_good(self):
        self.assertEqual(parse_telemetry(b'{"t":28.4,"h":86,"tank":62,"state":"IDLE"}')["h"], 86)
        self.assertIsNone(parse_telemetry(b'{"t":null,"h":null,"tank":5,"state":"FAULT"}')["t"])

    def test_bad(self):
        for p in (b"", b"abc", b"\xff\xfe", b"[1]", b'{"t":1}', b'{"t":"28","state":"IDLE"}',
                  b'{"h":NaN,"state":"IDLE"}', b'{"state":"IDLE","ai":[1]}'):
            with self.assertRaises(ValueError, msg=p):
                parse_telemetry(p)

    def test_commands(self):
        for c in ({"cmd": "mist", "val": 1}, {"cmd": "fan", "val": 100},
                  {"cmd": "mode", "val": "MANUAL"}, {"cmd": "reset"}):
            self.assertEqual(check_command(c), c)
        for c in (None, [], {}, {"cmd": "mist", "val": 2}, {"cmd": "mist", "val": True},
                  {"cmd": "fan", "val": 101}, {"cmd": "fan", "val": "50"},
                  {"cmd": "mode", "val": "auto"}, {"cmd": "explode"}):
            with self.assertRaises(ValueError, msg=c):
                check_command(c)


class Database(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            s = Storage(os.path.join(d, "x.db"))
            now = time.time()
            for i, h in enumerate((80, None, 90)):
                s.add_telemetry(now - 10 + 4 * i, {"t": 25, "h": h, "state": "IDLE"})
            s.add_event(now, "misting", "start")
            self.assertEqual(s.count(), 3)
            self.assertEqual(s.stats()["h"], {"min": 80, "max": 90, "avg": 85})
            self.assertEqual(len(s.history(10)), 3)      # 1 s slots: samples stay separate
            self.assertLess(len(s.history(24 * 60)), 3)  # 144 s slots: samples are averaged
            self.assertEqual(s.last_mistings(), [now])
            s._writer.close()


if __name__ == "__main__":
    unittest.main()
