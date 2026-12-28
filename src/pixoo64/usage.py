"""Aggregate Claude Code token usage from local transcripts.

Claude Code writes every session to ~/.claude/projects/<project>/<session>.jsonl
(plus subagent transcripts in subfolders). Each assistant line carries
message.usage. A streamed response may be logged on several lines with the same
message id, so records are de-duplicated by (message.id, requestId).

This only sees Claude Code usage on this machine — not claude.ai chats or other
computers.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

PROJECTS = Path.home() / ".claude" / "projects"


@dataclass
class Tokens:
    input: int = 0
    output: int = 0
    cache_write: int = 0
    cache_read: int = 0

    @property
    def total(self) -> int:
        return self.input + self.output + self.cache_write + self.cache_read

    def add(self, other: "Tokens") -> None:
        self.input += other.input
        self.output += other.output
        self.cache_write += other.cache_write
        self.cache_read += other.cache_read


@dataclass
class Usage:
    by_day: dict[date, Tokens] = field(default_factory=dict)

    def between(self, start: date, end: date) -> Tokens:
        t = Tokens()
        for d, v in self.by_day.items():
            if start <= d <= end:
                t.add(v)
        return t

    def summary(self, today: date | None = None) -> dict[str, Tokens]:
        today = today or date.today()
        all_time = Tokens()
        for v in self.by_day.values():
            all_time.add(v)
        return {
            "day": self.between(today, today),
            "week": self.between(today - timedelta(days=6), today),  # last 7 days
            "month": self.between(today.replace(day=1), today),
            "total": all_time,
        }

    def daily_series(self, days: int, today: date | None = None) -> list[Tokens]:
        today = today or date.today()
        return [
            self.by_day.get(today - timedelta(days=i), Tokens())
            for i in range(days - 1, -1, -1)
        ]


def load(root: Path = PROJECTS) -> Usage:
    seen: dict[tuple[str, str], tuple[date, Tokens]] = {}
    for path in root.rglob("*.jsonl"):
        try:
            fh = path.open(encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                if '"usage"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                msg = rec.get("message")
                if not isinstance(msg, dict) or not isinstance(msg.get("usage"), dict):
                    continue
                ts = rec.get("timestamp")
                if not ts:
                    continue
                u = msg["usage"]
                day = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().date()
                key = (msg.get("id") or "", rec.get("requestId") or rec.get("uuid") or "")
                # Later lines of the same streamed message hold the final counts.
                seen[key] = (
                    day,
                    Tokens(
                        input=u.get("input_tokens") or 0,
                        output=u.get("output_tokens") or 0,
                        cache_write=u.get("cache_creation_input_tokens") or 0,
                        cache_read=u.get("cache_read_input_tokens") or 0,
                    ),
                )
    usage = Usage()
    for day, t in seen.values():
        usage.by_day.setdefault(day, Tokens()).add(t)
    return usage


def human(n: int) -> str:
    """Compact number: 950, 12K, 3.4M, 1.2B."""
    for div, suf in ((1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K")):
        if n >= div:
            v = n / div
            return f"{v:.1f}{suf}" if v < 10 else f"{v:.0f}{suf}"
    return str(n)
