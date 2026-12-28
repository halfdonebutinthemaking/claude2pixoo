# claude2pixoo

![Claude Code usage on a Pixoo64](promo/pixoo-claude-usage.png)

Shows your Claude Code token usage and live sessions on a Divoom Pixoo64:

- **Header:** how many Claude Code sessions are working (green), waiting while a
  background shell runs (amber) and idle (grey) right now.
- **Rows:** tokens used today, this week (from Monday), this month and all time.
- **Bar chart:** daily usage over the last 14 days, today in orange.

It reads Claude Code's local files and talks to the Pixoo over its local HTTP API,
so nothing leaves your network. The core uses only the Python standard library.

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and a Pixoo64 on the same network.

```sh
uv run pixoo64 --scan-only                    # find the Pixoo's IP
uv run pixoo64 --ip <pixoo-ip> usage          # show usage once
./launchd/install.sh <pixoo-ip> 1             # macOS: keep it updated every minute
```

Tip: give the Pixoo a fixed IP (DHCP reservation) in your router so it doesn't change.

## The usage screen

```sh
uv run pixoo64 --ip <pixoo-ip> usage                   # push once
uv run pixoo64 --ip <pixoo-ip> usage --every 5         # keep refreshing every 5 min
uv run pixoo64 --ip <pixoo-ip> usage --metric fresh    # exclude cache reads
uv run pixoo64 usage --preview out.png                 # render a PNG, no device needed
```

Options: `--metric`, `--days` (bar chart length, default 14), `--every` (minutes),
`--no-sessions` (hide the session badge), `--preview`. Global options go before
`usage`: `--ip` (or the `PIXOO_IP` environment variable), `--brightness`, `--subnet`.

**Metrics.** Claude Code re-reads the conversation from cache on every turn, so cache
reads are usually around 99% of the total.

| Metric | Counts |
|---|---|
| `total` (default) | input + output + cache writes + cache reads |
| `fresh` | input + output + cache writes |
| `output` | generated tokens only |

## Where the data comes from

- **Tokens:** Claude Code logs every response, with the token counts the API
  returned, in `~/.claude/projects/**/*.jsonl`. Responses are counted once each and
  grouped by local date.
- **Sessions:** each running Claude Code process keeps `~/.claude/sessions/<pid>.json`
  with a `busy` or `idle` status. Only processes that are still running as `claude`
  are counted. A session that isn't busy but has a background shell running (a
  `zsh -c source ~/.claude/shell-snapshots/…` child process) counts as amber.

This covers Claude Code on this computer only, not claude.ai chats or other
machines. Pro and Max plans have no official API for usage; the Usage & Cost API
only works for Console (API) organisations.

## Run in the background (macOS)

`launchd/install.sh` installs a LaunchAgent (`claude2pixoo.usage`) that pushes the
usage screen on a timer and starts at login.

```sh
./launchd/install.sh <pixoo-ip> 1             # every minute
./launchd/install.sh <pixoo-ip> 5 fresh       # every 5 minutes, metric "fresh"
./launchd/install.sh uninstall
tail -f ~/Library/Logs/pixoo64-usage.log
```

On the first run macOS asks to allow Local Network access for Python. Until you
allow it, the job fails with "No route to host". The setting is under System
Settings → Privacy & Security → Local Network.

## Promo image

```sh
uv run --with pillow --with numpy tools/promo.py                      # promo/pixoo-claude-usage.png
uv run --with pillow --with numpy tools/promo.py out.png --no-caption
```

Renders the exact screen the Pixoo shows, with your current numbers, as a
1800×1800 product-style shot.

## Other commands and the library

```sh
uv run pixoo64 --ip <pixoo-ip> demo --text "Hello"    # rainbow test animation
uv run pixoo64                                        # same, scanning for the Pixoo
```

```python
from pixoo64 import Pixoo, Canvas

px = Pixoo("<pixoo-ip>")
c = Canvas()
c.rect(0, 0, 64, 64, (0, 0, 80))
c.circle(32, 32, 20, (255, 200, 0))
px.show_frames([c.to_bytes()])     # one or more 64×64 RGB frames
px.text("hi", y=50)                # device-rendered text overlay
```

`Pixoo` retries failed requests (default timeout 20 s, 3 tries), because the
Pixoo's Wi-Fi can be slow. Avoid pushing more than about once a second; send motion
as a multi-frame animation instead.
