# Smart Mushroom Grow House

ENG 318 Embedded Systems final project, Fulbright University Vietnam.
Oyster mushrooms need 80-90 % humidity day and night. The system measures, mists,
ventilates, and shows everything on a web page.

```
DHT20, tank level -> ESP32-S3 (5 FreeRTOS tasks) --greenhouse/telemetry--> Mosquitto -> gateway.py -> SQLite, web
mist maker, fan, LCD <- ESP32-S3 <--greenhouse/cmd-- Mosquitto <- buttons on the web page
```

| Folder | Content |
|---|---|
| `esp32/` | Firmware (PlatformIO). Rules in `include/fsm.h`, settings in `include/config.h` |
| `pi/` | Gateway: MQTT, logger, analytics and watchdog threads, Flask dashboard |
| `ai/` | Training data, training, export to `esp32/include/model.h` |
| `tools/` | `fake_esp32.py` (simulated board), `e2e_test.py` (whole-system test) |

## 1. ESP32-S3 (YoloUNO)

Wiring (unplug the power first; all GPIO are 3.3 V):

| Part | GPIO | Board pin |
|---|---|---|
| DHT20 and LCD 16x2 | SDA 11, SCL 12 | I2C port |
| Tank level sensor or potentiometer | 1 | A0 |
| Mist maker relay or LED | 6 | D3 |
| Fan MOSFET or LED (PWM) | 7 | D4 |
| AUTO/MANUAL, fault reset | 0 | BOOT button |

1. Copy `esp32/include/secrets.h.example` to `secrets.h`; fill in the 2.4 GHz Wi-Fi and the broker IP.
2. In `include/config.h` set `HAS_TANK_SENSOR` to `true` only when something is wired to A0.
3. Build, upload, and watch the log:

```
cd esp32
pio run -t upload
pio device monitor
```

NeoPixel: green IDLE, blue MISTING, yellow VENTING, red FAULT.

## 2. Raspberry Pi 4

```
sudo apt install mosquitto mosquitto-clients python3-flask python3-paho-mqtt
sudo cp pi/mosquitto-greenhouse.conf /etc/mosquitto/conf.d/greenhouse.conf
sudo systemctl restart mosquitto
cd pi && python3 gateway.py
```

Open `http://<pi-ip>:5000`. Settings are environment variables: `MQTT_HOST`, `MQTT_PORT`, `DB_PATH`, `WEB_PORT`.

## 3. Try it on a laptop, without boards

Needs Python 3 and a running Mosquitto.

```
python -m venv .venv
.venv\Scripts\pip install -r pi/requirements.txt numpy ziglang
.venv\Scripts\python pi/gateway.py
.venv\Scripts\python tools/fake_esp32.py        (second terminal; also --tank-empty, --sensor-fail, --offline 20)
```

## 4. AI

A 7 -> 16 -> 4 network looks at the last 60 s and answers `normal`, `need_mist`, `need_vent` or `tank_empty`.
It does not see the tank gauge: it finds an empty tank because misting does not raise the humidity.

```
python ai/simulate.py                                 simulated data
python ai/from_db.py pi/greenhouse.db --session day1  real data from the gateway
python ai/train.py && python ai/export_model.py && python ai/test_model.py
```

The current model is trained on **simulated data only**; see `ai/data/report.txt`. Accuracy on the real grow house is not known yet.

If an LED replaces the mist maker, humidity cannot rise, so the AI is expected to report
`tank_empty` and stop with FAULT after about 30-60 s. That is correct behaviour. Raise the humidity near the DHT20 by
hand (for example with warm breath) to show the normal case.

## 5. Tests

```
python -m unittest discover -s pi/tests    predictor, message checks, database
python tools/e2e_test.py                   broker + gateway + simulated board
python ai/test_model.py                    state machine rules; C++ and Python AI give the same result (needs Node.js)
```

## Sources

- `pi/rtos.py`, `find_period`/`predict_next` and the dashboard idea come from our LAB4.
- Libraries: DHT20 (Rob Tillaart), LiquidCrystal_I2C, PubSubClient, ArduinoJson, Adafruit NeoPixel, Flask, paho-mqtt, NumPy.
- AI tools were used; see `docs/AI_USAGE.md`.
