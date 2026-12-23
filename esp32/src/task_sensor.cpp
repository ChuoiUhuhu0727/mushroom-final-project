// Sensor task: button every 20 ms, DHT20 and tank level every 2 s.
#include <DHT20.h>
#include <driver/adc.h>
#include <driver/gpio.h>
#include <esp_task_wdt.h>
#include "app.h"

static constexpr int ADC_SAMPLES = 16;

static int tankRaw = 0;                  // shown in the log, needed for calibration

static void setupTank() {
  analogRead(PIN_TANK_ADC);              // configures the pin and the 0..3.1 V range
  // A loose wire must read 0 (= empty = stop), not a random level. analogRead() would
  // switch this resistor off again, so readTank() uses adc1_get_raw() instead.
  gpio_pulldown_en((gpio_num_t)PIN_TANK_ADC);
}

// Moving average of the last 16 ADC readings, in percent.
static int readTank() {
  static int buf[ADC_SAMPLES], pos = 0, count = 0;
  static long sum = 0;
  int raw = adc1_get_raw((adc1_channel_t)digitalPinToAnalogChannel(PIN_TANK_ADC));
  sum += raw - buf[pos];
  buf[pos] = raw;
  pos = (pos + 1) % ADC_SAMPLES;
  if (count < ADC_SAMPLES) count++;
  tankRaw = sum / count;
  return constrain(map(tankRaw, TANK_RAW_EMPTY, TANK_RAW_FULL, 0, 100), 0, 100);
}

// True once per press. The level must stay the same for 3 reads (60 ms).
static bool buttonPressed() {
  static bool stable = false;
  static int same = 0;
  bool down = digitalRead(PIN_BUTTON) == LOW || digitalRead(PIN_BUTTON_BOOT) == LOW;
  same = down == stable ? 0 : same + 1;
  if (same < 3) return false;
  same = 0;
  stable = down;
  return down;
}

void sensorTask(void*) {
  DHT20 dht(&Wire);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_BUTTON_BOOT, INPUT_PULLUP);
  if (HAS_TANK_SENSOR) setupTank();
  esp_task_wdt_add(nullptr);

  constexpr uint32_t ROUND = SENSOR_MS / BUTTON_MS;   // 100 steps of 20 ms
  constexpr uint32_t READ_STEP = 5;                   // the DHT20 needs 80 ms to measure
  uint32_t step = 0;
  int tank = -1;
  bool requested = false;
  TickType_t wake = xTaskGetTickCount();

  for (;;) {
    if (buttonPressed()) {
      logLine("Sensor", "button pressed");
      sendEvent({EV_BUTTON, 0, 0, 0, 0, 0});
    }
    if (HAS_TANK_SENSOR) tank = readTank();

    // The bus is free for the LCD while the DHT20 measures (steps 0 to 5).
    if (step == 0) {
      Lock l(i2cMutex, pdMS_TO_TICKS(1500));
      requested = l && dht.requestData() == 0;
    } else if (step == READ_STEP) {
      bool ok = false;
      if (requested) {
        Lock l(i2cMutex, pdMS_TO_TICKS(1500));
        ok = l && dht.readData() > 0 && dht.convert() == DHT20_OK;
      }
      float t = dht.getTemperature(), h = dht.getHumidity();
      ok = ok && h > 0 && h <= 100 && t > -40 && t < 80;
      bool mist;
      {
        Lock l(stateMutex);
        systemState.t = ok ? t : NAN;
        systemState.h = ok ? h : NAN;
        systemState.tank = tank;
        mist = systemState.mist;
      }
      if (ok) {
        Sample s{t, h, mist ? 1.0f : 0.0f};
        xQueueOverwrite(aiQueue, &s);
        sendEvent({EV_SENSOR, 0, t, h, 0, tank});
        logLine("Sensor", "t=%.1f h=%.1f tank=%d%% raw=%d", t, h, tank, tankRaw);
      } else {
        sendEvent({EV_SENSOR_FAIL, 0, 0, 0, 0, tank});
        logLine("Sensor", "DHT20 read failed, tank=%d%% raw=%d", tank, tankRaw);
      }
    }
    step = (step + 1) % ROUND;
    esp_task_wdt_reset();
    vTaskDelayUntil(&wake, pdMS_TO_TICKS(BUTTON_MS));
  }
}
