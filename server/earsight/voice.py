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
        """Record from the mic until stop_event is set or `seconds` pass. Returns WAV bytes.
        Uses a callback stream with a deadline, so a silent or stuck input device can never hang the app."""
        import queue
        import time
        import numpy as np
        import sounddevice as sd
        dev = self.cfg.mic_device if self.cfg.mic_device != "" else None
        if isinstance(dev, str) and dev.isdigit():
            dev = int(dev)
        info = sd.query_devices(dev, "input")
        sr = 16000
        try:
            sd.check_input_settings(device=dev, samplerate=sr, channels=1, dtype="int16")
        except Exception:
            sr = int(info["default_samplerate"])
        print(f"  [mic] recording from: {info['name']} ({sr} Hz)", flush=True)
        q, chunks = queue.Queue(), []
        def cb(indata, frames, t, status):
            q.put(indata.copy())
        with sd.InputStream(device=dev, samplerate=sr, channels=1, dtype="int16", callback=cb):
            end = time.time() + seconds
            while time.time() < end and not stop_event.is_set():
                try:
                    chunks.append(q.get(timeout=0.2))
                except queue.Empty:
                    pass
        print(f"  [mic] got {sum(len(c) for c in chunks) / sr:.1f} s of audio", flush=True)
        if not chunks:
            raise RuntimeError("The microphone gave no sound. Allow Terminal in System Settings > Privacy > Microphone, "
                               "or set MIC_DEVICE in .env (list them with: python -m sounddevice).")
        audio = np.concatenate(chunks)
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
            timeout=25,
        )
        r.raise_for_status()
        return r.json().get("text", "").strip()
