# Hardware

![Top view of the grow house with every part labelled](../docs/images/hardware-top.jpg)

The wet room is on the left: fan, humidity sensor, water cup and mist maker. The dry room is on the right: all boards.

## Parts and pins

| Part | Connected to | Used for |
|---|---|---|
| YoloUNO (ESP32-S3) | own 5 V charger, 2 A or more | sensors, control, AI |
| Raspberry Pi 4 | Wi-Fi only, own USB-C power | broker, database, dashboard |
| DHT20 | SDA GPIO11, SCL GPIO12, 3.3 V | temperature, humidity |
| LCD 16x2 (I2C) | the same I2C bus | local display |
| WS-V1 water sensor | S to A0 (GPIO1), + to **3.3 V** | water level |
| 5 V relay, active HIGH | IN to D3 (GPIO6) | switches the mist maker |
| Mist maker, 5 V | relay COM and NO, own USB charger | adds humidity |
| L298N | IN1 to D4 (GPIO7), IN2 to GND | drives the fan |
| Fan 3010, 5 V | L298N OUT1 and OUT2 | moves the air |
| BOOT button | GPIO0, on the board | AUTO/MANUAL, fault reset |

Unplug the power before you change a wire. All GPIO pins accept 3.3 V at most.

Every wire, step by step: [WIRING.vi.md](WIRING.vi.md) (Vietnamese).

## Why it is wired this way

- **The mist maker has its own charger.** Its current must not pull down the voltage of the YoloUNO.
- **Relay and L298N.** A GPIO pin cannot supply enough current for the mist maker or the fan.
- **Water sensor on ADC1.** On this chip, ADC2 does not work reliably while Wi-Fi is on.
- **Fan duty from 65 %.** The L298N loses more than 1 V. Our fan does not start below 60 %, so 1–100 % is mapped to 65–100 % PWM.

## Acrylic box

![Drawing of the box with its parts](enclosure/assembled.png)

[`enclosure/make_box.py`](enclosure/make_box.py) draws the box and checks that the plates fit. Send the two DXF files to the laser cutter: [3 mm plates](enclosure/cut_3mm.dxf) and the [5 mm base](enclosure/cut_5mm_base.dxf). [labelled_plates.pdf](enclosure/labelled_plates.pdf) shows which plate is which.

```bash
pip install ezdxf shapely matplotlib
python hardware/enclosure/make_box.py
```
