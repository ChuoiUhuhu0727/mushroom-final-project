// Control task: the only task that drives the mist maker and the fan.
#include <esp_task_wdt.h>
#include "app.h"

static constexpr uint8_t FAN_CHANNEL = 0;

// Percent asked for -> 8-bit PWM value. 0 is really off.
static uint32_t fanDuty(uint8_t pct) {
  if (pct == 0) return 0;
  return (FAN_MIN_DUTY + (100 - FAN_MIN_DUTY) * pct / 100) * 255 / 100;
}

static void writeOutputs(const Fsm& f) {
  digitalWrite(PIN_MIST, f.mist == MIST_ACTIVE_HIGH ? HIGH : LOW);
  ledcWrite(FAN_CHANNEL, fanDuty(f.fan));
}

static void handle(Fsm& f, const Event& e, uint32_t now) {
  bool ok = true;
  switch (e.type) {
    case EV_SENSOR:      f.onSensor(e.t, e.h, e.tank, now); break;
    case EV_SENSOR_FAIL: f.onSensorFail(e.tank, now); break;
    case EV_AI:          f.onAi((AiLabel)e.value, e.conf, now); break;
    case EV_CMD_MIST:    ok = f.onMistCommand(e.value, now); break;
    case EV_CMD_FAN:     ok = f.onFanCommand(e.value, now); break;
    case EV_CMD_MODE:    f.onMode((Mode)e.value, now); break;
    case EV_CMD_RESET:   f.onReset(now); break;
    case EV_BUTTON:      f.onButton(now); break;
  }
  if (!ok) logLine("Control", "command refused in %s/%s", name(f.mode), name(f.state));
}

void controlTask(void*) {
  Fsm fsm;
  State lastState = fsm.state;
  Mode lastMode = fsm.mode;
  ledcSetup(FAN_CHANNEL, FAN_PWM_HZ, 8);
  ledcAttachPin(PIN_FAN, FAN_CHANNEL);
  writeOutputs(fsm);
  esp_task_wdt_add(nullptr);

  for (;;) {
    Event e;
    bool got = xQueueReceive(eventQueue, &e, pdMS_TO_TICKS(CONTROL_TIMEOUT_MS)) == pdTRUE;
    uint32_t now = millis();
    if (got) handle(fsm, e, now);
    fsm.tick(now);                        // time limits work even without events
    writeOutputs(fsm);                    // outputs first, reporting after
    esp_task_wdt_reset();

    {
      Lock l(stateMutex);
      systemState.state = fsm.state;
      systemState.mode = fsm.mode;
      systemState.mist = fsm.mist;
      systemState.fan = fsm.fan;
      systemState.fault = fsm.fault();
    }
    if (fsm.state != lastState || fsm.mode != lastMode) {
      logLine("Control", "%s -> %s (%s) mode=%s mist=%d fan=%d", name(lastState), name(fsm.state),
              fsm.reason, name(fsm.mode), fsm.mist, fsm.fan);
      lastState = fsm.state;
      lastMode = fsm.mode;
      xSemaphoreGive(displaySem);
    }
  }
}
