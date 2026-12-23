// Display task: LCD 16x2 and NeoPixel. Redraws every 500 ms, or at once on displaySem.
#include <Adafruit_NeoPixel.h>
#include <LiquidCrystal_I2C.h>
#include <Wire.h>
#include "app.h"

static bool answers(uint8_t address) {
  Wire.beginTransmission(address);
  return Wire.endTransmission() == 0;
}

static LiquidCrystal_I2C* lcd = nullptr;
static uint8_t lcdAddress = 0;

static void findLcd() {
  Lock l(i2cMutex);
  for (uint8_t a : LCD_ADDRESSES) {
    if (!answers(a)) continue;
    delete lcd;
    lcd = new LiquidCrystal_I2C(a, 16, 2);
    lcd->init();
    lcd->backlight();
    lcdAddress = a;
    logLine("Display", "LCD found at 0x%02X", a);
    return;
  }
}

void displayTask(void*) {
  Adafruit_NeoPixel pixel(1, PIN_PIXEL, NEO_GRB + NEO_KHZ800);
  pixel.begin();
  pixel.setBrightness(40);
  char shown[2][17] = {"", ""};
  uint32_t lastSearch = 0, lastColor = 0xFFFFFFFF;
  bool searched = false;

  for (;;) {
    xSemaphoreTake(displaySem, pdMS_TO_TICKS(DISPLAY_MS));
    SystemState s = readState();

    static const uint32_t COLORS[] = {0x00FF00, 0x0000FF, 0xFFB000, 0xFF0000};  // IDLE MISTING VENTING FAULT
    uint32_t color = COLORS[(int)s.state];
    if (color != lastColor) { pixel.setPixelColor(0, color); pixel.show(); lastColor = color; }

    if (!lcdAddress && (!searched || millis() - lastSearch > 10000)) {
      findLcd();
      searched = true;
      lastSearch = millis();
      shown[0][0] = shown[1][0] = '\0';
    }
    if (!lcdAddress) continue;

    char text[2][40], line[2][17];
    if (isnan(s.h)) snprintf(text[0], sizeof text[0], "NO SENSOR");
    else if (s.tank < 0) snprintf(text[0], sizeof text[0], "%.1fC %.1f%%", s.t, s.h);
    else snprintf(text[0], sizeof text[0], "%.1fC %.0f%% W%d%%", s.t, s.h, s.tank);
    snprintf(text[1], sizeof text[1], "%s%s %s",
             s.state == State::FAULT ? "F:" : name(s.state), s.state == State::FAULT ? s.fault : "",
             s.mqtt ? name(s.mode) : "NO NET");
    for (int i = 0; i < 2; i++) {
      snprintf(line[i], sizeof line[i], "%-16.16s", text[i]);     // pad: clears old characters
      if (!strcmp(line[i], shown[i])) continue;
      Lock l(i2cMutex);                                           // short: one line at a time
      if (!answers(lcdAddress)) {
        logLine("Display", "LCD lost");
        lcdAddress = 0;
        break;
      }
      lcd->setCursor(0, i);
      lcd->print(line[i]);
      strcpy(shown[i], line[i]);
    }
  }
}
