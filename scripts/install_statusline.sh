#!/usr/bin/env bash
# Install or uninstall agy-kit custom statusLine into ~/.gemini/antigravity-cli/settings.json
#
# Usage:
#   ./scripts/install_statusline.sh
#   ./scripts/install_statusline.sh --stack-with-default --padding 1
#   ./scripts/install_statusline.sh --uninstall

set -euo pipefail

STACK_WITH_DEFAULT="false"
PADDING="0"
UNINSTALL="false"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --stack-with-default)
      STACK_WITH_DEFAULT="true"
      shift
      ;;
    --padding)
      PADDING="${2:-0}"
      shift 2
      ;;
    --uninstall)
      UNINSTALL="true"
      shift
      ;;
    -h|--help)
      echo "Usage: $0 [--stack-with-default] [--padding N] [--uninstall]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
STATUSLINE_SCRIPT="${REPO_ROOT}/statusline/statusline.py"
SETTINGS_PATH="${HOME}/.gemini/antigravity-cli/settings.json"

if [[ ! -f "${STATUSLINE_SCRIPT}" ]]; then
  echo "Error: Statusline script not found: ${STATUSLINE_SCRIPT}" >&2
  exit 1
fi

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Error: python3 (or python) is required but not found in PATH." >&2
  exit 1
fi

mkdir -p "$(dirname "${SETTINGS_PATH}")"

if [[ -f "${SETTINGS_PATH}" ]]; then
  cp -f "${SETTINGS_PATH}" "${SETTINGS_PATH}.bak"
  echo "[Backup] Saved original settings to ${SETTINGS_PATH}.bak"
fi

"${PYTHON_BIN}" - "${SETTINGS_PATH}" "${STATUSLINE_SCRIPT}" "${PYTHON_BIN}" "${STACK_WITH_DEFAULT}" "${PADDING}" "${UNINSTALL}" <<'PYEOF'
import json
import sys
from pathlib import Path

settings_path = Path(sys.argv[1])
script_path = sys.argv[2]
python_bin = sys.argv[3]
stack = sys.argv[4].lower() == "true"
padding = int(sys.argv[5])
uninstall = sys.argv[6].lower() == "true"

if settings_path.exists():
    try:
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        if not isinstance(settings, dict):
            settings = {}
    except Exception:
        settings = {}
else:
    settings = {}

if uninstall:
    settings["statusLine"] = {
        "type": "",
        "command": "",
        "enabled": False,
    }
    print("[Uninstall] Disabled custom statusLine.")
else:
    cmd = f'{python_bin} "{script_path}"'
    settings["statusLine"] = {
        "type": "command",
        "command": cmd,
        "enabled": True,
        "padding": padding,
        "stack_with_default": stack,
    }
    print(f"[Install] Configured statusLine -> {cmd}")

settings_path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"[Done] Updated {settings_path}")
PYEOF
