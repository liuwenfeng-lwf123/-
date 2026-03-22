#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
TARGET_DIR="${HOME}/.local/share/applications"
TARGET_FILE="${TARGET_DIR}/openclaw-command-center.desktop"
mkdir -p "$TARGET_DIR"
cat > "$TARGET_FILE" <<DESKTOP
[Desktop Entry]
Type=Application
Version=1.0
Name=OpenClaw Command Center
Comment=Desktop command center for OpenClaw chat and control
Exec=${ROOT}/run-command-center.sh
Path=${ROOT}
Terminal=false
Categories=Development;Utility;
DESKTOP
chmod +x "$TARGET_FILE"
printf 'Installed desktop entry: %s\n' "$TARGET_FILE"
