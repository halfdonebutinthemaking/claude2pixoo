# claude2pixoo

![Claude Code usage on a Pixoo64](promo/pixoo-claude-usage.png)

Talks to a Divoom Pixoo64 over its local HTTP API (`POST http://<ip>/post`) and
displays an animated rainbow with a pulsing circle and scrolling text. Uses only the
Python standard library.

## Usage

```sh
uv run pixoo64                       # scan local /24, use first Pixoo found
uv run pixoo64 --ip 192.168.2.50     # or: PIXOO_IP=192.168.2.50 uv run pixoo64
uv run pixoo64 --brightness 80 demo --text "Merry Xmas"
uv run pixoo64 --scan-only           # list devices only
```

## Claude token usage

```sh
uv run pixoo64 --ip 192.168.2.158 usage               # push once
uv run pixoo64 --ip 192.168.2.158 usage --every 10    # refresh every 10 min
uv run pixoo64 usage --metric fresh                   # exclude cache reads
uv run pixoo64 usage --preview out.png                # render locally, no device
```

Shows today / this week (Mon-) / this month / all time, plus a 14-day bar chart.
The header shows live Claude Code sessions: green dot = running (busy), grey dot =
idle (amber if the only non-busy ones are in another state, e.g. `shell`). Read from
`~/.claude/sessions/<pid>.json`, counting only PIDs that are still a live `claude`
process. Hide with `--no-sessions`.
Data comes from Claude Code's local transcripts (`~/.claude/projects/**/*.jsonl`,
`message.usage`), de-duplicated per response. It covers Claude Code on this
machine only, not claude.ai chats or other computers.

Metrics: `total` = input + output + cache writes + cache reads; `fresh` = without
cache reads; `output` = generated tokens only.

## Library

```python
from pixoo64 import Pixoo, Canvas
px = Pixoo("192.168.2.50")
c = Canvas(); c.rect(0, 0, 64, 64, (0, 0, 80)); c.circle(32, 32, 20, (255, 200, 0))
px.show_frames([c.to_bytes()])
px.text("hi", y=50)
```

Tip: give the Pixoo a fixed DHCP lease in the router so its IP doesn't change.

## Run in the background (macOS LaunchAgent)

```sh
./launchd/install.sh 192.168.2.158 1           # every minute (installed here)
./launchd/install.sh 192.168.2.158 5 fresh    # IP, minutes, metric
./launchd/install.sh uninstall
tail -f ~/Library/Logs/pixoo64-usage.log
```

On first run macOS asks to allow Local Network access for Python; until that's
allowed the job fails with "No route to host". It's under System Settings →
Privacy & Security → Local Network.

## Promo image

```sh
uv run --with pillow --with numpy tools/promo.py                     # promo/pixoo-claude-usage.png
uv run --with pillow --with numpy tools/promo.py out.png --no-caption
```

Renders the exact frame the device shows (real numbers) as a product shot: LED
cells with glow, bezel, slight perspective, glossy floor, optional caption.
