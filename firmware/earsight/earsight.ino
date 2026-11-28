// Earsight (Sesli Göz) firmware for the Axiometa Genesis Mini (ESP32-S3).
// The device is a thin remote: it reports knob / button events and shows what the laptop server sends.
// Audio cues that must feel instant (the tick on every knob step) are played locally.
//
// Protocol: one JSON object per line / per UDP packet.
//   device -> server: {"e":"hello"} {"e":"turn","d":1|-1} {"e":"press"} {"e":"hold"} {"e":"ask"}
//   server -> device: {"c":"screen","big":"500 mg","small":"Parol","bg":"#000000","fg":"#FFD400"}
//                     {"c":"beep","p":"tick|double|long|think|ok"}  {"c":"led","on":1}
//
// Libraries (Arduino Library Manager): Adafruit GFX, Adafruit ST7735 and ST7789, ArduinoJson (v7).
// Board: esp32 by Espressif (3.x) -> "Axiometa Genesis Mini".

#include <WiFi.h>
#include <WiFiUdp.h>
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>
#include <ArduinoJson.h>
#include "config.h"
#include "types.h"

// ---------------- screen ----------------
SPIClass tftSPI(FSPI);
Adafruit_ST7735* tft = nullptr;
bool screenOk = false;

uint16_t hex565(const char* hex) {
  if (!hex || hex[0] != '#' || strlen(hex) < 7) return 0;
  long v = strtol(hex + 1, nullptr, 16);
  uint8_t r = (v >> 16) & 0xFF, g = (v >> 8) & 0xFF, b = v & 0xFF;
  return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3);
}

void drawScreen(const char* big, const char* small, uint16_t bg, uint16_t fg) {
  if (!screenOk) return;
  tft->fillScreen(bg);
  tft->setTextColor(fg);
  tft->setTextWrap(false);
  const int W = tft->width(), H = tft->height();
  int top = 4;
  if (small && small[0]) {
    tft->setTextSize(2);
    int w = strlen(small) * 12;
    tft->setCursor(max(0, (W - w) / 2), top);
    tft->print(small);
    top += 22;
  }
  // largest built-in font size (6x8 px per char at size 1) that fits the remaining area
  int len = max(1, (int)strlen(big));
  int s = 6;
  while (s > 1 && (len * 6 * s > W - 4 || 8 * s > H - top - 2)) s--;
  tft->setTextSize(s);
  int w = len * 6 * s, h = 8 * s;
  tft->setCursor(max(0, (W - w) / 2), top + max(0, (H - top - h) / 2));
  tft->print(big);
}

// ---------------- buzzer ----------------
// Cues differ by rhythm, not pitch: the MLT-8530 is loud only near 2.7 kHz.
const Note P_TICK[]   = {{12, 0}};
const Note P_DOUBLE[] = {{40, 60}, {40, 0}};
const Note P_LONG[]   = {{350, 0}};
const Note P_OK[]     = {{60, 0}};
const Note P_THINK[]  = {{8, 0}};
const Note* curPat = nullptr; int curLen = 0, curIdx = 0; bool noteOn = false; uint32_t noteT = 0;

const int BUZZ_PINS[] = {BUZZER_PIN, BUZZER_PIN_B, BUZZER_PIN_C};
void buzzSetup() {
  for (int p : BUZZ_PINS) if (p >= 0) { ledcAttach(p, BUZZER_FREQ, 8); ledcWrite(p, 0); }
}
void buzz(bool on) {
  for (int p : BUZZ_PINS) if (p >= 0) { if (on) ledcWriteTone(p, BUZZER_FREQ); else ledcWrite(p, 0); }
}

void beep(const char* name) {
  if (BUZZER_PIN < 0) return;
  if      (!strcmp(name, "tick"))   { curPat = P_TICK;   curLen = 1; }
  else if (!strcmp(name, "double")) { curPat = P_DOUBLE; curLen = 2; }
  else if (!strcmp(name, "long"))   { curPat = P_LONG;   curLen = 1; }
  else if (!strcmp(name, "think"))  { curPat = P_THINK;  curLen = 1; }
  else                              { curPat = P_OK;     curLen = 1; }
  curIdx = 0; noteOn = false; noteT = 0;
}

void buzzerLoop() {
  if (!curPat || BUZZER_PIN < 0) return;
  uint32_t now = millis();
  if (!noteOn && now >= noteT) {
    if (curIdx >= curLen) { curPat = nullptr; return; }
    buzz(true);
    noteOn = true; noteT = now + curPat[curIdx].on;
  } else if (noteOn && now >= noteT) {
    buzz(false);
    noteOn = false; noteT = now + curPat[curIdx].off; curIdx++;
  }
}

// ---------------- transport (UDP + serial) ----------------
WiFiUDP udp;
bool wifiOn = false;
IPAddress serverIp;

void sendEvent(const char* e, int d) {
  JsonDocument doc;
  doc["e"] = e;
  if (d) doc["d"] = d;
  char buf[64];
  size_t n = serializeJson(doc, buf, sizeof(buf));
  Serial.println(buf);
  if (wifiOn) { udp.beginPacket(serverIp, SERVER_PORT); udp.write((uint8_t*)buf, n); udp.endPacket(); }
}

void handleCommand(const char* line) {
  JsonDocument doc;
  if (deserializeJson(doc, line)) return;
  const char* c = doc["c"] | "";
  if (!strcmp(c, "screen")) {
    drawScreen(doc["big"] | "", doc["small"] | "", hex565(doc["bg"] | "#000000"), hex565(doc["fg"] | "#FFD400"));
  } else if (!strcmp(c, "beep")) {
    beep(doc["p"] | "ok");
  } else if (!strcmp(c, "led")) {
    if (BTN_LED_PIN >= 0) digitalWrite(BTN_LED_PIN, (doc["on"] | 0) ? HIGH : LOW);
  }
}

String serialBuf;
void transportLoop() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n') { handleCommand(serialBuf.c_str()); serialBuf = ""; }
    else if (serialBuf.length() < 512) serialBuf += ch;
  }
  if (wifiOn) {
    int n = udp.parsePacket();
    if (n > 0) {
      static char pkt[600];
      int len = udp.read(pkt, sizeof(pkt) - 1);
      pkt[max(0, len)] = 0;
      handleCommand(pkt);
    }
  }
}

// ---------------- encoder ----------------
volatile int encTransitions = 0;
volatile uint8_t encState = 0;
const int8_t ENC_TABLE[16] = {0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0};

void IRAM_ATTR encISR() {
  encState = ((encState << 2) | (digitalRead(ENC_PIN_CLK) << 1) | digitalRead(ENC_PIN_DT)) & 0x0F;
  encTransitions += ENC_TABLE[encState];
}

void encoderLoop() {
  noInterrupts();
  int t = encTransitions;
  int steps = t / ENC_TRANSITIONS_PER_STEP;
  encTransitions -= steps * ENC_TRANSITIONS_PER_STEP;
  interrupts();
  if (ENC_REVERSE) steps = -steps;
  while (steps != 0) {
    int d = steps > 0 ? 1 : -1;
    beep("tick");                // instant feedback, no round trip
    sendEvent("turn", d);
    steps -= d;
  }
}

// ---------------- buttons ----------------
Btn encBtn = {ENC_PIN_SW, false, 0, false, HIGH};
Btn askBtn = {BTN_PIN, false, 0, false, HIGH};
Btn boardBtn = {BOARD_BTN_PIN, false, 0, false, HIGH};  // on-board button also asks

void buttonLoop(Btn& b, bool isEncoder) {
  if (b.pin < 0) return;
  bool pressed = digitalRead(b.pin) != b.idle;  // works for active-low and active-high modules
  uint32_t now = millis();
  if (pressed && !b.down && now - b.t > DEBOUNCE_MS) { b.down = true; b.t = now; b.held = false; }
  if (pressed && b.down && isEncoder && !b.held && now - b.t > HOLD_MS) {
    b.held = true; beep("double"); sendEvent("hold");
  }
  if (!pressed && b.down && now - b.t > DEBOUNCE_MS) {
    b.down = false;
    if (!b.held) { beep("ok"); sendEvent(isEncoder ? "press" : "ask"); }
    b.t = now;
  }
}

// ---------------- setup / loop ----------------
void setup() {
  Serial.begin(115200);
  delay(200);
  buzzSetup();

  pinMode(ENC_PIN_CLK, INPUT_PULLUP);
  pinMode(ENC_PIN_DT, INPUT_PULLUP);
  pinMode(ENC_PIN_SW, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(ENC_PIN_CLK), encISR, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_PIN_DT), encISR, CHANGE);
  if (BTN_PIN >= 0) pinMode(BTN_PIN, INPUT_PULLUP);
  if (BOARD_BTN_PIN >= 0) pinMode(BOARD_BTN_PIN, INPUT_PULLUP);
  if (BTN_LED_PIN >= 0) { pinMode(BTN_LED_PIN, OUTPUT); digitalWrite(BTN_LED_PIN, LOW); }
  delay(20);
  // Learn each button's resting level (don't touch the buttons while the board starts).
  encBtn.idle = digitalRead(ENC_PIN_SW);
  if (BTN_PIN >= 0) askBtn.idle = digitalRead(BTN_PIN);
  if (BOARD_BTN_PIN >= 0) boardBtn.idle = digitalRead(BOARD_BTN_PIN);
  Serial.printf("{\"log\":\"idle levels knob=%d blue=%d board=%d\"}\n", encBtn.idle, askBtn.idle, boardBtn.idle);

  if (TFT_PIN_CS >= 0 && TFT_PIN_DC >= 0) {
    tftSPI.begin(TFT_PIN_SCLK, -1, TFT_PIN_MOSI, TFT_PIN_CS);
    tft = new Adafruit_ST7735(&tftSPI, TFT_PIN_CS, TFT_PIN_DC, TFT_PIN_RST);
    tft->initR(INITR_MINI160x80);
    tft->setRotation(TFT_ROTATION);
    tft->invertDisplay(TFT_INVERT);
    screenOk = true;
    drawScreen("Earsight", "", hex565("#000000"), hex565("#FFD400"));
  }

  if (strlen(WIFI_SSID) > 0) {
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    uint32_t t0 = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t0 < 10000) { delay(100); }
    if (WiFi.status() == WL_CONNECTED) {
      serverIp.fromString(SERVER_IP);
      udp.begin(SERVER_PORT);
      wifiOn = true;
      Serial.print("{\"log\":\"wifi ok "); Serial.print(WiFi.localIP()); Serial.println("\"}");
    } else {
      Serial.println("{\"log\":\"wifi failed, serial only\"}");
    }
  }
  beep("double");
  sendEvent("hello");
}

uint32_t lastHello = 0;
void loop() {
  transportLoop();
  encoderLoop();
  buttonLoop(encBtn, true);
  buttonLoop(askBtn, false);
  buttonLoop(boardBtn, false);
  buzzerLoop();
  if (millis() - lastHello > 5000) { lastHello = millis(); sendEvent("hello"); }  // lets the server find us
}
