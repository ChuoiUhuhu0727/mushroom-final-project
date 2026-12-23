// Smart Mushroom Grow House - ESP32-S3 (YoloUNO). Creates the RTOS objects and 5 tasks.
#include <Wire.h>
#include <esp_task_wdt.h>
#include "app.h"

QueueHandle_t eventQueue, aiQueue;
SemaphoreHandle_t displaySem, stateMutex, i2cMutex;
SystemState systemState;
static SemaphoreHandle_t logMutex;
TaskHandle_t hControl, hSensor, hAi, hMqtt, hDisplay;

void logLine(const char* task, const char* fmt, ...) {
  char text[200], line[240];
  va_list args;
  va_start(args, fmt);
  vsnprintf(text, sizeof text, fmt, args);
  va_end(args);
  snprintf(line, sizeof line, "[%lu] [%s] %s\n", (unsigned long)millis(), task, text);
  // With a 0 ms timeout, Serial drops a line when another task is printing at the same
  // moment. Waiting here for our turn keeps every line; the wait is well under 1 ms.
  Lock l(logMutex);
  // When nobody reads the log, the buffer fills up. Writing into a full buffer makes the
  // USB driver of Arduino core 2.0.17 stop for good, so skip the line and count it.
  static uint32_t skipped = 0;
  if (Serial.availableForWrite() < (int)strlen(line) + 60) { skipped++; return; }
  if (skipped) { Serial.printf("[%lu] [Log] %lu lines skipped, nobody was reading\n", (unsigned long)millis(), (unsigned long)skipped); skipped = 0; }
  Serial.print(line);
}

void sendEvent(const Event& e) {
  if (xQueueSend(eventQueue, &e, 0) != pdTRUE) logLine("Queue", "eventQueue full, event %d lost", e.type);
}

static void must(bool ok, const char* what) {
  if (ok) return;
  logLine("Main", "cannot create %s, restarting", what);
  delay(1000);
  ESP.restart();
}

void setup() {
  // Safety first: mist maker OFF before anything else can fail
  digitalWrite(PIN_MIST, MIST_ACTIVE_HIGH ? LOW : HIGH);
  pinMode(PIN_MIST, OUTPUT);
  digitalWrite(PIN_MIST, MIST_ACTIVE_HIGH ? LOW : HIGH);

  logMutex = xSemaphoreCreateMutex();
  if (!logMutex) ESP.restart();
  Serial.setTxBufferSize(2048);
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);              // do not wait when no serial monitor is open
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setTimeOut(50);

  eventQueue = xQueueCreate(16, sizeof(Event));
  aiQueue = xQueueCreate(1, sizeof(Sample));
  displaySem = xSemaphoreCreateBinary();
  stateMutex = xSemaphoreCreateMutex();
  i2cMutex = xSemaphoreCreateMutex();
  must(eventQueue && aiQueue && displaySem && stateMutex && i2cMutex, "RTOS objects");

  // A task that hangs for 10 s reboots the board; setup() then turns the mist off.
  esp_task_wdt_init(WATCHDOG_S, true);

  //                       function     name       stack  arg      prio  handle
  must(xTaskCreate(controlTask, "Control", 4096, nullptr, 4, &hControl) == pdPASS, "Control");
  must(xTaskCreate(sensorTask,  "Sensor",  4096, nullptr, 3, &hSensor)  == pdPASS, "Sensor");
  must(xTaskCreate(aiTask,      "AI",      8192, nullptr, 2, &hAi)      == pdPASS, "AI");
  must(xTaskCreate(mqttTask,    "MQTT",    8192, nullptr, 2, &hMqtt)    == pdPASS, "MQTT");
  must(xTaskCreate(displayTask, "Display", 4096, nullptr, 1, &hDisplay) == pdPASS, "Display");
  logLine("Main", "5 tasks started, reset reason %d", (int)esp_reset_reason());
}

void loop() { vTaskDelete(nullptr); }    // everything runs in the tasks
