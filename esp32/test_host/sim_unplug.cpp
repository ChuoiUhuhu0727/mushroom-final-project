// SIMULATION on a laptop, not a board recording. Runs the real fsm.h, ai_core.h and
// model.h on a list of sensor readings. Started by tools/sim_unplug.py.
// The timing rules around them copy task_sensor.cpp, task_ai.cpp and task_control.cpp.
//   stdin, one reading per line:  <ms> <1 = read ok, 0 = read failed> <t> <h> <tank>
//   or: loop <fall of humidity, %/s>
//   argument 1: time of the last AI run before the list starts (0 = none)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../include/ai_core.h"
#include "../include/fsm.h"

static Fsm f;
static State last = State::IDLE;

static void report(uint32_t now) {        // like the end of controlTask
  if (f.state == last) return;
  printf("[%lu] [Control] %s -> %s (%s) mist=%d fan=%d\n", (unsigned long)now, name(last),
         name(f.state), f.reason, f.mist, f.fan);
  last = f.state;
}

// Closed loop with a simple air model: the humidity falls slowly until misting starts by itself,
// but the mist maker is unplugged. Prints the seconds from the start of misting to FAULT.
static void loop(float fallPerS) {
  Sample w[AI_WINDOW];
  int count = 0, start = -1;
  float h = 84;
  for (int s = 0; s < 1800; s += 2) {
    if (f.mist && start < 0) start = s;
    h -= 2 * (start < 0 ? 0.05f : fallPerS);
    bool mist = f.mist;
    f.onSensor(25, h, 80, s * 1000u + 1);
    if (count == AI_WINDOW) { memmove(w, w + 1, sizeof(Sample) * (AI_WINDOW - 1)); count--; }
    w[count++] = {25, h, mist ? 1.0f : 0.0f};
    if (count == AI_WINDOW && s % 10 == 8) {
      float x[N_IN], p[N_OUT];
      extractFeatures(w, x);
      int best = infer(x, p);
      f.onAi((AiLabel)best, p[best], s * 1000u + 1);
    }
    if (f.state == State::FAULT) { printf("%d", s - start); return; }
  }
  printf("none in 30 min");
}

int main(int argc, char** argv) {
  if (argc > 2 && !strcmp(argv[1], "loop")) { loop(atof(argv[2])); return 0; }
  Sample w[AI_WINDOW];
  int count = 0, ok, tank;
  uint32_t lastSample = 0, lastRun = argc > 1 ? strtoul(argv[1], nullptr, 10) : 0, prev = 0;
  unsigned long ms;
  float t, h;
  while (scanf("%lu %d %f %f %d", &ms, &ok, &t, &h, &tank) == 5) {
    uint32_t now = ms;
    // the Control task wakes up every 500 ms when no event arrives
    if (prev) for (uint32_t k = prev + 500; k < now; k += 500) { f.tick(k); report(k); }
    prev = now;
    bool mist = f.mist;                   // the sample carries the output before this event
    if (!ok) {
      printf("[%lu] [Sensor] DHT20 read failed, tank=%d%%\n", ms, tank);
      f.onSensorFail(tank, now);
      report(now);
      continue;                           // no sample for the AI
    }
    printf("[%lu] [Sensor] t=%.1f h=%.1f tank=%d%%\n", ms, t, h, tank);
    f.onSensor(t, h, tank, now);
    f.tick(now);
    report(now);

    if (count > 0 && now - lastSample > 3 * SENSOR_MS) {
      count = 0;
      printf("[%lu] [AI] gap in the data, window restarted\n", ms);
    }
    lastSample = now;
    if (count == AI_WINDOW) { memmove(w, w + 1, sizeof(Sample) * (AI_WINDOW - 1)); count--; }
    w[count++] = {t, h, mist ? 1.0f : 0.0f};
    if (count < AI_WINDOW || now - lastRun < AI_MS - SENSOR_MS / 2) continue;
    lastRun = now;
    float x[N_IN], p[N_OUT];
    extractFeatures(w, x);
    int best = infer(x, p);
    printf("[%lu] [AI] %s conf=%.2f (h=%.1f slope=%.2f/min mist=%.2f dh=%.1f)\n", ms,
           name((AiLabel)best), p[best], x[0], x[2], x[5], x[6]);
    f.onAi((AiLabel)best, p[best], now);
    report(now);
  }
}
