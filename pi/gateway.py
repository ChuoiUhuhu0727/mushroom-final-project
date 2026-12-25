"""
Smart Mushroom Grow House - Raspberry Pi gateway (also runs on a laptop)

  mqtt_task      : MQTT -> check the JSON -> ingest_q
  logger_task    : ingest_q -> SQLite (the only writer); finds state changes
  analytics_task : woken by a semaphore; predicts the next misting, 1-hour statistics
  watchdog_task  : no telemetry for 10 s -> ESP32 is offline
  main thread    : Flask dashboard, and the photo AI (vision.py)

Run:  python3 gateway.py      then open  http://<pi-ip>:5000
"""
import collections
import json
import math
import os
import queue
import threading
import time

import paho.mqtt.client as mqtt

from predictor import MIN_EVENTS, predict_next
from rtos import BinarySemaphore, task_create, task_delay
from storage import Storage
from web import create_app

MQTT_HOST = os.environ.get("MQTT_HOST", "localhost")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
DB_PATH = os.environ.get("DB_PATH", "greenhouse.db")
WEB_PORT = int(os.environ.get("WEB_PORT", "5000"))
PREFIX = os.environ.get("MQTT_PREFIX", "greenhouse")   # changed only by the tests
OFFLINE_AFTER_S = 10

STATES = ("IDLE", "MISTING", "VENTING", "FAULT")


def parse_telemetry(payload):
    """bytes -> dict. Raises ValueError when the message breaks the contract."""
    msg = json.loads(payload)                  # JSONDecodeError is a ValueError
    if not isinstance(msg, dict):
        raise ValueError("not a JSON object")
    for key in ("t", "h", "tank"):             # null = the sensor has no value
        v = msg.get(key)
        if v is None:
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f"{key} is not a number")
    if msg.get("state") not in STATES:
        raise ValueError("unknown state")
    for key in ("seq", "up", "mist", "fan", "conf"):
        if not isinstance(msg.get(key, 0), (int, float)):
            raise ValueError(f"{key} is not a number")
    for key in ("mode", "ai", "fault"):
        if not isinstance(msg.get(key, ""), str):
            raise ValueError(f"{key} is not text")
    return msg


def make_client(client_id):
    """paho-mqtt 2.x (pip) needs an API version, 1.x (apt on the Pi) has none."""
    if hasattr(mqtt, "CallbackAPIVersion"):
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    return mqtt.Client(client_id=client_id)


class Gateway:
    def __init__(self, db_path=DB_PATH):
        self.storage = Storage(db_path)
        self.ingest_q = queue.Queue(maxsize=1000)     # mqtt/web/watchdog -> logger
        self.event_q = queue.Queue()                  # logger -> analytics
        self.event_sem = BinarySemaphore()            # logger wakes analytics

        self.lock = threading.Lock()                  # protects everything below
        self.telemetry = None
        self.last_rx = None                           # time.monotonic()
        self.esp_online = False
        self.esp_info = {}
        self.broker_ok = False
        self.counters = {"received": 0, "bad": 0, "dropped": 0}
        self.analytics = {"events": 0, "next_ts": None, "method": None,
                          "error_s": None, "stats": None}
        self.console = collections.deque(maxlen=300)
        self.log_id = 0

        # os.getpid(): two gateways with the same id would kick each other out
        self.client = make_client(f"gateway-{os.getpid()}")
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)

    # ---------------------------------------------------------------- helpers
    def log(self, task, text):
        line = f"{time.strftime('%H:%M:%S')} [{task}] {text}"
        print(line, flush=True)
        with self.lock:
            self.log_id += 1
            self.console.append({"id": self.log_id, "text": line})

    def log_since(self, since):
        with self.lock:
            return [x for x in self.console if x["id"] > since]

    def snapshot(self):
        with self.lock:
            age = None if self.last_rx is None else time.monotonic() - self.last_rx
            return {"now": time.time(), "broker": self.broker_ok, "online": self.esp_online,
                    "age_s": age, "telemetry": self.telemetry, "esp": self.esp_info,
                    "counters": dict(self.counters), "analytics": dict(self.analytics)}

    def enqueue(self, item):
        try:
            self.ingest_q.put_nowait(item)
        except queue.Full:                            # never block the MQTT thread
            with self.lock:
                self.counters["dropped"] += 1

    def record(self, kind, text):
        """Event for the database; logger_task does the writing."""
        self.enqueue(("event", time.time(), kind, text))

    def send_command(self, command):
        """Called by Flask. Returns None, or the reason why it was not sent."""
        with self.lock:
            broker_ok, online = self.broker_ok, self.esp_online
        if not broker_ok:
            return "MQTT broker is not connected"
        if not online:
            return "ESP32 is offline"
        info = self.client.publish(f"{PREFIX}/cmd", json.dumps(command))
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            return "publish failed"
        self.record("cmd", json.dumps(command))
        return None

    # ---------------------------------------------------------------- MQTT
    # *args: paho 1.x and 2.x pass different extra arguments
    def on_connect(self, client, userdata, flags, rc, *args):
        ok = rc == 0
        with self.lock:
            self.broker_ok = ok
        if ok:                                        # subscribe again after every reconnect
            client.subscribe([(f"{PREFIX}/telemetry", 0), (f"{PREFIX}/status", 0)])
        self.log("MQTT", "connected to broker" if ok else f"connection refused: {rc}")

    def on_disconnect(self, *args):
        with self.lock:
            self.broker_ok = False
        self.log("MQTT", "lost the broker, retrying")

    def on_message(self, client, userdata, message):
        try:                                          # an exception here would stop the task
            if message.topic.endswith("/telemetry"):
                msg = parse_telemetry(message.payload)
                with self.lock:
                    self.counters["received"] += 1
                    self.telemetry = msg
                    self.last_rx = time.monotonic()
                    back = not self.esp_online
                    self.esp_online = True
                if back:
                    self.record("link", "ESP32 online")
                self.enqueue(("telemetry", time.time(), msg))
            else:
                info = json.loads(message.payload)
                if not isinstance(info, dict):
                    raise ValueError("status is not a JSON object")
                with self.lock:
                    self.esp_info = info
                if info.get("online") is False:       # MQTT Last Will
                    self.set_offline("Last Will received")
        except ValueError as e:                       # includes bad JSON and bad UTF-8
            with self.lock:
                self.counters["bad"] += 1
            self.log("MQTT", f"bad message ignored: {e}")

    def mqtt_task(self):
        self.client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=30)
        self.client.loop_forever(retry_first_connection=True)

    def set_offline(self, reason):
        with self.lock:
            was_online, self.esp_online = self.esp_online, False
        if was_online:
            self.record("link", f"ESP32 offline: {reason}")

    # ---------------------------------------------------------------- logger
    def logger_task(self):
        last = {}
        while True:
            item = self.ingest_q.get()
            try:
                if item[0] == "event":
                    _, ts, kind, text = item
                    self.storage.add_event(ts, kind, text)
                    self.log("Logger", f"{kind}: {text}")
                    if kind == "link":                # do not compare across a gap
                        last = {}
                    continue
                _, ts, msg = item
                self.storage.add_telemetry(ts, msg)
                for key in ("state", "mode", "ai", "fault"):
                    new, old = msg.get(key), last.get(key)
                    if key in last and new != old:
                        text = f"{old or '-'} -> {new or '-'}"
                        self.storage.add_event(ts, key, text)
                        self.log("Logger", f"{key}: {text}")
                        if key == "state" and new == "MISTING":
                            self.storage.add_event(ts, "misting", "start")
                            self.event_q.put(ts)
                            self.event_sem.give()
                    last[key] = new
            except Exception as e:                    # e.g. disk full: keep the task alive
                self.log("Logger", f"write failed: {e}")

    # ---------------------------------------------------------------- analytics
    def analytics_task(self):
        # start from the database, so a restart does not lose the pattern
        events = collections.deque(self.storage.last_mistings(), maxlen=100)
        prediction = None
        while True:
            # sleep until a misting starts; every 10 s refresh the statistics
            self.event_sem.take(timeout=10)
            # a binary semaphore can merge several gives, so empty the whole queue
            while not self.event_q.empty():
                ts = self.event_q.get()
                events.append(ts)
                if prediction is not None:
                    error = ts - prediction
                    self.log("Analytics", f"prediction error {error:+.1f} s")
                    self.record("prediction_error", f"{error:+.1f}")
                    with self.lock:
                        self.analytics["error_s"] = round(error, 1)
                if len(events) >= MIN_EVENTS:
                    prediction, method = predict_next(list(events))
                    when = time.strftime("%H:%M:%S", time.localtime(prediction))
                    self.log("Analytics", f"next misting predicted at {when} ({method})")
                    with self.lock:
                        self.analytics.update(next_ts=prediction, method=method)
            try:
                stats = self.storage.stats()
                with self.lock:
                    self.analytics.update(stats=stats, events=len(events))
            except Exception as e:
                self.log("Analytics", f"statistics failed: {e}")

    # ---------------------------------------------------------------- watchdog
    def watchdog_task(self):
        while True:
            task_delay(1000)
            with self.lock:
                late = self.esp_online and time.monotonic() - self.last_rx > OFFLINE_AFTER_S
            if late:
                self.set_offline(f"no telemetry for {OFFLINE_AFTER_S} s")

    def start(self):
        task_create(self.logger_task, "Logger")
        task_create(self.analytics_task, "Analytics")
        task_create(self.watchdog_task, "Watchdog")
        task_create(self.mqtt_task, "MQTT")


if __name__ == "__main__":
    gateway = Gateway()
    gateway.start()
    gateway.log("Main", f"dashboard on port {WEB_PORT}, broker {MQTT_HOST}:{MQTT_PORT}")
    create_app(gateway).run(host="0.0.0.0", port=WEB_PORT, threaded=True, use_reloader=False)
