"""
End-to-end test: broker + gateway.py + fake_esp32.py, no board needed (about 1 minute).
Needs Mosquitto on localhost:1883.  Run:  python tools/e2e_test.py

Each scenario has its own topic prefix, port and database, so they run in parallel
and never touch the real greenhouse/ topics.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
results = []


class Scenario:
    def __init__(self, name, port, *fake_args):
        self.name, self.port, self.fake_args = name, port, fake_args
        self.prefix = f"e2e{os.getpid()}_{port}"
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)

    def __enter__(self):
        env = dict(os.environ, DB_PATH=os.path.join(self.dir.name, "test.db"),
                   WEB_PORT=str(self.port), MQTT_PREFIX=self.prefix)
        self.log = open(os.path.join(self.dir.name, "log.txt"), "w")
        self.gw = subprocess.Popen([sys.executable, "gateway.py"], cwd=os.path.join(ROOT, "pi"),
                                   env=env, stdout=self.log, stderr=self.log)
        self.fake = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "tools", "fake_esp32.py"),
             "--prefix", self.prefix, *self.fake_args], stdout=self.log, stderr=self.log)
        return self

    def __exit__(self, *a):
        for p in (self.fake, self.gw):
            p.kill()
            p.wait()
        self.log.close()
        # remove the retained status message that the fake board left on the broker
        import paho.mqtt.publish as publish
        publish.single(f"{self.prefix}/status", None, retain=True)
        if any(not ok for n, _, ok in results if n == self.name):
            print(open(self.log.name).read())
        self.dir.cleanup()

    def get(self, path):
        return json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5))

    def post(self, body):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/cmd", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        try:
            return urllib.request.urlopen(req, timeout=5).status
        except urllib.error.HTTPError as e:
            return e.code

    def check(self, what, cond, timeout=20):
        """Wait until cond(status) is true."""
        end, ok = time.time() + timeout, False
        while time.time() < end and not ok:
            try:
                ok = bool(cond(self.get("/api/status")))
            except (OSError, TypeError, KeyError):       # not started / no data yet
                pass
            if not ok:
                time.sleep(0.3)
        results.append((self.name, what, ok))
        print(f"{'PASS' if ok else 'FAIL'}  {self.name}: {what}", flush=True)


def tel(**want):
    return lambda s: all(s["telemetry"][k] == v for k, v in want.items())


def normal():
    with Scenario("normal", 5051, "--start-h", "81") as s:
        s.check("telemetry arrives", lambda x: x["online"] and x["telemetry"]["h"] > 0)
        s.check("dry air starts misting", tel(state="MISTING", mist=1))
        s.check("humid air stops misting", tel(state="IDLE", mist=0), 30)
        s.check("bad command is refused", lambda x: s.post({"cmd": "mist", "val": 7}) == 400)
        s.check("AUTO -> MANUAL", lambda x: s.post({"cmd": "mode", "val": "MANUAL"}) == 200)
        s.check("board is in MANUAL", tel(mode="MANUAL"))
        s.post({"cmd": "mist", "val": 1})
        s.check("mist button works", tel(mist=1))
        s.post({"cmd": "mist", "val": 0})
        s.check("mist off works", tel(mist=0))
        s.post({"cmd": "fan", "val": 40})
        s.check("fan slider works", tel(fan=40))
        rows = len(s.get("/api/history?minutes=5"))
        s.check("database grows", lambda x: len(s.get("/api/history?minutes=5")) > rows)
        s.check("bad JSON does not stop the gateway", bad_json(s))
        s.fake.kill()
        s.check("killed board is reported offline", lambda x: not x["online"], 15)
        s.check("command is refused while offline", lambda x: s.post({"cmd": "reset"}) == 503)


def bad_json(s):
    def cond(x):
        import paho.mqtt.publish as publish
        if x["counters"]["bad"] == 0:
            publish.single(f"{s.prefix}/telemetry", "{broken")
            return False
        seq = x["telemetry"]["seq"]
        time.sleep(2.5)
        return s.get("/api/status")["telemetry"]["seq"] > seq
    return cond


def tank_empty():
    with Scenario("tank-empty", 5052, "--tank-empty") as s:
        s.check("FAULT, mist off", tel(state="FAULT", fault="tank", mist=0))


def sensor_fail():
    with Scenario("sensor-fail", 5053, "--sensor-fail") as s:
        s.check("FAULT, values are null", tel(state="FAULT", fault="sensor", mist=0, h=None))


def offline():
    with Scenario("offline", 5054, "--offline", "6") as s:
        s.check("online first", lambda x: x["online"])
        s.check("silent board goes offline", lambda x: not x["online"], 25)


threads = [threading.Thread(target=f) for f in (normal, tank_empty, sensor_fail, offline)]
for t in threads:
    t.start()
for t in threads:
    t.join()
failed = [r for r in results if not r[2]]
print(f"{len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed or len(results) < 17 else 0)
