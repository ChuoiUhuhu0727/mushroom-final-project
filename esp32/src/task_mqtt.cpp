// MQTT task: Wi-Fi, telemetry, status and commands. The only user of PubSubClient.
#include <ArduinoJson.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include <atomic>
#include "app.h"
#include "secrets.h"

static WiFiClient net;
static PubSubClient mqtt(net);

// Written by the Wi-Fi event task, read by the MQTT task. WiFi.status() cannot be used:
// in Arduino core 2.0.17 it stays "connected" after a disconnect with reason AUTH_EXPIRE.
static std::atomic<bool> linkUp{false}, refused{false};

static void startWifi() {
  WiFi.disconnect(true);                   // radio off: every attempt starts clean
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  refused = false;                         // after disconnect(): its own event does not count
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
}

// Waiting time between attempts: 1, 2, 4, ... 30 s
struct Backoff {
  uint32_t wait = 1000, next = 0;
  bool ready(uint32_t now) const { return (int32_t)(now - next) >= 0; }
  void failed(uint32_t now) { next = now + wait; wait = min<uint32_t>(wait * 2, 30000); }
  void ok() { wait = 1000; next = 0; }
};

static void onCommand(char*, byte* payload, unsigned int length) {
  JsonDocument doc;
  if (deserializeJson(doc, payload, length)) { logLine("MQTT", "bad JSON command ignored"); return; }
  const char* cmd = doc["cmd"] | "";
  JsonVariant val = doc["val"];
  Event e{};
  if (!strcmp(cmd, "mist") && val.is<int>() && (val == 0 || val == 1)) {
    e.type = EV_CMD_MIST; e.value = val.as<int>();
  } else if (!strcmp(cmd, "fan") && val.is<int>() && val.as<int>() >= 0 && val.as<int>() <= 100) {
    e.type = EV_CMD_FAN; e.value = val.as<int>();
  } else if (!strcmp(cmd, "mode") && (val == "AUTO" || val == "MANUAL")) {
    e.type = EV_CMD_MODE; e.value = (int)(val == "AUTO" ? Mode::AUTO : Mode::MANUAL);
  } else if (!strcmp(cmd, "reset")) {
    e.type = EV_CMD_RESET;
  } else {
    logLine("MQTT", "unknown command ignored");
    return;
  }
  logLine("MQTT", "command %s %d", cmd, e.value);
  sendEvent(e);
}

static void publishJson(const char* topic, const JsonDocument& doc, bool retain) {
  char buf[480];
  size_t n = serializeJson(doc, buf, sizeof buf);
  if (n >= sizeof buf - 1 || !mqtt.publish(topic, (const uint8_t*)buf, n, retain))
    logLine("MQTT", "publish to %s failed", topic);
}

static float round1(float v) { return roundf(v * 10) / 10; }

static void sendTelemetry() {
  static uint32_t seq = 0;
  SystemState s = readState();             // copy, then release the mutex before the network
  JsonDocument d;
  d["seq"] = seq++;
  d["up"] = millis();
  if (isnan(s.t)) d["t"] = nullptr; else d["t"] = round1(s.t);
  if (isnan(s.h)) d["h"] = nullptr; else d["h"] = round1(s.h);
  if (s.tank < 0) d["tank"] = nullptr; else d["tank"] = s.tank;
  d["state"] = name(s.state);
  d["mode"] = name(s.mode);
  d["mist"] = (int)s.mist;
  d["fan"] = s.fan;
  d["ai"] = name(s.ai);
  d["conf"] = roundf(s.conf * 100) / 100;
  d["fault"] = s.fault;
  publishJson("greenhouse/telemetry", d, false);
}

static void sendStatus(uint32_t reconnects) {
  JsonDocument d;
  d["online"] = true;
  d["up_s"] = millis() / 1000;
  d["rssi"] = WiFi.RSSI();
  d["reconnects"] = reconnects;
  d["heap"] = ESP.getFreeHeap();
  JsonObject st = d["stack"].to<JsonObject>();     // bytes that were never used
  const TaskHandle_t tasks[] = {hControl, hSensor, hAi, hMqtt, hDisplay};
  for (TaskHandle_t h : tasks) st[pcTaskGetTaskName(h)] = uxTaskGetStackHighWaterMark(h);
  publishJson("greenhouse/status", d, true);
  logLine("MQTT", "stack free: Control=%u Sensor=%u AI=%u MQTT=%u Display=%u",
          uxTaskGetStackHighWaterMark(hControl), uxTaskGetStackHighWaterMark(hSensor),
          uxTaskGetStackHighWaterMark(hAi), uxTaskGetStackHighWaterMark(hMqtt),
          uxTaskGetStackHighWaterMark(hDisplay));
}

void mqttTask(void*) {
  WiFi.persistent(false);
  WiFi.setAutoReconnect(false);            // this task decides when to retry
  // Both run in the Wi-Fi event task, so they only set the flag and log
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t) { linkUp = true; }, ARDUINO_EVENT_WIFI_STA_GOT_IP);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) {
    linkUp = false;
    refused = true;
    int r = info.wifi_sta_disconnected.reason;
    logLine("WiFi", "disconnected, reason %d %s", r, WiFi.disconnectReasonName((wifi_err_reason_t)r));
  }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onCommand);
  mqtt.setBufferSize(512);
  mqtt.setSocketTimeout(5);

  Backoff wifiTry, mqttTry;
  bool wifiWas = false, mqttWas = false, connecting = false;
  int mqttFails = 0;
  uint32_t connectStart = 0, lastTelemetry = 0, lastStatus = 0, connections = 0;

  for (;;) {
    uint32_t now = millis();
    bool wifi = linkUp;
    if (wifi && !wifiWas) {
      logLine("MQTT", "Wi-Fi connected, IP %s", WiFi.localIP().toString().c_str());
      wifiTry.ok(); mqttTry.ok();
      connecting = false;
    } else if (!wifi) {
      if (wifiWas) logLine("MQTT", "Wi-Fi lost, control keeps running");
      // one attempt gets 10 s, but ends early when the access point refuses it
      if (connecting && (now - connectStart > 10000 || (refused && now - connectStart > 1500))) {
        connecting = false;
        wifiTry.failed(now);
        logLine("MQTT", "Wi-Fi attempt failed, next in %lu s", (unsigned long)(wifiTry.next - now) / 1000);
      }
      if (!connecting && wifiTry.ready(now)) {
        startWifi();
        connecting = true;
        connectStart = now;
      }
    }
    wifiWas = wifi;

    if (wifi && !mqtt.connected() && mqttTry.ready(now)) {
      if (mqtt.connect("yolouno-mushroom", nullptr, nullptr, "greenhouse/status", 0, true, "{\"online\":false}")) {
        mqtt.subscribe("greenhouse/cmd");
        mqttTry.ok();
        mqttFails = 0;
        connections++;
        lastStatus = now - STATUS_MS;                      // send a status right away
        logLine("MQTT", "broker connected (#%lu)", (unsigned long)connections);
      } else {
        mqttTry.failed(millis());
        logLine("MQTT", "broker %s not reachable (rc %d)", MQTT_HOST, mqtt.state());
        // The access point can forget us while our Wi-Fi still says "connected".
        if (++mqttFails >= 3) {
          mqttFails = 0;
          logLine("MQTT", "3 failures in a row, joining the Wi-Fi again");
          linkUp = false;
        }
      }
    }

    bool online = wifi && mqtt.connected();
    if (online) {
      mqtt.loop();
      if (now - lastTelemetry >= TELEMETRY_MS) { lastTelemetry = now; sendTelemetry(); }
      if (now - lastStatus >= STATUS_MS) { lastStatus = now; sendStatus(connections - 1); }
    } else if (mqttWas) {
      logLine("MQTT", "broker lost");
    }
    mqttWas = online;
    {
      Lock l(stateMutex);
      systemState.wifi = wifi;
      systemState.mqtt = online;
    }
    vTaskDelay(pdMS_TO_TICKS(MQTT_MS));
  }
}
