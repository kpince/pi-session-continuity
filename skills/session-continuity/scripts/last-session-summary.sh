#!/usr/bin/env bash
set -euo pipefail

PI_HOME="${PI_HOME:-${HOME}/.pi/agent}"
if [[ -n "${PI_DURABLE_MEMORY_DIR:-}" ]]; then
  MEM_DIR="$PI_DURABLE_MEMORY_DIR"
elif [[ -d "${HOME}/.codex/memories" ]]; then
  MEM_DIR="${HOME}/.codex/memories"
else
  MEM_DIR="${PI_HOME}/memories"
fi
OPS="$MEM_DIR/ops-log.md"
SERVER="$MEM_DIR/server.md"
PROFILE="$MEM_DIR/profile.md"

section() {
  local title="$1" file="$2"
  awk -v title="$title" '
    $0 == title {found=1; print; next}
    found && /^## / {exit}
    found {print}
  ' "$file"
}

latest_section() {
  local file="$1"
  awk '
    /^## / {start=NR}
    {lines[NR]=$0}
    END {
      if (!start) exit 0
      for (i=start; i<=NR; i++) print lines[i]
    }
  ' "$file"
}

printf 'Last-session summary source: %s\n\n' "$MEM_DIR"

if [[ -f "$OPS" ]]; then
  printf 'Most recent ops-log entry:\n'
  latest_section "$OPS" | sed 's/^/  /'
  printf '\n'
else
  printf 'Most recent ops-log entry: not found.\n\n'
fi

if [[ -f "$SERVER" ]]; then
  printf 'Relevant current system status:\n'
  found=0
  for heading in '## Local Memory' '## Current Status' '## Agent Memory / Neo4j'; do
    if section "$heading" "$SERVER" | grep -q .; then
      section "$heading" "$SERVER" | sed 's/^/  /'
      found=1
      break
    fi
  done
  if [[ "$found" -eq 0 ]]; then
    printf '  No recognized current-status section found.\n'
  fi
  printf '\n'
fi

if [[ -f "$PROFILE" ]]; then
  printf 'Current user boundaries/preferences:\n'
  grep -E '^- (Do not touch|Be direct|Check the actual|Keep durable)' "$PROFILE" | sed 's/^/  /' || true
  printf '\n'
fi

if git -C "$MEM_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  printf 'Memory repo state:\n'
  git -C "$MEM_DIR" status --short --branch | sed 's/^/  /'
  last_commit=$(git -C "$MEM_DIR" log -1 --oneline 2>/dev/null || true)
  if [[ -n "$last_commit" ]]; then
    printf '  Last commit: %s\n' "$last_commit"
  fi
fi
