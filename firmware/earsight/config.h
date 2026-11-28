// Earsight firmware configuration.
// Fill in the values marked TODO once the kit is on the table.
#pragma once

// ---------- Wi-Fi + laptop server ----------
// Leave WIFI_SSID empty ("") to use USB serial only.
#define WIFI_SSID     "TODO-your-hotspot"
#define WIFI_PASSWORD "TODO-password"
#define SERVER_IP     "192.168.1.50"   // TODO: laptop IP on the same network (shown when the server starts)
#define SERVER_PORT   4210             // UDP, same on both sides

// ---------- Port layout ----------
// P1 encoder · P2 LED button · P3 screen · P4 buzzer
// Each AX22 port exposes 3 GPIOs + shared SPI/I2C. The GPIO numbers per port come from the
// Axiometa Genesis Mini board definition (Arduino IDE board "Axiometa Genesis Mini").
// The product-page examples were written for one port and use GPIO 1 / 14 / 41,
// with SPI on MOSI 11 / SCLK 13. Check each port's numbers in the board definition
// (or the pin labels on the board) and edit the TODO lines.

// Port 1: rotary encoder (EC11 with push switch) - numbers from the encoder product page example
#define ENC_PIN_CLK   14
#define ENC_PIN_DT    41
#define ENC_PIN_SW    1

// Port 2: LED tactile button
#define BTN_PIN       -1   // TODO: port 2 GPIO for the switch ("B" on the module)
#define BTN_LED_PIN   -1   // TODO: port 2 GPIO for the LED ("LED+" on the module); -1 = no LED

// Port 3: 0.96" ST7735S IPS screen, 160x80, SPI
#define TFT_PIN_CS    -1   // TODO: port 3 GPIO (CS)
#define TFT_PIN_DC    -1   // TODO: port 3 GPIO (DC)
#define TFT_PIN_RST   -1   // TODO: port 3 GPIO (RST)
#define TFT_PIN_MOSI  11   // shared SPI (from the screen product page example)
#define TFT_PIN_SCLK  13
#define TFT_ROTATION  3    // 3 = landscape as in the product example; try 1 if upside down
#define TFT_INVERT    true // most 0.96" IPS panels need colour inversion; flip if colours look wrong

// Port 4: passive buzzer (MLT-8530, loudest near 2.7 kHz)
#define BUZZER_PIN    -1   // TODO: port 4 GPIO ("S" on the module)
#define BUZZER_FREQ   2700

// ---------- Feel ----------
#define ENC_TRANSITIONS_PER_STEP 4    // EC11 30 detents / 15 pulses: 4 transitions = 2 detents = 1 step
#define ENC_REVERSE   false           // set true if turning right goes the wrong way
#define HOLD_MS       700             // encoder press held this long = "hold" (back to the mode menu)
#define DEBOUNCE_MS   25
