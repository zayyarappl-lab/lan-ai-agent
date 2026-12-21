#!/bin/bash
# Remove LAN Ops from this Mac. Does not uninstall Ollama, Hermes, or Telegram secrets.
set -euo pipefail

LABEL="ai.lan-ops.learn"
PLIST="${HOME}/Library/LaunchAgents/ai.lan-ops.learn.plist"

echo "== LAN Ops uninstall =="

launchctl bootout "gui/$(id -u)/${LABEL}" >/dev/null 2>&1 || true
rm -f "${PLIST}"
rm -f "${HOME}/.local/bin/lan-ops"
rm -rf "${HOME}/.hermes/skills/network/lan-ops"
rm -rf "${HOME}/.lan-ops"

if command -v hermes >/dev/null 2>&1; then
  hermes gateway restart >/dev/null 2>&1 || true
fi

echo "LAN Ops removed."
echo "Ollama, Hermes, Open Interpreter, and ~/.hermes/.env were left in place."
