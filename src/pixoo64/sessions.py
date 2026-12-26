"""Live Claude Code sessions on this machine.

Each running Claude Code process keeps ~/.claude/sessions/<pid>.json with a
"status" field ("busy" while working, "idle" while waiting for input, other
values such as "shell" for other states). Files of exited processes linger, so
only PIDs that are still alive *and* belong to a claude process are counted.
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

    @property
    def state(self) -> str:
        """'busy', 'idle' or 'other'."""
        return self.status if self.status in ("busy", "idle") else "other"


def _claude_pids() -> set[int]:
    try:
        out = subprocess.run(["ps", "-axo", "pid=,comm="], capture_output=True,
                             text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    pids = set()
    for line in out.splitlines():
        pid, _, comm = line.strip().partition(" ")
        if "claude" in comm.lower() and pid.isdigit():
            pids.add(int(pid))
    return pids


def live_sessions(root: Path = SESSIONS) -> list[Session]:
    alive = _claude_pids()
    result = []
    for f in sorted(root.glob("*.json")):
        try:
            d = json.loads(f.read_text())
            pid = int(d["pid"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if pid in alive:
            result.append(Session(pid, str(d.get("status") or "unknown"),
                                  str(d.get("name") or ""), str(d.get("cwd") or "")))
    return result


def counts(sessions: list[Session]) -> dict[str, int]:
    c = {"open": len(sessions), "busy": 0, "idle": 0, "other": 0}
    for s in sessions:
        c[s.state] += 1
    return c
