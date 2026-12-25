#!/usr/bin/env python3
"""Summarise frame times from a Metal HUD log.

Run a game with MTL_HUD_ENABLED=1 MTL_HUD_LOG_ENABLED=1 and pass the text log:

    python3 scripts/hud_stats.py Player.log --skip 10

Each "metal-HUD:" line holds: first frame number, two memory values in MB, then
pairs of (present interval, GPU time) in milliseconds.
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path
from statistics import fmean, median

MARKER = "metal-HUD:"


@dataclass(frozen=True)
class Frame:
    interval_ms: float
    gpu_ms: float


def parse(text: str) -> list[Frame]:
    frames: list[Frame] = []
    seen: set[int] = set()
    for line in text.splitlines():
        _, marker, payload = line.partition(MARKER)
        if not marker:
            continue
        if "<private>" in payload:
            raise ValueError("macOS redacted this log; use the game's own log file")
        fields = [float(part) for part in payload.split(",") if part.strip()]
        first = int(fields[0])
        if first in seen:  # the HUD may write the same line to two logs
            continue
        seen.add(first)
        values = fields[3:]
        if len(values) % 2:
            raise ValueError(f"frame {first}: incomplete interval/GPU pair")
        frames += [Frame(a, b) for a, b in zip(values[::2], values[1::2])]
    return frames


def skip_seconds(frames: list[Frame], seconds: float) -> list[Frame]:
    elapsed = 0.0
    for index, frame in enumerate(frames):
        if elapsed >= seconds * 1000:
            return frames[index:]
        elapsed += frame.interval_ms
    return []


def report(frames: list[Frame]) -> str:
    if not frames:
        raise ValueError("no frames to summarise")
    intervals = sorted((f.interval_ms for f in frames), reverse=True)
    slowest = intervals[: math.ceil(len(intervals) / 100)]
    middle = median(intervals)
    hitches = sum(value > 2.5 * middle for value in intervals)
    total_s = sum(intervals) / 1000
    return "\n".join(
        [
            f"frames         {len(frames)} over {total_s:.1f} s",
            f"average fps    {len(frames) / total_s:.1f}",
            f"1% low fps     {1000 / fmean(slowest):.1f}",
            f"worst frame    {intervals[0]:.1f} ms",
            f"hitches        {hitches} (over 2.5x the median)",
            f"GPU time       {fmean(f.gpu_ms for f in frames):.2f} ms average",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarise a Metal HUD log")
    parser.add_argument("log", type=Path)
    parser.add_argument("--skip", type=float, default=0.0, help="seconds to drop at the start")
    args = parser.parse_args()
    text = args.log.read_text(encoding="utf-8", errors="replace")
    print(report(skip_seconds(parse(text), args.skip)))


if __name__ == "__main__":
    main()
