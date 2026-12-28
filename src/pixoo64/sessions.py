"""Live Claude Code sessions on this machine.

Each running Claude Code process keeps ~/.claude/sessions/<pid>.json with a
"status" field ("busy" while working, "idle" while waiting for input, other
values such as "shell" for other states). Files of exited processes linger, so
only PIDs that are still alive *and* belong to a claude process are counted.

Background shells (Bash tool with run_in_background) run as child processes of
the claude process, started as `zsh -c source ~/.claude/shell-snapshots/...`.
A session that is not busy but still has such a child is counted as "bg".
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

SESSIONS = Path.home() / ".claude" / "sessions"


@dataclass
class Session:
    pid: int
    status: str
    name: str
    cwd: str
    shells: int = 0  # running shell children (background tasks, or the current tool)

    @property
    def state(self) -> str:
        """'busy', 'bg' (waiting, but a background shell is running) or 'idle'."""
        if self.status == "busy":
            return "busy"
        return "bg" if self.shells else "idle"


def _processes() -> tuple[set[int], dict[int, int]]:
    """PIDs of claude processes, and the number of tool shells under each."""
    try:
        out = subprocess.run(["ps", "-axo", "pid=,ppid=,comm=,args="], capture_output=True,
                             text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return set(), {}
    claude, shells = set(), {}
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) < 3 or not parts[0].isdigit() or not parts[1].isdigit():
            continue
        pid, ppid, comm = int(parts[0]), int(parts[1]), parts[2]
        args = parts[3] if len(parts) > 3 else ""
        if "claude" in comm.lower():
            claude.add(pid)
        if "/.claude/shell-snapshots/" in args:
            shells[ppid] = shells.get(ppid, 0) + 1
    return claude, shells


def live_sessions(root: Path = SESSIONS) -> list[Session]:
    alive, shells = _processes()
    result = []
    for f in sorted(root.glob("*.json")):
        try:
            d = json.loads(f.read_text())
            pid = int(d["pid"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if pid in alive:
            result.append(Session(pid, str(d.get("status") or "unknown"),
                                  str(d.get("name") or ""), str(d.get("cwd") or ""),
                                  shells.get(pid, 0)))
    return result


def counts(sessions: list[Session]) -> dict[str, int]:
    c = {"open": len(sessions), "busy": 0, "bg": 0, "idle": 0}
    for s in sessions:
        c[s.state] += 1
    return c
