"""Pixoo64 demo: find the device and display something."""

from __future__ import annotations

import argparse
import colorsys
import math
import os
import sys
import time

from .client import SIZE, Canvas, Pixoo, discover

__all__ = ["Pixoo", "Canvas", "discover", "main"]


def demo_frames(n: int = 12) -> list[bytes]:
    """A rainbow background with a pulsing circle, as an animation."""
    frames = []
    for f in range(n):
        c = Canvas()
        for y in range(SIZE):
            for x in range(SIZE):
                h = ((x + y) / (2 * SIZE) + f / n) % 1.0
                r, g, b = colorsys.hsv_to_rgb(h, 0.9, 0.35)
                c.set(x, y, (int(r * 255), int(g * 255), int(b * 255)))
        radius = 10 + int(6 * math.sin(2 * math.pi * f / n))
        c.circle(32, 22, radius, (255, 255, 255))
        c.circle(32, 22, max(radius - 3, 0), (255, 60, 60))
        frames.append(c.to_bytes())
    return frames


def _resolve_ip(args) -> str:
    ip = args.ip
    if not ip or getattr(args, "scan_only", False):
        print(f"Scanning {args.subnet or 'local /24'} for Pixoo devices...")
        found = discover(args.subnet)
        print("Found:", ", ".join(found) if found else "nothing")
        if getattr(args, "scan_only", False):
            sys.exit(0)
        if not found:
            sys.exit("No Pixoo found. Is it powered on and on the same Wi-Fi? Try --ip.")
        ip = found[0]
    return ip


def _connect(args) -> Pixoo:
    px = Pixoo(_resolve_ip(args))
    cfg = px.get_config()
    print(f"Connected to {px.ip}: brightness={cfg.get('Brightness')} "
          f"screen={'on' if cfg.get('LightSwitch') else 'off'}")
    if not cfg.get("LightSwitch"):
        px.screen(True)
    if args.brightness is not None:
        px.set_brightness(args.brightness)
    return px


def cmd_demo(args) -> None:
    t0 = time.monotonic()
    px = _connect(args)
    px.clear_text()
    px.show_frames(demo_frames(args.frames), speed_ms=150)
    px.text(args.text, y=46, color="#FFFF00")
    print(f"Displayed {args.frames}-frame animation + '{args.text}' "
          f"({time.monotonic() - t0:.1f}s)")


def cmd_usage(args) -> None:
    from .sessions import counts, live_sessions
    from .usage import human, load
    from .usage_screen import preview_png, render

    try:
        px = None if args.preview else _connect(args)
    except OSError as e:  # unreachable / timeout: one log line, not a traceback
        sys.exit(time.strftime("%H:%M ") + f"Pixoo not reachable: {e}")
    while True:
        usage = load()
        s = usage.summary()
        sess = None if args.no_sessions else counts(live_sessions())
        print(time.strftime("%H:%M ") + "  ".join(
            f"{k}={human(t.total)} (out {human(t.output)})" for k, t in s.items())
            + (f"  sessions={sess['open']} busy={sess['busy']} idle={sess['idle']}"
               f" other={sess['other']}" if sess else ""))
        frame = render(usage, metric=args.metric, days=args.days, sessions=sess)
        if args.preview:
            preview_png(frame, args.preview)
            print(f"Wrote {args.preview}")
            return
        try:
            px.clear_text()
            px.show_frames([frame])
        except Exception as e:  # flaky Wi-Fi: keep looping
            print(f"  push failed: {e}")
        if not args.every:
            return
        time.sleep(args.every * 60)


def main() -> None:
    p = argparse.ArgumentParser(description="Display things on a Pixoo64.")
    p.add_argument("--ip", default=os.environ.get("PIXOO_IP"), help="device IP (or env PIXOO_IP)")
    p.add_argument("--subnet", help="subnet to scan, e.g. 192.168.2.0/24")
    p.add_argument("--brightness", type=int, help="0-100")
    p.add_argument("--scan-only", action="store_true", help="just list devices found")
    sub = p.add_subparsers(dest="cmd")

    d = sub.add_parser("demo", help="rainbow animation + text (default)")
    d.add_argument("--text", default="Hello Pixoo!")
    d.add_argument("--frames", type=int, default=6, help="animation frames (1 = static)")
    d.set_defaults(func=cmd_demo)

    u = sub.add_parser("usage", help="show Claude Code token usage")
    u.add_argument("--metric", choices=["total", "fresh", "output"], default="total",
                   help="total = incl. cache reads; fresh = input+cache writes+output")
    u.add_argument("--days", type=int, default=14, help="days in the bar chart")
    u.add_argument("--every", type=float, default=0, help="refresh every N minutes")
    u.add_argument("--no-sessions", action="store_true",
                   help="hide the live session badge in the header")
    u.add_argument("--preview", metavar="PNG", help="render to a PNG instead of the device")
    u.set_defaults(func=cmd_usage)

    args = p.parse_args()
    if not args.cmd:
        args = p.parse_args([*sys.argv[1:], "demo"])
    args.func(args)
