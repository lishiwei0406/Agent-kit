#!/usr/bin/env python3
"""Debug helper: dumps raw stdin JSON from Antigravity CLI statusLine to disk."""

from __future__ import annotations

import json
import sys
from pathlib import Path

OUT_FILE = Path(__file__).resolve().parent.parent / "statusline" / ".cache" / "last_stdin.json"


def main() -> int:
    raw = sys.stdin.read() if sys.stdin and not sys.stdin.isatty() else ""
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        parsed = json.loads(raw) if raw.strip() else {}
        OUT_FILE.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        OUT_FILE.write_text(raw, encoding="utf-8")
    print(f"[debug] dumped stdin -> {OUT_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
