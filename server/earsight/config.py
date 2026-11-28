"""Settings, read from environment variables (or a .env file next to the server)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # python-dotenv is optional
    pass


def _list(name: str, default: str) -> list[str]:
    return [v.strip() for v in os.getenv(name, default).split(",") if v.strip()]


@dataclass
class Config:
    # API keys
    anthropic_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    elevenlabs_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    parallel_key: str = os.getenv("PARALLEL_API_KEY", "")
    gemini_key: str = os.getenv("GEMINI_API_KEY", "")

    # Which model reads photos and writes answers: "anthropic", "gemini", or "auto"
    # (auto = Anthropic if its key is set, else Gemini)
    llm_provider: str = os.getenv("LLM_PROVIDER", "auto")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    # Models
    vision_model: str = os.getenv("VISION_MODEL", "claude-sonnet-5-5")
    tts_model: str = os.getenv("TTS_MODEL", "eleven_multilingual_v2")
    stt_model: str = os.getenv("STT_MODEL", "scribe_v2")
    voices: list[str] = field(default_factory=lambda: _list("ELEVENLABS_VOICES", "21m00Tcm4TlvDq8ikWAM"))
    parallel_mode: str = os.getenv("PARALLEL_MODE", "fast")  # fast ~0.7 s, turbo ~0.2 s, advanced ~3 s

    # Behaviour
    language: str = os.getenv("LANGUAGE", "en")  # "en" or "tr"
    camera_index: int = int(os.getenv("CAMERA_INDEX", "0"))
    udp_port: int = int(os.getenv("UDP_PORT", "4210"))
    serial_port: str = os.getenv("SERIAL_PORT", "")  # e.g. /dev/cu.usbmodem1101; empty = off
    record_seconds: float = float(os.getenv("RECORD_SECONDS", "6"))
    dark_threshold: float = float(os.getenv("DARK_THRESHOLD", "35"))  # mean pixel value 0-255
    cache_dir: Path = Path(os.getenv("CACHE_DIR", Path.home() / ".earsight-cache"))


CONFIG = Config()
