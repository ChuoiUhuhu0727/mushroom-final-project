// Test of the humidifier behind the relay. Not the real firmware: no Wi-Fi, no AI, no tank check.
// Press BOOT: 3 rounds of 10 s mist and 10 s pause. Press BOOT again to stop at once.
#include <Arduino.h>
#include <DHT20.h>
#include <LiquidCrystal_I2C.h>
#include <Wire.h>

constexpr uint8_t PIN_RELAY = 6;                  // D3, relay turns on with HIGH
constexpr uint8_t PIN_FAN = 7, PIN_BOOT = 0;
constexpr int ROUNDS = 3;
constexpr uint32_t ON_MS = 10000, OFF_MS = 10000;

LiquidCrystal_I2C lcd(0x21, 16, 2);
DHT20 dht(&Wire);
float h = NAN;

void show(const char* top) {
  char a[17], b[17];
  snprintf(a, sizeof a, "%-16s", top);
  snprintf(b, sizeof b, "H = %-5.1f %%      ", h);
  lcd.setCursor(0, 0); lcd.print(a);
  lcd.setCursor(0, 1); lcd.print(b);
}

bool pressed() {                                  // true once per press, 60 ms debounce
  static bool stable = false; static int same = 0;
  bool down = digitalRead(PIN_BOOT) == LOW;
  same = down == stable ? 0 : same + 1;
  if (same < 3) return false;
  same = 0; stable = down;
  return down;
}

// Keeps the relay in one state for ms. Returns false when BOOT was pressed.
bool phase(bool on, uint32_t ms, int round) {
  digitalWrite(PIN_RELAY, on ? HIGH : LOW);
  Serial.printf("[%lu] round %d/%d relay %s\n", millis(), round, ROUNDS, on ? "ON, mist expected" : "OFF, no mist expected");
  uint32_t start = millis(), lastRead = 0;
  while (millis() - start < ms) {
    if (pressed()) return false;
    if (millis() - lastRead >= 2000) {
      lastRead = millis();
      h = dht.read() == DHT20_OK ? dht.getHumidity() : NAN;
      char t[17]; snprintf(t, sizeof t, "%s %d/%d", on ? "PHUN" : "NGHI", round, ROUNDS);
      show(t);
      Serial.printf("[%lu] humidity %.1f %%\n", millis(), h);
    }
    delay(20);
  }
  return true;
}

void setup() {
  digitalWrite(PIN_RELAY, LOW); pinMode(PIN_RELAY, OUTPUT); digitalWrite(PIN_RELAY, LOW);
  pinMode(PIN_FAN, OUTPUT); digitalWrite(PIN_FAN, LOW);
  pinMode(PIN_BOOT, INPUT_PULLUP);
  Serial.begin(115200); Serial.setTxTimeoutMs(0);
  Wire.begin(11, 12);
  lcd.init(); lcd.backlight();
  delay(1200);
  h = dht.read() == DHT20_OK ? dht.getHumidity() : NAN;
  show("NHAN BOOT DE THU");
  Serial.printf("[%lu] ready, relay OFF, press BOOT\n", millis());
}

void loop() {
  static uint32_t lastHint = 0;
  if (millis() - lastHint > 5000) { lastHint = millis(); Serial.printf("[%lu] waiting for BOOT, relay OFF\n", millis()); }
  if (!pressed()) { delay(20); return; }
  bool done = true;
  for (int r = 1; r <= ROUNDS && done; r++) done = phase(true, ON_MS, r) && phase(false, OFF_MS, r);
  digitalWrite(PIN_RELAY, LOW);
  Serial.printf("[%lu] test %s, relay OFF\n", millis(), done ? "finished" : "stopped by BOOT");
  show(done ? "XONG" : "DA DUNG");
}
