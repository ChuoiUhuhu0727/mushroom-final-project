// All settings in one place. GPIO numbers are written directly, because the board
// file borrows the M5Stack ATOMS3 variant and its D2/A0 names would be wrong.
#pragma once
#include <stdint.h>

// ---- what is really connected ----
// false until the level sensor (or a potentiometer) is wired to A0. An open ADC pin
// reads random values, so without it the tank level is reported as "none".
constexpr bool HAS_TANK_SENSOR = false;
constexpr bool MIST_ACTIVE_HIGH = true;       // false for a relay that turns on with LOW

// ---- pins ----
constexpr uint8_t PIN_SDA = 11, PIN_SCL = 12;
constexpr uint8_t PIN_TANK_ADC = 1;           // A0, ADC1 (ADC2 does not work with Wi-Fi)
constexpr uint8_t PIN_MIST = 6;               // D3
constexpr uint8_t PIN_FAN = 7;                // D4
constexpr uint8_t PIN_BUTTON = 0;             // BOOT button, LOW when pressed
constexpr uint8_t PIN_PIXEL = 45;
constexpr uint8_t LCD_ADDRESSES[] = {0x21, 0x27, 0x3F};

// ---- tank ADC calibration (raw 0..4095) ----
constexpr int TANK_RAW_EMPTY = 0, TANK_RAW_FULL = 4095;

// ---- state machine ----
constexpr float H_MIST_ON = 80, H_MIST_OFF = 88, H_VENT_ON = 92, H_VENT_OFF = 88;
constexpr float T_VENT_ON = 30, T_VENT_OFF = 29;
constexpr uint32_t MIST_MAX_MS = 60000, MIST_REST_MS = 30000, VENT_MAX_MS = 120000;
constexpr int TANK_LOW = 10, TANK_OK = 15;    // two levels, so the fault does not flicker
constexpr int SENSOR_FAIL_LIMIT = 3;
constexpr uint32_t SENSOR_STALE_MS = 10000;   // no sensor event at all: also a fault
constexpr uint32_t FAULT_CLEAR_MS = 10000;
constexpr uint8_t FAN_AUTO_PCT = 80;
constexpr float AI_MIN_CONF = 0.7f;
constexpr int AI_EMPTY_LIMIT = 2;

// ---- task timing ----
constexpr uint32_t CONTROL_TIMEOUT_MS = 500, BUTTON_MS = 20, SENSOR_MS = 2000;
constexpr uint32_t AI_MS = 10000, MQTT_MS = 50, TELEMETRY_MS = 2000, STATUS_MS = 10000;
constexpr uint32_t DISPLAY_MS = 500;
constexpr uint32_t WATCHDOG_S = 10;
