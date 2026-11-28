"""Grabs one photo from the chest-mounted phone (used as a webcam) or the laptop camera."""
import base64
from pathlib import Path


class Camera:
    def __init__(self, index: int = 0, still: str = ""):
        self.index = index
        self.still = still  # path to a test image; used instead of a camera when set
        self.cap = None

    def _open(self):
        import cv2
        if self.cap is None or not self.cap.isOpened():
            self.cap = cv2.VideoCapture(self.index)
        return self.cap

    def capture(self) -> tuple[str, float]:
        """Returns (base64 JPEG, mean brightness 0-255)."""
        import cv2
        if self.still:
            img = cv2.imread(str(Path(self.still).expanduser()))
            if img is None:
                raise RuntimeError(f"Could not read test image {self.still}")
        else:
            cap = self._open()
            img = None
            for _ in range(12):  # drop stale / warm-up frames so the photo is current
                ok, frame = cap.read()
                if ok:
                    img = frame
            if img is None:
                raise RuntimeError("Camera gave no image. Check CAMERA_INDEX and camera permission.")
        h, w = img.shape[:2]
        scale = min(1.0, 1024 / max(h, w))  # smaller upload = faster answer
        if scale < 1.0:
            img = cv2.resize(img, (int(w * scale), int(h * scale)))
        brightness = float(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).mean())
        ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
        try:  # keep the last photo so you can see exactly what the AI saw: open /tmp/earsight_last.jpg
            Path("/tmp/earsight_last.jpg").write_bytes(jpg.tobytes())
        except OSError:
            pass
        return base64.b64encode(jpg.tobytes()).decode(), brightness
