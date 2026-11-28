// Earsight firmware configuration.
#pragma once

// ---------- Wi-Fi + laptop server ----------
// Leave WIFI_SSID empty ("") to use USB serial only.
#define WIFI_SSID     ""   // empty = USB serial only; set your hotspot name for Wi-Fi
#define WIFI_PASSWORD "TODO-password"
#define SERVER_IP     "192.168.1.50"   // laptop IP, printed when the server starts
#define SERVER_PORT   4210             // UDP, same on both sides

// ---------- Port layout: P1 encoder · P2 LED button · P3 screen · P4 buzzer ----------
// Pin numbers come from the official board definition (arduino-esp32 variants/axiometa_genesis_mini/pins_arduino.h):
//   P1: IO0=4  IO1=3  IO2=2      P2: IO0=7  IO1=6  IO2=5
//   P3: IO0=9  IO1=16 IO2=15     P4: IO0=1  IO1=17 IO2=18
//   SPI: MOSI=12 MISO=13 SCK=14 · I2C: SDA=10 SCL=11 · on-board USER_BUTTON=45, RGB_LED=21
// Which module signal sits on IO0/IO1/IO2 follows Axiometa's own examples (written for port 1 of the
// Genesis One, whose IO0/IO1/IO2 are 1/14/41): encoder BT=IO0, CLK=IO1, DT=IO2; screen CS=IO0, RST=IO1, DC=IO2.
// The button and buzzer lines are best guesses: run firmware/port_probe once to confirm them.

#ifndef P1_IO0   // fall back to raw numbers if the board package doesn't define the port names
  #define P1_IO0 4
  #define P1_IO1 3
  #define P1_IO2 2
  #define P2_IO0 7
  #define P2_IO1 6
  #define P2_IO2 5
  #define P3_IO0 9
  #define P3_IO1 16
  #define P3_IO2 15
  #define P4_IO0 1
  #define P4_IO1 17
  #define P4_IO2 18
#endif

// Port 1: rotary encoder (EC11 with push switch)
#define ENC_PIN_SW    P1_IO0
#define ENC_PIN_CLK   P1_IO1
#define ENC_PIN_DT    P1_IO2

// Port 2: LED tactile button (module pins "B" and "LED+")
#define BTN_PIN       P2_IO1   // GPIO 6, confirmed with port_probe
#define BTN_LED_PIN   P2_IO0   // GPIO 7; -1 = no LED

// Fallback ask button: the board's own USER_BUTTON (GPIO 45), handy before the LED button is confirmed.
#define BOARD_BTN_PIN 45

// Port 3: 0.96" ST7735S IPS screen, 160x80, SPI
#define TFT_PIN_CS    P3_IO0
#define TFT_PIN_RST   P3_IO1
#define TFT_PIN_DC    P3_IO2
#define TFT_PIN_MOSI  12
#define TFT_PIN_SCLK  14
#define TFT_ROTATION  3        // 3 = landscape as in Axiometa's example; try 1 if upside down
#define TFT_INVERT    true     // flip if colours look inverted

// Port 4: passive buzzer (MLT-8530, loudest near 2.7 kHz), module pin "S"
#define BUZZER_PIN    P4_IO0   // main buzzer pin
// The buzzer module's signal line could sit on any of the three P4 IO pins; we drive all three
// (nothing else is on P4), so it sounds whichever one it is.
#define BUZZER_PIN_B  P4_IO1
#define BUZZER_PIN_C  P4_IO2
#define BUZZER_FREQ   2700

// ---------- Feel ----------
#define ENC_TRANSITIONS_PER_STEP 4    // EC11 30 detents / 15 pulses: 4 transitions = 2 detents = 1 step
#define ENC_REVERSE   false           // set true if turning right goes the wrong way
#define HOLD_MS       700             // encoder held this long = "hold" (back to the mode menu)
#define DEBOUNCE_MS   25
