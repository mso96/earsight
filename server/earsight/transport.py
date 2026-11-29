"""Talks to the device: UDP over Wi-Fi, USB serial, or a keyboard simulator.

Every message is one JSON object. Events from the device go to `on_event`;
commands to the device go out through every open channel.
"""
import json
import socket
import sys
import threading
from typing import Callable

Event = dict
Handler = Callable[[Event], None]


class Transport:
    def __init__(self, on_event: Handler, udp_port: int = 4210, serial_port: str = "", simulate: bool = False):
        self.on_event = on_event
        self.udp_port = udp_port
        self.serial_port = serial_port
        self.simulate = simulate
        self.device_addr = None
        self.sock = None
        self.ser = None
        self.screen_log = simulate  # in the simulator, print screen commands

    # ---- outgoing ----
    def send(self, cmd: dict) -> None:
        line = json.dumps(cmd, ensure_ascii=False)
        if self.sock and self.device_addr:
            try:
                self.sock.sendto(line.encode(), self.device_addr)
            except OSError:
                pass
        if self.ser:
            try:
                self.ser.write((line + "\n").encode())
            except Exception:
                pass
        if self.screen_log and cmd.get("c") == "screen":
            print(f"  [screen] {cmd.get('small', '')} | {cmd.get('big', '')}  ({cmd.get('fg')} on {cmd.get('bg')})")
        elif self.screen_log and cmd.get("c") == "beep":
            print(f"  [beep] {cmd.get('p')}")

    # ---- incoming ----
    def _handle_line(self, raw: str, addr=None) -> None:
        raw = raw.strip()
        if not raw:
            return
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            return
        if "log" in msg:
            print(f"  [device] {msg['log']}")
            return
        if addr is not None:
            self.device_addr = addr
        if "e" in msg:
            self.on_event(msg)

    def _udp_loop(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.bind(("0.0.0.0", self.udp_port))
        except OSError:
            print(f"  [warn] UDP port {self.udp_port} is busy: another Earsight server is probably still running "
                  f"(close it with x or Ctrl+C). Wi-Fi is off for now; USB serial still works.")
            self.sock = None
            return
        while True:
            data, addr = self.sock.recvfrom(2048)
            self._handle_line(data.decode(errors="ignore"), addr)

    def _serial_loop(self) -> None:
        import glob
        import os
        import serial  # pyserial
        port = self.serial_port
        if port == "auto" or not os.path.exists(port):
            found = sorted(glob.glob("/dev/cu.usbmodem*") + glob.glob("/dev/ttyACM*"))
            if not found:
                print(f"  [serial] no device found ({port}). Is the board plugged in?", flush=True)
                return
            if port != "auto":
                print(f"  [serial] {port} not found, using {found[0]}", flush=True)
            port = found[0]
        print(f"  [serial] connected to {port}", flush=True)
        self.ser = serial.Serial(port, 115200, timeout=1)
        while True:
            line = self.ser.readline().decode(errors="ignore")
            if line:
                self._handle_line(line)

    def _sim_loop(self) -> None:
        print("\nSimulator: type a key and press Enter")
        print("  d / a = turn right / left   p = press knob   h = hold knob   q = ask button   x = quit\n")
        keys = {"d": {"e": "turn", "d": 1}, "a": {"e": "turn", "d": -1}, "p": {"e": "press"},
                "h": {"e": "hold"}, "q": {"e": "ask"}}
        for line in sys.stdin:
            for ch in line.strip().lower():
                if ch == "x":
                    raise SystemExit(0)
                if ch in keys:
                    self.on_event(dict(keys[ch]))

    def start(self) -> None:
        threading.Thread(target=self._udp_loop, daemon=True).start()
        if self.serial_port:
            threading.Thread(target=self._serial_loop, daemon=True).start()
        if self.simulate:
            self._sim_loop()  # blocks in the main thread


def local_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()
