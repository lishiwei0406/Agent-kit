#!/usr/bin/env python3
"""Antigravity CLI (agy) custom statusLine renderer.

Reads session telemetry JSON from stdin and prints an ANSI TrueColor HUD status
bar to stdout. Designed to be fast (<50ms typical with local Git cache) and
never crash (always exits 0) so it will not trip Antigravity CLI's timeout or
circuit breaker.
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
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
GIT_CACHE_PATH = CACHE_DIR / "git_cache.json"
MODEL_STATE_PATH = CACHE_DIR / "model_state.json"
SESSION_SNAPSHOT_PATH = CACHE_DIR / "session_snapshots.json"
QUOTA_HISTORY_PATH = CACHE_DIR / "quota_history.json"
AGY_SETTINGS_PATH = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"
REFRESH_TOOL_PATH = REPO_ROOT / "tools" / "refresh_usage.py"

# ---------------------------------------------------------------------------
# ANSI TrueColor Helpers (Tokyo Night Neon HUD Palette)
# ---------------------------------------------------------------------------
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"


def fg_rgb(r: int, g: int, b: int) -> str:
    return f"\033[38;2;{r};{g};{b}m"


def bg_rgb(r: int, g: int, b: int) -> str:
    return f"\033[48;2;{r};{g};{b}m"


def lerp_rgb(
    c1: tuple[int, int, int], c2: tuple[int, int, int], t: float
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


# Core palette RGB tuples
C_BG_PILL = (31, 35, 53)       # #1f2335 dark surface pill
C_BG_PILL_HI = (41, 46, 66)    # #292e42 elevated pill
C_BG_WORK = (36, 40, 68)       # #242844 active task pill
C_BG_PLAN = (25, 43, 62)       # #192b3e plan mode tint
C_BG_AUTO = (54, 29, 52)       # #361d34 auto mode tint
C_BG_LOW_TIER = (24, 41, 46)   # #18292e tier-1 cool teal pill
C_BG_MED_TIER = (34, 39, 64)   # #222740 tier-2 neon indigo pill
C_BG_HIGH_TIER = (49, 28, 63)  # #311c3f tier-3 aurora plum pill
C_BG_MAX_TIER = (58, 25, 70)   # #3a1946 tier-4 supernova pill
C_BG_OK = (26, 46, 39)         # #1a2e27 emerald tint
C_BG_WARN = (51, 41, 24)       # #332918 amber tint
C_BG_LOW = (59, 34, 22)        # #3b2216 orange tint
C_BG_CRIT = (68, 22, 38)       # #441626 crimson alert tint

C_RAIL_IDLE = (86, 95, 137)    # #565f89 calm slate-blue
C_MUTED = (107, 115, 154)      # #6b739a muted lavender-gray
C_SUBTLE = (65, 72, 104)       # #414868 divider / track
C_TEXT = (192, 202, 245)       # #c0caf5 crisp foreground
C_WHITE = (232, 236, 255)      # #e8ecff highlight

C_CYAN = (125, 207, 255)       # #7dcfff electric cyan
C_BLUE = (122, 162, 247)       # #7aa2f7 tokyo blue
C_PURPLE = (187, 154, 247)     # #bb9af7 neon violet
C_MAGENTA = (255, 117, 181)    # #ff75b5 neon magenta
C_TEAL = (115, 218, 202)       # #73daca mint teal
C_GREEN = (158, 206, 106)      # #9ece6a emerald green
C_YELLOW = (224, 175, 104)     # #e0af68 warm amber
C_GOLD = (255, 214, 102)       # #ffd666 solar gold
C_ORANGE = (255, 158, 100)     # #ff9e64 vivid orange
C_RED = (247, 118, 142)        # #f7768e bright crimson
C_RED_BRIGHT = (255, 85, 114)  # #ff5572 alert crimson

# Pre-baked ANSI sequences
FG_MUTED = fg_rgb(*C_MUTED)
FG_SUBTLE = fg_rgb(*C_SUBTLE)
FG_TEXT = fg_rgb(*C_TEXT)
FG_WHITE = fg_rgb(*C_WHITE)
FG_CYAN = fg_rgb(*C_CYAN)
FG_BLUE = fg_rgb(*C_BLUE)
FG_PURPLE = fg_rgb(*C_PURPLE)
FG_MAGENTA = fg_rgb(*C_MAGENTA)
FG_TEAL = fg_rgb(*C_TEAL)
FG_GREEN = fg_rgb(*C_GREEN)
FG_YELLOW = fg_rgb(*C_YELLOW)
FG_ORANGE = fg_rgb(*C_ORANGE)
FG_RED = fg_rgb(*C_RED)

SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
WAVE_BARS = ["▁", "▂", "▃", "▄", "▅", "▆", "▇", "█"]
SUB_BLOCKS = [" ", "▏", "▎", "▍", "▌", "▋", "▊", "▉", "█"]

WORKING_STATES = {
    "working",
    "running",
    "thinking",
    "executing",
    "streaming",
    "busy",
    "in_progress",
}
TOOL_STATES = {"tool_use", "tool", "calling_tool", "running_tool"}
REVIEW_STATES = {"reviewing", "review", "waiting_review", "awaiting_review"}
ERROR_STATES = {"error", "failed", "errored"}

PROTECTED_BRANCHES = {"main", "master", "production", "prod", "release"}

NEON_CYCLE = [C_CYAN, C_BLUE, C_PURPLE, C_MAGENTA, C_PURPLE, C_BLUE]
PALETTE_LOW = [C_TEAL, C_CYAN, C_TEAL]
PALETTE_MED = [C_CYAN, C_BLUE, C_PURPLE, C_BLUE]
PALETTE_HIGH = [C_PURPLE, C_MAGENTA, C_ORANGE, C_GOLD, C_MAGENTA]
PALETTE_MAX = [C_CYAN, C_PURPLE, C_MAGENTA, C_GOLD, C_TEAL, C_CYAN]

STAR_MED = ["✦", "✧", "✦", "◈"]
STAR_HIGH = ["★", "✦", "✴", "✦"]
STAR_MAX = ["❖", "✴", "★", "✦", "✧", "✴"]


def cycle_color(
    palette: list[tuple[int, int, int]], phase: float
) -> tuple[int, int, int]:
    n = len(palette)
    pos = (phase % 1.0) * n
    idx = int(pos) % n
    nxt = (idx + 1) % n
    frac = pos - int(pos)
    return lerp_rgb(palette[idx], palette[nxt], frac)


def shimmer_text(
    text: str,
    base_rgb: tuple[int, int, int],
    hi_rgb: tuple[int, int, int],
    anim_t: float,
    bg: str = "",
    bold: bool = True,
) -> str:
    """Apply a smooth traveling highlight sweep across text."""
    if not text:
        return ""
    length = len(text)
    sweep = (anim_t * 2.2) % 1.4
    center = sweep * (length + 4) - 2.0
    prefix = f"{bg}{BOLD if bold else ''}"
    out = [prefix]
    for i, ch in enumerate(text):
        dist = abs(i - center)
        intensity = max(0.0, 1.0 - dist / 3.2)
        c = lerp_rgb(base_rgb, hi_rgb, intensity)
        out.append(f"{fg_rgb(*c)}{ch}")
    out.append(RESET)
    return "".join(out)


def gradient_wave_text(
    text: str,
    palette: list[tuple[int, int, int]],
    phase: float,
    spread: float = 0.08,
    bg: str = "",
    bold: bool = True,
    specular_t: float | None = None,
    specular_rgb: tuple[int, int, int] = C_WHITE,
    specular_boost: float = 0.65,
) -> str:
    """Render per-character flowing multi-color gradient with optional specular sweep."""
    if not text:
        return ""
    length = len(text)
    center = -999.0
    if specular_t is not None:
        sweep = (specular_t * 2.4) % 1.35
        center = sweep * (length + 4) - 2.0
    out = [f"{bg}{BOLD if bold else ''}"]
    for i, ch in enumerate(text):
        c = cycle_color(palette, phase + i * spread)
        if specular_t is not None:
            dist = abs(i - center)
            if dist < 3.0:
                c = lerp_rgb(c, specular_rgb, (1.0 - dist / 3.0) * specular_boost)
        out.append(f"{fg_rgb(*c)}{ch}")
    out.append(RESET)
    return "".join(out)


def pill(content: str, bg_c: tuple[int, int, int] = C_BG_PILL) -> str:
    bg_code = bg_rgb(*bg_c)
    return f"{bg_code} {content}{bg_code} {RESET}"


def load_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def load_config() -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "layout": "two_line",
        "show_animation": True,
        "animation_speed": 2.0,
        "show_starlight": True,
        "working_effect": "wave",
        "show_model": True,
        "show_mode": True,
        "show_subagents": True,
        "show_active_tool": True,
        "show_artifacts": True,
        "show_queue": True,
        "show_dir": True,
        "show_dir_drift": True,
        "show_git": True,
        "show_git_diff_stat": True,
        "git_diff_warn_lines": 400,
        "git_diff_warn_files": 10,
        "show_permissions": True,
        "show_sandbox": True,
        "show_turn_timer": True,
        "turn_timer_warn_seconds": 300,
        "show_tokens": True,
        "show_cost": True,
        "show_env_badges": True,
        "show_quota": True,
        "show_quota_bar": True,
        "show_burn_rate": True,
        "show_session_id": True,
        "enable_osc8_links": True,
        "quota_warn_pct": 50,
        "quota_low_pct": 25,
        "quota_critical_pct": 10,
        "usage_cache_ttl_seconds": 180,
        "git_cache_ttl_seconds": 2.5,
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


def format_cost(usd: int | float | None) -> str:
    if not isinstance(usd, (int, float)) or usd < 0:
        return ""
    if usd == 0:
        return ""
    if usd < 0.01:
        return f"${usd:.3f}"
    return f"${usd:.2f}"


def format_dir_parts(path_str: str, compact: bool = False) -> tuple[str, str]:
    """Return (prefix_path, leaf_name) so the project folder stands out."""
    if not path_str:
        return ("", "~")
    p = Path(path_str)
    try:
        home = Path.home()
        if p == home:
            return ("", "~")
        rel = p.relative_to(home)
        parts = rel.parts
        if compact:
            return ("~/…/", parts[-1]) if len(parts) > 1 else ("~/", parts[-1])
        if len(parts) <= 2:
            prefix = "~/" + ("/".join(parts[:-1]) + "/" if len(parts) > 1 else "")
            return (prefix, parts[-1])
        return (f"~/…/{parts[-2]}/", parts[-1])
    except Exception:
        parts = p.parts
        if not parts:
            return ("", str(path_str))
        if len(parts) == 1:
            return ("", str(parts[0]).replace("\\", "/"))
        if compact:
            drive = parts[0].replace("\\", "/")
            if not drive.endswith("/"):
                drive += "/"
            return (f"{drive}…/", parts[-1])
        if len(parts) <= 3:
            prefix = "/".join(parts[:-1]).replace("\\", "/").replace("//", "/")
            if not prefix.endswith("/"):
                prefix += "/"
            return (prefix, parts[-1])
        drive = parts[0].replace("\\", "/")
        if not drive.endswith("/"):
            drive += "/"
        return (f"{drive}…/{parts[-2]}/", parts[-1])


def ctx_color_rgb(pct: float) -> tuple[int, int, int]:
    """Smooth color gradient for context usage (higher is worse)."""
    if pct >= 85:
        return C_RED
    if pct >= 70:
        return lerp_rgb(C_ORANGE, C_RED, (pct - 70) / 15.0)
    if pct >= 50:
        return lerp_rgb(C_YELLOW, C_ORANGE, (pct - 50) / 20.0)
    if pct >= 25:
        return lerp_rgb(C_TEAL, C_YELLOW, (pct - 25) / 25.0)
    return lerp_rgb(C_GREEN, C_TEAL, pct / 25.0)


def quota_tier(
    pct: float, cfg: dict[str, Any]
) -> tuple[str, tuple[int, int, int], tuple[int, int, int] | None, str]:
    """Classify remaining quota into 4 distinct visual tiers."""
    crit_th = float(cfg.get("quota_critical_pct", 10))
    low_th = float(cfg.get("quota_low_pct", 25))
    warn_th = float(cfg.get("quota_warn_pct", 50))

    if pct <= crit_th:
        return ("critical", C_RED_BRIGHT, C_BG_CRIT, "⚠")
    if pct <= low_th:
        return ("low", C_ORANGE, C_BG_LOW, "▼")
    if pct <= warn_th:
        return ("warn", C_YELLOW, C_BG_WARN, "◈")
    return ("ok", C_GREEN, None, "●")


def smooth_progress_bar(
    pct: float,
    width: int = 10,
    is_active: bool = False,
    animate: bool = True,
    anim_t: float = 0.0,
) -> str:
    """Render a sub-character precision gradient progress bar."""
    clamped = max(0.0, min(100.0, pct))
    exact_filled = clamped / 100.0 * width
    full_blocks = int(exact_filled)
    remainder = exact_filled - full_blocks
    partial_idx = int(round(remainder * 8))

    scan_pos = -1
    if is_active and animate and width > 0:
        scan_pos = int(anim_t * 8.0) % width

    out: list[str] = []
    for i in range(width):
        pos_pct = ((i + 0.5) / max(width, 1)) * 100.0
        cell_rgb = lerp_rgb(
            ctx_color_rgb(pos_pct * 0.6 + clamped * 0.4),
            ctx_color_rgb(clamped),
            0.5,
        )
        if i < full_blocks:
            if is_active and animate and i == scan_pos:
                cell_rgb = lerp_rgb(cell_rgb, C_WHITE, 0.6)
            out.append(f"{fg_rgb(*cell_rgb)}█")
        elif i == full_blocks and partial_idx > 0:
            if partial_idx >= 8:
                out.append(f"{fg_rgb(*cell_rgb)}█")
            else:
                out.append(f"{fg_rgb(*cell_rgb)}{SUB_BLOCKS[partial_idx]}")
        else:
            if is_active and animate and i == scan_pos:
                pulse_c = cycle_color(NEON_CYCLE, anim_t * 0.5)
                out.append(f"{fg_rgb(*lerp_rgb(C_SUBTLE, pulse_c, 0.72))}─")
            else:
                out.append(f"{FG_SUBTLE}─")
    out.append(RESET)
    return "".join(out)


def mini_quota_bar(
    pct: float,
    color_rgb: tuple[int, int, int],
    width: int = 5,
    bg_c: tuple[int, int, int] | None = None,
) -> str:
    """Compact 5-segment pill bar (▰/▱) for quota buckets."""
    clamped = max(0.0, min(100.0, pct))
    filled = int(round(clamped / 100.0 * width))
    if clamped > 0 and filled == 0:
        filled = 1
    bg_str = bg_rgb(*bg_c) if bg_c else ""
    track_rgb = lerp_rgb(color_rgb, C_SUBTLE, 0.72) if bg_c else C_SUBTLE
    return (
        f"{bg_str}{fg_rgb(*color_rgb)}{'▰' * filled}"
        f"{fg_rgb(*track_rgb)}{'▱' * (width - filled)}"
    )


def _query_git_raw(
    cwd: str, timeout: float, fetch_diff_stat: bool = True
) -> tuple[str, int, int, int]:
    """Run git rev-parse, status --porcelain -uno, and optional diff --shortstat.

    Returns (branch, dirty_count, insertions, deletions), where dirty_count == -1
    means status timed out or failed (degrade gracefully by still showing branch).
    """
    run_kwargs: dict[str, Any] = {
        "capture_output": True,
        "text": True,
        "timeout": timeout,
    }
    if os.name == "nt":
        run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        branch_res = subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "-C",
                cwd,
                "rev-parse",
                "--abbrev-ref",
                "HEAD",
            ],
            **run_kwargs,
        )
        if branch_res.returncode != 0:
            return ("", 0, 0, 0)
        branch = branch_res.stdout.strip()
        if not branch:
            return ("", 0, 0, 0)
    except Exception:
        return ("", 0, 0, 0)

    dirty_count = -1
    try:
        status_res = subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "-C",
                cwd,
                "status",
                "--porcelain",
                "-uno",
                "--ignore-submodules=dirty",
            ],
            **run_kwargs,
        )
        if status_res.returncode == 0:
            dirty_count = sum(
                1 for ln in status_res.stdout.splitlines() if ln.strip()
            )
    except Exception:
        dirty_count = -1

    ins = 0
    dels = 0
    if fetch_diff_stat and dirty_count > 0:
        try:
            diff_res = subprocess.run(
                [
                    "git",
                    "--no-optional-locks",
                    "-C",
                    cwd,
                    "diff",
                    "HEAD",
                    "--shortstat",
                    "--ignore-submodules=dirty",
                ],
                **run_kwargs,
            )
            if diff_res.returncode != 0:
                diff_res = subprocess.run(
                    [
                        "git",
                        "--no-optional-locks",
                        "-C",
                        cwd,
                        "diff",
                        "--shortstat",
                        "--ignore-submodules=dirty",
                    ],
                    **run_kwargs,
                )
            if diff_res.returncode == 0 and diff_res.stdout:
                m_ins = re.search(r"(\d+)\s+insertion", diff_res.stdout)
                m_del = re.search(r"(\d+)\s+deletion", diff_res.stdout)
                if m_ins:
                    ins = int(m_ins.group(1))
                if m_del:
                    dels = int(m_del.group(1))
        except Exception:
            pass

    return (branch, dirty_count, ins, dels)


def get_git_info(
    payload: dict[str, Any],
    cwd: str,
    timeout: float,
    cache_ttl: float,
    cfg: dict[str, Any] | None = None,
    compact: bool = False,
) -> str:
    """P0: Git branch, dirty count & diff shortstat with local cache and alerts."""
    cfg = cfg or {}
    show_diff = bool(cfg.get("show_git_diff_stat", True)) and not compact
    warn_lines = int(cfg.get("git_diff_warn_lines", 400))
    warn_files = int(cfg.get("git_diff_warn_files", 10))

    # Check if payload.vcs explicitly declares a non-git VCS without branch info
    vcs = payload.get("vcs") if isinstance(payload.get("vcs"), dict) else {}
    vcs_type = str(vcs.get("type") or "").strip().lower()
    vcs_branch = str(vcs.get("branch") or "").strip()

    branch = ""
    dirty_count = 0
    ins = 0
    dels = 0

    if (
        vcs_branch
        and isinstance(vcs.get("dirty_count"), int)
        and (not show_diff or vcs.get("dirty_count", 0) == 0)
    ):
        branch = vcs_branch
        dirty_count = int(vcs["dirty_count"])
    elif cwd and Path(cwd).exists() and (not vcs_type or vcs_type == "git"):
        norm_cwd = os.path.normcase(os.path.abspath(cwd))
        now = time.time()
        cache = load_json(GIT_CACHE_PATH, {})
        if not isinstance(cache, dict):
            cache = {}

        entry = cache.get(norm_cwd)
        if (
            isinstance(entry, dict)
            and cache_ttl > 0
            and (now - float(entry.get("ts", 0))) < cache_ttl
            and (not show_diff or "ins" in entry)
        ):
            branch = str(entry.get("branch") or "")
            dirty_count = int(entry.get("dirty") or 0)
            ins = int(entry.get("ins") or 0)
            dels = int(entry.get("del") or 0)
        else:
            branch, dirty_count, ins, dels = _query_git_raw(
                cwd, timeout, fetch_diff_stat=show_diff
            )
            try:
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                # Keep cache bounded to recent 12 workspaces
                if len(cache) > 12:
                    cache = dict(
                        sorted(
                            cache.items(),
                            key=lambda kv: float(kv[1].get("ts", 0))
                            if isinstance(kv[1], dict)
                            else 0,
                            reverse=True,
                        )[:11]
                    )
                cache[norm_cwd] = {
                    "ts": now,
                    "branch": branch,
                    "dirty": dirty_count,
                    "ins": ins,
                    "del": dels,
                }
                tmp = GIT_CACHE_PATH.with_suffix(".tmp")
                tmp.write_text(json.dumps(cache), encoding="utf-8")
                os.replace(tmp, GIT_CACHE_PATH)
            except Exception:
                pass
    elif vcs_branch:
        branch = vcs_branch

    if not branch:
        return ""

    is_protected = branch.lower() in PROTECTED_BRANCHES
    high_churn = (
        (warn_files > 0 and dirty_count >= warn_files)
        or (warn_lines > 0 and (ins + dels) >= warn_lines)
    )

    if dirty_count > 0:
        if high_churn:
            dirty_str = f" {FG_ORANGE}{BOLD}⚠ *{dirty_count}{RESET}"
        else:
            dirty_str = f" {FG_YELLOW}{BOLD}*{dirty_count}{RESET}"
        if show_diff and (ins > 0 or dels > 0):
            diff_str = f" {FG_GREEN}+{ins}{FG_MUTED}/{FG_RED}-{dels}{RESET}"
            dirty_str += diff_str
    elif dirty_count == 0:
        dirty_str = f" {FG_GREEN}✓{RESET}"
    else:
        dirty_str = ""

    if is_protected:
        # Highlight main/master in amber so accidental direct edits stand out
        return f"{FG_ORANGE}{BOLD}⎇ {branch}{RESET}{dirty_str}"
    return f"{FG_PURPLE}⎇ {branch}{RESET}{dirty_str}"


def get_permission_info(cwd: str, compact: bool = False) -> str:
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

    extras = []
    if allow_cnt:
        extras.append(f"+{allow_cnt}")
    if deny_cnt:
        extras.append(f"-{deny_cnt}")
    extra_str = f" {FG_MUTED}{','.join(extras)}" if (extras and not compact) else ""

    if trusted:
        lbl = "Trust" if compact else "Trusted"
        return pill(f"{FG_GREEN}✓ {lbl}{extra_str}", C_BG_OK)
    return pill(f"{FG_YELLOW}⚠ Ask{extra_str}", C_BG_WARN)


def get_sandbox_info(payload: dict[str, Any]) -> str:
    """P1: Sandbox isolation badge (🛡 SBX / 🔓 NO-SBX)."""
    sbx = payload.get("sandbox")
    if not isinstance(sbx, dict) or "enabled" not in sbx:
        return ""
    if bool(sbx.get("enabled")):
        return pill(f"{FG_TEAL}{BOLD}🛡 SBX", C_BG_OK)
    return pill(f"{FG_MUTED}🔓 NO-SBX", C_BG_PILL)


def get_mode_and_confirm_badges(
    payload: dict[str, Any], animate: bool, anim_t: float
) -> tuple[list[str], bool]:
    """P0: Operation mode ([PLAN]/[AUTO]/[EDITS]) and tool confirmation alert."""
    badges: list[str] = []
    confirm_pending = bool(payload.get("tool_confirmation_pending"))

    if confirm_pending:
        if animate:
            pulse = 0.5 + 0.5 * math.sin(anim_t * 6.5)
            fg_c = lerp_rgb(C_YELLOW, C_RED_BRIGHT, pulse)
            bg_c = lerp_rgb(C_BG_WARN, (96, 28, 42), pulse)
        else:
            fg_c = C_RED_BRIGHT
            bg_c = C_BG_CRIT
        badges.append(pill(f"{BOLD}{fg_rgb(*fg_c)}⚠ CONFIRM", bg_c))

    mode = str(payload.get("cycle_mode") or "").strip().lower()
    if mode and mode not in ("default", "normal", "standard"):
        if mode == "plan":
            badges.append(pill(f"{BOLD}{FG_CYAN}PLAN", C_BG_PLAN))
        elif mode in ("accept-edits", "accept_edits", "edits"):
            badges.append(pill(f"{BOLD}{FG_TEAL}EDITS", C_BG_OK))
        elif mode == "auto":
            badges.append(pill(f"{BOLD}{FG_MAGENTA}AUTO", C_BG_AUTO))
        else:
            badges.append(pill(f"{BOLD}{FG_YELLOW}{mode.upper()}", C_BG_WARN))

    return (badges, confirm_pending)


def format_seconds_countdown(seconds: int | float | None) -> str:
    if seconds is None:
        return ""
    try:
        delta = int(seconds)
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


def format_reset_countdown(iso_time: str | None) -> str:
    if not iso_time:
        return ""
    try:
        dt = datetime.fromisoformat(iso_time.replace("Z", "+00:00"))
        delta = int((dt - datetime.now(timezone.utc)).total_seconds())
        return format_seconds_countdown(delta)
    except Exception:
        return ""


def trigger_async_usage_refresh() -> None:
    if not REFRESH_TOOL_PATH.exists():
        return
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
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
            [
                sys.executable,
                str(REFRESH_TOOL_PATH),
                "--out",
                str(USAGE_CACHE_PATH),
                "--lock",
                str(USAGE_LOCK_PATH),
            ],
            **kwargs,
        )
    except Exception:
        pass


def extract_quota_buckets(
    payload: dict[str, Any], model_name: str, ttl_seconds: int
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, bool]:
    """Return (five_h_bucket, weekly_bucket, is_syncing)."""
    lower_model = (model_name or "").lower()
    prefer_3p = any(k in lower_model for k in ("claude", "gpt", "opus", "sonnet"))

    q = payload.get("quota")
    if isinstance(q, dict) and q:
        if isinstance(q.get("remaining_fraction"), (int, float)):
            return (q, None, False)

        prefix = "3p" if prefer_3p else "gemini"
        five_h = q.get(f"{prefix}-5h")
        weekly = q.get(f"{prefix}-weekly")
        if not isinstance(five_h, dict) and not isinstance(weekly, dict):
            alt = "gemini" if prefer_3p else "3p"
            five_h = q.get(f"{alt}-5h")
            weekly = q.get(f"{alt}-weekly")
        if isinstance(five_h, dict) or isinstance(weekly, dict):
            return (
                five_h if isinstance(five_h, dict) else None,
                weekly if isinstance(weekly, dict) else None,
                False,
            )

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
        return (None, None, True)

    groups = (
        cache.get("data", {})
        .get("command", {})
        .get("data", {})
        .get("groups", [])
    )
    if not isinstance(groups, list) or not groups:
        return (None, None, False)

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

    return (five_h, weekly, False)


def _bucket_reset_seconds(bucket: dict[str, Any]) -> float:
    """Extract remaining seconds until quota bucket resets."""
    sec = bucket.get("reset_in_seconds")
    if isinstance(sec, (int, float)) and sec > 0:
        return float(sec)
    iso_time = bucket.get("reset_time")
    if iso_time:
        try:
            dt = datetime.fromisoformat(str(iso_time).replace("Z", "+00:00"))
            delta = (dt - datetime.now(timezone.utc)).total_seconds()
            return max(0.0, delta)
        except Exception:
            pass
    return 0.0


def compute_burn_ratio(
    bucket_key: str, rem_frac: float, reset_sec: float, now: float
) -> float:
    """Track quota samples in local cache and return reset_sec / eta_sec (>1.0 means will exhaust early)."""
    if reset_sec <= 0 or rem_frac <= 0:
        return 0.0

    hist = load_json(QUOTA_HISTORY_PATH, {})
    if not isinstance(hist, dict):
        hist = {}

    samples = hist.get(bucket_key)
    if not isinstance(samples, list):
        samples = []

    # Detect quota window reset (remaining fraction jumped up noticeably)
    if samples:
        last = samples[-1]
        if isinstance(last, dict) and rem_frac > float(last.get("rem", 0.0)) + 0.05:
            samples = []

    # Append new sample only if >= 20s elapsed or fraction dropped noticeably
    should_write = False
    if not samples:
        samples.append({"ts": now, "rem": rem_frac})
        should_write = True
    else:
        last = samples[-1]
        last_ts = float(last.get("ts", 0.0))
        last_rem = float(last.get("rem", rem_frac))
        if (now - last_ts) >= 20.0 or abs(rem_frac - last_rem) >= 0.002:
            samples.append({"ts": now, "rem": rem_frac})
            # Keep last 24 points within last 5 hours
            cutoff = now - 18000.0
            samples = [
                s for s in samples if isinstance(s, dict) and float(s.get("ts", 0)) >= cutoff
            ][-24:]
            should_write = True

    if should_write:
        hist[bucket_key] = samples
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = QUOTA_HISTORY_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(hist), encoding="utf-8")
            os.replace(tmp, QUOTA_HISTORY_PATH)
        except Exception:
            pass

    # Compute burn slope against earliest valid point at least 60s old
    for s in samples:
        if not isinstance(s, dict):
            continue
        old_ts = float(s.get("ts", 0.0))
        old_rem = float(s.get("rem", 0.0))
        dt = now - old_ts
        if dt >= 60.0 and old_rem > rem_frac:
            rate = (old_rem - rem_frac) / dt  # fraction per second
            if rate > 1e-8:
                eta_sec = rem_frac / rate
                return reset_sec / eta_sec
    return 0.0


def render_quota_bucket(
    label: str,
    bucket: dict[str, Any],
    cfg: dict[str, Any],
    anim_t: float,
    show_bar: bool,
    burn_ratio: float = 0.0,
) -> tuple[str, str]:
    """Render a single quota bucket with 4-tier color alerts + burn-rate coloring."""
    rem = bucket.get("remaining_fraction")
    if not isinstance(rem, (int, float)):
        return ("", "ok")

    pct = max(0.0, min(100.0, rem * 100.0))
    tier, fg_c, bg_c, icon = quota_tier(pct, cfg)

    burn_alert = burn_ratio > 1.0 and bool(cfg.get("show_burn_rate", True))
    if burn_alert and tier in ("ok", "warn"):
        # Smooth 24-bit TrueColor shift from amber -> orange -> crimson by burn severity
        t_burn = max(0.0, min(1.0, (burn_ratio - 1.0) / 0.6))
        fg_c = lerp_rgb(C_YELLOW, C_RED_BRIGHT, t_burn)
        bg_c = lerp_rgb(C_BG_WARN, C_BG_CRIT, t_burn)
        icon = "🔥"
        if burn_ratio >= 1.5:
            tier = "low"
        elif tier == "ok":
            tier = "warn"

    animate = bool(cfg.get("show_animation", True))
    if tier == "critical" and animate:
        pulse = 0.5 + 0.5 * math.sin(anim_t * 6.0)
        fg_c = lerp_rgb(C_RED, C_RED_BRIGHT, pulse)
        if bg_c is not None:
            bg_c = lerp_rgb(C_BG_CRIT, (104, 28, 48), pulse)

    cd = format_seconds_countdown(bucket.get("reset_in_seconds"))
    if not cd:
        cd = format_reset_countdown(bucket.get("reset_time"))

    bar_str = f" {mini_quota_bar(pct, fg_c, width=5, bg_c=bg_c)}" if show_bar else ""
    fg_code = fg_rgb(*fg_c)

    if bg_c is not None:
        bg_code = bg_rgb(*bg_c)
        lbl_c = fg_rgb(*lerp_rgb(fg_c, C_WHITE, 0.35))
        cd_c = fg_rgb(*lerp_rgb(fg_c, C_MUTED, 0.45))
        cd_str = f" {cd_c}{cd}" if cd else ""
        alert_tag = (
            f"{BOLD}{fg_code}{icon} "
            if tier in ("critical", "low")
            else f"{fg_code}{icon} "
        )
        inner = f"{alert_tag}{lbl_c}{label}{bar_str} {BOLD}{fg_code}{pct:.0f}%{cd_str}"
        return (f"{bg_code} {inner}{bg_code} {RESET}", tier)

    cd_str = f"{FG_MUTED}({cd}){RESET}" if cd else ""
    return (
        f"{FG_MUTED}{label}{bar_str} {BOLD}{fg_code}{pct:.0f}%{RESET}{cd_str}",
        tier,
    )


def get_quota_info(
    payload: dict[str, Any],
    model_name: str,
    cfg: dict[str, Any],
    anim_t: float,
    compact: bool = False,
    now: float | None = None,
) -> tuple[str, str]:
    """Return (rendered_quota, worst_tier)."""
    ttl = int(cfg.get("usage_cache_ttl_seconds", 180))
    five_h, weekly, syncing = extract_quota_buckets(payload, model_name, ttl)

    if syncing:
        frame = SPINNER_FRAMES[int(anim_t * 8.0) % len(SPINNER_FRAMES)]
        return (f"{FG_MUTED}{frame} 5h:-- Wk:--{RESET}", "ok")

    show_bar = bool(cfg.get("show_quota_bar", True)) and not compact
    show_burn = bool(cfg.get("show_burn_rate", True))
    severity_rank = {"ok": 0, "warn": 1, "low": 2, "critical": 3}
    worst = "ok"
    parts: list[str] = []

    lower_model = (model_name or "").lower()
    grp_prefix = "3p" if any(k in lower_model for k in ("claude", "gpt", "opus", "sonnet")) else "gemini"
    ts_now = now if now is not None else time.time()

    if isinstance(five_h, dict):
        burn_ratio = 0.0
        if show_burn and isinstance(five_h.get("remaining_fraction"), (int, float)):
            burn_ratio = compute_burn_ratio(
                f"{grp_prefix}-5h",
                float(five_h["remaining_fraction"]),
                _bucket_reset_seconds(five_h),
                ts_now,
            )
        s, t = render_quota_bucket(
            "5h", five_h, cfg, anim_t, show_bar, burn_ratio=burn_ratio
        )
        if s:
            parts.append(s)
            if severity_rank[t] > severity_rank[worst]:
                worst = t

    if isinstance(weekly, dict):
        s, t = render_quota_bucket("Wk", weekly, cfg, anim_t, show_bar)
        if s:
            parts.append(s)
            if severity_rank[t] > severity_rank[worst]:
                worst = t

    if not parts:
        return (f"{FG_MUTED}5h:-- Wk:--{RESET}", "ok")

    return (" ".join(parts), worst)


def classify_agent_state(payload: dict[str, Any]) -> str:
    """Normalize agent_state into: working | tool_use | reviewing | error | idle."""
    env_override = os.environ.get("AGY_STATUSLINE_STATE", "").strip().lower()
    raw = env_override or str(payload.get("agent_state") or "").strip().lower()
    if raw in TOOL_STATES:
        return "tool_use"
    if raw in WORKING_STATES:
        return "working"
    if raw in REVIEW_STATES:
        return "reviewing"
    if raw in ERROR_STATES:
        return "error"
    return "idle"


def osc8_link(target: str, display_text: str, enabled: bool = True) -> str:
    """Wrap display_text in an OSC 8 clickable terminal hyperlink (ST terminated)."""
    if not enabled or not target:
        return display_text
    try:
        if target.startswith(("file://", "http://", "https://")):
            uri = target
        else:
            p = Path(target)
            if not p.exists():
                return display_text
            uri = p.resolve().as_uri()
        return f"\033]8;;{uri}\033\\{display_text}\033]8;;\033\\"
    except Exception:
        return display_text


def format_duration(seconds: float) -> str:
    """Format elapsed turn duration as 42s / 01m42s / 1h05m."""
    total = int(max(0, seconds))
    if total < 60:
        return f"{total}s"
    mins, secs = divmod(total, 60)
    if mins < 60:
        return f"{mins:02d}m{secs:02d}s"
    hours, mins = divmod(mins, 60)
    return f"{hours}h{mins:02d}m"


def update_turn_timer(conv_id: str, state: str, now: float) -> float:
    """Maintain per-conversation turn start timestamp in local snapshot cache."""
    key = conv_id or "default"
    is_active = state in ("working", "tool_use")
    snaps = load_json(SESSION_SNAPSHOT_PATH, {})
    if not isinstance(snaps, dict):
        snaps = {}

    entry = snaps.get(key)
    if not isinstance(entry, dict):
        entry = {}

    prev_active = bool(entry.get("active", False))
    active_since = float(entry.get("active_since", 0.0) or 0.0)
    dirty = False

    if is_active:
        if not prev_active or active_since <= 0.0:
            active_since = now
            snaps[key] = {"active": True, "active_since": active_since, "ts": now}
            dirty = True
        elapsed = max(0.0, now - active_since)
    else:
        if prev_active:
            snaps[key] = {"active": False, "active_since": 0.0, "ts": now}
            dirty = True
        elapsed = 0.0

    if dirty:
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            if len(snaps) > 20:
                snaps = dict(
                    sorted(
                        snaps.items(),
                        key=lambda kv: float(kv[1].get("ts", 0))
                        if isinstance(kv[1], dict)
                        else 0.0,
                        reverse=True,
                    )[:16]
                )
            tmp = SESSION_SNAPSHOT_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(snaps), encoding="utf-8")
            os.replace(tmp, SESSION_SNAPSHOT_PATH)
        except Exception:
            pass

    return elapsed


def _format_tool_label(raw_name: str) -> str:
    """Format raw tool or MCP function name into concise 'tool:xxx' or 'mcp:server'."""
    name = raw_name.strip()
    if not name:
        return ""
    low = name.lower()
    if low.startswith("mcp__"):
        parts = name[5:].split("__")
        srv = parts[0] if parts else name[5:]
        return f"mcp:{srv[:14]}"
    if low.startswith("mcp:"):
        parts = name[4:].split(":")
        srv = parts[0] if parts else name[4:]
        return f"mcp:{srv[:14]}"
    if low.startswith("mcp_"):
        parts = name[4:].split("_")
        srv = parts[0] if parts else name[4:]
        return f"mcp:{srv[:14]}"
    # Strip namespace prefix like default_api:run_command
    if ":" in name:
        name = name.rsplit(":", 1)[-1]
    if len(name) > 16:
        name = name[:15] + "…"
    return f"tool:{name}"


def extract_active_tool(transcript_path: str) -> str:
    """Seek to the last 8KB of transcript_path (<2ms) to extract the running tool name."""
    if not transcript_path:
        return ""
    try:
        p = Path(transcript_path)
        if not p.is_file():
            return ""
        size = p.stat().st_size
        if size <= 0:
            return ""
        read_bytes = min(size, 8192)
        with p.open("rb") as f:
            f.seek(size - read_bytes)
            tail = f.read(read_bytes).decode("utf-8", errors="ignore")

        # 1) Prefer exact JSONL parse from the bottom up for recent PLANNER_RESPONSE tool_calls
        for line in reversed(tail.splitlines()):
            line = line.strip()
            if not line or '"tool_calls"' not in line:
                continue
            try:
                obj = json.loads(line)
                tcs = obj.get("tool_calls")
                if isinstance(tcs, list) and tcs:
                    last_tc = tcs[-1]
                    if isinstance(last_tc, dict) and last_tc.get("name"):
                        return _format_tool_label(str(last_tc["name"]))
            except Exception:
                pass

        # 2) Fallback regex for truncated JSON lines at tail boundary
        m_blocks = re.findall(r'"tool_calls"\s*:\s*\[([^\]]*)\]', tail)
        if m_blocks:
            names = re.findall(r'"name"\s*:\s*"([A-Za-z0-9_:\-\.]+)"', m_blocks[-1])
            if names:
                return _format_tool_label(names[-1])
        m_direct = re.findall(r'"tool_name"\s*:\s*"([A-Za-z0-9_:\-\.]+)"', tail)
        if m_direct:
            return _format_tool_label(m_direct[-1])
    except Exception:
        pass
    return ""


def resolve_artifact_dir(payload: dict[str, Any]) -> str:
    """Infer artifact directory from payload.artifact_dir or transcript_path."""
    explicit = str(payload.get("artifact_dir") or "").strip()
    if explicit and Path(explicit).exists():
        return explicit
    tp = str(payload.get("transcript_path") or "").strip()
    if not tp:
        return ""
    try:
        p = Path(tp).resolve()
        # Typical layout: <brain>/<conv_id>/.system_generated/logs/transcript.jsonl
        for parent in p.parents:
            if parent.name == ".system_generated":
                brain_dir = parent.parent
                if brain_dir.is_dir():
                    return str(brain_dir)
                break
        if p.parent.is_dir():
            return str(p.parent)
    except Exception:
        pass
    return ""


def render_subagents_badge(
    payload: dict[str, Any], animate: bool, anim_t: float, compact: bool
) -> str:
    """Render concurrent subagents progress badge: 🤖 Sub 1/2 [code-explorer]."""
    parts: list[str] = []
    subs = payload.get("subagents")
    if isinstance(subs, list) and subs:
        total = len(subs)
        running_items = [
            s
            for s in subs
            if isinstance(s, dict)
            and str(s.get("status") or "").strip().lower()
            in ("running", "working", "in_progress", "active", "pending", "busy")
        ]
        if running_items:
            active_cnt = len(running_items)
            first = running_items[0]
            label = str(first.get("role") or first.get("name") or "").strip()
            if len(label) > 16:
                label = label[:15] + "…"
            role_part = f" {FG_MUTED}[{FG_CYAN}{label}{FG_MUTED}]" if (label and not compact) else ""
            icon_c = (
                fg_rgb(*cycle_color([C_CYAN, C_PURPLE, C_TEAL], anim_t * 0.8))
                if animate
                else FG_CYAN
            )
            parts.append(
                pill(
                    f"{icon_c}🤖 {FG_TEXT}Sub {BOLD}{FG_CYAN}{active_cnt}/{total}{role_part}",
                    C_BG_WORK,
                )
            )
    else:
        agent_obj = payload.get("agent")
        if isinstance(agent_obj, dict):
            aname = str(agent_obj.get("name") or "").strip()
            if aname and aname.lower() not in ("main", "default", "antigravity", "coordinator"):
                if len(aname) > 14:
                    aname = aname[:13] + "…"
                parts.append(pill(f"{FG_PURPLE}🤖 {FG_TEXT}{aname}", C_BG_PILL_HI))

    return " ".join(parts)


def format_workspace_dir(
    payload: dict[str, Any], cwd: str, compact: bool, show_drift: bool
) -> str:
    """Render workspace directory with Monorepo subdirectory drift awareness."""
    ws = payload.get("workspace") if isinstance(payload.get("workspace"), dict) else {}
    proj_dir = str(ws.get("project_dir") or "").strip()
    if show_drift and proj_dir and cwd:
        try:
            p_proj = Path(proj_dir).resolve()
            p_cwd = Path(cwd).resolve()
            if p_cwd != p_proj:
                rel = p_cwd.relative_to(p_proj)
                rel_posix = rel.as_posix()
                if rel_posix and rel_posix != ".":
                    proj_name = p_proj.name or str(p_proj)
                    if compact and len(rel_posix) > 18:
                        rel_parts = rel.parts
                        rel_posix = f"…/{rel_parts[-1]}" if len(rel_parts) > 1 else rel_posix
                    return (
                        f"{FG_BLUE}▸ {BOLD}{FG_BLUE}{proj_name}"
                        f"{FG_MUTED}/{FG_CYAN}{rel_posix}{RESET}"
                    )
        except Exception:
            pass

    dir_prefix, dir_leaf = format_dir_parts(cwd, compact=compact)
    return f"{FG_BLUE}▸ {FG_MUTED}{dir_prefix}{BOLD}{FG_BLUE}{dir_leaf}{RESET}"


def get_env_badges(payload: dict[str, Any], cwd: str, compact: bool = False) -> str:
    """Detect active Python virtualenv and mounted MCP servers (zero blocking I/O)."""
    if compact:
        return ""
    badges: list[str] = []

    # 1) Python virtual environment from env vars
    conda_env = os.environ.get("CONDA_DEFAULT_ENV", "").strip()
    venv_path = os.environ.get("VIRTUAL_ENV", "").strip()
    py_env = ""
    if conda_env and conda_env.lower() != "base":
        py_env = conda_env
    elif venv_path:
        vp = Path(venv_path)
        py_env = vp.parent.name if vp.name.lower() in (".venv", "venv", "env") and vp.parent.name else vp.name
    elif conda_env:
        py_env = conda_env

    if py_env:
        if len(py_env) > 14:
            py_env = py_env[:13] + "…"
        badges.append(f"{FG_TEAL}🐍 {FG_TEXT}{py_env}{RESET}")

    # 2) Mounted MCP servers (project-level .agents/mcp_config.json preferred)
    ws = payload.get("workspace") if isinstance(payload.get("workspace"), dict) else {}
    proj_dir = str(ws.get("project_dir") or "").strip()
    candidates: list[Path] = []
    if cwd:
        candidates.append(Path(cwd) / ".agents" / "mcp_config.json")
    if proj_dir and proj_dir != cwd:
        candidates.append(Path(proj_dir) / ".agents" / "mcp_config.json")
    candidates.append(Path.home() / ".gemini" / "antigravity-cli" / "mcp_config.json")

    mcp_count = 0
    for cfg_path in candidates:
        if cfg_path.is_file():
            data = load_json(cfg_path, {})
            if isinstance(data, dict):
                servers = data.get("mcpServers") or data.get("servers") or {}
                if isinstance(servers, dict):
                    mcp_count = sum(
                        1
                        for v in servers.values()
                        if not (isinstance(v, dict) and v.get("disabled") is True)
                    )
                    if mcp_count > 0:
                        break

    if mcp_count > 0:
        badges.append(f"{FG_PURPLE}🔌 {FG_MUTED}MCP:{BOLD}{FG_PURPLE}{mcp_count}{RESET}")

    return " ".join(badges)


def render_agent_state_badge(
    state: str,
    task_count: int,
    effort_tier: int,
    cfg: dict[str, Any],
    anim_t: float,
    active_tool: str = "",
    turn_elapsed: float = 0.0,
    artifact_count: int = 0,
    artifact_dir: str = "",
    pending_input_count: int = 0,
    compact: bool = False,
) -> str:
    """P1: Rich agent runtime state, active tool, timer, review artifacts, queue & tasks."""
    animate = bool(cfg.get("show_animation", True))
    osc8_on = bool(cfg.get("enable_osc8_links", True))
    is_active = state in ("working", "tool_use")
    parts: list[str] = []

    timer_str = ""
    if is_active and bool(cfg.get("show_turn_timer", True)) and turn_elapsed >= 1.0:
        warn_sec = float(cfg.get("turn_timer_warn_seconds", 300))
        dur_txt = format_duration(turn_elapsed)
        if warn_sec > 0 and turn_elapsed >= warn_sec:
            timer_str = f" {BOLD}{FG_ORANGE}({dur_txt})"
        else:
            timer_str = f" {FG_MUTED}({dur_txt})"

    if is_active:
        tool_tag = active_tool if (state == "tool_use" and active_tool) else ("TOOL" if state == "tool_use" else "RUN")
        if not animate:
            icon = "⚙" if state == "tool_use" else "⚡"
            parts.append(pill(f"{BOLD}{FG_CYAN}{icon} {tool_tag}{timer_str}", C_BG_WORK))
        else:
            effect = str(cfg.get("working_effect", "wave")).lower()
            spinner = SPINNER_FRAMES[int(anim_t * 10.0) % len(SPINNER_FRAMES)]
            if state == "tool_use":
                palette = [C_YELLOW, C_ORANGE, C_CYAN, C_YELLOW]
                bg_c = C_BG_WORK
            elif effort_tier >= 4:
                palette = PALETTE_MAX
                bg_c = C_BG_MAX_TIER
            elif effort_tier == 3:
                palette = PALETTE_HIGH
                bg_c = C_BG_HIGH_TIER
            elif effort_tier == 2:
                palette = PALETTE_MED
                bg_c = C_BG_WORK
            else:
                palette = PALETTE_LOW
                bg_c = C_BG_LOW_TIER

            spin_rgb = cycle_color(palette, anim_t * 0.85)
            bg_code = bg_rgb(*bg_c)

            if state == "tool_use" and active_tool:
                # Emphasize specific tool/MCP name cleanly with spinner + gear
                parts.append(
                    f"{bg_code} {BOLD}{fg_rgb(*spin_rgb)}{spinner} "
                    f"{FG_ORANGE}⚙ {BOLD}{FG_YELLOW}{active_tool}{bg_code}{timer_str}{bg_code} {RESET}"
                )
            elif effect == "scanner":
                width = 6 if effort_tier >= 4 else 5
                pos = int((0.5 + 0.5 * math.sin(anim_t * 6.5)) * (width - 1) + 0.5)
                dots = []
                for i in range(width):
                    dist = abs(i - pos)
                    if dist == 0:
                        c = cycle_color(palette, anim_t * 0.85)
                        dots.append(f"{fg_rgb(*c)}●")
                    elif dist == 1:
                        c = lerp_rgb(C_SUBTLE, cycle_color(palette, anim_t * 0.85), 0.55)
                        dots.append(f"{fg_rgb(*c)}•")
                    else:
                        dots.append(f"{FG_SUBTLE}·")
                lbl_c = fg_rgb(*C_ORANGE) if state == "tool_use" else ""
                tag_str = f" {BOLD}{lbl_c}{tool_tag}" if state == "tool_use" else ""
                parts.append(
                    f"{bg_code} {BOLD}{fg_rgb(*spin_rgb)}{spinner} {''.join(dots)}{tag_str}{bg_code}{timer_str}{bg_code} {RESET}"
                )
            elif effect == "dots":
                n_dots = int(anim_t * 5.0) % 4
                dots = "●" * n_dots + "○" * (3 - n_dots)
                base_c = C_ORANGE if state == "tool_use" else palette[0]
                lbl = shimmer_text(tool_tag, base_c, C_WHITE, anim_t, bg=bg_code, bold=True)
                parts.append(
                    f"{bg_code} {BOLD}{fg_rgb(*spin_rgb)}{spinner} {lbl}{bg_code} {fg_rgb(*palette[-1])}{dots}{bg_code}{timer_str}{bg_code} {RESET}"
                )
            else:
                # Default "wave": 4/5/6-bar equalizer scaling with effort tier
                bar_count = 6 if effort_tier >= 4 else (5 if effort_tier == 3 else 4)
                eq_chars: list[str] = []
                for idx in range(bar_count):
                    val = 0.5 + 0.5 * math.sin(anim_t * 9.0 + idx * 1.15)
                    bar_idx = min(len(WAVE_BARS) - 1, int(val * len(WAVE_BARS)))
                    c = cycle_color(palette, anim_t * 0.75 + idx * 0.14)
                    eq_chars.append(f"{fg_rgb(*c)}{WAVE_BARS[bar_idx]}")
                tag_str = (
                    f"{bg_code} {BOLD}{FG_ORANGE}TOOL"
                    if state == "tool_use"
                    else ""
                )
                parts.append(
                    f"{bg_code} {BOLD}{fg_rgb(*spin_rgb)}{spinner} {''.join(eq_chars)}{tag_str}{bg_code}{timer_str}{bg_code} {RESET}"
                )
    elif state == "reviewing":
        pulse = 0.5 + 0.5 * math.sin(anim_t * 3.5) if animate else 1.0
        fg_c = lerp_rgb(C_PURPLE, C_YELLOW, pulse)
        if artifact_count > 0 and bool(cfg.get("show_artifacts", True)):
            unit = "artifact" if artifact_count == 1 else "artifacts"
            art_txt = f"📄 {artifact_count}" if compact else f"📄 {artifact_count} {unit}"
            art_linked = osc8_link(artifact_dir, art_txt, enabled=osc8_on)
            parts.append(
                pill(
                    f"{BOLD}{fg_rgb(*fg_c)}👁 REVIEW {fg_rgb(*C_GOLD)}{art_linked}",
                    C_BG_PILL_HI,
                )
            )
        else:
            parts.append(pill(f"{BOLD}{fg_rgb(*fg_c)}👁 REVIEW", C_BG_PILL_HI))
    elif state == "error":
        pulse = 0.5 + 0.5 * math.sin(anim_t * 6.0) if animate else 1.0
        fg_c = lerp_rgb(C_RED, C_RED_BRIGHT, pulse)
        parts.append(pill(f"{BOLD}{fg_rgb(*fg_c)}✗ ERROR", C_BG_CRIT))
    else:
        if animate:
            breath = 0.5 + 0.5 * math.sin(anim_t * 2.4)
            dot_rgb = lerp_rgb(C_GREEN, C_TEAL, breath)
        else:
            dot_rgb = C_GREEN
        parts.append(f"{fg_rgb(*dot_rgb)}● {FG_MUTED}IDLE{RESET}")

    # Standalone artifacts badge when not in reviewing state
    if state != "reviewing" and artifact_count > 0 and bool(cfg.get("show_artifacts", True)):
        unit = "artifact" if artifact_count == 1 else "artifacts"
        art_txt = f"📄 {artifact_count}" if compact else f"📄 {artifact_count} {unit}"
        art_linked = osc8_link(artifact_dir, art_txt, enabled=osc8_on)
        parts.append(pill(f"{FG_YELLOW}{art_linked}", C_BG_PILL_HI))

    if pending_input_count > 0 and bool(cfg.get("show_queue", True)):
        q_txt = f"📥 +{pending_input_count}" if compact else f"📥 +{pending_input_count} queued"
        parts.append(pill(f"{BOLD}{FG_CYAN}{q_txt}", C_BG_PLAN))

    if task_count > 0:
        unit = "task" if task_count == 1 else "tasks"
        if animate:
            gear_c = fg_rgb(*cycle_color([C_CYAN, C_PURPLE, C_TEAL], anim_t * 0.75))
        else:
            gear_c = FG_CYAN
        parts.append(pill(f"{gear_c}⚙ {BOLD}{FG_TEXT}{task_count} {unit}", C_BG_WORK))

    return " ".join(parts)


def classify_effort(payload: dict[str, Any]) -> tuple[int, str, str, str]:
    """Return (tier_level 0..4, effort_label, clean_model_name, raw_model_name)."""
    model_obj = payload.get("model") if isinstance(payload.get("model"), dict) else {}
    raw_name = str(
        model_obj.get("display_name") or model_obj.get("id") or "Antigravity"
    )
    effort = str(model_obj.get("effort") or "").strip()

    # Fallback: infer effort from parenthesized suffix like "Gemini 4 Neon (High)"
    if not effort:
        m = re.search(
            r"\((minimal|none|low|fast|lite|med|medium|high|hight|xhigh|max|ultra|extreme)\)\s*$",
            raw_name,
            flags=re.IGNORECASE,
        )
        if m:
            effort = m.group(1)

    clean_name = raw_name
    if effort:
        clean_name = (
            re.sub(
                rf"\s*\({re.escape(effort)}\)\s*$",
                "",
                clean_name,
                flags=re.IGNORECASE,
            ).strip()
            or raw_name
        )

    eff_low = effort.lower()
    if eff_low in ("max", "xhigh", "ultra", "extreme", "deep"):
        return (4, eff_low.upper(), clean_name, raw_name)
    if eff_low in ("high", "hight"):
        return (3, "HIGH", clean_name, raw_name)
    if eff_low in ("medium", "med", "balanced"):
        return (2, "MEDIUM", clean_name, raw_name)
    if eff_low in ("low", "fast", "lite"):
        return (1, eff_low.upper(), clean_name, raw_name)
    if eff_low in ("minimal", "none", "off"):
        return (0, eff_low.upper(), clean_name, raw_name)
    return (0, eff_low.upper() if eff_low else "", clean_name, raw_name)


def check_model_switch_burst(model_key: str, now: float) -> float:
    """Detect model/effort switch and return a 2.5s decaying burst intensity (0..1)."""
    state = load_json(MODEL_STATE_PATH, {})
    if not isinstance(state, dict):
        state = {}
    last_key = str(state.get("key") or "")
    switched_at = float(state.get("switched_at") or 0.0)

    if model_key and model_key != last_key:
        switched_at = now
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = MODEL_STATE_PATH.with_suffix(".tmp")
            tmp.write_text(
                json.dumps({"key": model_key, "switched_at": now}),
                encoding="utf-8",
            )
            os.replace(tmp, MODEL_STATE_PATH)
        except Exception:
            pass
        return 1.0

    elapsed = now - switched_at
    if 0.0 <= elapsed < 2.5:
        return max(0.0, 1.0 - elapsed / 2.5)
    return 0.0


OSC8_RE = re.compile(r"\033\]8;;[^\033\x07]*(?:\033\\|\x07)")
ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def visible_width(text: str) -> int:
    """Compute approximate terminal cell width, stripping OSC 8 & ANSI SGR escapes."""
    clean = ANSI_RE.sub("", OSC8_RE.sub("", text))
    w = 0
    for ch in clean:
        if unicodedata.combining(ch) or ch in ("\ufe0e", "\ufe0f", "\u200d"):
            continue
        eaw = unicodedata.east_asian_width(ch)
        if eaw in ("W", "F"):
            w += 2
        elif ord(ch) >= 0x1F300:
            # Conservative width=2 for emoji symbols like 🛡 so we never wrap
            w += 2
        else:
            w += 1
    return w


def render_starfield(
    width: int,
    row: int,
    tier: int,
    is_active: bool,
    animate: bool,
    anim_t: float,
    burst: float = 0.0,
) -> str:
    """Render a twinkling cosmic starlight background strip scaling with effort tier."""
    if width < 4 or tier <= 0:
        return ""

    # Tier-specific sky aesthetics
    base_bg = (26, 27, 38)  # #1a1b26 Tokyo Night terminal base
    if tier >= 4:
        nebula_a = (38, 22, 58)
        nebula_b = (24, 38, 62)
        star_pal = PALETTE_MAX
        density = 0.34
        glyphs = ["·", "⋆", "✧", "✦", "✴", "★"]
        has_meteor = True
        meteor_head = "★"
    elif tier == 3:
        nebula_a = (34, 21, 50)
        nebula_b = (44, 24, 42)
        star_pal = PALETTE_HIGH
        density = 0.25
        glyphs = ["·", "⋆", "✧", "✦", "✴"]
        has_meteor = row == 1 or width >= 20
        meteor_head = "✦"
    elif tier == 2:
        nebula_a = (24, 27, 46)
        nebula_b = (28, 32, 54)
        star_pal = PALETTE_MED
        density = 0.17
        glyphs = ["·", "⋅", "⋆", "✧"]
        has_meteor = False
        meteor_head = "✧"
    else:
        nebula_a = (22, 29, 36)
        nebula_b = (24, 33, 40)
        star_pal = PALETTE_LOW
        density = 0.11
        glyphs = ["·", "⋅"]
        has_meteor = False
        meteor_head = "·"

    # Model-switch burst temporarily boosts starlight density & brightness
    eff_density = min(0.55, density + burst * 0.18)
    twinkle_speed = (2.8 if is_active else 1.4) + burst * 2.0

    # Periodic shooting star position (glides right-to-left or left-to-right)
    meteor_x = -10
    if has_meteor and animate and width >= 10:
        cycle_len = width + 18
        speed_m = 5.5 if tier >= 4 else 4.0
        offset_m = 9 if row == 1 else 0
        pos = int(anim_t * speed_m + offset_m) % cycle_len
        if pos < width:
            meteor_x = pos

    out: list[str] = [" "]  # 1-col clean breathing space after content
    sky_w = width - 1
    for col in range(sky_w):
        # Smooth left/right edge fade so nebula blends seamlessly into terminal bg
        edge_fade = min(1.0, (col + 1) / 4.0, (sky_w - col) / 3.0)
        wave = 0.5 + 0.5 * math.sin((col * 0.22) + (anim_t * 0.5 if animate else 0.0) + row * 1.7)
        neb_rgb = lerp_rgb(nebula_a, nebula_b, wave)
        cell_bg = lerp_rgb(base_bg, neb_rgb, edge_fade * (0.95 if tier >= 3 else 0.7))
        bg_code = bg_rgb(*cell_bg)

        # Shooting star head & glowing tail
        if meteor_x >= 0:
            dist = meteor_x - col
            if dist == 0:
                hc = C_WHITE if tier >= 4 else C_GOLD
                out.append(f"{bg_code}{BOLD}{fg_rgb(*hc)}{meteor_head}")
                continue
            if dist == 1:
                tc = C_GOLD if tier >= 4 else C_ORANGE
                out.append(f"{bg_code}{fg_rgb(*tc)}{'═' if tier >= 4 else '─'}")
                continue
            if dist == 2:
                tc = C_MAGENTA if tier >= 4 else C_PURPLE
                out.append(f"{bg_code}{fg_rgb(*tc)}─")
                continue
            if dist == 3 and tier >= 4:
                out.append(f"{bg_code}{fg_rgb(*C_CYAN)}·")
                continue

        # Deterministic star placement & smooth twinkling
        h = ((row + 1) * 73856093 ^ (col + 17) * 19349663) & 0xFFFFFFFF
        h = ((h >> 16) ^ h) * 0x45D9F3B & 0xFFFFFFFF
        r_val = (h & 0xFFFF) / 65535.0

        if r_val < eff_density:
            phase = ((h >> 16) & 0xFF) / 255.0 * math.tau
            twinkle = (
                0.5 + 0.5 * math.sin(anim_t * twinkle_speed + phase)
                if animate
                else 0.7
            )
            twinkle = min(1.0, twinkle + burst * 0.35)
            if twinkle < 0.22:
                out.append(f"{bg_code} ")
            else:
                g_idx = min(
                    len(glyphs) - 1,
                    int((r_val / max(eff_density, 0.01)) * len(glyphs) * (0.65 + 0.35 * twinkle)),
                )
                star_base = cycle_color(
                    star_pal, ((h >> 8) & 0xFF) / 255.0 + (anim_t * 0.15 if animate else 0.0)
                )
                # Dim when fading out, gleam white/gold at peak twinkle
                if twinkle > 0.82:
                    star_rgb = lerp_rgb(star_base, C_WHITE, (twinkle - 0.82) / 0.18 * 0.7)
                else:
                    star_rgb = lerp_rgb(cell_bg, star_base, 0.35 + 0.65 * twinkle)
                bold_seq = BOLD if (twinkle > 0.85 and tier >= 3) else ""
                out.append(f"{bg_code}{bold_seq}{fg_rgb(*star_rgb)}{glyphs[g_idx]}")
        else:
            out.append(f"{bg_code} ")

    out.append(RESET)
    return "".join(out)


def render_model_badge(
    payload: dict[str, Any],
    is_active: bool,
    animate: bool,
    anim_t: float,
    now: float,
) -> tuple[str, str, int, float]:
    """Render model pill with escalating visual flair by effort tier (0..4).

    Returns (rendered_model_pill, raw_model_name, effort_tier, switch_burst).
    """
    tier, eff_label, clean_name, raw_name = classify_effort(payload)
    burst = check_model_switch_burst(f"{clean_name}|{eff_label}", now) if animate else 0.0
    spark = is_active or burst > 0.0

    # Tier 4: MAX / XHIGH / ULTRA — Supernova Prismatic Aura
    if tier >= 4:
        pulse = 0.5 + 0.5 * math.sin(anim_t * 3.8) if animate else 0.5
        bg_c = lerp_rgb(C_BG_MAX_TIER, (76, 30, 82), pulse * (0.85 if spark else 0.45))
        bg_code = bg_rgb(*bg_c)
        brk_c = fg_rgb(*cycle_color(PALETTE_MAX, anim_t * (0.9 if spark else 0.4)))
        star = STAR_MAX[int(anim_t * (6.0 if spark else 2.5)) % len(STAR_MAX)] if animate else "❖"
        star_c = fg_rgb(*cycle_color([C_GOLD, C_WHITE, C_MAGENTA, C_CYAN], anim_t * 0.9))
        name_rendered = gradient_wave_text(
            clean_name,
            PALETTE_MAX,
            phase=anim_t * (0.75 if spark else 0.35),
            spread=0.075,
            bg=bg_code,
            bold=True,
            specular_t=anim_t if (animate and spark) else None,
            specular_rgb=C_WHITE,
            specular_boost=0.8,
        )
        eff_rendered = gradient_wave_text(
            f"⚡{eff_label}",
            [C_GOLD, C_WHITE, C_MAGENTA, C_GOLD],
            phase=anim_t * 0.9,
            spread=0.14,
            bg=bg_code,
            bold=True,
        )
        burst_fx = f"{bg_code}{fg_rgb(*C_GOLD)}✨" if burst > 0.25 else ""
        return (
            f"{brk_c}⟪{bg_code} {burst_fx}{star_c}{star} {name_rendered}{bg_code} {eff_rendered}{bg_code} {RESET}{brk_c}⟫{RESET}",
            raw_name,
            tier,
            burst,
        )

    # Tier 3: HIGH — Aurora Blaze (Violet -> Magenta -> Orange -> Gold)
    if tier == 3:
        pulse = 0.5 + 0.5 * math.sin(anim_t * 3.0) if animate else 0.4
        bg_c = lerp_rgb(C_BG_HIGH_TIER, (64, 34, 72), pulse * (0.7 if spark else 0.3))
        bg_code = bg_rgb(*bg_c)
        brk_c = fg_rgb(*cycle_color(PALETTE_HIGH, anim_t * (0.7 if spark else 0.3)))
        star = STAR_HIGH[int(anim_t * (5.0 if spark else 2.0)) % len(STAR_HIGH)] if animate else "★"
        star_c = fg_rgb(*cycle_color(PALETTE_HIGH, anim_t * 0.8))
        name_rendered = gradient_wave_text(
            clean_name,
            PALETTE_HIGH,
            phase=anim_t * (0.55 if spark else 0.22),
            spread=0.06,
            bg=bg_code,
            bold=True,
            specular_t=anim_t if (animate and spark) else None,
            specular_rgb=C_GOLD,
            specular_boost=0.7,
        )
        eff_c = fg_rgb(*cycle_color([C_MAGENTA, C_ORANGE, C_GOLD], anim_t * 0.65)) if animate else fg_rgb(*C_MAGENTA)
        burst_fx = f"{bg_code}{fg_rgb(*C_GOLD)}✦" if burst > 0.25 else ""
        return (
            f"{brk_c}⟨{bg_code} {burst_fx}{star_c}{star} {name_rendered}{bg_code} {BOLD}{eff_c}⚡{eff_label}{bg_code} {RESET}{brk_c}⟩{RESET}",
            raw_name,
            tier,
            burst,
        )

    # Tier 2: MEDIUM — Neon Glow (Cyan -> Blue -> Violet)
    if tier == 2:
        bg_code = bg_rgb(*C_BG_MED_TIER)
        star = STAR_MED[int(anim_t * (4.0 if spark else 1.5)) % len(STAR_MED)] if animate else "✦"
        star_c = fg_rgb(*cycle_color(PALETTE_MED, anim_t * (0.6 if spark else 0.25)))
        if animate:
            name_rendered = gradient_wave_text(
                clean_name,
                PALETTE_MED,
                phase=anim_t * (0.35 if spark else 0.12),
                spread=0.045,
                bg=bg_code,
                bold=True,
                specular_t=anim_t if spark else None,
                specular_rgb=C_WHITE,
                specular_boost=0.6,
            )
        else:
            name_rendered = f"{bg_code}{BOLD}{FG_CYAN}{clean_name}{RESET}"
        eff_part = f"{bg_code} {FG_PURPLE}{eff_label}" if eff_label else ""
        return (
            f"{bg_code} {star_c}{star} {name_rendered}{eff_part}{bg_code} {RESET}",
            raw_name,
            tier,
            burst,
        )

    # Tier 1: LOW — Crisp Mint Teal (Calm & Minimal)
    if tier == 1:
        bg_code = bg_rgb(*C_BG_LOW_TIER)
        if animate:
            breath = 0.5 + 0.5 * math.sin(anim_t * 2.0)
            icon_c = lerp_rgb(C_TEAL, C_CYAN, breath)
        else:
            icon_c = C_TEAL
        if spark and animate:
            name_rendered = shimmer_text(
                clean_name, C_TEAL, C_WHITE, anim_t * 0.75, bg=bg_code, bold=True
            )
        else:
            name_rendered = f"{bg_code}{BOLD}{FG_TEAL}{clean_name}{RESET}"
        eff_part = f"{bg_code} {FG_MUTED}{eff_label}" if eff_label else ""
        return (
            f"{bg_code} {fg_rgb(*icon_c)}◇ {name_rendered}{eff_part}{bg_code} {RESET}",
            raw_name,
            tier,
            burst,
        )

    # Tier 0: Minimal / Unset
    bg_code = bg_rgb(*C_BG_PILL)
    name_rendered = (
        shimmer_text(clean_name, C_CYAN, C_WHITE, anim_t * 0.7, bg=bg_code, bold=True)
        if (spark and animate)
        else f"{bg_code}{BOLD}{FG_CYAN}{clean_name}{RESET}"
    )
    eff_part = f"{bg_code} {FG_MUTED}{eff_label}" if eff_label else ""
    return (
        f"{bg_code} {FG_MUTED}◇ {name_rendered}{eff_part}{bg_code} {RESET}",
        raw_name,
        tier,
        burst,
    )


def render(payload: dict[str, Any], cfg: dict[str, Any]) -> str:
    now = time.time()
    speed = max(0.2, min(10.0, float(cfg.get("animation_speed", 2.0))))
    anim_t = now * speed
    animate = bool(cfg.get("show_animation", True))
    osc8_on = bool(cfg.get("enable_osc8_links", True))

    state = classify_agent_state(payload)
    is_active = state in ("working", "tool_use")
    task_count = int(payload.get("task_count") or 0)
    artifact_count = int(payload.get("artifact_count") or 0)
    pending_input_count = int(payload.get("pending_input_count") or 0)
    term_width = int(payload.get("terminal_width") or 120)
    compact = term_width < 96

    conv_id = str(
        payload.get("conversation_id") or payload.get("session_id") or ""
    ).strip()
    transcript_path = str(payload.get("transcript_path") or "").strip()

    # Local snapshot: per-turn active timer
    turn_elapsed = (
        update_turn_timer(conv_id, state, now)
        if bool(cfg.get("show_turn_timer", True))
        else 0.0
    )

    # Tail-seek transcript_path (<2ms) when in tool_use state
    active_tool = ""
    if state == "tool_use" and bool(cfg.get("show_active_tool", True)):
        active_tool = extract_active_tool(transcript_path)

    artifact_dir = resolve_artifact_dir(payload) if artifact_count > 0 else ""

    sep = f" {FG_SUBTLE}│{RESET} "

    model_badge, raw_model_name, effort_tier, switch_burst = render_model_badge(
        payload, is_active, animate, anim_t, now
    )
    mode_badges, confirm_pending = (
        get_mode_and_confirm_badges(payload, animate, anim_t)
        if cfg.get("show_mode", True)
        else ([], bool(payload.get("tool_confirmation_pending")))
    )

    quota_str = ""
    worst_quota_tier = "ok"
    if cfg.get("show_quota", True):
        quota_str, worst_quota_tier = get_quota_info(
            payload, raw_model_name, cfg, anim_t, compact=compact, now=now
        )

    # Dynamic rail accent color (priority: confirm > error/critical > active > low > effort aura > idle)
    if confirm_pending:
        pulse = 0.5 + 0.5 * math.sin(anim_t * 6.5) if animate else 1.0
        rail_rgb = lerp_rgb(C_YELLOW, C_RED_BRIGHT, pulse)
    elif state == "error" or worst_quota_tier == "critical":
        pulse = 0.5 + 0.5 * math.sin(anim_t * 6.0) if animate else 1.0
        rail_rgb = lerp_rgb(C_RED, C_RED_BRIGHT, pulse)
    elif is_active and animate:
        rail_pal = (
            PALETTE_MAX
            if effort_tier >= 4
            else (PALETTE_HIGH if effort_tier == 3 else NEON_CYCLE)
        )
        rail_rgb = cycle_color(rail_pal, anim_t * 0.65)
    elif is_active:
        rail_rgb = C_CYAN
    elif state == "reviewing":
        rail_rgb = C_PURPLE
    elif worst_quota_tier == "low":
        rail_rgb = C_ORANGE
    elif effort_tier >= 4 and animate:
        rail_rgb = cycle_color(PALETTE_MAX, anim_t * 0.3)
    elif effort_tier == 3 and animate:
        rail_rgb = cycle_color(PALETTE_HIGH, anim_t * 0.25)
    else:
        rail_rgb = C_RAIL_IDLE

    rail_fg = fg_rgb(*rail_rgb)

    # --- Line 1: State/Tool/Timer/Review/Queue + Subagents + Confirm/Mode + Model + Dir + Git + Trust/Sandbox ---
    line1_parts: list[str] = []

    lead_items = [
        render_agent_state_badge(
            state,
            task_count,
            effort_tier,
            cfg,
            anim_t,
            active_tool=active_tool,
            turn_elapsed=turn_elapsed,
            artifact_count=artifact_count,
            artifact_dir=artifact_dir,
            pending_input_count=pending_input_count,
            compact=compact,
        )
    ]
    if cfg.get("show_subagents", True):
        sub_badge = render_subagents_badge(payload, animate, anim_t, compact=compact)
        if sub_badge:
            lead_items.append(sub_badge)
    lead_items.extend(mode_badges)
    if cfg.get("show_model", True):
        lead_items.append(model_badge)
    line1_parts.append(" ".join(lead_items))

    ws = payload.get("workspace") if isinstance(payload.get("workspace"), dict) else {}
    cwd = ws.get("current_dir") or payload.get("cwd") or os.getcwd()

    if cfg.get("show_dir", True):
        dir_str = format_workspace_dir(
            payload, cwd, compact=compact, show_drift=bool(cfg.get("show_dir_drift", True))
        )
        line1_parts.append(dir_str)

    if cfg.get("show_git", True):
        git_str = get_git_info(
            payload,
            cwd,
            float(cfg.get("git_timeout_seconds", 0.4)),
            float(cfg.get("git_cache_ttl_seconds", 2.5)),
            cfg=cfg,
            compact=compact,
        )
        if git_str:
            line1_parts.append(git_str)

    sec_badges: list[str] = []
    if cfg.get("show_permissions", True):
        perm_str = get_permission_info(cwd, compact=compact)
        if perm_str:
            sec_badges.append(perm_str)
    if cfg.get("show_sandbox", True):
        sbx_str = get_sandbox_info(payload)
        if sbx_str:
            sec_badges.append(sbx_str)
    if sec_badges:
        line1_parts.append(" ".join(sec_badges))

    # --- Line 2: Context Window + >200K + Cost + Env/MCP + Quota (Burn-Rate) + Session ID (OSC 8) ---
    line2_parts: list[str] = []

    if cfg.get("show_tokens", True):
        ctx = (
            payload.get("context_window")
            if isinstance(payload.get("context_window"), dict)
            else {}
        )
        used_pct = float(ctx.get("used_percentage") or 0.0)
        in_tok = format_tokens(ctx.get("total_input_tokens"))
        out_tok = format_tokens(ctx.get("total_output_tokens"))
        bar_w = 8 if compact else 10
        exceeds_200k = bool(payload.get("exceeds_200k_tokens"))
        bar = smooth_progress_bar(
            max(used_pct, 88.0) if exceeds_200k else used_pct,
            width=bar_w,
            is_active=is_active,
            animate=animate,
            anim_t=anim_t,
        )
        tok_fg = fg_rgb(*C_RED_BRIGHT) if exceeds_200k else fg_rgb(*ctx_color_rgb(used_pct))

        if is_active and animate:
            arrow_c = fg_rgb(*cycle_color([C_CYAN, C_PURPLE, C_TEAL], anim_t * 1.1))
        else:
            arrow_c = FG_MUTED

        ctx_lbl = f"{BOLD}{FG_RED}CTX{RESET}" if exceeds_200k else f"{FG_MUTED}CTX{RESET}"
        tok_str = (
            f"{ctx_lbl} {bar} {BOLD}{tok_fg}{used_pct:.0f}%{RESET} "
            f"{FG_MUTED}{in_tok}{arrow_c}↓{FG_MUTED}/{out_tok}{arrow_c}↑{RESET}"
        )
        if exceeds_200k:
            tok_str += f" {pill(f'{BOLD}{FG_RED}!>200K', C_BG_CRIT)}"
        line2_parts.append(tok_str)

    if cfg.get("show_cost", True):
        cost_obj = payload.get("cost") if isinstance(payload.get("cost"), dict) else {}
        cost_str = format_cost(cost_obj.get("total_usd"))
        if cost_str:
            line2_parts.append(f"{FG_YELLOW}{BOLD}{cost_str}{RESET}")

    if cfg.get("show_env_badges", True):
        env_str = get_env_badges(payload, cwd, compact=compact)
        if env_str:
            line2_parts.append(env_str)

    if quota_str:
        line2_parts.append(quota_str)

    if cfg.get("show_session_id", True) and not compact:
        if conv_id:
            sid_display = f"{FG_MUTED}[{conv_id[:8]}]{RESET}"
            sid_linked = osc8_link(transcript_path, sid_display, enabled=osc8_on)
            line2_parts.append(sid_linked)

    show_starlight = bool(cfg.get("show_starlight", True))
    safe_width = max(0, term_width - 3)

    def _with_starlight(line_text: str, row_idx: int) -> str:
        if not show_starlight or effort_tier <= 0:
            return line_text
        rem = safe_width - visible_width(line_text)
        if rem < 4:
            return line_text
        return line_text + render_starfield(
            rem, row_idx, effort_tier, is_active, animate, anim_t, switch_burst
        )

    if cfg.get("layout") == "one_line":
        single = f"{rail_fg}▸{RESET} " + sep.join(line1_parts + line2_parts)
        return _with_starlight(single, 0)

    lines = [_with_starlight(f"{rail_fg}╭─{RESET} " + sep.join(line1_parts), 0)]
    if line2_parts:
        lines.append(
            _with_starlight(f"{rail_fg}╰─{RESET} " + sep.join(line2_parts), 1)
        )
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
        sys.stdout.write("Antigravity CLI")
        raise SystemExit(0)
