// Earsight port probe: find which GPIO each module signal uses. Takes 2 minutes.
// 1. Plug the modules in (P1 encoder, P2 LED button, P3 screen, P4 buzzer) and upload this sketch.
// 2. Open Serial Monitor at 115200.
// 3. Turn the knob, press the knob, press the blue button: each change prints "P2_IO0 (GPIO 7) -> LOW" etc.
// 4. Every few seconds it beeps one P4 pin and prints which: the one you hear is BUZZER_PIN.
//    It also blinks each P2 pin: the one that lights the button is BTN_LED_PIN.
// Then put the numbers in firmware/earsight/config.h.

struct Pin { const char* name; int gpio; bool input; int last; };
Pin pins[] = {
  {"P1_IO0", 4, true, -1}, {"P1_IO1", 3, true, -1}, {"P1_IO2", 2, true, -1},
  {"P2_IO0", 7, true, -1}, {"P2_IO1", 6, true, -1}, {"P2_IO2", 5, true, -1},
  {"USER_BUTTON", 45, true, -1},
};
const int P4[] = {1, 17, 18};
const int P2[] = {7, 6, 5};

void setup() {
  Serial.begin(115200);
  delay(1500);
  for (auto& p : pins) pinMode(p.gpio, INPUT_PULLUP);
  Serial.println("Port probe ready: turn / press things.");
}

uint32_t nextOut = 3000; int outStep = 0;
void loop() {
  for (auto& p : pins) {
    int v = digitalRead(p.gpio);
    if (v != p.last) {
      if (p.last != -1) Serial.printf("%s (GPIO %d) -> %s\n", p.name, p.gpio, v ? "HIGH" : "LOW");
      p.last = v;
    }
  }
  if (millis() > nextOut) {
    nextOut = millis() + 2500;
    int i = outStep % 6;
    if (i < 3) {
      Serial.printf("Beeping P4_IO%d (GPIO %d)\n", i, P4[i]);
      pinMode(P4[i], OUTPUT); tone(P4[i], 2700, 300); delay(350); noTone(P4[i]); pinMode(P4[i], INPUT);
    } else {
      int k = i - 3;
      Serial.printf("Blinking P2_IO%d (GPIO %d)\n", k, P2[k]);
      pinMode(P2[k], OUTPUT); digitalWrite(P2[k], HIGH); delay(400); digitalWrite(P2[k], LOW);
      pinMode(P2[k], INPUT_PULLUP);
    }
    outStep++;
  }
  delay(2);
}
