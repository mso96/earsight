"""Vision (Claude or Gemini) and grounded answers (Parallel search + the same model)."""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

import requests

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
PARALLEL_URL = "https://api.parallel.ai/v1/search"

LANG_NAME = {"en": "English", "tr": "Turkish"}

MODE_TASKS = {
    "read": "Read the printed text on the main object (label, box, letter, menu, sign). "
            "Lead with what it is, then the facts a person acts on: name, dose or strength, amounts, dates, warnings. "
            "If no readable text is in view, do NOT describe the room: set sentences to [\"No text found.\"] "
            "(in the output language) and put the aiming hint in framing.",
    "describe": "Describe the scene for a blind person, nearest first: obstacles, steps, doors, people. "
                "Give each one's direction as a clock position (12 o'clock is straight ahead, 3 o'clock is right) "
                "and a rough distance in steps, e.g. 'A door at 2 o'clock, about five steps away.' "
                "Say first if something is in the way right in front. You cannot see far: never give route directions.",
    "letter": "This is a letter, bill or official form. Do NOT read it word for word. Summarise it for an elderly person: "
              "who it is from, what they want, any amount to pay, the deadline, and what the person should do next. "
              "If it looks like a scam (urgent pressure, asks for bank details, passwords or gift cards, odd sender), say so first and clearly. "
              "key_big: the amount or the deadline; key_small: what it is, e.g. 'Pay by 12 Dec'.",
    "money": "Identify any banknotes or coins: currency and value of each, then the total.",
    "color": "Name the main colour of the object being held, plus any pattern, in everyday words.",
}

VISION_SYSTEM = """You are the eyes of Earsight, a wearable for blind, low-vision and elderly people.
The photo comes from a phone camera on the user's chest. Answer in {lang}.
Reply with ONLY a JSON object, no other text:
{{
  "title": "what the object is, 1-4 words, e.g. 'Parol 500 mg'",
  "key_big": "the single most important fact, max 8 characters, e.g. '500 mg' or '£24.50' (empty if none)",
  "key_small": "label for key_big, max 14 characters, e.g. 'Parol' or 'Total due'",
  "sentences": ["3 to 6 short spoken sentences, most important first, max 15 words each"],
  "framing": "if text is cut off, blurred or the object is not in view, one short instruction such as 'Move the box a little to the left.'; else empty string",
  "query_terms": "2-5 keywords to look this object up on the web, e.g. 'Parol 500 mg tablet leaflet'",
  "when_to_take": "ONLY if the label itself says when to take it, copy that instruction short, e.g. '1-3 tablets at night'; else empty string",
  "reminder_times": ["24-hour HH:MM times for that instruction: morning 08:00, midday 13:00, evening 18:00, night or bedtime 21:00, twice a day 08:00 and 20:00, three times a day 08:00 14:00 20:00, four times 08:00 12:00 16:00 20:00; [] if the label gives no timing"]
}}
Never guess unreadable numbers, doses or dates: say they are unreadable instead.
Spell out units for speech where it helps (say 'milligrams' in sentences, keep '500 mg' in key_big)."""

ANSWER_SYSTEM = """You are Earsight, a wearable assistant for blind, low-vision and elderly people. Answer in {lang}.
Answer the user's spoken question in at most 3 short spoken sentences.
If an object is given, the question is about that object. If not, it is a general question (news, sport scores, weather, opening hours, facts).
Use ONLY the web sources given and what is visible in the object description. Prefer official leaflets, manufacturers and health services;
for news and sport prefer the most recent reputable reports, and say the date when it matters (e.g. 'last night, 27 November').
Start with the answer. Then name the source in a few words (e.g. 'according to the patient leaflet').
For medicine, never invent doses; if the sources do not answer, say so and suggest asking a pharmacist.
You also get the user's scan history with times. Use it for questions like 'Did I take this today?' or 'When did I last read my bill?'.
A 'read' entry only proves the item was scanned, so say 'you scanned it at 9:12 this morning', never 'you took it'.
A 'taken' entry means the user pressed the knob to confirm taking it when a reminder rang: then you may say 'you confirmed taking it at 9:02'.
For history questions, give the times in plain words (this morning, yesterday at 6 pm) and set source to 'your Earsight history'.
Reply with ONLY a JSON object: {{"answer": ["sentence", "..."], "key_big": "max 8 chars or empty", "key_small": "max 14 chars", "source": "short source name"}}"""


@dataclass
class Reading:
    title: str = ""
    key_big: str = ""
    key_small: str = ""
    sentences: list[str] = field(default_factory=list)
    framing: str = ""
    query_terms: str = ""
    when_to_take: str = ""
    reminder_times: list[str] = field(default_factory=list)


def _json_from_text(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"No JSON in model reply: {text[:200]}")
    return json.loads(m.group(0))


class AI:
    def __init__(self, cfg):
        self.cfg = cfg

    def provider(self) -> str:
        p = self.cfg.llm_provider
        if p == "auto":
            p = "anthropic" if self.cfg.anthropic_key else "gemini"
        return p

    def _llm(self, system: str, content: list, max_tokens: int = 700) -> str:
        """content: list of {"type":"text","text":...} and {"type":"image","data":base64jpeg}."""
        if self.provider() == "gemini":
            return self._gemini(system, content, max_tokens)
        return self._anthropic(system, content, max_tokens)

    def _anthropic(self, system: str, content: list, max_tokens: int) -> str:
        if not self.cfg.anthropic_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set (or set GEMINI_API_KEY to use Gemini)")
        parts = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": c["data"]}}
                 if c["type"] == "image" else {"type": "text", "text": c["text"]} for c in content]
        r = requests.post(
            ANTHROPIC_URL,
            headers={"x-api-key": self.cfg.anthropic_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": self.cfg.vision_model, "max_tokens": max_tokens, "system": system,
                  "messages": [{"role": "user", "content": parts}]},
            timeout=60,
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Anthropic error {r.status_code}: {r.text[:300]}")
        return "".join(b.get("text", "") for b in r.json().get("content", []))

    def _gemini(self, system: str, content: list, max_tokens: int) -> str:
        if not self.cfg.gemini_key:
            raise RuntimeError("No model key: set GEMINI_API_KEY (free at aistudio.google.com) or ANTHROPIC_API_KEY")
        parts = [{"inline_data": {"mime_type": "image/jpeg", "data": c["data"]}} if c["type"] == "image"
                 else {"text": c["text"]} for c in content]
        print(f"  [gemini] asking {self.cfg.gemini_model}...", flush=True)
        r = requests.post(
            GEMINI_URL.format(model=self.cfg.gemini_model),
            headers={"x-goog-api-key": self.cfg.gemini_key, "Content-Type": "application/json"},
            json={"system_instruction": {"parts": [{"text": system}]},
                  "contents": [{"role": "user", "parts": parts}],
                  "generationConfig": {"maxOutputTokens": max(4096, max_tokens * 4),
                                       "responseMimeType": "application/json",
                                       "mediaResolution": "MEDIA_RESOLUTION_HIGH",  # small print on boxes needs full detail
                                       "thinkingConfig": {"thinkingLevel": "low"}}},  # fast answers matter more here
            timeout=30,
        )
        print(f"  [gemini] {self.cfg.gemini_model} answered in {r.elapsed.total_seconds():.1f}s (HTTP {r.status_code})", flush=True)
        if r.status_code >= 400:
            raise RuntimeError(f"Gemini error {r.status_code}: {r.text[:300]} (check GEMINI_MODEL)")
        cands = r.json().get("candidates", [])
        if not cands:
            raise RuntimeError(f"Gemini returned no answer: {r.text[:300]}")
        return "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", []))

    def look(self, image_b64: str, mode: str) -> Reading:
        lang = LANG_NAME.get(self.cfg.language, "English")
        text = self._llm(
            VISION_SYSTEM.format(lang=lang),
            [{"type": "text", "text": MODE_TASKS.get(mode, MODE_TASKS["read"])},
             {"type": "image", "data": image_b64}],
        )
        d = _json_from_text(text)
        return Reading(
            title=str(d.get("title", "")), key_big=str(d.get("key_big", ""))[:10],
            key_small=str(d.get("key_small", ""))[:16], sentences=[str(s) for s in d.get("sentences", []) if s],
            framing=str(d.get("framing", "")), query_terms=str(d.get("query_terms", "")),
            when_to_take=str(d.get("when_to_take", "") or ""),
            reminder_times=[t for t in (d.get("reminder_times") or []) if isinstance(t, str) and re.fullmatch(r"\d{1,2}:\d{2}", t)][:4],
        )

    def search(self, question: str, reading: Reading | None) -> list[dict]:
        """Parallel Search API: web results with excerpts. With a reading the question is about that object;
        without one it is a general question (news, scores, weather...)."""
        if not self.cfg.parallel_key:
            return []
        today = time.strftime("%A %d %B %Y")
        if reading:
            subject = reading.title or reading.query_terms
            queries = [q for q in [reading.query_terms, f"{subject} {question}"[:80]] if q.strip()][:3]
            objective = (f"Answer this question about {subject}: {question} Prefer official sources such as the "
                         f"patient information leaflet, the manufacturer or a national health service.")
        else:
            queries = [question[:80], f"{question[:60]} {time.strftime('%d %B %Y')}"]
            objective = (f"Today is {today}. Answer this spoken question: {question} "
                         f"Prefer the most recent reputable sources (official sites, major news outlets).")
        r = requests.post(
            PARALLEL_URL,
            headers={"x-api-key": self.cfg.parallel_key, "Content-Type": "application/json"},
            json={
                "objective": objective,
                "search_queries": queries or [question[:60]],
                "mode": self.cfg.parallel_mode,
                "advanced_settings": {"max_results": 5},
            },
            timeout=30,
        )
        r.raise_for_status()
        return r.json().get("results", [])

    def parse_alarm(self, request: str, reading: Reading | None) -> dict:
        """'Remind me to take this every day at 9 pm' -> {"time": "21:00", "label": "Amitriptyline 10 mg", "repeat": true}."""
        now = time.strftime("%A %d %B %Y, %H:%M")
        holding = reading.title if reading else "nothing"
        prompt = (f"Now: {now}. The user is holding: {holding}.\nRequest: {request}\n"
                  "Return ONLY JSON: {\"time\": \"HH:MM 24-hour local time\", \"label\": \"what to take or do, 1-5 words; "
                  "use the held item if they say 'this'\", \"repeat\": true if daily/every day/each morning else false}. "
                  "For 'in N minutes' add N minutes to now. If no time is given, use {\"time\": \"\"}.")
        d = _json_from_text(self._llm("You turn spoken reminder requests into JSON.", [{"type": "text", "text": prompt}], 200))
        return {"time": str(d.get("time", "")).strip(), "label": str(d.get("label", "") or holding),
                "repeat": bool(d.get("repeat", False))}

    def answer(self, question: str, reading: Reading | None, results: list[dict], history: str = "") -> dict:
        lang = LANG_NAME.get(self.cfg.language, "English")
        sources = "\n\n".join(
            f"[{i + 1}] {res.get('title', '')} ({res.get('url', '')})\n" + "\n".join(res.get("excerpts", [])[:3])[:1500]
            for i, res in enumerate(results)
        ) or "(no web sources found)"
        obj = (f"Object: {reading.title}\nWhat the camera read: {' '.join(reading.sentences)}" if reading
               else "Object: (nothing in hand right now)")
        now = time.strftime("%A %d %B %Y, %H:%M")
        prompt = (f"Now: {now}\n{obj}\n\nQuestion: {question}\n\nWeb sources:\n{sources}\n\n"
                  f"Scan history (oldest first):\n{history or '(none)'}")
        d = _json_from_text(self._llm(ANSWER_SYSTEM.format(lang=lang), [{"type": "text", "text": prompt}], 500))
        if results and not d.get("source"):
            d["source"] = results[0].get("title", "")
        return d
