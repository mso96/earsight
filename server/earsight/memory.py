"""Remembers what was scanned and when, so the user can ask "Did I take this today?"."""
from __future__ import annotations

import json
import time
from pathlib import Path


class Memory:
    def __init__(self, path: Path, keep: int = 200):
        self.path, self.keep = Path(path), keep
        try:
            self.items = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.items = []

    def add(self, mode: str, title: str, key_big: str, summary: str, when: float | None = None) -> None:
        self.items.append({"t": when or time.time(), "mode": mode, "title": title, "key": key_big, "summary": summary[:300]})
        self.items = self.items[-self.keep:]
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.items, ensure_ascii=False, indent=1))
        except OSError:
            pass

    def as_text(self, limit: int = 40) -> str:
        """Newest last, with local times, for the model."""
        if not self.items:
            return "(nothing scanned yet)"
        return "\n".join(
            f"- {time.strftime('%a %d %b %H:%M', time.localtime(i['t']))} · {i['mode']} · {i['title']}"
            f"{' (' + i['key'] + ')' if i.get('key') else ''}: {i['summary']}"
            for i in self.items[-limit:]
        )


MEMORY_WORDS = ("did i", "have i", "when did i", "last time i", "how many times have", "how many times did",
                "did i take", "already took", "have i taken", "scanned",
                "aldım mı", "aldim mi", "ne zaman aldım", "ne zaman aldim", "kaç kez aldım", "kac kez aldim", "okuttum mu")


def is_memory_question(q: str) -> bool:
    q = q.lower()
    return any(w in q for w in MEMORY_WORDS)
