// Shared types and RTOS objects. All of them are created in main.cpp.
#pragma once
#include <Arduino.h>
#include "ai_core.h"
#include "config.h"
#include "fsm.h"

enum EventType : uint8_t {
  EV_SENSOR, EV_SENSOR_FAIL, EV_AI, EV_CMD_MIST, EV_CMD_FAN, EV_CMD_MODE, EV_CMD_RESET, EV_BUTTON
};
struct Event {
  EventType type;
  int value;             // command value, or the AiLabel
  float t, h, conf;
  int tank;              // percent, -1 = no level sensor
};

struct SystemState {     // read and written only while holding stateMutex
  float t = NAN, h = NAN;
  int tank = -1;
  State state = State::IDLE;
  Mode mode = Mode::AUTO;
  bool mist = false;
  uint8_t fan = 0;
  const char* fault = "";
  AiLabel ai = AiLabel::NORMAL;
  float conf = 0;
  bool wifi = false, mqtt = false;
};

extern QueueHandle_t eventQueue;        // everything that Control must react to
extern QueueHandle_t aiQueue;           // length 1: the newest sample for the AI
extern SemaphoreHandle_t displaySem;    // binary: Control tells Display to redraw now
extern SemaphoreHandle_t stateMutex;    // protects systemState
extern SemaphoreHandle_t i2cMutex;      // DHT20 and LCD share one I2C bus
extern SystemState systemState;
extern TaskHandle_t hControl, hSensor, hAi, hMqtt, hDisplay;

void controlTask(void*);
void sensorTask(void*);
void aiTask(void*);
void mqttTask(void*);
void displayTask(void*);

// RAII lock: the mutex is always given back at the end of the block.
class Lock {
 public:
  explicit Lock(SemaphoreHandle_t m, TickType_t wait = portMAX_DELAY) : m_(m), ok_(xSemaphoreTake(m, wait) == pdTRUE) {}
  ~Lock() { if (ok_) xSemaphoreGive(m_); }
  Lock(const Lock&) = delete;
  Lock& operator=(const Lock&) = delete;
  explicit operator bool() const { return ok_; }
 private:
  SemaphoreHandle_t m_;
  bool ok_;
};

inline SystemState readState() { Lock l(stateMutex); return systemState; }

void sendEvent(const Event& e);                      // never blocks; logs when the queue is full
void logLine(const char* task, const char* fmt, ...) __attribute__((format(printf, 2, 3)));
