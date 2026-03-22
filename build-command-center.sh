#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p dist
python3 -m py_compile launcher.py openclaw_center/launcher.py openclaw_center/backend/cli.py openclaw_center/backend/store.py openclaw_center/backend/service.py openclaw_center/backend/server.py openclaw_center/ui/app.py
python3 -m zipapp openclaw_center -m 'openclaw_center.launcher:main' -o dist/openclaw-command-center.pyz
printf 'Built %s\n' "$(pwd)/dist/openclaw-command-center.pyz"
