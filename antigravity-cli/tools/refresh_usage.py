#!/usr/bin/env python3
"""Background worker that refreshes `agy usage --json` into a local cache file.

Usage:
    python tools/refresh_usage.py [--out PATH] [--lock PATH]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_CACHE = Path(__file__).resolve().parent.parent / "statusline" / ".cache" / "usage_cache.json"


def find_agy() -> str:
    return shutil.which("agy") or "agy"


def refresh(out_path: Path, timeout: int = 30) -> bool:
    agy_bin = find_agy()
    run_kwargs: dict[str, object] = {
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": timeout,
    }
    if os.name == "nt":
        run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        res = subprocess.run(
            [agy_bin, "usage", "--json"],
            **run_kwargs,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return False
        data = json.loads(res.stdout)
        payload = {
            "fetched_at": time.time(),
            "data": data,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = out_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, out_path)
        return True
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Refresh Antigravity CLI usage cache.")
    parser.add_argument("--out", type=Path, default=DEFAULT_CACHE, help="Output cache JSON path")
    parser.add_argument("--lock", type=Path, default=None, help="Optional lock file to remove when done")
    parser.add_argument("--timeout", type=int, default=30, help="Subprocess timeout in seconds")
    args = parser.parse_args()

    try:
        ok = refresh(args.out, timeout=args.timeout)
        return 0 if ok else 1
    finally:
        if args.lock and args.lock.exists():
            try:
                args.lock.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
