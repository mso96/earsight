"""Settings, read from environment variables (or a .env file next to the server)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # python-dotenv is optional
    pass


def _env(name: str, default: str = "") -> str:
    """Read a setting, dropping any trailing '# comment' (older python-dotenv keeps them in the value)."""
    value = os.getenv(name, default) or ""
    if value.lstrip().startswith("#"):
        return default
    return value.split(" #")[0].split("\t#")[0].strip().strip('"').strip("'")


def _list(name: str, default: str) -> list[str]:
    return [v.strip() for v in _env(name, default).split(",") if v.strip()]


@dataclass
class Config:
    # API keys
    anthropic_key: str = _env("ANTHROPIC_API_KEY", "")
    elevenlabs_key: str = _env("ELEVENLABS_API_KEY", "")
    parallel_key: str = _env("PARALLEL_API_KEY", "")
    gemini_key: str = _env("GEMINI_API_KEY", "")

    # Which model reads photos and writes answers: "anthropic", "gemini", or "auto"
    # (auto = Anthropic if its key is set, else Gemini)
    llm_provider: str = _env("LLM_PROVIDER", "auto")
    gemini_model: str = _env("GEMINI_MODEL", "gemini-3.6-flash")

    # Models
    vision_model: str = _env("VISION_MODEL", "claude-sonnet-5-5")
    tts_model: str = _env("TTS_MODEL", "eleven_multilingual_v2")
    stt_model: str = _env("STT_MODEL", "scribe_v2")
    voices: list[str] = field(default_factory=lambda: _list("ELEVENLABS_VOICES", "21m00Tcm4TlvDq8ikWAM"))
    parallel_mode: str = _env("PARALLEL_MODE", "fast")  # fast ~0.7 s, turbo ~0.2 s, advanced ~3 s

    # Behaviour
    language: str = _env("LANGUAGE", "en")  # "en" or "tr"
    camera_index: int = int(_env("CAMERA_INDEX", "0"))
    udp_port: int = int(_env("UDP_PORT", "4210"))
    serial_port: str = _env("SERIAL_PORT", "")  # e.g. /dev/cu.usbmodem1101; empty = off
    mic_device: str = _env("MIC_DEVICE", "")   # empty = system default; a number or name from `python -m sounddevice`
    record_seconds: float = float(_env("RECORD_SECONDS", "6"))
    dark_threshold: float = float(_env("DARK_THRESHOLD", "35"))  # mean pixel value 0-255
    cache_dir: Path = Path(_env("CACHE_DIR", str(Path.home() / ".earsight-cache")))


CONFIG = Config()
