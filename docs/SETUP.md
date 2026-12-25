# Setup

[Tiếng Việt](SETUP.vi.md)

## 1. YoloUNO (ESP32-S3)

1. Wire the parts: [hardware/](../hardware/).
2. Copy `esp32/include/secrets.h.example` to `secrets.h`. Fill in a **2.4 GHz** Wi-Fi and the IP address of the broker. Git ignores this file.
3. Calibrate the water sensor. Read `raw` in the serial log when the sensor is dry and when it is in water. Put the two numbers in `TANK_RAW_EMPTY` and `TANK_RAW_FULL` in `esp32/include/config.h`.
4. Build, upload and watch the log:

```bash
cd esp32
pio run -t upload
pio device monitor
```

NeoPixel colours: green IDLE, blue MISTING, yellow VENTING, red FAULT.

To test only the relay and the mist maker, upload `tools/mist_test` and press BOOT. It mists for 10 s and rests for 10 s, three times. Upload the main firmware again afterwards.

## 2. Raspberry Pi 4

```bash
sudo apt install mosquitto mosquitto-clients python3-flask python3-paho-mqtt
sudo cp pi/mosquitto-greenhouse.conf /etc/mosquitto/conf.d/greenhouse.conf
sudo systemctl restart mosquitto
cd pi && python3 gateway.py
```

Open `http://<pi-ip>:5000`. Settings are environment variables: `MQTT_HOST`, `MQTT_PORT`, `DB_PATH`, `WEB_PORT`.

To start the gateway at every boot, put the project in `/home/mushroom/mushroom`, or edit the paths in the service file:

```bash
sudo cp pi/mushroom-gateway.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now mushroom-gateway
journalctl -u mushroom-gateway -f       # its log
```

### Photo AI (optional)

The dashboard can check a photo for mushrooms. It uses MobileNetV2, a pretrained model that we did not train. Without these two packages, only this function is off:

```bash
pip install --user --break-system-packages onnxruntime pillow
sudo systemctl restart mushroom-gateway
```

Tested on a laptop on 25 Dec 2026 with photos from Wikimedia Commons: 23 of 30 oyster mushroom photos and 24 of 24 other photos were right. To repeat it: `python ai/check_photos.py <mushrooms> <others>`. The photo list is in `ai/data/photo_test_sources.json`.

## 3. Laptop, without boards

You need Python 3 and a running Mosquitto. On Windows:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r pi/requirements.txt numpy ziglang
.venv\Scripts\python pi/gateway.py
.venv\Scripts\python tools/fake_esp32.py     # second terminal
```

`fake_esp32.py` can also show faults: `--tank-empty`, `--sensor-fail`, `--offline 20`.

## 4. Train the AI

```bash
python ai/simulate.py                                   # make simulated data
python ai/from_db.py pi/greenhouse.db --session day1    # or use real data from the gateway
python ai/train.py && python ai/export_model.py && python ai/test_model.py
```

`ai/data/sim.csv` is not in Git. `simulate.py` makes the same file again, because its random seed is fixed. `test_model.py` needs Node.js.

The current model learned only from simulated data. See `ai/data/report.txt`.

## 5. Common problems

| What you see | Cause and fix |
|---|---|
| `AUTH_EXPIRE` again and again in the log | The Wi-Fi drops the board. A laptop hotspot did this; a 2.4 GHz phone hotspot works. One time at boot is normal. |
| `broker ... not reachable` | The IP of the broker changed, or a firewall blocks port 1883. Change `MQTT_HOST` and upload again. |
| `FAULT: water tank is empty` | The water sensor is dry or not connected. |
| FAULT `ai_tank` while misting | The humidity does not rise. The mist maker is not working, the water is empty, or the box is open. |
| The board does not start | BOOT was held down while the power came on. Release it and press RESET. |
| Mosquitto accepts only the laptop itself | Add `listener 1883` and `allow_anonymous true` to `mosquitto.conf`, restart it, and open port 1883 in the firewall. Use this only in a private network. |
