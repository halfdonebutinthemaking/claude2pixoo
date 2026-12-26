"""Render a product-shot style image of the Pixoo64 showing the real usage frame.

    uv run --with pillow tools/promo.py [out.png] [--metric total] [--no-caption]
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from pixoo64.client import SIZE
from pixoo64.sessions import counts, live_sessions
from pixoo64.usage import load
from pixoo64.usage_screen import render

W, H = 1800, 1800  # square: works for most social posts
CELL = 13          # px per LED on the flat screen (64*13 = 832)
FONT = "/System/Library/Fonts/SFNS.ttf"
FONT_ROUNDED = "/System/Library/Fonts/SFNSRounded.ttf"


def led_screen(frame: bytes) -> Image.Image:
    """Flat LED panel: rounded diffused cells, dark grid, bloom."""
    side = SIZE * CELL
    leds = Image.new("RGB", (side, side), (8, 8, 10))
    d = ImageDraw.Draw(leds)
    for y in range(SIZE):
        for x in range(SIZE):
            i = (y * SIZE + x) * 3
            r, g, b = frame[i:i + 3]
            x0, y0 = x * CELL + 1, y * CELL + 1
            box = (x0, y0, x0 + CELL - 2, y0 + CELL - 2)
            if r or g or b:
                d.rounded_rectangle(box, radius=3, fill=(r, g, b))
            else:  # unlit LED behind the diffuser, faintly visible
                d.rounded_rectangle(box, radius=3, fill=(18, 18, 21))
    # hot centre on each lit cell for an LED-behind-diffuser look
    hot = leds.filter(ImageFilter.GaussianBlur(1.2))
    leds = ImageChops.screen(leds, ImageChops.multiply(hot, hot))
    # bloom
    glow = leds.filter(ImageFilter.GaussianBlur(9))
    leds = ImageChops.screen(leds, glow.point(lambda v: int(v * 0.55)))
    return leds


def device(frame: bytes) -> Image.Image:
    """Screen in a black bezel with a subtle top highlight."""
    screen = led_screen(frame)
    side = screen.width
    bezel = 70
    full = side + 2 * bezel
    dev = Image.new("RGBA", (full, full), (0, 0, 0, 0))
    m = Image.new("L", (full, full), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, full - 1, full - 1), radius=46, fill=255)
    body = Image.new("RGBA", (full, full), (22, 22, 25, 255))
    # vertical sheen on the bezel
    sheen = Image.linear_gradient("L").resize((full, full)).point(lambda v: int(40 - v * 0.15))
    body = Image.composite(Image.new("RGBA", (full, full), (70, 70, 78, 255)), body, sheen)
    dev.paste(body, (0, 0), m)
    # inner lip
    ImageDraw.Draw(dev).rounded_rectangle(
        (bezel - 10, bezel - 10, bezel + side + 9, bezel + side + 9), radius=14, fill=(6, 6, 8, 255))
    dev.paste(screen, (bezel, bezel))
    # glass glare: soft diagonal band
    glare = Image.new("L", (full, full), 0)
    ImageDraw.Draw(glare).polygon(
        [(0, 0), (full * 0.55, 0), (full * 0.15, full), (0, full)], fill=18)
    glare = glare.filter(ImageFilter.GaussianBlur(60))
    dev = Image.composite(Image.new("RGBA", (full, full), (255, 255, 255, 255)), dev,
                          ImageChops.multiply(glare, m))
    # thin rim highlight
    ImageDraw.Draw(dev).rounded_rectangle((1, 1, full - 2, full - 2), radius=46,
                                          outline=(90, 90, 98, 255), width=2)
    return dev


def perspective(img: Image.Image, yaw_deg: float = 14) -> Image.Image:
    """Rotate the flat device slightly around its vertical axis."""
    w, h = img.size
    t = math.radians(yaw_deg)
    shrink = 0.22 * math.sin(t) * 0.5
    nw = int(w * math.cos(t))  # true foreshortening keeps it square
    # destination corners (left edge full height, right edge foreshortened)
    dst = [(0, 0), (nw, h * shrink), (nw, h * (1 - shrink)), (0, h)]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    coeffs = _coeffs(dst, src)
    return img.transform((nw, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC)


def _coeffs(pa, pb):
    import numpy as np  # noqa: PLC0415 - only needed here
    A = []
    for (x, y), (u, v) in zip(pa, pb):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    B = [c for p in pb for c in p]
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()


def background() -> Image.Image:
    """Warm studio backdrop with floor horizon and vignette."""
    bg = Image.new("RGB", (W, H))
    px = bg.load()
    horizon = int(H * 0.73)
    for y in range(H):
        if y < horizon:
            k = y / horizon
            c = (int(34 + 20 * k), int(26 + 12 * k), int(30 + 8 * k))
        else:
            k = (y - horizon) / (H - horizon)
            c = (int(30 - 14 * k), int(22 - 10 * k), int(24 - 10 * k))
        for x in range(W):
            px[x, y] = c
    bg = bg.filter(ImageFilter.GaussianBlur(25))
    # warm light pool behind device
    pool = Image.new("L", (W, H), 0)
    ImageDraw.Draw(pool).ellipse((W * 0.12, H * 0.05, W * 0.88, H * 0.78), fill=120)
    pool = pool.filter(ImageFilter.GaussianBlur(220))
    bg = Image.composite(Image.new("RGB", (W, H), (217, 119, 87)), bg, pool.point(lambda v: v // 3))
    # vignette
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse((-W * 0.25, -H * 0.2, W * 1.25, H * 1.2), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(260))
    return Image.composite(bg, Image.new("RGB", (W, H), (6, 5, 6)), vig)


def compose(frame: bytes, caption: bool = True) -> Image.Image:
    img = background().convert("RGBA")
    dev = perspective(device(frame), yaw_deg=10)
    scale = 1000 / dev.height
    dev = dev.resize((int(dev.width * scale), int(dev.height * scale)), Image.LANCZOS)
    x = (W - dev.width) // 2
    y = int(H * 0.73) - dev.height + 30  # bottom edge sits on the floor

    # light spill from the screen onto the floor
    spill = Image.new("L", (W, H), 0)
    ImageDraw.Draw(spill).ellipse((x - 120, y + dev.height - 40, x + dev.width + 120,
                                   y + dev.height + 200), fill=110)
    spill = spill.filter(ImageFilter.GaussianBlur(70))
    img = Image.composite(Image.new("RGBA", (W, H), (120, 150, 200, 255)), img,
                          spill.point(lambda v: v // 3))
    # contact shadow
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).ellipse((x + 30, y + dev.height - 18, x + dev.width - 30,
                                y + dev.height + 26), fill=230)
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    img = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 255)), img, sh)

    # glossy floor reflection
    refl = dev.transpose(Image.FLIP_TOP_BOTTOM)
    fade = Image.linear_gradient("L").resize(refl.size).point(lambda v: max(0, 60 - v))
    a = ImageChops.multiply(refl.getchannel("A"), fade)
    refl.putalpha(a)
    refl = refl.filter(ImageFilter.GaussianBlur(3))
    img.alpha_composite(refl, (x, y + dev.height + 6))

    # device glow onto the backdrop
    halo = dev.filter(ImageFilter.GaussianBlur(80))
    halo.putalpha(halo.getchannel("A").point(lambda v: v // 4))
    img.alpha_composite(halo, (x, y))
    img.alpha_composite(dev, (x, y))

    if caption:
        d = ImageDraw.Draw(img)
        title = ImageFont.truetype(FONT_ROUNDED, 84)
        sub = ImageFont.truetype(FONT, 40)
        t1 = "My Claude Code tokens, live."
        t2 = "Today · week · month · all time — on a Pixoo64"
        for txt, f, yy, col in ((t1, title, 1440, (245, 238, 232)),
                                (t2, sub, 1550, (190, 170, 160))):
            tw = d.textlength(txt, font=f)
            d.text(((W - tw) / 2, yy), txt, font=f, fill=col)
    return img.convert("RGB")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("out", nargs="?", default="promo/pixoo-claude-usage.png")
    p.add_argument("--metric", default="total", choices=["total", "fresh", "output"])
    p.add_argument("--no-caption", action="store_true")
    a = p.parse_args()
    frame = render(load(), metric=a.metric, sessions=counts(live_sessions()))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    compose(frame, caption=not a.no_caption).save(out, optimize=True)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
