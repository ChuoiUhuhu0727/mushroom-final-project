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
| `tools/` | `fake_esp32.py` (simulated board), `e2e_test.py` (whole-system test), `mist_test/` (test program for the humidifier relay) |
| `box/` | Laser-cut acrylic box: `make_box.py` draws and checks it, `.dxf` files are for cutting (needs `pip install ezdxf shapely matplotlib`) |

**Continuing the work on another computer?** Start with [docs/TIEP_TUC.md](docs/TIEP_TUC.md) (Vietnamese): current status, next steps, setup, known problems.

Report (draft): [docs/REPORT.md](docs/REPORT.md). Logs from the real boards: `evidence/`.

## 1. ESP32-S3 (YoloUNO)

Parts and pins (every wire, step by step, in Vietnamese: [docs/DAU_DAY.md](docs/DAU_DAY.md)).
Unplug the power first; all GPIO are 3.3 V.

| Part | Connected to | Used for |
|---|---|---|
| DHT20 | I2C port: SDA GPIO11, SCL GPIO12 | temperature, humidity |
| LCD 16x2 (I2C) | the same I2C bus | local display |
| WS-V1 water sensor | S to A0 (GPIO1), + to **3.3 V** | water level, analog |
| 1-channel 5 V relay, active HIGH | IN to D3 (GPIO6) | switches the humidifier supply |
| USB-C humidifier, 5 V | relay COM and NO, own USB charger | misting |
| L298N | IN1 to D4 (GPIO7), IN2 to GND | drives the fan with PWM |
| Fan 3010, 5 V | L298N OUT1, OUT2 | ventilation |
| BOOT button on the YoloUNO | GPIO0, nothing to wire | AUTO/MANUAL, fault reset |
| Raspberry Pi 4 | Wi-Fi | MQTT broker, database, dashboard |

1. Copy `esp32/include/secrets.h.example` to `secrets.h`; fill in the 2.4 GHz Wi-Fi and the broker IP.
2. `config.h` holds the calibration of our own water sensor. For another sensor: read `raw` in the serial log, dry and full, and put the two
   numbers in `TANK_RAW_EMPTY` and `TANK_RAW_FULL` in `include/config.h`.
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

To start the gateway at every boot, put the project in `/home/mushroom/mushroom` (or edit the paths in the service file):

```
sudo cp pi/mushroom-gateway.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now mushroom-gateway
journalctl -u mushroom-gateway -f                     its log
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
It looks at the trend, which a single threshold cannot do:

- Mist is on but the humidity does not rise: `tank_empty` (the tank is empty, **or the door is open**).
- Humidity drops much faster than usual: `need_mist`, earlier than the 80 % limit.
- Humidity stays above 90 % for a minute: `need_vent`.

It does not see the tank gauge. Two `tank_empty` answers in a row put the system in FAULT.

```
python ai/simulate.py                                 simulated data
python ai/from_db.py pi/greenhouse.db --session day1  real data from the gateway
python ai/train.py && python ai/export_model.py && python ai/test_model.py
```

`ai/data/sim.csv` is not in Git; `simulate.py` makes the same file again (fixed random seed).
The current model is trained on **simulated data only**; see `ai/data/report.txt`. Accuracy on the real grow house is not known yet.

The DHT20 and the humidifier must share one small, partly closed box. In an open room the
humidity does not rise while misting, and the AI then correctly reports `tank_empty` and stops
with FAULT, usually during the second misting (100-140 s in our simulated tests). The same happens if the humidifier itself did not start.

## 5. Tests

```
python -m unittest discover -s pi/tests    predictor, message checks, database
python tools/e2e_test.py                   broker + gateway + simulated board
python ai/test_model.py                    state machine rules; AI situations; C++ and Python AI give the same result (needs Node.js)
```

## Sources

- `pi/rtos.py`, `find_period`/`predict_next` and the dashboard idea come from our LAB4.
- Libraries: DHT20 (Rob Tillaart), LiquidCrystal_I2C, PubSubClient, ArduinoJson, Adafruit NeoPixel, Flask, paho-mqtt, NumPy.
- AI tools were used; see `docs/AI_USAGE.md`.
