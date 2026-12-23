// State machine of the grow house. Plain C++ without Arduino, so the rules are
// tested on a laptop (test_host/test_core.cpp). Only the Control task uses it.
#pragma once
#include <math.h>
#include <stdint.h>
#include "config.h"

enum class State : uint8_t { IDLE, MISTING, VENTING, FAULT };
enum class Mode : uint8_t { AUTO, MANUAL };
enum class AiLabel : uint8_t { NORMAL, NEED_MIST, NEED_VENT, TANK_EMPTY };

inline const char* name(State s) {
  static const char* const n[] = {"IDLE", "MISTING", "VENTING", "FAULT"};
  return n[(int)s];
}
inline const char* name(Mode m) { return m == Mode::AUTO ? "AUTO" : "MANUAL"; }
inline const char* name(AiLabel a) {
  static const char* const n[] = {"normal", "need_mist", "need_vent", "tank_empty"};
  return n[(int)a];
}

class Fsm {
 public:
  // outputs
  State state = State::IDLE;
  Mode mode = Mode::AUTO;
  bool mist = false;
  uint8_t fan = 0;                 // percent
  const char* reason = "boot";     // why the last change happened

  const char* fault() const {
    return sensorFault_ ? "sensor" : tankFault_ ? "tank" : aiFault_ ? "ai_tank" : "";
  }

  // ---- events; now = millis() ----
  void onSensor(float t, float h, int tank, uint32_t now) {
    t_ = t; h_ = h;
    haveData_ = true;
    fails_ = 0;
    sensorFault_ = false;
    lastSensor_ = now;
    updateTank(tank);
    tick(now);
  }
  void onSensorFail(int tank, uint32_t now) {
    lastSensor_ = now;
    if (++fails_ >= SENSOR_FAIL_LIMIT) sensorFault_ = true;
    updateTank(tank);
    tick(now);
  }
  void onAi(AiLabel label, float conf, uint32_t now) {
    if (mode != Mode::AUTO || state == State::FAULT || conf < AI_MIN_CONF) {
      emptyCount_ = 0;
      return;
    }
    // "tank empty" has a meaning only while the mist maker is on
    bool empty = label == AiLabel::TANK_EMPTY && state == State::MISTING;
    emptyCount_ = empty ? emptyCount_ + 1 : 0;
    if (emptyCount_ >= AI_EMPTY_LIMIT) aiFault_ = true;
    if (state == State::IDLE && haveData_ && fails_ == 0) {
      // The AI may act earlier than the limits, but not when the job is already done
      if (label == AiLabel::NEED_MIST && h_ < H_MIST_OFF && rested(now)) go(State::MISTING, "AI need_mist", now);
      if (label == AiLabel::NEED_VENT && !aired()) go(State::VENTING, "AI need_vent", now);
    }
    tick(now);
  }
  void onMode(Mode m, uint32_t now) {
    if (m == mode) return;
    mode = m;
    if (state != State::FAULT) go(State::IDLE, "mode changed", now);
    tick(now);
  }
  bool onMistCommand(bool on, uint32_t now) {      // returns false if refused
    if (mode != Mode::MANUAL || state == State::FAULT) return false;
    if (on == mist) return true;                   // repeated "on" does not extend the 60 s
    uint8_t keepFan = fan;
    go(on ? State::MISTING : keepFan ? State::VENTING : State::IDLE, "command", now);
    fan = keepFan;
    return true;
  }
  bool onFanCommand(uint8_t pct, uint32_t now) {
    if (mode != Mode::MANUAL || state == State::FAULT || pct > 100) return false;
    if (!mist) go(pct ? State::VENTING : State::IDLE, "command", now);
    fan = pct;
    return true;
  }
  void onReset(uint32_t now) {
    if (!tankFault_) aiFault_ = false;             // gauge says empty: refill first
    tick(now);
  }
  void onButton(uint32_t now) {
    if (state == State::FAULT) onReset(now);
    else onMode(mode == Mode::AUTO ? Mode::MANUAL : Mode::AUTO, now);
  }

  // Time-based rules. Also called every 500 ms when no event arrives.
  void tick(uint32_t now) {
    if (now - lastSensor_ > SENSOR_STALE_MS) sensorFault_ = true;
    bool bad = sensorFault_ || tankFault_ || aiFault_;
    if (bad) lastBad_ = now;
    uint32_t held = now - since_;

    if (bad && state != State::FAULT) { go(State::FAULT, fault(), now); return; }

    switch (state) {
      case State::FAULT:
        if (!bad && now - lastBad_ >= FAULT_CLEAR_MS) go(State::IDLE, "fault cleared", now);
        break;
      case State::MISTING:
        if (held >= MIST_MAX_MS) stopMist("60 s limit", now);
        else if (mode == Mode::AUTO && h_ >= H_MIST_OFF) stopMist("humid enough", now);
        break;
      case State::VENTING:
        if (mode == Mode::AUTO && aired()) go(State::IDLE, "aired", now);
        else if (mode == Mode::AUTO && held >= VENT_MAX_MS) go(State::IDLE, "120 s limit", now);
        break;
      case State::IDLE:
        if (mode != Mode::AUTO || !haveData_ || fails_ > 0) break;
        if (h_ < H_MIST_ON && rested(now)) go(State::MISTING, "too dry", now);
        else if (h_ > H_VENT_ON) go(State::VENTING, "too humid", now);
        else if (t_ > T_VENT_ON) go(State::VENTING, "too hot", now);
        break;
    }
  }

 private:
  float t_ = 0, h_ = 0;
  bool haveData_ = false, sensorFault_ = false, tankFault_ = false, aiFault_ = false;
  bool everMisted_ = false;
  int fails_ = 0, emptyCount_ = 0;
  uint32_t since_ = 0, mistEnd_ = 0, lastSensor_ = 0, lastBad_ = 0;

  bool rested(uint32_t now) const { return !everMisted_ || now - mistEnd_ >= MIST_REST_MS; }
  bool aired() const { return h_ < H_VENT_OFF && t_ < T_VENT_OFF; }
  void updateTank(int tank) {                      // tank < 0: no level sensor
    if (tank < 0 || tank >= TANK_OK) tankFault_ = false;
    else if (tank < TANK_LOW) tankFault_ = true;
  }
  void stopMist(const char* why, uint32_t now) {   // in MANUAL the fan may stay on
    uint8_t keepFan = mode == Mode::MANUAL ? fan : 0;
    go(keepFan ? State::VENTING : State::IDLE, why, now);
    fan = keepFan;
  }
  void go(State next, const char* why, uint32_t now) {
    if (mist && next != State::MISTING) { mistEnd_ = now; everMisted_ = true; }
    state = next;
    since_ = now;
    reason = why;
    emptyCount_ = 0;
    mist = next == State::MISTING;
    fan = next == State::VENTING ? FAN_AUTO_PCT : 0;
  }
};
