# Earsight (Sesli Göz)

**Turn it. Press it. Hear the world.**

Earsight is a forearm-worn reading assistant for blind, low-vision and elderly people.
Hold a medicine box, a bill or a menu in front of you, press the knob, and hear what it says in a natural voice.
Press the blue button and ask a follow-up ("How many per day?"); the answer comes from real web sources, such as the official leaflet, and names its source.

| Part | Job |
| --- | --- |
| Phone on the chest | The camera (used as a webcam by the laptop) |
| Axiometa Genesis Mini on the forearm | Knob (P1), LED button (P2), 0.96" screen (P3), buzzer (P4) |
| Laptop server (`server/`) | Camera, vision model, Parallel search, ElevenLabs voice |
| ElevenLabs | Text-to-speech and speech-to-text |
| Parallel | Search API: grounds every follow-up answer in real sources |
| Claude or Gemini | Reads the photo and writes short spoken answers (Claude if `ANTHROPIC_API_KEY` is set, else Gemini with a free `GEMINI_API_KEY`) |

## Controls

| Action | What happens |
| --- | --- |
| Turn the knob (menu) | Choose a mode: Read, Describe surroundings, Identify money, Tell colour, Reading speed, Change voice, Screen colours |
| Press the knob | Run the mode: take a photo and read it aloud, or change the setting |
| Turn the knob (after a reading) | Step through the answer sentence by sentence; a double beep at the end |
| Hold the knob | Back to the mode menu |
| Blue button | Ask a question; press again to stop recording early |

The device ticks on every knob step (played on the device, no delay). The screen shows the one key fact in huge, high-contrast letters; blue means listening, orange means thinking, red means error.
If the photo is very dark, Earsight says so ("Is the light on?").

## Run the server (laptop)

```bash
cd server
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # add ELEVENLABS_API_KEY, PARALLEL_API_KEY and GEMINI_API_KEY (or ANTHROPIC_API_KEY)
python -m earsight --simulate                 # no hardware: d/a turn, p press, h hold, q ask
python -m earsight --simulate --still box.jpg # use a test photo instead of the camera
python -m earsight                            # with the device (Wi-Fi UDP)
python -m earsight --serial /dev/cu.usbmodem1101   # with the device on USB
```

On startup the server prints the laptop's IP address: put it in `firmware/earsight/config.h` as `SERVER_IP`.
Camera: on a Mac, an iPhone on the same Apple ID appears as a camera (Continuity Camera); try `--camera 1`.
Audio plays through the laptop's output (Bluetooth earbuds or a speaker). Speed uses `afplay -r` on macOS or `ffplay` elsewhere.

Tests (no keys needed): `cd server && python -m pytest -q`

## Flash the firmware (device)

1. Arduino IDE → Boards Manager → install **esp32 by Espressif** (3.x), select **Axiometa Genesis Mini**.
2. Library Manager → install **Adafruit GFX**, **Adafruit ST7735 and ST7789**, **ArduinoJson** (7.x).
3. Plug the modules in: P1 encoder, P2 LED button, P3 screen, P4 buzzer.
4. Upload `firmware/port_probe/port_probe.ino` once, open Serial Monitor (115200), turn and press things: it prints which GPIO each signal uses and beeps/blinks pins to find the buzzer and button LED.
5. Edit `firmware/earsight/config.h`: Wi-Fi name, password and `SERVER_IP` (or leave `WIFI_SSID` empty and use USB serial), and correct any pin the probe showed differently. Defaults come from the official board definition (P1 4/3/2, P2 7/6/5, P3 9/16/15, P4 1/17/18, SPI MOSI 12 / SCK 14).
6. Upload `firmware/earsight/earsight.ino`. The board's own button (GPIO 45) also works as the ask button.

### Protocol

One JSON object per UDP packet or serial line.

| Direction | Messages |
| --- | --- |
| device → server | `{"e":"hello"}` `{"e":"turn","d":1}` `{"e":"press"}` `{"e":"hold"}` `{"e":"ask"}` |
| server → device | `{"c":"screen","big":"500 mg","small":"Parol","bg":"#000000","fg":"#FFD400"}` `{"c":"beep","p":"tick\|double\|long\|think\|ok"}` `{"c":"led","on":1}` |

## 3D-printed parts

`hardware/` holds the forearm saddle, the knob cap (13 and 15 mm pockets) and the lid with the screen bezel, as STL and editable OpenSCAD. The lid's sizes are estimates until the kit is measured: print `lid_test_plate.stl` first (15 min) and check every hole.

## Safety

Earsight reads what is printed and what its sources say; it is not a doctor or a pharmacist. For medicine it never invents doses: if the sources don't answer, it says so and suggests asking a pharmacist.
