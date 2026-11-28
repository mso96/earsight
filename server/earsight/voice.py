"""ElevenLabs text-to-speech and speech-to-text, plus playback and recording on the laptop."""
import hashlib
import io
import shutil
import subprocess
import sys
import tempfile
import threading
import wave
from pathlib import Path

import requests

TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}"
STT_URL = "https://api.elevenlabs.io/v1/speech-to-text"


class Voice:
    def __init__(self, cfg):
        self.cfg = cfg
        self.voice_idx = 0
        self.rate = 1.0          # playback speed; blind users often listen fast
        self._proc = None
        self._lock = threading.Lock()
        cfg.cache_dir.mkdir(parents=True, exist_ok=True)

    @property
    def voice(self) -> str:
        return self.cfg.voices[self.voice_idx % len(self.cfg.voices)]

    def next_voice(self) -> int:
        self.voice_idx = (self.voice_idx + 1) % len(self.cfg.voices)
        return self.voice_idx

    # ---- text to speech ----
    def synth(self, text: str) -> Path:
        key = hashlib.sha1(f"{self.voice}|{self.cfg.tts_model}|{text}".encode()).hexdigest()[:20]
        path = self.cfg.cache_dir / f"{key}.mp3"
        if path.exists():
            return path
        if not self.cfg.elevenlabs_key:
            raise RuntimeError("ELEVENLABS_API_KEY is not set")
        r = requests.post(
            TTS_URL.format(voice=self.voice),
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": self.cfg.elevenlabs_key, "Content-Type": "application/json"},
            json={"text": text, "model_id": self.cfg.tts_model},
            timeout=60,
        )
        r.raise_for_status()
        path.write_bytes(r.content)
        return path

    def stop(self) -> None:
        with self._lock:
            if self._proc and self._proc.poll() is None:
                self._proc.terminate()
            self._proc = None

    def say(self, text: str, wait: bool = True) -> None:
        """Speak text; a new call interrupts whatever is playing."""
        if not text:
            return
        print(f"  [say x{self.rate}] {text}")
        try:
            path = self.synth(text)
        except Exception as e:
            print(f"  [tts error] {e}")
            return
        self.stop()
        cmd = self._player_cmd(path)
        if not cmd:
            print("  [no audio player found: install ffmpeg (ffplay) or use macOS]")
            return
        with self._lock:
            self._proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            proc = self._proc
        if wait:
            proc.wait()

    def _player_cmd(self, path: Path):
        if sys.platform == "darwin" and shutil.which("afplay"):
            return ["afplay", "-r", f"{self.rate:.2f}", "-q", "1", str(path)]
        if shutil.which("ffplay"):
            return ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "-af", f"atempo={self.rate:.2f}", str(path)]
        return None

    # ---- speech to text ----
    def record(self, seconds: float, stop_event: threading.Event) -> bytes:
        """Record from the laptop/earbud mic until stop_event is set or `seconds` pass. Returns WAV bytes."""
        import numpy as np
        import sounddevice as sd
        sr, chunks = 16000, []
        with sd.InputStream(samplerate=sr, channels=1, dtype="int16") as stream:
            for _ in range(int(seconds * 10)):
                if stop_event.is_set():
                    break
                data, _ = stream.read(sr // 10)
                chunks.append(data.copy())
        audio = np.concatenate(chunks) if chunks else np.zeros((0, 1), dtype="int16")
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(audio.tobytes())
        return buf.getvalue()

    def transcribe(self, wav: bytes) -> str:
        if not self.cfg.elevenlabs_key:
            raise RuntimeError("ELEVENLABS_API_KEY is not set")
        r = requests.post(
            STT_URL,
            headers={"xi-api-key": self.cfg.elevenlabs_key},
            data={"model_id": self.cfg.stt_model},
            files={"file": ("question.wav", wav, "audio/wav")},
            timeout=60,
        )
        r.raise_for_status()
        return r.json().get("text", "").strip()
