// Buzzer finder: beeps each Port 4 pin in turn (bit-banged 2.7 kHz, no PWM driver needed)
// and prints which one is playing. Listen for the beep, read the number.
const int PINS[] = {1, 17, 18};

void beepPin(int pin, int ms) {
  pinMode(pin, OUTPUT);
  uint32_t end = millis() + ms;
  while (millis() < end) {           // 2700 Hz square wave = 185 us per half period
    digitalWrite(pin, HIGH); delayMicroseconds(185);
    digitalWrite(pin, LOW);  delayMicroseconds(185);
  }
  digitalWrite(pin, LOW);
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  for (int p : PINS) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
}

void loop() {
  for (int i = 0; i < 3; i++) {
    Serial.printf(">>> NOW BEEPING: number %d (GPIO %d)\n", i + 1, PINS[i]);
    beepPin(PINS[i], 1000);
    Serial.println("    (silence)");
    delay(1500);
  }
  Serial.println("---- again ----");
}
