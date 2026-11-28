# Earsight

**It reads the world out loud.**

Earsight is a wrist-worn reading assistant for blind, low-vision and elderly people.
Hold up a medicine box, a letter or a banknote, press the knob, and hear what it says in a natural voice, in about two seconds.
Ask a follow-up out loud and the answer comes from real web sources, with the source named.
It also reads the dosing time on a label and reminds you to take your pills.

<img src="docs/earsight.png" alt="Earsight on the forearm: an orange knob, a blue button and a small high-contrast screen showing 500 mg" width="520">

Built at a London hackathon (November 2026) on the Axiometa Genesis Mini, with ElevenLabs, Parallel and Gemini.

## What it does

| Mode | What you get |
| --- | --- |
| **Read** | Medicine boxes, labels, packaging. Most important fact first: name, strength, amount, warnings. If the label says when to take it ("1-3 tablets at night"), Earsight offers a daily reminder: press the knob to accept. |
| **Ask anything** | Press the knob and ask out loud: "What was the score last night?", "Will it rain today?". Parallel searches the live web; the answer names its source. |
| **Read a letter** | A summary, not word for word: who it's from, what they want, how much, by when. Warns first if it looks like a scam. |
| **Describe surroundings** | What is ahead: doors, steps, people, nearest first. |
| **Identify money** | Notes and coins, then the total. |
| **Tell colour** | The main colour and pattern, in everyday words. |
| **Reminders** | Lists your reminders. |
| Reading speed, Screen contrast | Settings. |

**Blue button** at any time: ask about what you just read ("Should I take this before or after food?"), set a reminder ("Remind me every day at 9 pm", "in one minute"), cancel them, or ask your history ("Did I take my pills today?").

**When a reminder rings**: the buzzer sounds, the LED lights, the screen turns red and Earsight says what to take. Press the knob = taken (saved to history), hold = snooze 10 minutes. It repeats every minute, up to five times.

**Memory**: every reading is saved with its time in `~/.earsight-cache/history.json`. Earsight only says "you took it" when you confirmed a reminder; otherwise it says "you scanned it at 9:12".

## Controls

| Action | What happens |
| --- | --- |
| Turn the knob | Choose a mode (its name is spoken, with a tick). After a reading: step through it sentence by sentence; a double beep at the end. |
| Press the knob | Run the mode, accept an offered reminder, or confirm a ringing reminder. |
| Hold the knob | Back to the menu (or snooze a ringing reminder). |
| Blue button | Ask out loud. Press again (or press the knob) to stop recording early. |

Screen colours: blue = listening, orange = thinking, red = error or reminder.

## How it fits together

| Part | Job |
| --- | --- |
| iPhone on the chest | The camera, as a Mac webcam via [Camo](https://reincubate.com/camo/) (Continuity Camera is not visible to OpenCV) |
| Axiometa Genesis Mini on the forearm | Knob, LED button, 0.96" screen, buzzer. A thin remote: it sends events and shows what the laptop sends |
| Laptop server (`server/`) | Camera, AI, search, voice, reminders and memory |
| Gemini (`gemini-3.6-flash`) | Reads the photo and writes short spoken answers (Claude works too if `ANTHROPIC_API_KEY` is set) |
| ElevenLabs | Text-to-speech and speech-to-text |
| Parallel | Search API that grounds every answer in real pages |

## Run it

### 1. Laptop server

```bash
cd server
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # add GEMINI_API_KEY, ELEVENLABS_API_KEY, PARALLEL_API_KEY
```

```bash
python -m earsight --serial /dev/cu.usbmodem101          # with the device on USB
python -m earsight --serial /dev/cu.usbmodem101 --reset  # same, forgetting history and reminders first
python -m earsight --simulate                            # no hardware: d/a turn, p press, h hold, q ask
python -m earsight --simulate --still box.jpg            # use a photo instead of the camera
```

Options: `--camera N` picks the camera (run the snippet below to list them), `--lang tr` speaks Turkish.
The last photo is saved to `/tmp/earsight_last.jpg`, so you can check what the AI saw.

```bash
python -c "import cv2
for i in range(4):
    c=cv2.VideoCapture(i); [c.read() for _ in range(10)]; ok,f=c.read()
    print(i, f'{f.shape[1]}x{f.shape[0]}' if ok else '-'); c.release()"
```

Tests, no keys needed: `python -m pytest -q`

### 2. Device firmware

Needs [arduino-cli](https://arduino.github.io/arduino-cli/), the **esp32** core (3.x or later) and the libraries **Adafruit GFX**, **Adafruit ST7735 and ST7789** and **ArduinoJson** 7.

```bash
arduino-cli compile --upload -p /dev/cu.usbmodem101 \
  --fqbn esp32:esp32:axiometa_genesis_mini firmware/earsight
```

Stop the server first: it holds the USB port. The board plays two beeps when it starts.

**Plugging in the modules** (board held with USB at the top). Each module's labelled pin row faces the port's signal header:

| Port | Position | Module | Label row faces |
| --- | --- | --- | --- |
| P3 | top left | Screen | bottom |
| P2 | top right | LED button | top (USB side) |
| P4 | bottom left | Buzzer | bottom |
| P1 | bottom right | Knob (encoder) | top (USB side) |

A module plugged in 180° the wrong way gives no signal and can brown out the board.
`firmware/port_probe` prints every GPIO that changes, and `firmware/buzzer_test` beeps each buzzer pin in turn.
Pins live in `firmware/earsight/config.h` (from the official board definition, checked with the probe).
Wi-Fi is optional: leave `WIFI_SSID` empty to use USB serial only.

### Protocol

One JSON object per serial line (or UDP packet on port 4210).

| Direction | Messages |
| --- | --- |
| device → server | `{"e":"hello"}` `{"e":"turn","d":1}` `{"e":"press"}` `{"e":"hold"}` `{"e":"ask"}` |
| server → device | `{"c":"screen","big":"10 mg","small":"Amitriptyline","bg":"#000000","fg":"#FFD400"}` `{"c":"beep","p":"tick\|double\|long\|think\|ok"}` `{"c":"led","on":1}` |

## 3D-printed parts

`hardware/` has the forearm saddle, the knob cap (13 and 15 mm pockets) and the lid with the screen bezel, as STL, OpenSCAD and a Bambu Studio project.
Print `lid_test_plate.stl` first (15 minutes) to check the holes against your kit.

## Safety

Earsight reads what is printed and what its sources say. It is not a doctor or a pharmacist.
It never invents a dose: if the sources don't answer, it says so and suggests asking a pharmacist.
Reminders are only set when you confirm them.

## Author

**Sefa Oruc**, indie builder and marketer. [@msefaoruc](https://x.com/msefaoruc)
