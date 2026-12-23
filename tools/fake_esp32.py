"""
Fake ESP32 for testing the Pi side without a board. ALL ITS DATA IS SIMULATED.

  python tools/fake_esp32.py                    normal grow house
  python tools/fake_esp32.py --tank-empty       tank gauge at 5 %  -> FAULT
  python tools/fake_esp32.py --sensor-fail      DHT20 unplugged    -> FAULT
  python tools/fake_esp32.py --offline 20       connection dies after 20 s

Humidity moves faster than in a real grow house, so a demo does not take hours.
"""
import argparse
import json
import random
import time

import paho.mqtt.client as mqtt

p = argparse.ArgumentParser()
p.add_argument("--host", default="localhost")
p.add_argument("--port", type=int, default=1883)
p.add_argument("--prefix", default="greenhouse")
p.add_argument("--start-h", type=float, default=84.0)
p.add_argument("--tank-empty", action="store_true")
p.add_argument("--sensor-fail", action="store_true")
p.add_argument("--offline", type=float, metavar="SECONDS")
args = p.parse_args()

H_LOW, H_OK, H_HIGH, MIST_MAX, MIST_REST = 80, 88, 92, 60, 30   # same as config.h

h, t = args.start_h, 26.0
tank = 5.0 if args.tank_empty else 80.0
state, mode, mist, fan, fault = "IDLE", "AUTO", 0, 0, ""
since, rest_until, fails, clear_since = time.monotonic(), 0.0, 0, None
start = time.monotonic()


def go(new, why):
    global state, mist, fan, since, rest_until
    if state == "MISTING" and new != "MISTING":
        rest_until = time.monotonic() + MIST_REST
    print(f"[{time.monotonic() - start:6.1f}] {state} -> {new} ({why})", flush=True)
    state, since = new, time.monotonic()
    mist, fan = int(new == "MISTING"), 100 if new == "VENTING" else 0


def on_connect(client, userdata, flags, rc, *a):
    print("connected:", rc, flush=True)
    client.subscribe(f"{args.prefix}/cmd")


def on_message(client, userdata, m):
    global mode, fan, mist
    try:
        c = json.loads(m.payload)
        cmd, val = c["cmd"], c.get("val")
    except (ValueError, KeyError, TypeError):
        return print("bad command ignored", m.payload, flush=True)
    print("command:", c, flush=True)
    if cmd == "mode" and val in ("AUTO", "MANUAL"):
        mode = val
        if state != "FAULT":
            go("IDLE", f"mode {val}")
    elif cmd in ("mist", "fan") and mode == "MANUAL" and state != "FAULT":
        if cmd == "mist" and val == 1 and mist == 0:
            go("MISTING", "command")
        elif cmd == "mist" and val == 0 and mist == 1:
            go("IDLE", "command")
        elif cmd == "fan":
            keep = val
            if mist == 0:
                go("VENTING" if val else "IDLE", "command")
            fan = keep


if hasattr(mqtt, "CallbackAPIVersion"):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
else:
    client = mqtt.Client()
client.on_connect, client.on_message = on_connect, on_message
client.will_set(f"{args.prefix}/status", '{"online":false}', retain=True)
client.connect(args.host, args.port, 30)
client.loop_start()

seq = 0
try:
    while True:
        now = time.monotonic()
        if args.offline and now - start > args.offline:
            print("simulating a dead ESP32", flush=True)
            break                                   # no clean disconnect: see below
        # ---- simulated environment, one step = 1 s ----
        h += 1.2 if mist else -0.25
        h -= 0.01 * fan
        h = min(99.0, max(30.0, h + random.gauss(0, 0.05)))
        t = min(32.0, max(22.0, t + random.gauss(0, 0.03)))
        if mist:
            tank = max(0.0, tank - 0.05)
        # ---- small copy of the ESP32 state machine ----
        fails = fails + 1 if args.sensor_fail else 0
        fault = "sensor" if fails >= 3 else "tank" if tank < 10 else ""
        held = now - since
        if fault and state != "FAULT":
            go("FAULT", fault)
        elif state == "FAULT":
            clear_since = None if fault else clear_since or now
            if clear_since and now - clear_since >= 10:
                clear_since = None
                go("IDLE", "fault cleared")
        elif state == "MISTING" and (held >= MIST_MAX or (mode == "AUTO" and h >= H_OK)):
            go("IDLE", "limit" if held >= MIST_MAX else "humid enough")
        elif mode == "AUTO" and state == "IDLE":
            if h < H_LOW and now >= rest_until:
                go("MISTING", "too dry")
            elif h > H_HIGH:
                go("VENTING", "too humid")
        elif mode == "AUTO" and state == "VENTING" and (h < H_OK or held >= 120):
            go("IDLE", "aired")

        if seq % 2 == 0:                            # telemetry every 2 s
            ok = not args.sensor_fail
            ai = "need_mist" if h < 81 else "need_vent" if h > 91 else "normal"
            client.publish(f"{args.prefix}/telemetry", json.dumps({
                "seq": seq // 2, "up": int((now - start) * 1000),
                "t": round(t, 1) if ok else None, "h": round(h, 1) if ok else None,
                "tank": round(tank), "state": state, "mode": mode, "mist": mist,
                "fan": fan, "ai": ai if ok else "normal", "conf": 0.9, "fault": fault}))
        if seq % 10 == 0:
            client.publish(f"{args.prefix}/status", json.dumps({
                "online": True, "up_s": int(now - start), "rssi": -50, "reconnects": 0,
                "stack": {}, "fake": True}), retain=True)
        seq += 1
        time.sleep(1)
    client._sock_close()                            # drop the socket: triggers the Last Will
    client.loop_stop()
except KeyboardInterrupt:
    client.loop_stop()
