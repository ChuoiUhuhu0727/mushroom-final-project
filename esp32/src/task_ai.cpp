// AI task: keeps the last 60 s of samples and classifies them every 10 s.
#include "app.h"

void aiTask(void*) {
  static Sample window[AI_WINDOW];        // oldest first
  int count = 0;
  uint32_t lastSample = 0, lastRun = 0;

  for (;;) {
    Sample s;
    if (xQueueReceive(aiQueue, &s, portMAX_DELAY) != pdTRUE) continue;
    uint32_t now = millis();
    if (count > 0 && now - lastSample > 3 * SENSOR_MS) {
      count = 0;                          // gap: old and new samples do not belong together
      logLine("AI", "gap in the data, window restarted");
      Lock l(stateMutex);
      systemState.ai = AiLabel::NORMAL;
      systemState.conf = 0;
    }
    lastSample = now;
    if (count == AI_WINDOW) {
      memmove(window, window + 1, sizeof(Sample) * (AI_WINDOW - 1));
      count--;
    }
    window[count++] = s;
    // Samples come every 2 s with about 1 ms of jitter; the 1 s margin keeps the 10 s period.
    if (count < AI_WINDOW || now - lastRun < AI_MS - SENSOR_MS / 2) continue;  // under 60 s: stay "normal"
    lastRun = now;

    float x[N_IN], prob[N_OUT];
    uint32_t t0 = micros();
    extractFeatures(window, x);
    int best = infer(x, prob);
    uint32_t us = micros() - t0;
    {
      Lock l(stateMutex);
      systemState.ai = (AiLabel)best;
      systemState.conf = prob[best];
    }
    sendEvent({EV_AI, best, 0, 0, prob[best], 0});
    logLine("AI", "%s conf=%.2f time=%lu us (h=%.1f slope=%.2f/min mist=%.2f dh=%.1f)",
            name((AiLabel)best), prob[best], (unsigned long)us, x[0], x[2], x[5], x[6]);
  }
}
