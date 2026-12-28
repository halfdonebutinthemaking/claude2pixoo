"""Render Claude token usage as a single 64x64 frame."""

from __future__ import annotations

from datetime import date

from .client import SIZE, Canvas
from .font import draw_text, text_width
from .usage import Tokens, Usage, human

METRICS = {
    # everything incl. cache reads (what most usage tools call "total")
    "total": lambda t: t.total,
    # tokens actually processed fresh: input + cache writes + output
    "fresh": lambda t: t.input + t.cache_write + t.output,
    "output": lambda t: t.output,
}

ORANGE = (217, 119, 87)
GREY = (140, 140, 140)
WHITE = (235, 235, 235)
ROWS = [("DAY", "day", (120, 200, 255)), ("WEEK", "week", (120, 255, 160)),
        ("MONTH", "month", (255, 210, 90)), ("ALL", "total", (255, 120, 200))]


GREEN = (90, 230, 120)
IDLE = (120, 120, 130)
AMBER = (255, 170, 60)


def _sessions_badge(c: Canvas, counts: dict[str, int]) -> None:
    """Right-aligned '<dot>busy <dot>bg <dot>idle' in the header; the amber
    background-shell group is left out when it is empty."""
    items = [(GREEN, counts["busy"])]
    if counts["bg"]:
        items.append((AMBER, counts["bg"]))
    items.append((IDLE, counts["idle"]))
    x = SIZE - 1
    for color, n in reversed(items):
        s = str(n)
        x -= text_width(s)
        draw_text(c, x, 1, s, color)
        x -= 4
        c.rect(x, 2, x + 3, 5, color)  # 3x3 status dot
        x -= 3


def render(usage: Usage, metric: str = "total", days: int = 14,
           today: date | None = None, sessions: dict[str, int] | None = None) -> bytes:
    value = METRICS[metric]
    c = Canvas()

    title = "CLAUDE" if metric == "total" else metric.upper()
    if sessions is None:
        draw_text(c, (SIZE - text_width(title)) // 2, 1, title, ORANGE)
    else:
        draw_text(c, 1, 1, title, ORANGE)
        _sessions_badge(c, sessions)
    c.rect(0, 7, SIZE, 8, (50, 30, 25))

    summary = usage.summary(today)
    for i, (label, key, color) in enumerate(ROWS):
        y = 10 + i * 7
        draw_text(c, 1, y, label, GREY)
        s = human(value(summary[key]))
        draw_text(c, SIZE - 1 - text_width(s), y, s, color)

    # bar chart of the last `days` days, oldest left, today rightmost
    series: list[Tokens] = usage.daily_series(days, today)
    vals = [value(t) for t in series]
    top, bottom = 40, 62
    peak = max(vals) or 1
    bar_w = (SIZE - 2) // days
    x0 = (SIZE - bar_w * days) // 2
    c.rect(0, bottom + 1, SIZE, bottom + 2, (40, 40, 40))
    for i, v in enumerate(vals):
        h = round((bottom - top) * v / peak)
        if v and h == 0:
            h = 1
        col = ORANGE if i == days - 1 else (90, 140, 200)
        c.rect(x0 + i * bar_w, bottom + 1 - h, x0 + (i + 1) * bar_w - 1, bottom + 1, col)
    return c.to_bytes()


def preview_png(frame: bytes, path: str, scale: int = 8) -> None:
    """Write the frame as an upscaled PNG (stdlib only) for checking the layout."""
    import struct
    import zlib

    w = h = SIZE * scale
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        row = frame[(y // scale) * SIZE * 3:(y // scale + 1) * SIZE * 3]
        for x in range(w):
            i = (x // scale) * 3
            raw += row[i:i + 3]

    def chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
