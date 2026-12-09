#!/usr/bin/env python3
"""Antigravity CLI (agy) custom statusLine renderer.

Reads session telemetry JSON from stdin and prints an ANSI-styled status bar
to stdout. Designed to be fast (<50ms typical) and never crash (always exits 0)
so it will not trip Antigravity CLI's 5s timeout or 30-failure circuit breaker.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Ensure UTF-8 output on Windows consoles (avoid GBK UnicodeEncodeError)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stdin, "reconfigure"):
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
CACHE_DIR = SCRIPT_DIR / ".cache"
CONFIG_PATH = SCRIPT_DIR / "config.json"
USAGE_CACHE_PATH = CACHE_DIR / "usage_cache.json"
USAGE_LOCK_PATH = CACHE_DIR / "usage_refresh.lock"
AGY_SETTINGS_PATH = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"
REFRESH_TOOL_PATH = REPO_ROOT / "tools" / "refresh_usage.py"

# ANSI styles (Tokyo Night inspired palette)
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
FG_MUTED = "\033[38;5;244m"
FG_CYAN = "\033[38;5;117m"
FG_BLUE = "\033[38;5;111m"
FG_PURPLE = "\033[38;5;141m"
FG_GREEN = "\033[38;5;114m"
FG_YELLOW = "\033[38;5;221m"
FG_ORANGE = "\033[38;5;215m"
FG_RED = "\033[38;5;203m"
FG_WHITE = "\033[38;5;253m"

SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
PULSE_COLORS = [
    "\033[38;5;111m",
    "\033[38;5;117m",
    "\033[38;5;141m",
    "\033[38;5;117m",
]


def load_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def load_config() -> dict[str, Any]:
    defaults = {
        "layout": "two_line",
        "show_animation": True,
        "show_model": True,
        "show_dir": True,
        "show_git": True,
        "show_permissions": True,
        "show_tokens": True,
        "show_quota": True,
        "usage_cache_ttl_seconds": 180,
        "git_timeout_seconds": 0.4,
        "debug_dump_stdin": False,
    }
    cfg = load_json(CONFIG_PATH, {})
    if isinstance(cfg, dict):
        defaults.update(cfg)
    return defaults


def read_stdin_payload() -> dict[str, Any]:
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return {}
        raw = sys.stdin.read()
        if not raw.strip():
            return {}
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def format_tokens(count: int | float | None) -> str:
    if not count:
        return "0"
    n = float(count)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(int(n))


def shorten_dir(path_str: str) -> str:
    if not path_str:
        return "~"
    p = Path(path_str)
    try:
        home = Path.home()
        if p == home:
            return "~"
        rel = p.relative_to(home)
        parts = rel.parts
        if len(parts) <= 2:
            return "~/" + "/".join(parts)
        return f"~/…/{parts[-2]}/{parts[-1]}"
    except Exception:
        parts = p.parts
        if len(parts) <= 3:
            return str(p).replace("\\", "/")
        return f"{parts[0]}…/{parts[-2]}/{parts[-1]}".replace("\\", "/")


def pct_color(pct: float, higher_is_worse: bool = True) -> str:
    if higher_is_worse:
        if pct >= 85:
            return FG_RED
        if pct >= 65:
            return FG_YELLOW
        return FG_GREEN
    else:
        if pct <= 20:
            return FG_RED
        if pct <= 50:
            return FG_YELLOW
        return FG_GREEN


def progress_bar(pct: float, width: int = 10, higher_is_worse: bool = True) -> str:
    clamped = max(0.0, min(100.0, pct))
    filled = int(round(clamped / 100.0 * width))
    color = pct_color(clamped, higher_is_worse=higher_is_worse)
    return f"{color}{'█' * filled}{FG_MUTED}{'░' * (width - filled)}{RESET}"


def get_git_info(cwd: str, timeout: float) -> str:
    if not cwd or not Path(cwd).exists():
        return ""
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        branch_res = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=creationflags,
        )
        if branch_res.returncode != 0:
            return ""
        branch = branch_res.stdout.strip()
        if not branch:
            return ""

        dirty_flag = ""
        status_res = subprocess.run(
            ["git", "-C", cwd, "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=creationflags,
        )
        if status_res.returncode == 0:
            lines = [ln for ln in status_res.stdout.splitlines() if ln.strip()]
            if lines:
                dirty_flag = f" {FG_YELLOW}*{len(lines)}{RESET}"
            else:
                dirty_flag = f" {FG_GREEN}✓{RESET}"

        return f"{FG_PURPLE}⎇ {branch}{RESET}{dirty_flag}"
    except Exception:
        return ""


def get_permission_info(cwd: str) -> str:
    settings = load_json(AGY_SETTINGS_PATH, {})
    if not isinstance(settings, dict):
        return ""

    trusted = False
    trusted_list = settings.get("trustedWorkspaces", [])
    if cwd and isinstance(trusted_list, list):
        try:
            norm_cwd = os.path.normcase(os.path.abspath(cwd))
            for item in trusted_list:
                norm_item = os.path.normcase(os.path.abspath(str(item)))
                if norm_cwd == norm_item or norm_cwd.startswith(norm_item + os.sep):
                    trusted = True
                    break
        except Exception:
            pass

    perms = settings.get("permissions", {})
    allow_cnt = len(perms.get("allow", [])) if isinstance(perms, dict) else 0
    deny_cnt = len(perms.get("deny", [])) if isinstance(perms, dict) else 0

    badge = f"{FG_GREEN}🔓Trusted{RESET}" if trusted else f"{FG_YELLOW}🔒Ask{RESET}"
    extras = []
    if allow_cnt:
        extras.append(f"+{allow_cnt}")
    if deny_cnt:
        extras.append(f"-{deny_cnt}")
    if extras:
        badge += f"{FG_MUTED}({','.join(extras)}){RESET}"
    return badge


def format_reset_countdown(iso_time: str | None) -> str:
    if not iso_time:
        return ""
    try:
        dt = datetime.fromisoformat(iso_time.replace("Z", "+00:00"))
        delta = int((dt - datetime.now(timezone.utc)).total_seconds())
        if delta <= 0:
            return "now"
        days, rem = divmod(delta, 86400)
        hours, rem = divmod(rem, 3600)
        mins = rem // 60
        if days > 0:
            return f"{days}d{hours}h"
        if hours > 0:
            return f"{hours}h{mins:02d}m"
        return f"{mins}m"
    except Exception:
        return ""


def trigger_async_usage_refresh() -> None:
    if not REFRESH_TOOL_PATH.exists():
        return
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        # Skip if a refresh worker is already running (lock newer than 45s)
        if USAGE_LOCK_PATH.exists():
            lock_age = time.time() - USAGE_LOCK_PATH.stat().st_mtime
            if lock_age < 45:
                return
        USAGE_LOCK_PATH.write_text(str(os.getpid()), encoding="utf-8")

        kwargs: dict[str, Any] = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if os.name == "nt":
            kwargs["creationflags"] = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "DETACHED_PROCESS", 0)
            )
        else:
            kwargs["start_new_session"] = True

        subprocess.Popen(
            [sys.executable, str(REFRESH_TOOL_PATH), "--out", str(USAGE_CACHE_PATH), "--lock", str(USAGE_LOCK_PATH)],
            **kwargs,
        )
    except Exception:
        pass


def get_quota_info(payload: dict[str, Any], model_name: str, ttl_seconds: int) -> str:
    # 1. Check if stdin payload already carries quota directly
    if isinstance(payload.get("quota"), dict) and payload["quota"]:
        q = payload["quota"]
        rem = q.get("remaining_fraction")
        if isinstance(rem, (int, float)):
            pct = rem * 100.0
            c = pct_color(pct, higher_is_worse=False)
            return f"Quota {c}{pct:.0f}%{RESET}"

    # 2. Fall back to async-refreshed local cache from `agy usage --json`
    cache = load_json(USAGE_CACHE_PATH)
    now = time.time()
    need_refresh = True
    if isinstance(cache, dict):
        fetched_at = cache.get("fetched_at", 0)
        if isinstance(fetched_at, (int, float)) and (now - fetched_at) < ttl_seconds:
            need_refresh = False

    if need_refresh:
        trigger_async_usage_refresh()

    if not isinstance(cache, dict):
        return f"{FG_MUTED}5h:-- Wk:-- (syncing){RESET}"

    groups = (
        cache.get("data", {})
        .get("command", {})
        .get("data", {})
        .get("groups", [])
    )
    if not isinstance(groups, list) or not groups:
        return f"{FG_MUTED}5h:-- Wk:--{RESET}"

    # Pick group matching active model (default to Gemini Models)
    lower_model = (model_name or "").lower()
    prefer_3p = any(k in lower_model for k in ("claude", "gpt", "opus", "sonnet"))
    selected_group = groups[0]
    for grp in groups:
        gname = str(grp.get("name", "")).lower()
        if prefer_3p and ("claude" in gname or "gpt" in gname):
            selected_group = grp
            break
        if not prefer_3p and "gemini" in gname:
            selected_group = grp
            break

    five_h = None
    weekly = None
    for bucket in selected_group.get("buckets", []):
        win = bucket.get("window")
        if win == "5h":
            five_h = bucket
        elif win == "weekly":
            weekly = bucket

    parts = []
    if isinstance(five_h, dict) and isinstance(five_h.get("remaining_fraction"), (int, float)):
        p5 = five_h["remaining_fraction"] * 100.0
        cd = format_reset_countdown(five_h.get("reset_time"))
        cd_str = f"{FG_MUTED}({cd}){RESET}" if cd else ""
        parts.append(f"5h:{pct_color(p5, False)}{p5:.0f}%{RESET}{cd_str}")

    if isinstance(weekly, dict) and isinstance(weekly.get("remaining_fraction"), (int, float)):
        pw = weekly["remaining_fraction"] * 100.0
        cd = format_reset_countdown(weekly.get("reset_time"))
        cd_str = f"{FG_MUTED}({cd}){RESET}" if cd else ""
        parts.append(f"Wk:{pct_color(pw, False)}{pw:.0f}%{RESET}{cd_str}")

    return " ".join(parts) if parts else f"{FG_MUTED}5h:-- Wk:--{RESET}"


def render(payload: dict[str, Any], cfg: dict[str, Any]) -> str:
    sep = f" {FG_MUTED}│{RESET} "

    # Animation frame driven by timestamp
    now = time.time()
    spinner = ""
    if cfg.get("show_animation", True):
        frame = SPINNER_FRAMES[int(now * 3) % len(SPINNER_FRAMES)]
        pulse = PULSE_COLORS[int(now * 2) % len(PULSE_COLORS)]
        spinner = f"{pulse}{frame}{RESET} "

    # Model
    model_obj = payload.get("model") if isinstance(payload.get("model"), dict) else {}
    model_name = model_obj.get("display_name") or model_obj.get("id") or "Antigravity"
    effort = model_obj.get("effort")
    model_str = f"{BOLD}{FG_CYAN}{model_name}{RESET}"
    if effort:
        model_str += f" {FG_MUTED}[{effort}]{RESET}"

    # Workspace directory
    ws = payload.get("workspace") if isinstance(payload.get("workspace"), dict) else {}
    cwd = ws.get("current_dir") or payload.get("cwd") or os.getcwd()
    dir_str = f"{FG_BLUE}📁 {shorten_dir(cwd)}{RESET}"

    # Line 1 segments
    line1_parts: list[str] = []
    if cfg.get("show_model", True):
        line1_parts.append(f"{spinner}{model_str}")
    elif spinner:
        line1_parts.append(spinner.strip())

    if cfg.get("show_dir", True):
        line1_parts.append(dir_str)

    if cfg.get("show_git", True):
        git_str = get_git_info(cwd, float(cfg.get("git_timeout_seconds", 0.4)))
        if git_str:
            line1_parts.append(git_str)

    if cfg.get("show_permissions", True):
        perm_str = get_permission_info(cwd)
        if perm_str:
            line1_parts.append(perm_str)

    # Line 2 segments (Tokens + Quota)
    line2_parts: list[str] = []
    if cfg.get("show_tokens", True):
        ctx = payload.get("context_window") if isinstance(payload.get("context_window"), dict) else {}
        used_pct = float(ctx.get("used_percentage") or 0.0)
        in_tok = format_tokens(ctx.get("total_input_tokens"))
        out_tok = format_tokens(ctx.get("total_output_tokens"))
        bar = progress_bar(used_pct, width=10, higher_is_worse=True)
        tok_color = pct_color(used_pct, higher_is_worse=True)
        tok_str = f"Ctx {bar} {tok_color}{used_pct:.0f}%{RESET} {FG_MUTED}({in_tok}↓/{out_tok}↑){RESET}"
        if payload.get("exceeds_200k_tokens"):
            tok_str += f" {FG_RED}{BOLD}>200k!{RESET}"
        line2_parts.append(tok_str)

    if cfg.get("show_quota", True):
        ttl = int(cfg.get("usage_cache_ttl_seconds", 180))
        quota_str = get_quota_info(payload, model_name, ttl)
        if quota_str:
            line2_parts.append(quota_str)

    if cfg.get("layout") == "one_line":
        return sep.join(line1_parts + line2_parts)

    lines = [sep.join(line1_parts)]
    if line2_parts:
        lines.append(sep.join(line2_parts))
    return "\n".join(lines)


def main() -> int:
    cfg = load_config()
    payload = read_stdin_payload()

    if cfg.get("debug_dump_stdin") or os.environ.get("AGY_STATUSLINE_DEBUG") == "1":
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            (CACHE_DIR / "last_stdin.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    output = render(payload, cfg)
    sys.stdout.write(output)
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        # Never fail hard inside statusLine
        sys.stdout.write("Antigravity CLI")
        raise SystemExit(0)
