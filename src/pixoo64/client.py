"""Minimal client for the Divoom Pixoo64 local HTTP API (stdlib only).

The device listens on port 80 and accepts JSON commands via POST /post:
    {"Command": "<Group>/<Action>", ...params}
Responses contain {"error_code": 0} on success.
"""

from __future__ import annotations

import base64
import ipaddress
import json
import socket
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SIZE = 64
Color = tuple[int, int, int]


class PixooError(RuntimeError):
    pass


class Pixoo:
    def __init__(self, ip: str, timeout: float = 20.0, retries: int = 3):
        self.ip = ip
        self.timeout = timeout
        self.retries = retries
        self.url = f"http://{ip}/post"

    # --- transport -------------------------------------------------------
    def command(self, command: str, **params) -> dict:
        body = json.dumps({"Command": command, **params}).encode()
        req = urllib.request.Request(
            self.url, data=body, headers={"Content-Type": "application/json"}
        )
        for attempt in range(self.retries):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read() or b"{}")
                break
            except (TimeoutError, OSError):
                if attempt == self.retries - 1:
                    raise
                time.sleep(0.5 * (attempt + 1))
        if data.get("error_code", 0) != 0:
            raise PixooError(f"{command} failed: {data}")
        return data

    # --- info / settings -------------------------------------------------
    def get_config(self) -> dict:
        return self.command("Channel/GetAllConf")

    def set_brightness(self, percent: int) -> None:
        self.command("Channel/SetBrightness", Brightness=max(0, min(100, percent)))

    def screen(self, on: bool) -> None:
        self.command("Channel/OnOffScreen", OnOff=1 if on else 0)

    # --- drawing ---------------------------------------------------------
    def show_frames(self, frames: list[bytes], speed_ms: int = 100) -> None:
        """Show one or more 64x64 RGB frames (each 64*64*3 bytes).

        The GIF id counter is reset first; the device is known to lock up if
        the id keeps growing across many pushes.
        """
        self.command("Draw/ResetHttpGifId")
        for offset, frame in enumerate(frames):
            if len(frame) != SIZE * SIZE * 3:
                raise ValueError(f"frame {offset} has {len(frame)} bytes")
            self.command(
                "Draw/SendHttpGif",
                PicNum=len(frames),
                PicWidth=SIZE,
                PicOffset=offset,
                PicID=1,
                PicSpeed=speed_ms,
                PicData=base64.b64encode(frame).decode(),
            )

    def text(
        self,
        text: str,
        x: int = 0,
        y: int = 0,
        color: str = "#FFFFFF",
        text_id: int = 1,
        font: int = 2,
        width: int = SIZE,
        scroll_speed: int = 50,
        align: int = 2,  # 1 left, 2 centre, 3 right
    ) -> None:
        """Overlay (scrolling if too long) text on top of the current image."""
        self.command(
            "Draw/SendHttpText",
            TextId=text_id,
            x=x,
            y=y,
            dir=0,
            font=font,
            TextWidth=width,
            speed=scroll_speed,
            TextString=text,
            color=color,
            align=align,
        )

    def clear_text(self) -> None:
        self.command("Draw/ClearHttpText")


class Canvas:
    """Tiny 64x64 RGB framebuffer."""

    def __init__(self, fill: Color = (0, 0, 0)):
        self.buf = bytearray(bytes(fill) * SIZE * SIZE)

    def set(self, x: int, y: int, c: Color) -> None:
        if 0 <= x < SIZE and 0 <= y < SIZE:
            i = (y * SIZE + x) * 3
            self.buf[i : i + 3] = bytes(c)

    def rect(self, x0: int, y0: int, x1: int, y1: int, c: Color) -> None:
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.set(x, y, c)

    def circle(self, cx: int, cy: int, r: int, c: Color) -> None:
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.set(x, y, c)

    def to_bytes(self) -> bytes:
        return bytes(self.buf)


# --- discovery -----------------------------------------------------------
def _local_ip() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("10.255.255.255", 1))  # no packet is sent
        return s.getsockname()[0]


def _probe(ip: str) -> str | None:
    try:
        cfg = Pixoo(ip, timeout=4, retries=1).command("Channel/GetAllConf")
        return ip if "Brightness" in cfg else None
    except Exception:
        return None


def discover(subnet: str | None = None) -> list[str]:
    """Scan a /24 (default: this machine's) for devices answering the Pixoo API."""
    if subnet is None:
        subnet = str(ipaddress.ip_network(f"{_local_ip()}/24", strict=False))
    hosts = [str(h) for h in ipaddress.ip_network(subnet).hosts()]
    with ThreadPoolExecutor(max_workers=64) as pool:
        return [ip for ip in pool.map(_probe, hosts) if ip]
