# Smart Mushroom Grow House

**ENG 318 Embedded Systems, Final Project Report, Fall 2026. DRAFT of 23/12/2026.**
Instructor: Dr. Le Trong Nhan. Team: `[team ID]`. Members: `[names and student IDs, only in the final PDF]`.

> Draft notes for the team
> - `[...]` marks something a team member must fill in. Every member checks and rewrites the part they are responsible for.
> - Numbers come from the files named next to them. Results from **simulated** data or a **simulated** board are always marked.
> - Before submission: follow the course report template, add photos, export as `CourseCode_TeamID_FinalProject.pdf`.

## 1. Introduction

### 1.1 Problem
Oyster mushrooms need humid air around the clock. A study of *Pleurotus ostreatus* found the best fruit body shape above 80 % relative humidity, and poor shape when CO2 is too high [1], so both misting and fresh air matter. We chose 80-90 % as our target. Doing this by hand means checking day and night. A simple timer cannot tell that the tank is empty or that the door was left open.

### 1.2 Proposed features

| # | Feature | Elements |
|---|---|---|
| F1 | Measure temperature, humidity and water level; show them on an LCD | E06, E07 |
| F2 | Mist and ventilate automatically with a state machine | E01, E02, E03 |
| F3 | Stop safely on a sensor fault, an empty tank or ineffective misting; keep working without a network | E05 |
| F4 | On-device AI that looks at the last 60 s, not at one value | E16 |
| F5 | Send data to the Raspberry Pi and accept commands | E09 |
| F6 | Store history, show statistics, predict the next misting | E12, E13 |
| F7 | Web dashboard with live state, history and control | E14 |

### 1.3 Minimum requirements

| Code | How it is met | Evidence |
|---|---|---|
| M1 | YoloUNO is the real-time node, Raspberry Pi 4 the gateway; they exchange data | `pi_board_log`, `pi_mqtt_two_way` |
| M2 | Five FreeRTOS tasks | `esp32/src/main.cpp` |
| M3 | MQTT over Wi-Fi | `pi_mqtt_two_way` |
| M4 | A neural network runs in the AI task on the ESP32-S3 | `ai_tank_empty_no_mist` |

Evidence files are in `evidence/` and their names start with `2026-12-23_`.

## 2. System design

### 2.1 Architecture

```mermaid
flowchart LR
  subgraph ESP[YoloUNO, ESP32-S3]
    S[Sensor task] -->|eventQueue| C[Control task, FSM]
    S -->|aiQueue| A[AI task] -->|eventQueue| C
    C -->|displaySem| D[Display task]
    M[MQTT task] -->|eventQueue| C
  end
  DHT[DHT20, water sensor, button] --> S
  C --> ACT[relay for humidifier, fan]
  D --> LCD[LCD, NeoPixel]
  subgraph PI[Raspberry Pi 4]
    B[Mosquitto] --> G[mqtt task] -->|ingest_q| L[logger task] --> DB[(SQLite)]
    L -->|event_q + semaphore| AN[analytics task]
    W[Flask dashboard] --> B
    DB --> W
  end
  M <-->|Wi-Fi, MQTT| B
```

The ESP32-S3 makes every control decision itself. The Pi stores, analyses and displays, so the mushrooms are still cared for when the Pi or the network is down.

### 2.2 Hardware

| Part | Connection |
|---|---|
| DHT20, LCD 16x2 | I2C, SDA GPIO11, SCL GPIO12, LCD at 0x21 |
| WS-V1 water sensor | GPIO1 (ADC1, because ADC2 does not work with Wi-Fi), powered from 3.3 V |
| 5 V relay, active high | GPIO6; made to switch the 5 V supply of a USB humidifier **(humidifier not connected yet)** |
| 5 V fan through an L298N | GPIO7, PWM 500 Hz |
| BOOT button, NeoPixel | GPIO0, GPIO45, both on the board |

`[photo of the complete circuit]`

### 2.3 FreeRTOS tasks

| Task | Period | Priority | Stack (bytes) | Reason |
|---|---|---|---|---|
| Control | on event, 500 ms timeout | 4 | 4096 | turning the humidifier off must never wait |
| Sensor | 2 s; button every 20 ms | 3 | 4096 | regular input data |
| AI | 10 s | 2 | 8192 | longer computation, may be late |
| MQTT | 50 ms; telemetry every 2 s | 2 | 8192 | a slow network must not block Control |
| Display | 500 ms, or at once on a state change | 1 | 4096 | a late screen does no harm |

Communication between tasks:
- `eventQueue` (16 items) carries every sensor value, AI result, command and button press to Control. Only Control drives the relay and the fan.
- `aiQueue` (1 item, overwritten) always holds the newest sample.
- `displaySem` is a binary semaphore that wakes the Display task.
- `stateMutex` protects the shared state, `i2cMutex` the bus shared by the DHT20 and the LCD, `logMutex` the serial log.

### 2.4 State machine

Humidity is in %, temperature in °C.

```mermaid
stateDiagram-v2
  [*] --> IDLE
  IDLE --> MISTING: humidity below 80 or AI need_mist
  MISTING --> IDLE: humidity reaches 88 or 60 s passed
  IDLE --> VENTING: humidity above 92 or temperature above 30 or AI need_vent
  VENTING --> IDLE: humidity below 88 and temperature below 29, or 120 s passed
  IDLE --> FAULT
  MISTING --> FAULT
  VENTING --> FAULT
  FAULT --> IDLE: cause gone for 10 s
```

- FAULT starts after 3 failed DHT20 reads, no sensor data for 10 s, water below 10 %, or two confident `tank_empty` answers in a row while misting. It turns the humidifier and the fan off.
- A fault found by the AI also needs a button press or a `reset` command, because a person should look at the tank and the door first.
- After misting the system rests for at least 30 s. In MANUAL mode the fault rules and the 60 s limit still apply.

### 2.5 Data format

| Topic | Direction | Example |
|---|---|---|
| `greenhouse/telemetry` | ESP32 to Pi, 2 s | `{"seq":9,"up":20039,"t":23.6,"h":63.1,"tank":0,"state":"FAULT","mode":"MANUAL","mist":0,"fan":0,"ai":"normal","conf":0,"fault":"tank"}` |
| `greenhouse/cmd` | Pi to ESP32 | `{"cmd":"mode","val":"AUTO"}`; also `mist` 0/1, `fan` 0-100, `reset` |
| `greenhouse/status` | ESP32 to Pi, 10 s | uptime, signal strength, reconnects, free stack; Last Will `{"online":false}` |

## 3. Implementation

### 3.1 ESP32-S3 firmware
- The rules are in `esp32/include/fsm.h`, plain C++ without Arduino, so they can be tested on a laptop.
- The water level is a moving average of 16 ADC readings. The button must read the same for 60 ms.
- The L298N loses more than 1 V. Our fan starts from standstill at 60 % PWM (observed by a team member), so 1-100 % is mapped to 65-100 % PWM.
- The task watchdog restarts the board if Control or Sensor hangs for 10 s. The first lines of `setup()` turn the humidifier off.

Two problems found only on the real board:
1. After the access point dropped the board, `WiFi.status()` still said "connected", so it never rejoined. The firmware now follows Wi-Fi events and retries with a growing delay.
2. The USB serial log stopped for good when nobody was reading it. The firmware now skips and counts lines instead of filling the buffer.

### 3.2 Raspberry Pi gateway
Four threads do the work and Flask runs in the main thread:
- `mqtt_task` checks each message. `logger_task` is the only one that writes to SQLite.
- `analytics_task` sleeps on a binary semaphore until a misting starts, then predicts the next one. `watchdog_task` marks the ESP32 offline after 10 s of silence.
- The prediction looks for a repeating pattern in the intervals between mistings, and uses a moving average if there is none.
- The dashboard draws its own charts, so it works without internet. A systemd service starts the gateway at boot.

`[screenshot of the dashboard]`

### 3.3 TinyML
- **Input:** seven features of the last 60 s: humidity now, its mean and slope, temperature and its slope, share of time misting, humidity change since misting began.
- **Network:** 7 -> 16 -> 4, ReLU and softmax, trained in Python. The inference function is our own C++ code, without a TinyML library.
- **Output:** `normal`, `need_mist`, `need_vent` or `tank_empty`. It is used only when the confidence is at least 0.7.
- **Effect:** it can start misting or ventilation early, and it can stop the system.

Why not if-else? The network does not see the water gauge. It notices that *misting is on but the humidity does not rise*, which no single value shows. This happens when the tank is empty, the door is open or the humidifier did not start.

## 4. Testing and measurement

### 4.1 Tests on the real hardware

| Test | Result | Evidence |
|---|---|---|
| Water sensor calibration | raw 0 dry, about 58 at 0.5 cm, about 1978 covered | `tank_calibration` |
| Water sensor left alone for 1 min | 30 readings, raw 2042-2118, always 100 %, slowly falling | `tank_stability` |
| Button | 3 presses, 3 events | `button` |
| Relay | closed at the start of misting, opened at the 60 s limit; both clicks heard | `relay` |
| Misting with no humidifier connected | AI stopped the system after 52 s although the gauge showed 100 % | `ai_tank_empty_no_mist` |
| ESP32 to Pi | 18 messages in a row, none missing | `pi_mqtt_two_way` |
| Pi to ESP32 | mode commands executed | `pi_board_log` |
| Fan from the gateway | 100, 50, 1, 0 % accepted; the fan was seen turning | `fan_from_web` |
| Pi rebooted while running | board reconnected 24 s after losing the broker; the sensor period stayed 1999-2001 ms | `pi_reboot_reconnect` |
| Laptop hotspot as access point | **failed**, it kept dropping the board; a phone hotspot works | `wifi_laptop_hotspot_drops` |

The relay test above ended at the 60 s limit, not by the AI: detection can need a second misting.

### 4.2 Resources

| Task | Stack (bytes) | Lowest free value in our logs |
|---|---|---|
| Control | 4096 | 1848 |
| Sensor | 4096 | 1588 |
| AI | 8192 | 5656 |
| MQTT | 8192 | 5540 |
| Display | 4096 | 1912 |

One AI inference takes about 0.13 ms, at most 0.18 ms in our logs. `[not measured yet: CPU load, command latency]`

### 4.3 AI accuracy: simulated data only

| Measure, SIMULATED test sessions | Neural network | If-else on current values |
|---|---|---|
| Accuracy, 15120 examples | 87.5 % | 73.6 % |
| Recall of `tank_empty` | 94.1 % | 0 % |

- Training and test data are split by session, not by row. The C++ and Python versions give the same result on 1000 windows.
- With confidence of at least 0.7 the accuracy is 92.8 %, on 83.8 % of the examples.
- `tank_empty` has a precision of only 65.0 %, so one answer is not enough to stop; the state machine asks for two in a row.
- **The accuracy in a real grow house is not known yet.** `[retrain and test with real data]`

### 4.4 Software tests

| Test | Result |
|---|---|
| Gateway unit tests, run on the Pi | 8 of 8 |
| Gateway with a **simulated** board, run on the Pi | 17 of 17 checks |
| State machine and closed loop, on a laptop | 67 of 67 checks |
| Chosen AI situations | 15 of 15 |

### 4.5 Not tested yet
- Real misting, and so the complete humidity control loop.
- Unplugging the DHT20 while running; automatic ventilation on the real board.
- The prediction error on real mistings.

## 5. Conclusion

**Achieved.** Both boards work together: sensing, state machine, AI, two-way MQTT, database and dashboard run on the real hardware, and the system recovers by itself after a Pi reboot.

**Limitations.** The humidifier is not connected yet. The AI has learned only from simulated data. MQTT has no password, so it must stay in a private network. The Pi address is fixed in the firmware.

**Future work.** Connect the humidifier, record real sessions (normal, empty tank, open door), retrain, and add MQTT login and automatic discovery of the Pi.

## 6. Source code guide

Code: https://github.com/ChuoiUhuhu0727/mushroom-final-project

`README.md` explains how to install, configure and run both boards. Wiring is in `docs/DAU_DAY.md` (Vietnamese). Demo video: `[link]`.

## Appendix A. Self-assessment

"Shown" means there is evidence from the real hardware. Points are the maximum of each element, not a claim of the final score.

| Code | Max | Status | Still missing |
|---|---|---|---|
| E01 | 1.0 | Shown | |
| E02 | 1.0 | Shown | |
| E03 | 1.0 | Partly shown | automatic VENTING on the real board |
| E05 | 1.0 | Partly shown | unplugging the DHT20 |
| E06 | 0.5 | Shown | photo |
| E07 | 0.5 | Shown | photo or video |
| E09 | 1.0 | Shown | |
| E12 | 1.0 | Shown | |
| E13 | 1.0 | Partly shown | prediction and its error on real mistings |
| E14 | 1.0 | Shown | screenshot |
| E16 | 1.5 | Shown | accuracy on real data |
| **Total** | **10.5** | capped at 8 | |

## Appendix B. Task allocation

| Member | Part | Work done | Share |
|---|---|---|---|
| `[name]` | A. ESP32 firmware | `[fill in]` | `[ ]` |
| `[name]` | B. Raspberry Pi gateway | `[fill in]` | `[ ]` |
| `[name]` | C. AI, measurements, report | `[fill in]` | `[ ]` |

## Appendix C. Reused work and use of AI tools

- `find_period`, `predict_next`, the task and semaphore helpers and the dashboard idea come from our LAB4. `[state the use of AI in LAB4]`
- Libraries: DHT20 (Rob Tillaart), LiquidCrystal_I2C, PubSubClient, ArduinoJson, Adafruit NeoPixel, Flask, paho-mqtt, NumPy.
- **Claude (Anthropic) wrote the first version of all the code, the tests and this draft**, and helped to flash, debug and measure. Team members chose the topic, the main idea and the parts, did the wiring, and carried out and observed the hardware tests. The dated list is in `docs/AI_USAGE.md`. `[each member: what you checked, changed and can explain]`

## References

1. K.-Y. Jang et al., "Characterization of Fruitbody Morphology on Various Environmental Conditions in *Pleurotus ostreatus*", *Mycobiology*, vol. 31, no. 3, p. 145, 2003. https://doi.org/10.4489/myco.2003.31.3.145
2. A. Banks and R. Gupta (eds.), *MQTT Version 3.1.1*, OASIS Standard, 2014. https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html
3. FreeRTOS, *Mastering the FreeRTOS Real Time Kernel*. https://github.com/FreeRTOS/FreeRTOS-Kernel-Book
4. Espressif Systems, *ESP-IDF Programming Guide v4.4, ESP32-S3: FreeRTOS*. https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32s3/api-reference/system/freertos.html
5. R. A. Light, "Mosquitto: server and client implementation of the MQTT protocol", *Journal of Open Source Software*, vol. 2, 265, 2017. https://doi.org/10.21105/joss.00265
6. P. Warden and D. Situnayake, *TinyML: Machine Learning with TensorFlow Lite on Arduino and Ultra-Low-Power Microcontrollers*, O'Reilly Media, 2020.
7. R. Tillaart, *DHT20 Arduino library*. https://github.com/RobTillaart/DHT20
8. Pallets, *Flask documentation 2.2*. https://flask.palletsprojects.com/en/2.2.x/
