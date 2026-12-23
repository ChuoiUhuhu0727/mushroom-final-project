// All settings in one place. GPIO numbers are written directly, because the board
// file borrows the M5Stack ATOMS3 variant and its D2/A0 names would be wrong.
#pragma once
#include <stdint.h>

// ---- what is really connected ----
// WS-V1 water sensor on A0. If its wire falls off, the pin is pulled to 0 and the
// system stops with a tank fault. Set to false only to run without the sensor.
constexpr bool HAS_TANK_SENSOR = true;
constexpr bool MIST_ACTIVE_HIGH = true;       // our 1-channel relay module turns on with HIGH

// ---- pins ----
constexpr uint8_t PIN_SDA = 11, PIN_SCL = 12;
constexpr uint8_t PIN_TANK_ADC = 1;           // A0, ADC1 (ADC2 does not work with Wi-Fi)
constexpr uint8_t PIN_MIST = 6;               // D3 -> relay IN; the relay switches the USB humidifier
constexpr uint8_t PIN_FAN = 7;                // D4 -> L298N IN1 (IN2 to GND, ENA jumper on)
constexpr uint8_t PIN_BUTTON = 5;             // D2, 6x6 push button to GND, LOW when pressed
constexpr uint8_t PIN_BUTTON_BOOT = 0;        // BOOT button on the board does the same job
constexpr uint8_t PIN_PIXEL = 45;
constexpr uint8_t LCD_ADDRESSES[] = {0x21, 0x27, 0x3F};

// ---- WS-V1 calibration (raw 0..4095, sensor powered from 3.3 V) ----
// Measured on our sensor on 2026-12-23 (evidence/2026-12-23_tank_calibration.txt):
// dry 0, tip about 0.5 cm in water 58, metal traces under water 1978.
// With these values the 10 % stop level is raw 240, a little above the 0.5 cm mark.
constexpr int TANK_RAW_EMPTY = 50, TANK_RAW_FULL = 1950;

// ---- fan 3010 5 V behind the L298N ----
// The L298N loses more than 1 V, so the 5 V fan cannot start at a low duty cycle.
// 1..100 % is therefore mapped to FAN_MIN_DUTY..100 %. Tune both on the real fan.
constexpr uint32_t FAN_PWM_HZ = 500;
constexpr int FAN_MIN_DUTY = 60;

// ---- state machine ----
constexpr float H_MIST_ON = 80, H_MIST_OFF = 88, H_VENT_ON = 92, H_VENT_OFF = 88;
constexpr float T_VENT_ON = 30, T_VENT_OFF = 29;
constexpr uint32_t MIST_MAX_MS = 60000, MIST_REST_MS = 30000, VENT_MAX_MS = 120000;
constexpr int TANK_LOW = 10, TANK_OK = 15;    // two levels, so the fault does not flicker
constexpr int SENSOR_FAIL_LIMIT = 3;
constexpr uint32_t SENSOR_STALE_MS = 10000;   // no sensor event at all: also a fault
constexpr uint32_t FAULT_CLEAR_MS = 10000;
constexpr uint8_t FAN_AUTO_PCT = 100;
constexpr float AI_MIN_CONF = 0.7f;
constexpr int AI_EMPTY_LIMIT = 2;

// ---- task timing ----
constexpr uint32_t CONTROL_TIMEOUT_MS = 500, BUTTON_MS = 20, SENSOR_MS = 2000;
constexpr uint32_t AI_MS = 10000, MQTT_MS = 50, TELEMETRY_MS = 2000, STATUS_MS = 10000;
constexpr uint32_t DISPLAY_MS = 500;
constexpr uint32_t WATCHDOG_S = 10;
