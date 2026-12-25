# Smart Mushroom Grow House

**English** | [Tiếng Việt](README.vi.md)

A small grow house for oyster mushrooms. It keeps the air humid by itself, and it **notices when misting does not work**, then stops safely.

`ESP32-S3` `FreeRTOS` `TinyML` `MQTT` `Raspberry Pi 4` `Flask`

![The mist maker working in the real grow house](docs/images/mist-demo.webp)

*The real system while misting, 24 Dec 2026. Look above the cup: the mist rises there.*

## What it does

- **Measures** temperature, humidity and water level every 2 s.
- **Controls** the mist maker and the fan with a state machine. Target humidity: 80–90 %.
- **Checks the result.** A small neural network on the ESP32-S3 looks at the last 60 s. If the mist is on but the humidity does not rise, the system stops.
- **Works without a network.** The ESP32-S3 makes every control decision. The Raspberry Pi only stores, predicts and shows.
- **Shows** live values, history and control buttons on a web page.

## System block diagram

![System block diagram](docs/images/block-diagram.en.png)

## State machine

| State | Starts when | Ends when |
|---|---|---|
| **IDLE** (green) | nothing to do | another state is needed |
| **MISTING** (blue) | humidity below 80 %, or the AI says `need_mist` | humidity reaches 88 %, or 60 s passed; then it rests for 30 s |
| **VENTING** (yellow) | above 92 % or 30 °C, or the AI says `need_vent` | below 88 % and 29 °C, or 120 s passed |
| **FAULT** (red) | the sensor fails, the water is low, or the AI says `tank_empty` twice in a row | the cause is gone for 10 s; an AI fault also needs a button press or a reset command |

FAULT can start from every state. It turns the mist and the fan off. The colour is the colour of the NeoPixel light.

## Results on the real board

![Humidity after the mist starts: it rises when the mist maker works and stays flat when it is not connected](docs/images/mist-vs-no-mist.png)

| What we measured | Result |
|---|---|
| Humidity in one misting cycle | 70.7 % to 83.9 % |
| Time to notice that misting has no effect | 52 s and 108 s, in two runs |
| Time to reconnect after the Pi restarts | 24 s |
| 2 s sensor period while Wi-Fi reconnects | 1999–2001 ms |
| Time for one AI answer | about 0.13 ms |

The first number comes from our demo video. The logs for the others are in [`evidence/`](evidence/).

## Firmware

Five FreeRTOS tasks. Only the Control task may switch the mist maker and the fan.

| Task | Job | Priority | Runs |
|---|---|---|---|
| Control | State machine, relay, fan | 4 (highest) | on an event, or every 500 ms |
| Sensor | DHT20, water level, button | 3 | every 2 s; button every 20 ms |
| AI | Classify the last 60 s | 2 | every 10 s |
| MQTT | Wi-Fi, data, commands | 2 | every 50 ms |
| Display | LCD and NeoPixel | 1 (lowest) | on a change, or every 500 ms |

Why these choices? See [docs/DESIGN.md](docs/DESIGN.md).

## Hardware

| Part | YoloUNO pin | Note |
|---|---|---|
| DHT20, LCD 16x2 | SDA GPIO11, SCL GPIO12 | one shared I2C bus |
| WS-V1 water sensor | GPIO1 (ADC1) | power it from **3.3 V** |
| Relay for the mist maker | GPIO6 | the mist maker has its own 5 V charger |
| L298N for the 5 V fan | GPIO7 | PWM, 500 Hz |
| BOOT button, NeoPixel | GPIO0, GPIO45 | already on the board |

Wiring, power and the acrylic box: [hardware/](hardware/).

## Quick start

**Without any hardware.** You need Python 3 and a running Mosquitto broker. A simulated board sends the data.

```bash
pip install -r pi/requirements.txt
python pi/gateway.py            # terminal 1, then open http://localhost:5000
python tools/fake_esp32.py      # terminal 2
```

**With the real board.** Copy `esp32/include/secrets.h.example` to `secrets.h`. Fill in your Wi-Fi and the address of the broker. Then:

```bash
cd esp32
pio run -t upload
pio device monitor
```

Raspberry Pi setup, calibration, AI training and common problems: [docs/SETUP.md](docs/SETUP.md).

## Web dashboard

![Web dashboard with simulated data](docs/images/dashboard.png)

*Screenshot with simulated data.*

## Tests

```bash
python -m unittest discover -s pi/tests   # gateway: 10 tests
python ai/test_model.py                   # state machine and AI
python tools/e2e_test.py                  # broker, gateway and simulated board
python tools/sim_unplug.py                # what happens when the sensor is unplugged
```

## Repository

```
esp32/      firmware (PlatformIO, C++)
pi/         gateway: MQTT, SQLite, prediction, dashboard, photo AI
ai/         training data, training, export to C++
hardware/   wiring, parts, laser-cut box
tools/      simulated board, whole-system test, mist maker test
evidence/   logs from the real board
docs/       design, setup, AI-use log
```

## Limits

- The AI learned only from **simulated data**. Its accuracy on that data is 87.5 %. Its accuracy in a real grow house is not known yet.
- Unplugging the humidity sensor and the photo AI were tested on a laptop, not yet on the real boards.
- MQTT has no password. Use it only in a private network.

## About

Final project for ENG 318 Embedded Systems, Fulbright University Vietnam, Fall 2026.

We used AI tools; the log is in [docs/AI_USAGE.md](docs/AI_USAGE.md). Libraries, reused code and references are in [docs/DESIGN.md](docs/DESIGN.md#sources).
