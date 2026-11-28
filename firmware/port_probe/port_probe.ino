// Earsight port probe: find which GPIO each module signal uses. Takes 2 minutes.
// 1. Plug the modules in (P1 encoder, P2 LED button, P3 screen, P4 buzzer) and upload this sketch.
// 2. Open the serial monitor at 115200.
// 3. Turn the knob, press the knob, press the blue button: every change prints "GPIO 3 (P1_IO1) -> LOW".
//    It watches EVERY usable GPIO, so a module plugged in the wrong way round still shows up
//    (on SPI/I2C pin numbers instead of its port's IO pins).
// 4. Press the on-board button 45 to start a buzzer + LED test: it beeps and lights one pin at a time
//    and prints which. The beep you hear = BUZZER_PIN, the pin that lights the blue button = BTN_LED_PIN.

struct Pin { int gpio; const char* name; int last; };
Pin pins[] = {
  {4, "P1_IO0", -1}, {3, "P1_IO1", -1}, {2, "P1_IO2", -1},
  {7, "P2_IO0", -1}, {6, "P2_IO1", -1}, {5, "P2_IO2", -1},
  {9, "P3_IO0", -1}, {16, "P3_IO1", -1}, {15, "P3_IO2", -1},
  {1, "P4_IO0", -1}, {17, "P4_IO1", -1}, {18, "P4_IO2", -1},
  {12, "MOSI", -1}, {13, "MISO", -1}, {14, "SCK", -1}, {10, "SDA", -1}, {11, "SCL", -1},
  {8, "BAT_SENSE", -1}, {45, "USER_BUTTON", -1},
};
const int N = sizeof(pins) / sizeof(pins[0]);
const int OUTS[] = {1, 17, 18, 7, 6, 5, 4, 3, 2};   // buzzer candidates (P4), LED candidates (P2), then P1
const char* OUT_NAMES[] = {"P4_IO0", "P4_IO1", "P4_IO2", "P2_IO0", "P2_IO1", "P2_IO2", "P1_IO0", "P1_IO1", "P1_IO2"};

void setup() {
  Serial.begin(115200);
  delay(1500);
  for (int i = 0; i < N; i++) pinMode(pins[i].gpio, INPUT_PULLUP);
  Serial.println("Port probe ready.");
  Serial.println("Turn the knob, press the knob, press the blue button: changes print below.");
  Serial.println("Press the board's button 45 to run the beep + light test.");
}

void outputTest() {
  Serial.println("--- Beep + light test: listen and watch the blue button ---");
  for (int k = 0; k < 9; k++) {
    int g = OUTS[k];
    Serial.printf(">>> NOW: GPIO %d (%s)  ... beep + light for 1.5 s\n", g, OUT_NAMES[k]);
    pinMode(g, OUTPUT);
    tone(g, 2700);
    delay(700);
    noTone(g);
    digitalWrite(g, HIGH);
    delay(800);
    digitalWrite(g, LOW);
    pinMode(g, INPUT_PULLUP);
    delay(600);
  }
  Serial.println("--- Test done. Press 45 again to repeat ---");
  for (int i = 0; i < N; i++) pins[i].last = digitalRead(pins[i].gpio);
}

void loop() {
  for (int i = 0; i < N; i++) {
    int v = digitalRead(pins[i].gpio);
    if (v != pins[i].last) {
      if (pins[i].last != -1) {
        Serial.printf("GPIO %d (%s) -> %s\n", pins[i].gpio, pins[i].name, v ? "HIGH" : "LOW");
        if (pins[i].gpio == 45 && v == LOW) { delay(300); outputTest(); }
      }
      pins[i].last = v;
    }
  }
  delay(2);
}
