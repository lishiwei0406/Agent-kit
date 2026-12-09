#!/usr/bin/env bash
# Sync shared skills (repo root skills/) and antigravity-cli skills into ~/.gemini/config/skills
#
# Usage:
#   ./antigravity-cli/scripts/sync_skills.sh
#   ./antigravity-cli/scripts/sync_skills.sh --symlink
#   ./antigravity-cli/scripts/sync_skills.sh --dry-run

set -euo pipefail

DRY_RUN="false"
USE_SYMLINK="false"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN="true"
      shift
      ;;
    --symlink)
      USE_SYMLINK="true"
      shift
      ;;
    -h|--help)
      echo "Usage: $0 [--symlink] [--dry-run]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODULE_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${MODULE_ROOT}/.." && pwd)"
DST_ROOT="${HOME}/.gemini/config/skills"

if [[ "${DRY_RUN}" == "false" ]]; then
  mkdir -p "${DST_ROOT}"
fi

FOUND=0
for src_root in "${REPO_ROOT}/skills" "${MODULE_ROOT}/skills"; do
  [[ -d "${src_root}" ]] || continue
  for dir in "${src_root}"/*; do
    [[ -d "${dir}" && -f "${dir}/SKILL.md" ]] || continue
    FOUND=1
    name="$(basename "${dir}")"
    target="${DST_ROOT}/${name}"

    if [[ "${DRY_RUN}" == "true" ]]; then
      if [[ "${USE_SYMLINK}" == "true" ]]; then
        echo "[DryRun] Would symlink ${dir} -> ${target}"
      else
        echo "[DryRun] Would copy ${dir} -> ${target}"
      fi
      continue
    fi

    rm -rf "${target}"
    if [[ "${USE_SYMLINK}" == "true" ]]; then
      ln -s "${dir}" "${target}"
      echo "[Linked] ${name} -> ${target}"
    else
      cp -r "${dir}" "${target}"
      echo "[Synced] ${name} -> ${target}"
    fi
  done
done

if [[ "${FOUND}" -eq 0 ]]; then
  echo "No skills with SKILL.md found."
fi
