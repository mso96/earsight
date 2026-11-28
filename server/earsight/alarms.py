"""Medicine reminders: set by voice ("Remind me to take this every day at 9 pm"), confirmed with a knob press."""
from __future__ import annotations

import json
import time
from pathlib import Path


class Alarms:
    def __init__(self, path: Path):
        self.path = Path(path)
        try:
            self.items = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.items = []

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.items, ensure_ascii=False, indent=1))
        except OSError:
            pass

    def add(self, hhmm: str, label: str, repeat: bool = True) -> dict:
        h, m = (int(x) for x in hhmm.split(":"))
        hm = f"{h:02d}:{m:02d}"
        # A time that has already passed today starts tomorrow, so it doesn't ring straight away.
        passed = hm <= time.strftime("%H:%M")
        item = {"id": int(time.time() * 1000), "time": hm, "label": label, "repeat": repeat,
                "last": time.strftime("%Y-%m-%d") if passed else ""}
        self.items.append(item)
        self._save()
        return item

    def clear(self) -> int:
        n = len(self.items)
        self.items = []
        self._save()
        return n

    def due(self, now: float | None = None) -> list[dict]:
        """Alarms whose time has come today and that have not fired today. Marks them fired."""
        lt = time.localtime(now or time.time())
        today, hm = time.strftime("%Y-%m-%d", lt), time.strftime("%H:%M", lt)
        fired = []
        for a in self.items:
            if a["time"] <= hm and a.get("last") != today:
                a["last"] = today
                fired.append(a)
        if fired:
            self.items = [a for a in self.items if a.get("repeat", True) or a not in fired]
            self._save()
        return fired

    def describe(self) -> str:
        return ", ".join(f"{a['label']} at {a['time']}{' every day' if a.get('repeat', True) else ''}" for a in self.items)


ALARM_WORDS = ("remind", "reminder", "alarm", "wake me", "hatırlat", "hatirlat", "alarm kur")
CANCEL_WORDS = ("cancel", "delete", "remove", "stop all", "iptal", "sil", "kaldır", "kaldir")


def is_alarm_request(q: str) -> bool:
    q = q.lower()
    return any(w in q for w in ALARM_WORDS)


def is_cancel_request(q: str) -> bool:
    q = q.lower()
    return is_alarm_request(q) and any(w in q for w in CANCEL_WORDS)
