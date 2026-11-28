#pragma once
// Types and prototypes live here so the Arduino builder's auto-generated
// prototypes never appear before the structs they use.
#include <Arduino.h>

struct Note { uint16_t on, off; };
struct Btn  { int pin; bool down; uint32_t t; bool held; int idle; };  // idle = level when not pressed, read at boot

void sendEvent(const char* e, int d = 0);
void buttonLoop(Btn& b, bool isEncoder);
void buzz(bool on);
void buzzSetup();
