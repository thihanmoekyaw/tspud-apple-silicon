#!/usr/bin/env python3
"""Summarise frame times from one Metal HUD session.

Run a game with MTL_HUD_ENABLED=1 MTL_HUD_LOG_ENABLED=1 and pass its text log:

    python3 scripts/hud_stats.py Player.log --skip 10

Each "metal-HUD:" line holds: first frame number, two memory values in MB, then
pairs of (present interval, GPU time) in milliseconds. A log that cannot be read
without guessing is refused, because a wrong comparison is worse than none.
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from statistics import fmean, median

MARKER = "metal-HUD:"
HEADER_FIELDS = 3
# Real logs number lines up to 11 frames off from the pairs they hold.
FRAME_NUMBER_SLACK = 30


@dataclass(frozen=True)
class Frame:
    interval_ms: float
    gpu_ms: float


@dataclass
class Session:
    frames: list[Frame] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def parse_numbers(payload: str) -> list[float]:
    values = [float(part) for part in payload.strip().rstrip(",").split(",")]
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("a value is negative or not finite")
    return values


def parse(text: str) -> Session:
    if "<private>" in text:
        raise ValueError("macOS redacted this log; use the game's own log file")
    payloads = [line.partition(MARKER)[2].strip() for line in text.splitlines() if MARKER in line]
    session = Session()
    last_first = -1
    expected: int | None = None
    previous = ""
    for index, payload in enumerate(payloads):
        if payload == previous:  # the HUD may write each line twice
            continue
        previous = payload
        is_last = index == len(payloads) - 1
        try:
            fields = parse_numbers(payload)
            if len(fields) < HEADER_FIELDS or len(fields) % 2 != HEADER_FIELDS % 2:
                raise ValueError("incomplete line")
        except ValueError as error:
            if not is_last:
                raise ValueError(f"HUD line {index + 1}: {error}") from error
            session.warnings.append("dropped an incomplete last line")
            break
        first = int(fields[0])
        if first <= last_first:
            raise ValueError(f"frame {first} follows frame {last_first}: more than one session?")
        last_first = first
        drift = 0 if expected is None else first - expected
        if drift < -FRAME_NUMBER_SLACK:
            raise ValueError(f"lines overlap by {-drift} frames at frame {first}")
        if drift > FRAME_NUMBER_SLACK:
            session.warnings.append(f"about {drift} frames missing before frame {first}")
        values = fields[HEADER_FIELDS:]
        session.frames += [Frame(a, b) for a, b in zip(values[::2], values[1::2])]
        expected = first + len(values) // 2
    return session


def skip_seconds(frames: list[Frame], seconds: float) -> list[Frame]:
    elapsed = 0.0
    for index, frame in enumerate(frames):
        if elapsed >= seconds * 1000:
            return frames[index:]
        elapsed += frame.interval_ms
    return []


def report(frames: list[Frame]) -> str:
    intervals = sorted((frame.interval_ms for frame in frames), reverse=True)
    total_s = sum(intervals) / 1000
    if total_s <= 0:
        raise ValueError("no frames to summarise")
    slowest = intervals[: max(1, len(intervals) // 100)]
    hitch_ms = 2.5 * median(intervals)
    return "\n".join(
        [
            f"frames         {len(frames)} over {total_s:.1f} s",
            f"average fps    {len(frames) / total_s:.1f}",
            f"1% low fps     {1000 / fmean(slowest):.1f} (slowest {len(slowest)} frames)",
            f"worst frame    {intervals[0]:.1f} ms",
            f"hitches        {sum(value > hitch_ms for value in intervals)} (over {hitch_ms:.1f} ms)",
            f"GPU time       {fmean(frame.gpu_ms for frame in frames):.2f} ms average",
        ]
    )


def seconds_arg(text: str) -> float:
    value = float(text)
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError("must be zero or more")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarise a Metal HUD log")
    parser.add_argument("log", type=Path)
    parser.add_argument("--skip", type=seconds_arg, default=0.0, help="seconds to drop at the start")
    args = parser.parse_args()
    try:
        session = parse(args.log.read_text(encoding="utf-8", errors="replace"))
        summary = report(skip_seconds(session.frames, args.skip))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for warning in session.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
