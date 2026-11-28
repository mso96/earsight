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


def _parse_alarm(self, request, reading):
    return {"time": "21:00", "label": reading.title if reading else "pills", "repeat": True}


FakeAI.parse_alarm = _parse_alarm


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


def test_ask_with_nothing_read_is_a_general_web_question(tmp_path):
    app = make(tmp_path)
    app.voice.transcribe = lambda wav: "What was the Arsenal score last night?"
    seen = {}
    app.ai.search = lambda q, reading: seen.setdefault("reading", reading) or [{"title": "BBC Sport", "url": "https://bbc.co.uk/sport", "excerpts": ["Arsenal 2-1"]}]
    app.ai.answer = lambda q, reading, results, history="": {"answer": ["Arsenal won 2-1."], "source": results[0]["title"]}
    app.handle({"e": "ask"})
    assert seen["reading"] is None
    assert "Arsenal won 2-1." in app.voice.said[-1] and "BBC Sport" in app.voice.said[-1]


def test_ask_anything_mode_ignores_the_object(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "press"})                       # Parol is read
    app.mode_idx = [m[0] for m in MODES].index("ask")
    app.state = "menu"
    seen = {}
    app.ai.search = lambda q, reading: seen.setdefault("reading", reading) or []
    app.handle({"e": "press"})                       # knob press in Ask mode starts a question
    assert seen["reading"] is None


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


def test_set_reminder_by_voice_ring_and_confirm(tmp_path):
    app = make(tmp_path)
    app.handle({"e": "press"})                                  # read Parol
    app.voice.transcribe = lambda wav: "Remind me to take this every day at 9 pm"
    app.handle({"e": "ask"})
    assert app.alarms.items[0]["time"] == "21:00" and app.alarms.items[0]["label"] == "Parol 500 mg"
    assert "21:00" in app.voice.said[-1]
    app.handle({"e": "alarm", "alarm": app.alarms.items[0]})    # the clock fires it
    assert app.ringing and {"c": "beep", "p": "long"} in app.transport.sent
    assert "Time for your Parol" in app.voice.said[-1]
    app.handle({"e": "press"})                                  # knob press = taken
    assert app.ringing is None and app.memory.items[-1]["mode"] == "taken"
    assert "Well done" in app.voice.said[-1]


def test_hold_snoozes_ringing_reminder(tmp_path):
    app = make(tmp_path)
    a = app.alarms.add("23:59", "pills")
    app.handle({"e": "alarm", "alarm": a})
    app.handle({"e": "hold"})
    assert app.ringing is None and len(app.alarms.items) == 2 and app.alarms.items[-1]["repeat"] is False


def test_reminders_mode_lists_and_voice_cancels(tmp_path):
    app = make(tmp_path)
    app.mode_idx = [m[0] for m in MODES].index("alarms")
    app.handle({"e": "press"})
    assert "No reminders" in app.voice.said[-1]
    app.alarms.add("08:00", "pills")
    app.handle({"e": "press"})
    assert "pills at 08:00" in app.voice.said[-1]
    app.voice.transcribe = lambda wav: "Cancel my reminders"
    app.handle({"e": "ask"})
    assert app.alarms.items == []


def test_alarm_due_once_per_day(tmp_path):
    from earsight.alarms import Alarms
    import time as _t
    al = Alarms(tmp_path / "a.json")
    a = al.add("23:59", "pills")
    a["last"] = ""                                               # pretend it was set earlier today
    t = _t.mktime(_t.strptime(_t.strftime("%Y-%m-%d") + " 23:59:30", "%Y-%m-%d %H:%M:%S"))
    assert len(al.due(t)) == 1 and al.due(t) == []


def test_label_timing_offers_reminder_and_press_accepts(tmp_path):
    app = make(tmp_path)
    app.ai.look = lambda img, mode: Reading(title="Amitriptyline 10 mg", key_big="10 mg", sentences=["Amitriptyline 10 milligrams."],
                                            when_to_take="1-3 tablets at night", reminder_times=["21:00"])
    app.handle({"e": "press"})
    assert "Press the knob" in app.voice.said[-1] and "21:00" in app.voice.said[-1]
    app.handle({"e": "press"})                                  # accept
    assert [(a["time"], a["label"]) for a in app.alarms.items] == [("21:00", "Amitriptyline 10 mg")]
    app.handle({"e": "press"})                                  # reading it again: no duplicate offer
    assert app.offer is None and len(app.alarms.items) == 1


def test_blue_button_voice_command_switches_mode_and_runs_it(tmp_path):
    from earsight.app import voice_command
    assert voice_command("What colour is this?") == "color"
    assert voice_command("How much money is this") == "money"
    assert voice_command("Read this") == "read"
    assert voice_command("Read the letter") == "letter"
    assert voice_command("What's in front of me?") == "describe"
    assert voice_command("Should I take this before or after food?") is None
    app = make(tmp_path)
    seen = {}
    app.ai.look = lambda img, mode: seen.setdefault("mode", mode) and Reading(title="Blue shirt", sentences=["Navy blue."])
    app.voice.transcribe = lambda wav: "What colour is this?"
    app.handle({"e": "ask"})
    assert seen["mode"] == "color" and app.mode[0] == "color"


def test_voice_speed_command(tmp_path):
    app = make(tmp_path)
    app.voice.transcribe = lambda wav: "Faster"
    app.handle({"e": "ask"})
    assert app.voice.rate == 1.25
