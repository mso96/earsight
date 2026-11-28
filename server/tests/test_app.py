"""State-machine tests with fake camera, AI, voice and transport (no keys or hardware needed)."""
import threading
from pathlib import Path

from earsight.ai import Reading
from earsight.app import MODES, Earsight
from earsight.config import Config


class FakeTransport:
    def __init__(self, on_event):
        self.on_event, self.sent = on_event, []

    def send(self, cmd):
        self.sent.append(cmd)

    def screens(self):
        return [c for c in self.sent if c["c"] == "screen"]


class FakeVoice:
    def __init__(self):
        self.said, self.rate, self.idx = [], 1.0, 0

    def say(self, text, wait=True):
        self.said.append(text)

    def stop(self):
        pass

    def next_voice(self):
        self.idx += 1
        return self.idx

    def record(self, seconds, stop_event):
        return b"wav"

    def transcribe(self, wav):
        return "How many per day?"


class FakeAI:
    def look(self, img, mode):
        return Reading(title="Parol 500 mg", key_big="500 mg", key_small="Parol",
                       sentences=["Parol, paracetamol 500 milligrams.", "Expires March 2027."], query_terms="Parol 500 mg leaflet")

    def search(self, q, reading):
        return [{"title": "Parol patient leaflet", "url": "https://example.org/parol", "excerpts": ["1-2 tablets up to 3 times a day"]}]

    def answer(self, q, reading, results, history=""):
        self.last_history, self.last_results = history, results
        if "today" in q:
            return {"answer": ["Yes, you scanned Parol at 9:12 this morning."], "source": "your Earsight history"}
        return {"answer": ["Adults take one or two tablets, up to three times a day."], "key_big": "1-2", "key_small": "tablets", "source": "patient leaflet"}


class FakeCamera:
    def __init__(self, brightness=120.0):
        self.brightness = brightness

    def capture(self):
        return "img", self.brightness


def make(tmp_path: Path, brightness=120.0):
    cfg = Config()
    cfg.cache_dir = tmp_path
    app = Earsight(cfg, FakeTransport)
    app.voice, app.ai, app.camera = FakeVoice(), FakeAI(), FakeCamera(brightness)
    app.say = lambda text, wait=False: app.voice.say(text)  # synchronous for tests
    return app


def test_turn_cycles_modes_and_speaks(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "turn", "d": 1})
    assert app.mode[0] == MODES[1][0]
    assert app.voice.said[-1] == MODES[1][1]
    app.handle({"e": "turn", "d": -1})
    app.handle({"e": "turn", "d": -1})
    assert app.mode[0] == MODES[-1][0]  # wraps around


def test_press_reads_and_shows_key_fact(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "press"})
    assert app.state == "result"
    assert app.transport.screens()[-1]["big"] == "500 mg"
    assert "Parol" in app.voice.said[-1]


def test_turn_in_result_steps_sentences_then_end(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "press"})
    app.handle({"e": "turn", "d": 1})
    assert app.voice.said[-1] == "Expires March 2027."
    app.handle({"e": "turn", "d": 1})
    assert app.voice.said[-1] == "End."
    assert {"c": "beep", "p": "double"} in app.transport.sent


def test_hold_returns_to_menu(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "press"})
    app.handle({"e": "hold"})
    assert app.state == "menu"


def test_ask_before_reading_explains(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "ask"})
    assert "Read something first" in app.voice.said[-1]


def test_ask_uses_sources_and_names_them(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "press"})
    app.handle({"e": "ask"})
    assert "three times a day" in app.voice.said[-1]
    assert "Source: patient leaflet." in app.voice.said[-1]
    assert {"c": "led", "on": 1} in app.transport.sent and {"c": "led", "on": 0} in app.transport.sent


def test_dark_room_warning(tmp_path):
    app = make(tmp_path, brightness=5)
    app.handle({"e": "press"})
    assert "dark" in app.voice.said[-1].lower()


def test_speed_and_theme_settings(tmp_path):
    app = make(tmp_path)
    app.mode_idx = [m[0] for m in MODES].index("speed")
    app.handle({"e": "press"})
    assert app.voice.rate == 1.25
    app.mode_idx = [m[0] for m in MODES].index("theme")
    app.handle({"e": "press"})
    assert app.theme_idx == 1


def test_second_ask_stops_recording(tmp_path):
    app = make(tmp_path)
    app.recording = True
    app.on_event({"e": "ask"})
    assert app.stop_recording.is_set()
    assert app.events.empty()


def test_reading_is_remembered_and_memory_question_skips_web(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "press"})
    assert app.memory.items[-1]["title"] == "Parol 500 mg"
    assert (tmp_path / "history.json").exists()
    app.voice.transcribe = lambda wav: "Did I take this today?"
    app.handle({"e": "ask"})
    assert app.ai.last_results == []               # no Parallel search for history questions
    assert "Parol 500 mg" in app.ai.last_history
    assert "9:12" in app.voice.said[-1]


def test_memory_survives_restart_and_ask_works_without_reading(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "press"})
    app2 = make(tmp_path)                           # new session, same history file
    assert app2.reading is None and app2.memory.items
    app2.voice.transcribe = lambda wav: "Did I take my pills today?"
    app2.handle({"e": "ask"})
    assert "9:12" in app2.voice.said[-1]


def test_letter_mode_is_a_vision_mode(tmp_path):
    app = make(tmp_path)
    app.mode_idx = [m[0] for m in MODES].index("letter")
    app.handle({"e": "press"})
    assert app.state == "result" and app.memory.items[-1]["mode"] == "letter"
