#!/usr/bin/env python3
"""Refuse to commit anything that does not look like our own source text.

Reads staged blobs (default) or everything in HEAD (--head), never the
working tree, so what is checked is exactly what git stores.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import PurePosixPath

ALLOWED_SUFFIXES = frozenset({".py", ".sh", ".md", ".toml", ".yml", ".json", ".cs"})
ALLOWED_NAMES = frozenset({".gitignore", "LICENSE", "NOTICE", "pre-commit"})
MAX_BYTES = 200_000
PERSONAL_PATH = re.compile(rb"/(?:Users|home|Volumes)/[A-Za-z0-9_.-]+")


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def problems(name: str, data: bytes) -> list[str]:
    path = PurePosixPath(name)
    found: list[str] = []
    if path.name not in ALLOWED_NAMES and path.suffix not in ALLOWED_SUFFIXES:
        found.append("file type is not on the allowlist")
    if len(data) > MAX_BYTES:
        found.append(f"{len(data)} bytes is over the {MAX_BYTES} limit")
    try:
        text_ok = b"\0" not in data and bool(data.decode("utf-8") or not data)
    except UnicodeDecodeError:
        text_ok = False
    if not text_ok:
        found.append("not UTF-8 text")
    match = PERSONAL_PATH.search(data)
    if match:
        found.append(f"contains a personal path: {match.group().decode()}")
    return found


def main() -> int:
    if "--head" in sys.argv[1:]:
        names = git("ls-tree", "-r", "-z", "--name-only", "HEAD")
        prefix = "HEAD:"
    else:
        names = git("diff", "--cached", "--name-only", "--diff-filter=d", "-z")
        prefix = ":"
    failed = False
    for name in filter(None, names.decode().split("\0")):
        for problem in problems(name, git("cat-file", "blob", prefix + name)):
            failed = True
            print(f"{name}: {problem}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
