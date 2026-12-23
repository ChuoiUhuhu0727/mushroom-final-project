// Laptop test for the board logic that needs no hardware. Started by ai/test_model.py.
//   test_core fsm : checks the state machine rules
//   test_core ai  : reads windows (90 numbers each) from stdin, prints features and result
#include <stdio.h>
#include <string.h>
#include "../include/ai_core.h"
#include "../include/fsm.h"

static int failed = 0, total = 0;
#define CHECK(c) do { total++; if (!(c)) { failed++; printf("FAIL line %d: %s\n", __LINE__, #c); } } while (0)

struct Rig {                              // state machine + clock + steady sensor
  Fsm f; uint32_t now = 0; float t = 25, h = 85; int tank = 80; bool dead = false;
  void run(uint32_t ms) {                 // 500 ms ticks, sensor every 2 s
    for (uint32_t end = now + ms; now < end;) {
      now += 500;
      if (now % 2000 == 0) { if (dead) f.onSensorFail(tank, now); else f.onSensor(t, h, tank, now); }
      f.tick(now);
    }
  }
  void ai(AiLabel l, float c = 0.9f) { f.onAi(l, c, now); }
};

static void testFsm() {
  { Rig r; r.run(4000); CHECK(r.f.state == State::IDLE); CHECK(!r.f.mist && r.f.fan == 0); }
  { Rig r; r.h = 79; r.run(2000); CHECK(r.f.state == State::MISTING && r.f.mist);      // dry
    r.h = 88; r.run(2000); CHECK(r.f.state == State::IDLE && !r.f.mist); }             // humid enough
  { Rig r; r.h = 70; r.run(2000); r.run(59000); CHECK(r.f.mist);                       // 60 s limit
    r.run(1500); CHECK(!r.f.mist);
    r.run(27000); CHECK(!r.f.mist); r.run(5000); CHECK(r.f.mist); }                    // 30 s rest
  { Rig r; r.h = 93; r.run(2000); CHECK(r.f.state == State::VENTING && r.f.fan == FAN_AUTO_PCT && !r.f.mist);
    r.h = 87; r.run(2000); CHECK(r.f.state == State::IDLE && r.f.fan == 0); }
  { Rig r; r.t = 31; r.run(2000); CHECK(r.f.state == State::VENTING);
    r.t = 29.5f; r.run(4000); CHECK(r.f.state == State::VENTING);
    r.t = 28; r.run(2000); CHECK(r.f.state == State::IDLE); }
  // sensor fault: third failure stops the mist, 10 s of good data clears it
  { Rig r; r.h = 70; r.run(2000); r.dead = true; r.run(4000); CHECK(r.f.mist);
    r.run(2000); CHECK(r.f.state == State::FAULT && !r.f.mist); CHECK(!strcmp(r.f.fault(), "sensor"));
    r.h = 85; r.dead = false; r.run(8000); CHECK(r.f.state == State::FAULT);
    r.run(6000); CHECK(r.f.state == State::IDLE); }
  // the Sensor task hangs: no events at all
  { Rig r; r.h = 70; r.run(2000); for (int i = 0; i < 25; i++) { r.now += 500; r.f.tick(r.now); }
    CHECK(r.f.state == State::FAULT && !r.f.mist); }
  // tank gauge, with hysteresis
  { Rig r; r.h = 70; r.run(2000); r.tank = 9; r.run(2000); CHECK(r.f.state == State::FAULT && !r.f.mist);
    r.tank = 12; r.run(20000); CHECK(r.f.state == State::FAULT);
    r.h = 85; r.tank = 50; r.run(14000); CHECK(r.f.state == State::IDLE); }
  { Rig r; r.tank = -1; r.run(4000); CHECK(r.f.state == State::IDLE); }                // no gauge
  // AI: acts early, needs confidence, tank_empty twice in a row while misting
  { Rig r; r.h = 82; r.run(2000); r.ai(AiLabel::NEED_MIST, 0.6f); CHECK(!r.f.mist);
    r.ai(AiLabel::NEED_MIST); CHECK(r.f.mist);
    r.ai(AiLabel::TANK_EMPTY); CHECK(r.f.mist); r.ai(AiLabel::NORMAL); r.ai(AiLabel::TANK_EMPTY); CHECK(r.f.mist);
    r.ai(AiLabel::TANK_EMPTY); CHECK(r.f.state == State::FAULT && !r.f.mist); CHECK(!strcmp(r.f.fault(), "ai_tank"));
    r.run(60000); CHECK(r.f.state == State::FAULT);                                    // waits for a person
    r.f.onButton(r.now); r.run(12000); CHECK(r.f.state == State::IDLE && r.f.mode == Mode::AUTO); }
  { Rig r; r.run(2000); r.ai(AiLabel::TANK_EMPTY); r.ai(AiLabel::TANK_EMPTY); CHECK(r.f.state == State::IDLE); }
  { Rig r; r.h = 90; r.run(2000); r.ai(AiLabel::NEED_MIST); CHECK(!r.f.mist); r.ai(AiLabel::NEED_VENT);
    CHECK(r.f.state == State::VENTING); }
  // MANUAL
  { Rig r; r.run(2000); CHECK(!r.f.onMistCommand(true, r.now));                        // refused in AUTO
    r.f.onMode(Mode::MANUAL, r.now); r.h = 60; r.run(4000); CHECK(!r.f.mist);
    r.ai(AiLabel::NEED_MIST); CHECK(!r.f.mist);
    CHECK(r.f.onFanCommand(50, r.now) && r.f.fan == 50);
    CHECK(r.f.onMistCommand(true, r.now) && r.f.mist && r.f.fan == 50);
    r.run(30000); r.f.onMistCommand(true, r.now); r.run(31000); CHECK(!r.f.mist && r.f.fan == 50);
    r.f.onMistCommand(true, r.now); r.dead = true; r.run(8000);
    CHECK(r.f.state == State::FAULT && !r.f.mist && r.f.fan == 0);
    CHECK(!r.f.onMistCommand(true, r.now)); }
  { Rig r; r.run(2000); r.f.onButton(r.now); CHECK(r.f.mode == Mode::MANUAL); r.f.onButton(r.now); CHECK(r.f.mode == Mode::AUTO); }
  // millis() wraps to 0 after 49.7 days
  { Rig r; r.now = 0xFFFFFFFFu - 20000; r.now -= r.now % 2000; r.h = 70; r.f.onSensor(25, 70, 80, r.now); CHECK(r.f.mist);
    for (int i = 0; i < 130; i++) { r.now += 500; r.f.onSensor(25, 70, 80, r.now); if (i == 110) CHECK(r.f.mist); }
    CHECK(!r.f.mist && r.f.state == State::IDLE); }
}

// The whole decision chain of the board: air -> samples -> AI -> state machine.
// Returns the second at which FAULT started, or -1.
static int closedLoop(float mistPerS, float lossPerS, float h, int seconds, int phase) {
  Fsm f;
  Sample w[AI_WINDOW];
  int n = 0;
  for (int s = 0; s < seconds; s += 2) {
    uint32_t now = s * 1000u + 1;
    h += 2 * ((f.mist ? mistPerS : 0) - lossPerS);
    if (h < 40) h = 40;
    if (n == AI_WINDOW) { memmove(w, w + 1, sizeof(Sample) * (AI_WINDOW - 1)); n--; }
    w[n++] = {26, h, f.mist ? 1.0f : 0.0f};
    f.onSensor(26, h, 80, now);           // the gauge says 80 %: only the AI can notice
    if (n == AI_WINDOW && s % 10 == phase) {
      float x[N_IN], p[N_OUT];
      extractFeatures(w, x);
      int best = infer(x, p);
      f.onAi((AiLabel)best, p[best], now);
    }
    if (f.state == State::FAULT) return s;
  }
  return -1;
}

static void testClosedLoop() {
  for (int phase = 0; phase < 10; phase += 2) {
    CHECK(closedLoop(0.25f, 0.03f, 84, 1800, phase) == -1);    // healthy for 30 min
    CHECK(closedLoop(0.20f, 0.02f, 70, 1800, phase) == -1);    // healthy, very dry start
    int flat = closedLoop(0, 0, 78, 600, phase), falling = closedLoop(0, 0.03f, 84, 600, phase);
    printf("closed loop, AI phase %d s: FAULT after %d s (flat), %d s (falling)\n", phase, flat, falling);
    CHECK(flat > 0 && flat <= 200);
    CHECK(falling > 0 && falling <= 400);
  }
}

int main(int argc, char** argv) {
  if (argc > 1 && !strcmp(argv[1], "ai")) {
    Sample w[AI_WINDOW];
    for (;;) {
      for (Sample& s : w) if (scanf("%f %f %f", &s.t, &s.h, &s.mist) != 3) return 0;
      float x[N_IN], p[N_OUT];
      extractFeatures(w, x);
      int best = infer(x, p);
      for (float v : x) printf("%.9g ", v);
      for (float v : p) printf("%.9g ", v);
      printf("%d\n", best);
    }
  }
  testFsm();
  testClosedLoop();
  printf("FSM and closed loop: %d/%d checks passed\n", total - failed, total);
  return failed != 0;
}
