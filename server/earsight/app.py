"""Earsight's brain: turns knob/button events into camera, AI and voice actions."""
from __future__ import annotations

import queue
import threading
import time
import re
import traceback
from pathlib import Path

from .ai import AI, Reading
from .alarms import Alarms, is_alarm_request, is_cancel_request
from .camera import Camera
from .memory import Memory, is_memory_question
from .voice import Voice

# (id, English name, Turkish name, English screen word, Turkish screen word)
MODES = [
    ("read", "Read", "Oku", "READ", "OKU"),
    ("ask", "Ask anything", "Bir şey sor", "ASK", "SOR"),
    ("letter", "Read a letter", "Mektup oku", "LETTER", "MEKTUP"),
    ("describe", "Describe surroundings", "Ortamı anlat", "AROUND", "ORTAM"),
    ("money", "Identify money", "Para tanı", "MONEY", "PARA"),
    ("color", "Tell colour", "Renk söyle", "COLOUR", "RENK"),
    ("alarms", "Reminders", "Hatırlatıcılar", "REMIND", "ALARM"),
    ("speed", "Reading speed", "Okuma hızı", "SPEED", "HIZ"),
    ("theme", "Screen contrast", "Ekran kontrastı", "SCREEN", "EKRAN"),
]
VISION_MODES = {"read", "letter", "describe", "money", "color"}
REMEMBERED_MODES = {"read", "letter", "money"}  # what "Did I take this today?" can look back on
SPEEDS = [1.0, 1.25, 1.5, 1.75, 2.0]
THEMES = [("#000000", "#FFD400", "yellow on black", "siyah üstüne sarı"),
          ("#000000", "#FFFFFF", "white on black", "siyah üstüne beyaz"),
          ("#FFD400", "#000000", "black on yellow", "sarı üstüne siyah")]
LISTEN = ("#1F5BFF", "#FFFFFF")
THINK = ("#FF8A00", "#111111")
ERROR = ("#D62828", "#FFFFFF")

TEXT = {
    "en": {"ready": "Earsight is ready. Turn the knob to choose, press it to read, press the blue button to ask.",
           "listening": "Listening", "looking": "Looking", "dark": "It is very dark here. Is the light on?",
           "first": "Read something first, then ask about it.", "nothing": "I didn't catch that. Please try again.",
           "error": "Sorry, something went wrong. Please try again.", "speed": "Speed {v}", "voice": "Voice {v}",
           "theme": "{v}", "source": "Source: {v}.", "end": "End.", "mode": "Mode",
           "ring": "It's {time}. Time for your {label}. Press the knob when you have taken it.",
           "taken": "Well done. I've noted that you took your {label}.",
           "snooze": "OK, I'll remind you again in 10 minutes.",
           "alarm_set": "Done. I'll remind you to take your {label} at {time}{daily}.", "daily": ", every day",
           "alarm_none": "No reminders yet. Read a medicine, press the blue button and say: remind me every day at 9 pm.",
           "alarm_list": "You have {n} reminders: {list}. To remove them, press the blue button and say: cancel my reminders.",
           "offer": "The label says {when}. Press the knob and I'll remind you at {times} every day.",
           "and": " and ",
           "alarm_cleared": "All {n} reminders are cancelled.", "alarm_notime": "What time? For example: remind me at 9 pm."},
    "tr": {"ready": "Earsight hazır. Seçmek için topuzu çevir, okumak için topuza bas, soru sormak için mavi butona bas.",
           "listening": "Dinliyorum", "looking": "Bakıyorum", "dark": "Burası çok karanlık. Işık açık mı?",
           "first": "Önce bir şey okut, sonra onun hakkında sor.", "nothing": "Anlayamadım. Lütfen tekrar dene.",
           "error": "Bir sorun oldu. Lütfen tekrar dene.", "speed": "Hız {v}", "voice": "Ses {v}",
           "theme": "{v}", "source": "Kaynak: {v}.", "end": "Son.", "mode": "Mod",
           "ring": "Saat {time}. {label} zamanı. Aldığında topuza bas.",
           "taken": "Aferin. {label} aldığını not ettim.",
           "snooze": "Tamam, 10 dakika sonra tekrar hatırlatırım.",
           "alarm_set": "Tamam. {label} için saat {time}{daily} hatırlatacağım.", "daily": ", her gün",
           "alarm_none": "Henüz hatırlatıcı yok. Bir ilaç okut, mavi butona bas ve 'her gün saat 9'da hatırlat' de.",
           "alarm_list": "{n} hatırlatıcın var: {list}. Silmek için mavi butona bas ve 'hatırlatıcıları iptal et' de.",
           "offer": "Kutuda '{when}' yazıyor. Topuza basarsan her gün saat {times} hatırlatırım.",
           "and": " ve ",
           "alarm_cleared": "{n} hatırlatıcının hepsi iptal edildi.", "alarm_notime": "Saat kaçta? Örneğin: akşam 9'da hatırlat."},
}


# Spoken commands for the blue button: say what you want instead of turning the knob.
VOICE_COMMANDS = [
    ("color", r"\b(colou?r|what colou?r)\b"),
    ("money", r"\b(money|bank ?note|note is this|coins?|cash|para)\b"),
    ("letter", r"\b(letter|bill|mail|envelope|mektup|fatura)\b"),
    ("describe", r"(describe|around me|in front of me|what'?s ahead|where am i|ortam|etraf)"),
    ("read", r"^(please )?(read( this| it| the label| that)?|what does (it|this) say|what is this|what'?s this|oku)\b"),
    ("alarms", r"\b(my reminders|list (my )?reminders|what reminders)\b"),
    ("faster", r"\b(faster|speed up|daha hızlı)\b"),
    ("slower", r"\b(slower|slow down|daha yavaş)\b"),
]


def voice_command(text: str) -> str | None:
    t = text.lower().strip(" .!?")
    if len(t.split()) > 8:          # long sentences are questions, not commands
        return None
    for name, pat in VOICE_COMMANDS:
        if re.search(pat, t):
            return name
    return None


class Earsight:
    def __init__(self, cfg, transport_factory, still: str = ""):
        self.cfg = cfg
        self.t = TEXT.get(cfg.language, TEXT["en"])
        self.lang = 1 if cfg.language == "en" else 2
        self.ai = AI(cfg)
        self.voice = Voice(cfg)
        self.camera = Camera(cfg.camera_index, still)
        self.memory = Memory(Path(cfg.cache_dir) / "history.json")
        self.alarms = Alarms(Path(cfg.cache_dir) / "alarms.json")
        self.ringing: dict | None = None
        self.ring_t, self.ring_n = 0.0, 0
        self.offer: dict | None = None   # reminder suggested from the label, accepted with a knob press
        self.transport = transport_factory(self.on_event)
        self.events: "queue.Queue[dict]" = queue.Queue()
        self.mode_idx = 0
        self.state = "menu"          # "menu" or "result"
        self.reading: Reading | None = None
        self.lines: list[str] = []
        self.line_idx = 0
        self.theme_idx = 0
        self.recording = False
        self.stop_recording = threading.Event()
        self._thinking = threading.Event()

    # ---------- helpers ----------
    @property
    def mode(self):
        return MODES[self.mode_idx]

    def screen(self, big: str, small: str = "", colors=None):
        bg, fg = colors or THEMES[self.theme_idx][:2]
        self.transport.send({"c": "screen", "big": big, "small": small, "bg": bg, "fg": fg})

    def beep(self, pattern: str):
        self.transport.send({"c": "beep", "p": pattern})

    def say(self, text: str, wait: bool = False):
        """Speak without blocking the event loop, so a knob turn can interrupt."""
        if wait:
            self.voice.say(text, True)
        else:
            threading.Thread(target=self.voice.say, args=(text, False), daemon=True).start()

    def show_mode(self, speak: bool = True):
        m = self.mode
        self.screen(m[2 + self.lang], f"{self.t['mode']} {self.mode_idx + 1}/{len(MODES)}")
        if speak:
            self.say(m[self.lang])

    def thinking(self, on: bool):
        if on:
            self._thinking.set()
            self.screen(self.t["looking"] + "...", "", THINK)
            def pulse():
                while self._thinking.is_set():
                    self.beep("think")
                    time.sleep(1.0)
            threading.Thread(target=pulse, daemon=True).start()
        else:
            self._thinking.clear()

    # ---------- events ----------
    def on_event(self, ev: dict):
        # A second press of the ask button ends recording right away (not queued behind the recording).
        if ev.get("e") in ("ask", "press") and self.recording:
            self.stop_recording.set()
            return
        self.events.put(ev)

    def run(self):
        threading.Thread(target=self._worker, daemon=True).start()
        threading.Thread(target=self._alarm_clock, daemon=True).start()
        self.transport.start()  # blocks in simulator mode
        while True:
            time.sleep(1)

    def _alarm_clock(self):
        """Checks reminders twice a minute; repeats a ringing reminder every minute (5 times) until confirmed."""
        while True:
            for a in self.alarms.due():
                self.events.put({"e": "alarm", "alarm": a})
            if self.ringing and time.time() - self.ring_t > 60 and self.ring_n < 5:
                self.events.put({"e": "alarm", "alarm": self.ringing})
            time.sleep(20)

    def _worker(self):
        self.show_mode(speak=False)
        self.say(self.t["ready"])
        while True:
            ev = self.events.get()
            try:
                self.handle(ev)
            except Exception as e:
                traceback.print_exc()
                self.thinking(False)
                self.beep("long")
                self.screen("Error", "", ERROR)
                self.say(self.t["error"])

    def handle(self, ev: dict):
        e = ev.get("e")
        if e == "hello":
            return
        if e == "alarm":
            self.ring(ev["alarm"])
            return
        if self.ringing and e in ("press", "hold"):
            self.answer_ring(confirmed=(e == "press"))
            return
        print(f"  [event] {e}{' ' + str(ev.get('d')) if 'd' in ev else ''}", flush=True)
        if e == "turn":
            self.on_turn(int(ev.get("d", 1)))
        elif e == "press":
            self.on_press()
        elif e == "hold":
            self.offer = None
            self.voice.stop()
            self.state = "menu"
            self.show_mode()
        elif e == "ask":
            self.on_ask()

    def on_turn(self, d: int):
        if self.state == "result" and self.lines:
            new = self.line_idx + d
            if new < 0 or new >= len(self.lines):
                self.beep("double")
                self.say(self.t["end"])
                return
            self.line_idx = new
            self.say(self.lines[new])
            return
        self.mode_idx = (self.mode_idx + d) % len(MODES)
        self.show_mode()

    # ---------- reminders ----------
    def ring(self, a: dict):
        if not self.ringing or self.ringing.get("id") != a.get("id"):
            self.ring_n = 0
        self.ringing, self.ring_t = a, time.time()
        self.ring_n += 1
        print(f"  [alarm] {a['time']} {a['label']} (ring {self.ring_n})", flush=True)
        self.voice.stop()
        self.transport.send({"c": "led", "on": 1})
        self.screen(a["time"], a["label"][:14], ERROR)
        self.beep("long")
        self.say(self.t["ring"].format(time=a["time"], label=a["label"]))

    def answer_ring(self, confirmed: bool):
        a, self.ringing = self.ringing, None
        self.transport.send({"c": "led", "on": 0})
        self.voice.stop()
        if confirmed:
            self.memory.add("taken", a["label"], "", f"Confirmed taking {a['label']} when the {a['time']} reminder rang.")
            self.beep("ok")
            self.screen("OK", a["label"][:14])
            self.say(self.t["taken"].format(label=a["label"]))
        else:
            self.alarms.add(time.strftime("%H:%M", time.localtime(time.time() + 600)), a["label"], repeat=False)
            self.beep("double")
            self.screen("+10 min", a["label"][:14])
            self.say(self.t["snooze"])
        self.state = "menu"

    def list_alarms(self):
        if not self.alarms.items:
            self.screen("0", self.mode[2 + self.lang])
            self.say(self.t["alarm_none"])
            return
        nxt = sorted(self.alarms.items, key=lambda a: a["time"])[0]
        self.screen(nxt["time"], nxt["label"][:14])
        self.say(self.t["alarm_list"].format(n=len(self.alarms.items), list=self.alarms.describe()))

    def set_alarm(self, request: str):
        if is_cancel_request(request):
            n = self.alarms.clear()
            self.screen("0", self.mode[2 + self.lang])
            self.say(self.t["alarm_cleared"].format(n=n))
            return
        self.thinking(True)
        try:
            d = self.ai.parse_alarm(request, self.reading)
        finally:
            self.thinking(False)
        if not d["time"]:
            self.say(self.t["alarm_notime"])
            return
        a = self.alarms.add(d["time"], d["label"], d["repeat"])
        print(f"  [alarm] set {a['time']} {a['label']} repeat={a['repeat']}", flush=True)
        self.beep("ok")
        self.screen(a["time"], a["label"][:14])
        self.say(self.t["alarm_set"].format(label=a["label"], time=a["time"], daily=self.t["daily"] if a["repeat"] else ""))

    def run_voice_command(self, cmd: str):
        """'What colour is this?' -> switch to Colour and take the photo, as if the knob had been turned and pressed."""
        print(f"  [voice command] {cmd}", flush=True)
        if cmd in ("faster", "slower"):
            i = SPEEDS.index(self.voice.rate) if self.voice.rate in SPEEDS else 0
            i = min(i + 1, len(SPEEDS) - 1) if cmd == "faster" else max(i - 1, 0)
            self.voice.rate = SPEEDS[i]
            self.screen(f"{self.voice.rate:g}x", "")
            self.say(self.t["speed"].format(v=f"{self.voice.rate:g}"))
            return
        self.mode_idx = [m[0] for m in MODES].index(cmd)
        self.state = "menu"
        if cmd == "alarms":
            self.list_alarms()
        else:
            self.look(cmd)

    def accept_offer(self):
        o, self.offer = self.offer, None
        for t in o["times"]:
            self.alarms.add(t, o["label"], repeat=True)
        print(f"  [alarm] set from label: {o['times']} {o['label']}", flush=True)
        self.beep("ok")
        self.screen(o["times"][0], o["label"][:14])
        self.say(self.t["alarm_set"].format(label=o["label"], time=self.t["and"].join(o["times"]), daily=self.t["daily"]))

    def on_press(self):
        if self.state == "result" and self.offer:
            self.accept_offer()
            return
        mid = self.mode[0]
        if mid == "ask":
            self.on_ask(general=True)
            return
        if mid == "alarms":
            self.list_alarms()
            return
        if mid in VISION_MODES:
            self.look(mid)
        elif mid == "speed":
            i = (SPEEDS.index(self.voice.rate) + 1) % len(SPEEDS) if self.voice.rate in SPEEDS else 0
            self.voice.rate = SPEEDS[i]
            self.screen(f"{self.voice.rate:g}x", self.mode[2 + self.lang])
            self.say(self.t["speed"].format(v=f"{self.voice.rate:g}"))
        elif mid == "voice":
            n = self.voice.next_voice() + 1
            self.screen(str(n), self.mode[2 + self.lang])
            self.say(self.t["voice"].format(v=n))
        elif mid == "theme":
            self.theme_idx = (self.theme_idx + 1) % len(THEMES)
            self.show_mode(speak=False)
            self.say(THEMES[self.theme_idx][2 if self.lang == 1 else 3])

    def look(self, mid: str):
        self.voice.stop()
        img, brightness = self.camera.capture()
        print(f"  [camera] photo taken, brightness {brightness:.0f} -> open /tmp/earsight_last.jpg", flush=True)
        if brightness < self.cfg.dark_threshold:
            self.screen("DARK" if self.lang == 1 else "KARANLIK", "", ERROR)
            self.say(self.t["dark"])
            return
        self.thinking(True)
        try:
            reading = self.ai.look(img, mid)
        finally:
            self.thinking(False)
        self.reading = reading
        self.lines = reading.sentences + ([reading.framing] if reading.framing else [])  # answer first, aiming tip last
        self.line_idx = 0
        self.state = "result"
        if mid in REMEMBERED_MODES and reading.sentences and reading.title:
            self.memory.add(mid, reading.title, reading.key_big, " ".join(reading.sentences))
        self.offer = None
        if mid == "read" and reading.reminder_times:
            have = {(a["time"], a["label"]) for a in self.alarms.items}
            times = [f"{int(t.split(':')[0]):02d}:{t.split(':')[1]}" for t in reading.reminder_times]
            times = [t for t in times if (t, reading.title) not in have]
            if times:
                self.offer = {"times": times, "label": reading.title}
                self.lines.append(self.t["offer"].format(when=reading.when_to_take or "a time to take it",
                                                         times=self.t["and"].join(times)))
        self.screen(reading.key_big or reading.title[:10], reading.key_small or "")
        self.beep("ok")
        self.say(" ".join(self.lines))

    def on_ask(self, general: bool = False):
        """Blue button: a question about what was just read. In 'Ask anything' mode (or with nothing read yet)
        it is a general web question instead: news, scores, weather."""
        general = general or self.mode[0] == "ask" or not self.reading
        self.voice.stop()
        self.transport.send({"c": "led", "on": 1})
        self.screen(self.t["listening"], "", LISTEN)
        self.beep("ok")
        self.stop_recording.clear()
        self.recording = True
        try:
            wav = self.voice.record(self.cfg.record_seconds, self.stop_recording)
        finally:
            self.recording = False
            self.transport.send({"c": "led", "on": 0})
        self.thinking(True)
        try:
            question = self.voice.transcribe(wav)
            print(f"  [question] {question!r}")
            if not question:
                self.thinking(False)
                self.say(self.t["nothing"])
                return
            cmd = voice_command(question)
            if cmd and not is_alarm_request(question) and not is_memory_question(question) \
                    and not (cmd == "read" and self.mode[0] == "ask"):
                self.thinking(False)
                self.run_voice_command(cmd)
                return
            if is_alarm_request(question):
                self.thinking(False)
                self.set_alarm(question)
                return
            subject = None if general else self.reading
            if is_memory_question(question):
                results = []
                print("  [memory] answering from scan history", flush=True)
            else:
                results = self.ai.search(question, subject)
                print(f"  [parallel] {len(results)} results{' (general)' if general else ''}: "
                      + ", ".join(r.get('url', '') for r in results[:3]), flush=True)
            ans = self.ai.answer(question, subject, results, self.memory.as_text())
        finally:
            self.thinking(False)
        sentences = [str(s) for s in ans.get("answer", []) if s]
        if ans.get("source"):
            sentences.append(self.t["source"].format(v=ans["source"]))
        self.lines, self.line_idx, self.state = sentences, 0, "result"
        self.screen(ans.get("key_big") or (subject.key_big if subject else "") or "?",
                    ans.get("key_small") or (subject.key_small if subject else ""))
        self.beep("ok")
        self.say(" ".join(sentences))
