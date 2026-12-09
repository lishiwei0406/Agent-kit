#!/usr/bin/env bash
# Sync skills from this repository into ~/.gemini/config/skills
#
# Usage:
#   ./scripts/sync_skills.sh
#   ./scripts/sync_skills.sh --symlink
#   ./scripts/sync_skills.sh --dry-run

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
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SRC_ROOT="${REPO_ROOT}/skills"
DST_ROOT="${HOME}/.gemini/config/skills"

if [[ ! -d "${SRC_ROOT}" ]]; then
  echo "Error: Skills directory not found: ${SRC_ROOT}" >&2
  exit 1
fi

if [[ "${DRY_RUN}" == "false" ]]; then
  mkdir -p "${DST_ROOT}"
fi

FOUND=0
for dir in "${SRC_ROOT}"/*; do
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

if [[ "${FOUND}" -eq 0 ]]; then
  echo "No skills with SKILL.md found under ${SRC_ROOT}"
fi
