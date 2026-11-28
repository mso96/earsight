"""Run the Earsight laptop server.

    python -m earsight              # waits for the device over Wi-Fi (UDP) and/or USB serial
    python -m earsight --simulate   # no hardware: control it from the keyboard
"""
import argparse
import os

from .app import Earsight
from .config import CONFIG
from .transport import Transport, local_ip


def main():
    p = argparse.ArgumentParser(description="Earsight laptop server")
    p.add_argument("--simulate", action="store_true", help="control from the keyboard, no device needed")
    p.add_argument("--serial", default=CONFIG.serial_port, help="USB serial port of the device, e.g. /dev/cu.usbmodem1101")
    p.add_argument("--still", default="", help="use this image file instead of the camera (for testing)")
    p.add_argument("--lang", choices=["en", "tr"], default=CONFIG.language)
    p.add_argument("--camera", type=int, default=CONFIG.camera_index)
    p.add_argument("--reset", action="store_true", help="forget scan history and reminders (clean start before a demo)")
    args = p.parse_args()

    if args.reset:
        for name in ("history.json", "alarms.json"):
            try:
                (CONFIG.cache_dir / name).unlink()
            except FileNotFoundError:
                pass
        print("Reset: scan history and reminders cleared.")

    CONFIG.language = args.lang
    CONFIG.camera_index = args.camera
    print(f"Earsight server · laptop IP {local_ip()} · UDP port {CONFIG.udp_port} · language {CONFIG.language}")
    print("Put this IP in firmware/earsight/config.h as SERVER_IP.")
    missing = [k for k, v in {"ANTHROPIC_API_KEY or GEMINI_API_KEY": CONFIG.anthropic_key or CONFIG.gemini_key,
                              "ELEVENLABS_API_KEY": CONFIG.elevenlabs_key,
                              "PARALLEL_API_KEY": CONFIG.parallel_key}.items() if not v]
    if missing:
        print("Missing keys (see .env.example): " + ", ".join(missing))

    app = Earsight(CONFIG, lambda on_event: Transport(on_event, CONFIG.udp_port, args.serial, args.simulate), args.still)
    try:
        app.run()
    except KeyboardInterrupt:
        print("\nEarsight stopped.")
        os._exit(0)   # exit at once, even if the mic or serial port is still busy


if __name__ == "__main__":
    main()
