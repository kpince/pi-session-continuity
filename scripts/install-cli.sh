#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
DEST="${HOME}/.local/bin"
mkdir -p "$DEST"
ln -sfn "$ROOT/bin/pi-recall" "$DEST/pi-recall"
printf 'Installed %s/pi-recall\n' "$DEST"
printf 'Ensure %s is on PATH.\n' "$DEST"
