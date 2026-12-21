#!/bin/bash
# Full bootstrap for the LAN AI Agent on macOS.
# Installs Ollama, models, Open Interpreter, Hermes, Telegram wiring, and LAN Ops.
# Safe to re-run. Never prints or stores the bot token in this repo.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
HOME_DIR="${HOME}"
LAN_HOME="${HOME_DIR}/.lan-ops"
APP_DIR="${LAN_HOME}/app"
BIN_DIR="${HOME_DIR}/.local/bin"
SKILL_DIR="${HOME_DIR}/.hermes/skills/network/lan-ops"
PLIST="${HOME_DIR}/Library/LaunchAgents/ai.lan-ops.learn.plist"
LABEL="ai.lan-ops.learn"
HERMES_ENV="${HOME_DIR}/.hermes/.env"
OI_CONFIG="${HOME_DIR}/.openinterpreter/config.toml"
SKIP_TELEGRAM=0
LAN_OPS_ONLY=0

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

  (no options)     Install the full LAN AI Agent stack
  --lan-ops-only   Install only LAN Ops, skill, and discovery
  --skip-telegram  Install tools but do not ask for a Telegram token
  -h, --help       Show this help

Non-interactive Telegram setup:
  TELEGRAM_BOT_TOKEN=... TELEGRAM_ALLOWED_USERS=123456789 ./install.sh
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --lan-ops-only) LAN_OPS_ONLY=1 ;;
    --skip-telegram) SKIP_TELEGRAM=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1"; usage; exit 2 ;;
  esac
  shift
done

log() { printf '\n== %s ==\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

ensure_path() {
  export PATH="${BIN_DIR}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:${PATH}"
  if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  elif [[ -x /usr/local/bin/brew ]]; then
    eval "$(/usr/local/bin/brew shellenv)"
  fi
  mkdir -p "${BIN_DIR}"
  if ! grep -q '.local/bin' "${HOME_DIR}/.zshrc" 2>/dev/null; then
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> "${HOME_DIR}/.zshrc"
    echo "Added ~/.local/bin to ~/.zshrc"
  fi
}

install_homebrew() {
  if have brew; then
    echo "Homebrew already installed"
    return
  fi
  log "Installing Homebrew"
  NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  ensure_path
}

wait_for_ollama() {
  local i
  for i in $(seq 1 60); do
    if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
      echo "Ollama API is ready"
      return 0
    fi
    sleep 1
  done
  echo "Ollama API did not start on http://127.0.0.1:11434"
  return 1
}

install_ollama() {
  log "Ollama"
  if ! have ollama; then
    install_homebrew
    HOMEBREW_NO_AUTO_UPDATE=1 brew install ollama
  else
    echo "Ollama already installed: $(ollama --version 2>/dev/null || echo present)"
  fi
  if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
    echo "Starting Ollama..."
    if [[ -d /Applications/Ollama.app ]]; then
      open -a Ollama || true
    fi
    if have brew; then
      brew services start ollama >/dev/null 2>&1 || true
    fi
    if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
      nohup ollama serve >/tmp/ollama-serve.log 2>&1 &
    fi
  fi
  wait_for_ollama
}

ensure_models() {
  log "Ollama models"
  if ! ollama list | awk 'NR>1 {print $1}' | grep -x 'qwen2.5:7b' >/dev/null; then
    echo "Pulling qwen2.5:7b (this can take several minutes)..."
    ollama pull qwen2.5:7b
  else
    echo "qwen2.5:7b already present"
  fi

  cat > /tmp/Modelfile.qwen25-16k <<'EOF'
FROM qwen2.5:7b
PARAMETER num_ctx 16384
EOF
  cat > /tmp/Modelfile.qwen25-64k <<'EOF'
FROM qwen2.5:7b
PARAMETER num_ctx 65536
EOF
  ollama create qwen2.5-16k -f /tmp/Modelfile.qwen25-16k >/dev/null
  ollama create qwen2.5-64k -f /tmp/Modelfile.qwen25-64k >/dev/null
  echo "Models ready:"
  ollama list | awk 'NR==1 || /qwen2.5/'
}

configure_openinterpreter() {
  log "Open Interpreter config"
  mkdir -p "${HOME_DIR}/.openinterpreter"
  if [[ ! -f "${OI_CONFIG}" ]] && have i; then
    # Create a default config if the CLI can start once.
    printf '/exit\n' | i >/dev/null 2>&1 || true
  fi
  /usr/bin/python3 - "${OI_CONFIG}" <<'PY'
import pathlib, re, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text() if path.exists() else ""
keys = [
    ("model_provider", '"ollama"'),
    ("model", '"qwen2.5-16k:latest"'),
    ("oss_provider", '"ollama"'),
    ("harness", '"native"'),
]
for key, value in keys:
    pattern = re.compile(r"(?m)^%s\s*=\s*.*$" % re.escape(key))
    line = "%s = %s" % (key, value)
    if pattern.search(text):
        text = pattern.sub(line, text, count=1)
    else:
        text = line + "\n" + text
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(text)
print("Open Interpreter defaults set to local Ollama qwen2.5-16k")
PY
}

install_openinterpreter() {
  log "Open Interpreter"
  if have i && have interpreter; then
    echo "Open Interpreter already installed"
  else
    curl -fsSL https://www.openinterpreter.com/install | sh
    ensure_path
  fi
  if ! have i; then
    echo "Open Interpreter install finished, but 'i' is not on PATH yet."
    echo "Open a new Terminal or run: source ~/.zshrc"
  fi
  configure_openinterpreter
}

install_hermes() {
  log "Hermes Agent"
  if have hermes; then
    echo "Hermes already installed: $(hermes --version 2>/dev/null || echo present)"
  else
    curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash -s -- --non-interactive --skip-browser --skip-computer-use --no-gateway-service
    ensure_path
  fi
  if ! have hermes; then
    echo "Hermes is not on PATH. Run: source ~/.zshrc"
    exit 1
  fi
  hermes pm install --extra telegram || true
}

configure_hermes() {
  log "Hermes config"
  hermes config set model.provider custom
  hermes config set model.base_url http://127.0.0.1:11434/v1
  hermes config set model.default "qwen2.5-64k:latest"
  hermes config set model.context_length 65536
  hermes config set model.ollama_num_ctx 65536
  hermes config set network.force_ipv4 true
  hermes config set tools.tool_search.enabled off
  hermes config set agent.reasoning_effort "" || true

  /usr/bin/python3 - "${HOME_DIR}/.hermes/config.yaml" <<'PY'
import pathlib, re, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text() if path.exists() else ""
if re.search(r"(?m)^agent:\s*$", text):
    if re.search(r"(?m)^\s+reasoning_effort:", text):
        text = re.sub(r"(?m)^(\s+reasoning_effort:\s*).*$", r'\1""', text, count=1)
    else:
        text = re.sub(r"(?m)^agent:\s*$", 'agent:\n  reasoning_effort: ""', text, count=1)
else:
    text += '\nagent:\n  reasoning_effort: ""\n'
if "platforms:" in text and "telegram:" in text:
    text = re.sub(r"(?m)^(\s+telegram:\s*\n\s+enabled:\s*)\S+", r"\1true", text, count=1)
path.write_text(text)
print("Hermes reasoning disabled and Telegram left enabled")
PY
}

env_has_telegram() {
  [[ -f "${HERMES_ENV}" ]] || return 1
  grep -q '^TELEGRAM_BOT_TOKEN=.\+' "${HERMES_ENV}" || return 1
  grep -q '^TELEGRAM_ALLOWED_USERS=[0-9]\+' "${HERMES_ENV}" || return 1
}

write_telegram_env() {
  local token="$1"
  local user_id="$2"
  mkdir -p "${HOME_DIR}/.hermes"
  umask 077
  if [[ -f "${HERMES_ENV}" ]]; then
    # Keep unrelated keys, replace Telegram keys only.
    grep -vE '^(TELEGRAM_BOT_TOKEN|TELEGRAM_ALLOWED_USERS|HERMES_API_TIMEOUT)=' "${HERMES_ENV}" > "${HERMES_ENV}.tmp" || true
  else
    : > "${HERMES_ENV}.tmp"
  fi
  {
    cat "${HERMES_ENV}.tmp"
    echo "TELEGRAM_BOT_TOKEN=${token}"
    echo "TELEGRAM_ALLOWED_USERS=${user_id}"
    echo "HERMES_API_TIMEOUT=1800"
  } > "${HERMES_ENV}"
  rm -f "${HERMES_ENV}.tmp"
  chmod 600 "${HERMES_ENV}"
  echo "Wrote Telegram settings to ~/.hermes/.env (mode 600)"
}

setup_telegram() {
  log "Telegram"
  if [[ "${SKIP_TELEGRAM}" -eq 1 ]]; then
    echo "Skipping Telegram setup"
    return
  fi
  if env_has_telegram; then
    echo "Telegram secrets already present in ~/.hermes/.env"
    chmod 600 "${HERMES_ENV}"
    return
  fi

  local token="${TELEGRAM_BOT_TOKEN:-}"
  local user_id="${TELEGRAM_ALLOWED_USERS:-}"

  if [[ -z "${token}" || -z "${user_id}" ]]; then
    if [[ ! -t 0 ]]; then
      echo "Telegram secrets are missing."
      echo "Create a bot with @BotFather, get your numeric ID from @userinfobot, then rerun:"
      echo "  TELEGRAM_BOT_TOKEN=... TELEGRAM_ALLOWED_USERS=... ./install.sh"
      exit 1
    fi
    echo "Create a NEW bot for this Mac:"
    echo "  1. Telegram -> @BotFather -> /newbot"
    echo "  2. Telegram -> @userinfobot and copy the numeric user ID"
    echo "Do not reuse a token that is already running on another Mac."
    printf "Paste bot token: "
    read -rs token
    echo
    printf "Paste numeric Telegram user ID: "
    read -r user_id
  fi

  if [[ ! "${user_id}" =~ ^[0-9]+$ ]]; then
    echo "Telegram user ID must be numeric."
    exit 1
  fi
  if [[ ! "${token}" =~ ^[0-9]+:[A-Za-z0-9_-]+$ ]]; then
    echo "Bot token format looks invalid."
    exit 1
  fi
  write_telegram_env "${token}" "${user_id}"
}

start_gateway() {
  log "Hermes gateway"
  if [[ "${SKIP_TELEGRAM}" -eq 1 ]] && ! env_has_telegram; then
    echo "Gateway not started because Telegram secrets are missing"
    return
  fi
  hermes gateway install --force --start-now --start-on-login
  sleep 3
  if ! hermes gateway status 2>/dev/null | grep 'supervised by launchd' >/dev/null; then
    echo "Gateway not running yet, starting it..."
    hermes gateway start || true
    sleep 3
  fi
  hermes gateway status || true
}

install_lan_ops() {
  log "LAN Ops"
  mkdir -p "${APP_DIR}" "${BIN_DIR}" "${LAN_HOME}/snapshots" "${HOME_DIR}/Library/LaunchAgents"

  cp "${ROOT}/lan-ops/lan_ops.py" "${APP_DIR}/lan_ops.py"
  cp "${ROOT}/lan-ops/config.example.json" "${APP_DIR}/config.example.json"
  rm -rf "${APP_DIR}/playbooks" "${APP_DIR}/knowledge"
  cp -R "${ROOT}/lan-ops/playbooks" "${APP_DIR}/playbooks"
  cp -R "${ROOT}/lan-ops/knowledge" "${APP_DIR}/knowledge"
  chmod 755 "${APP_DIR}/lan_ops.py"

  if [[ ! -f "${LAN_HOME}/config.json" ]]; then
    cp "${ROOT}/lan-ops/config.example.json" "${LAN_HOME}/config.json"
    echo "Wrote ${LAN_HOME}/config.json"
  fi

  cat > "${BIN_DIR}/lan-ops" <<EOF
#!/bin/bash
set -euo pipefail
export LAN_OPS_HOME="${LAN_HOME}"
export LAN_OPS_APP="${APP_DIR}"
exec /usr/bin/python3 "${APP_DIR}/lan_ops.py" "\$@"
EOF
  chmod 755 "${BIN_DIR}/lan-ops"

  if have brew && ! have nmap; then
    echo "Installing nmap..."
    HOMEBREW_NO_AUTO_UPDATE=1 brew install nmap || echo "nmap install skipped"
  fi

  if [[ -d "${HOME_DIR}/.hermes" ]]; then
    mkdir -p "${SKILL_DIR}"
    cp "${ROOT}/skills/lan-ops/SKILL.md" "${SKILL_DIR}/SKILL.md"
    echo "Installed Hermes skill: ${SKILL_DIR}/SKILL.md"
  fi

  /usr/bin/python3 -m py_compile "${APP_DIR}/lan_ops.py"
  "${BIN_DIR}/lan-ops" doctor
  echo "Running first LAN discovery (read-only)..."
  "${BIN_DIR}/lan-ops" discover

  cat > "${PLIST}" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>${LABEL}</string>
  <key>ProgramArguments</key>
  <array>
    <string>${BIN_DIR}/lan-ops</string>
    <string>learn-cycle</string>
  </array>
  <key>StartInterval</key>
  <integer>1800</integer>
  <key>RunAtLoad</key>
  <true/>
  <key>StandardOutPath</key>
  <string>${LAN_HOME}/learn.log</string>
  <key>StandardErrorPath</key>
  <string>${LAN_HOME}/learn.log</string>
</dict>
</plist>
EOF

  launchctl bootout "gui/$(id -u)/${LABEL}" >/dev/null 2>&1 || true
  launchctl bootstrap "gui/$(id -u)" "${PLIST}"
  launchctl enable "gui/$(id -u)/${LABEL}" >/dev/null 2>&1 || true
  echo "Installed learn service: ${PLIST}"
}

verify_stack() {
  log "Verification"
  local fail=0
  have ollama || { echo "MISSING ollama"; fail=1; }
  have hermes || { echo "MISSING hermes"; fail=1; }
  have lan-ops || have "${BIN_DIR}/lan-ops" || { echo "MISSING lan-ops"; fail=1; }
  curl -fsS http://127.0.0.1:11434/api/tags >/dev/null || { echo "Ollama API not reachable"; fail=1; }
  ollama list | grep 'qwen2.5-64k' >/dev/null || { echo "MISSING qwen2.5-64k"; fail=1; }
  "${BIN_DIR}/lan-ops" doctor || fail=1
  if have hermes; then
    hermes config get model.default || true
    hermes config get tools.tool_search.enabled || true
    hermes gateway status || true
  fi
  if [[ "${fail}" -ne 0 ]]; then
    echo "Verification found problems. See messages above."
    return 1
  fi
  echo "Verification passed"
}

echo "== LAN AI Agent install =="
echo "project: ${ROOT}"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This installer is for macOS."
  exit 1
fi

if [[ "$(uname -m)" != "arm64" ]]; then
  echo "Warning: this project was built for Apple Silicon arm64. Continuing anyway."
fi

ensure_path

if [[ "${LAN_OPS_ONLY}" -eq 1 ]]; then
  install_lan_ops
  echo
  echo "LAN Ops install complete."
  exit 0
fi

install_ollama
ensure_models
install_openinterpreter
install_hermes
configure_hermes
setup_telegram
install_lan_ops
start_gateway
verify_stack

echo
echo "Install complete."
echo "On this Mac:"
echo "  lan-ops inventory"
echo "  lan-ops ask \"what is on my LAN\""
echo "On Telegram: open your bot, send /new, then ask a LAN question."
echo "Keep this Mac on, logged in, and running Ollama."
