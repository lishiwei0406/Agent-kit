#!/usr/bin/env python3
"""Antigravity CLI (agy) dynamic terminal window/tab title renderer.

Reads the same session telemetry JSON from stdin as statusline.py and prints a
single line of plain text (NO ANSI escape codes) highlighting high-priority
signals (CONFIRM / ERROR / REVIEW / active tool / IDLE) and workspace name so
multi-tab terminals (Windows Terminal, Zellij, tmux, iTerm2) are scannable at a
glance. Always exits 0.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stdin, "reconfigure"):
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).resolve().parent
CACHE_DIR = SCRIPT_DIR / ".cache"
SESSION_SNAPSHOT_PATH = CACHE_DIR / "session_snapshots.json"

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


def classify_state(payload: dict[str, Any]) -> str:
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


def _format_tool_label(raw_name: str) -> str:
    name = raw_name.strip()
    if not name:
        return ""
    low = name.lower()
    if low.startswith("mcp__"):
        return f"mcp:{name[5:].split('__')[0][:14]}"
    if low.startswith("mcp:"):
        return f"mcp:{name[4:].split(':')[0][:14]}"
    if low.startswith("mcp_"):
        return f"mcp:{name[4:].split('_')[0][:14]}"
    if ":" in name:
        name = name.rsplit(":", 1)[-1]
    return f"tool:{name[:15]}"


def extract_active_tool(transcript_path: str) -> str:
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

        m_blocks = re.findall(r'"tool_calls"\s*:\s*\[([^\]]*)\]', tail)
        if m_blocks:
            names = re.findall(r'"name"\s*:\s*"([A-Za-z0-9_:\-\.]+)"', m_blocks[-1])
            if names:
                return _format_tool_label(names[-1])
    except Exception:
        pass
    return ""


def read_turn_elapsed(conv_id: str) -> str:
    """Read-only lookup of active turn elapsed time from statusline snapshot."""
    try:
        if not SESSION_SNAPSHOT_PATH.is_file():
            return ""
        snaps = json.loads(SESSION_SNAPSHOT_PATH.read_text(encoding="utf-8"))
        if not isinstance(snaps, dict):
            return ""
        entry = snaps.get(conv_id or "default")
        if not isinstance(entry, dict) or not entry.get("active"):
            return ""
        since = float(entry.get("active_since") or 0.0)
        if since <= 0:
            return ""
        total = int(max(0.0, time.time() - since))
        if total < 2:
            return ""
        if total < 60:
            return f"{total}s"
        mins, secs = divmod(total, 60)
        if mins < 60:
            return f"{mins:02d}m{secs:02d}s"
        hours, mins = divmod(mins, 60)
        return f"{hours}h{mins:02d}m"
    except Exception:
        return ""


def format_repo_label(payload: dict[str, Any]) -> str:
    ws = payload.get("workspace") if isinstance(payload.get("workspace"), dict) else {}
    cwd = str(ws.get("current_dir") or payload.get("cwd") or os.getcwd()).strip()
    proj_dir = str(ws.get("project_dir") or "").strip()

    if proj_dir and cwd:
        try:
            p_proj = Path(proj_dir).resolve()
            p_cwd = Path(cwd).resolve()
            if p_cwd != p_proj:
                rel = p_cwd.relative_to(p_proj).as_posix()
                if rel and rel != ".":
                    return f"{p_proj.name}/{rel}"
        except Exception:
            pass

    if cwd:
        p = Path(cwd)
        return p.name or str(p)
    return "Antigravity"


def render_title(payload: dict[str, Any]) -> str:
    state = classify_state(payload)
    confirm_pending = bool(payload.get("tool_confirmation_pending"))
    artifact_count = int(payload.get("artifact_count") or 0)
    pending_input_count = int(payload.get("pending_input_count") or 0)
    conv_id = str(payload.get("conversation_id") or payload.get("session_id") or "").strip()
    transcript_path = str(payload.get("transcript_path") or "").strip()

    # Primary high-priority signal
    if confirm_pending:
        signal = "⚠ CONFIRM"
    elif state == "error":
        signal = "✗ ERROR"
    elif state == "reviewing":
        signal = f"👁 REVIEW ({artifact_count})" if artifact_count > 0 else "👁 REVIEW"
    elif state == "tool_use":
        tool = extract_active_tool(transcript_path) or "TOOL"
        dur = read_turn_elapsed(conv_id)
        signal = f"⚙ {tool} ({dur})" if dur else f"⚙ {tool}"
    elif state == "working":
        dur = read_turn_elapsed(conv_id)
        signal = f"▶ RUN ({dur})" if dur else "▶ RUN"
    else:
        signal = "● IDLE"

    parts = [signal]

    # Active subagents count
    subs = payload.get("subagents")
    if isinstance(subs, list) and subs:
        active = sum(
            1
            for s in subs
            if isinstance(s, dict)
            and str(s.get("status") or "").strip().lower()
            in ("running", "working", "in_progress", "active", "pending", "busy")
        )
        if active > 0:
            parts.append(f"Sub {active}/{len(subs)}")

    if pending_input_count > 0:
        parts.append(f"+{pending_input_count}Q")

    parts.append(format_repo_label(payload))

    # Ensure strictly single-line plain text (no newlines, no ANSI escapes)
    title = " │ ".join(p for p in parts if p)
    return re.sub(r"[\r\n\x1b]+", " ", title).strip()


def main() -> int:
    payload = read_stdin_payload()
    sys.stdout.write(render_title(payload))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        sys.stdout.write("Antigravity CLI")
        raise SystemExit(0)
