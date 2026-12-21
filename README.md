# LAN AI Agent

Local AI assistant for a Mac on your LAN.

You talk to it from Telegram. It uses a local Ollama model, learns the devices on your network, answers with live evidence, suggests a fix, and changes anything only after you say **Yes**.

This repository is safe to publish. Secrets stay on each Mac and are never stored in git.

## What you get

```text
Phone Telegram
    -> Hermes Agent (always on, starts at login)
        -> local Ollama
            -> lan-ops
                -> discover LAN
                -> answer from inventory
                -> diagnose with real checks
                -> ask Yes / No
                -> run only the confirmed fix
```

| Piece | Role |
|---|---|
| Ollama | Local model server |
| Hermes Agent | Telegram remote agent |
| Telegram bot | Phone chat, locked to your user ID |
| `lan-ops` | LAN discovery, inventory, diagnosis, approval-gated fixes |
| Open Interpreter (`i`) | Optional local Terminal agent |

Open Interpreter is not the Telegram inbox. Telegram talks to Hermes.

The LAN loop is:

```text
discover devices
  -> store inventory
    -> collect live status
      -> answer from evidence
        -> suggest a solution
          -> ask Yes / No
            -> run only the confirmed fix
              -> recheck and remember
```

## Requirements

- Mac, Apple Silicon recommended
- 16 GB RAM or more
- macOS with Terminal
- Internet for the first install and model download
- Telegram on your phone
- The Mac must stay on, logged in, on the LAN, and running Ollama

Homebrew is recommended.

## Repository layout

```text
README.md                 this guide
install.sh                installs the full stack on the current Mac
uninstall.sh              removes LAN Ops from the current Mac
lan-ops/                  discovery, diagnosis, playbooks
skills/lan-ops/SKILL.md   Hermes skill
.gitignore                keeps secrets and runtime data out of git
```

Do **not** commit:

- `~/.hermes/.env`
- Telegram bot tokens
- SNMP communities if they are private
- `~/.lan-ops/` runtime inventory

## Quick start

On a new Mac, clone this repo and run one installer:

```bash
git clone https://github.com/zayyarappl-lab/lan-ai-agent.git
cd lan-ai-agent
chmod +x install.sh uninstall.sh
./install.sh
```

`./install.sh` installs:

- Homebrew if missing
- Ollama
- `qwen2.5:7b`, `qwen2.5-16k`, and `qwen2.5-64k`
- Open Interpreter
- Hermes Agent and Telegram support
- LAN Ops, discovery, and the 30-minute learn job
- Hermes gateway, start at login

It will ask for:

- a **new** Telegram bot token from `@BotFather`
- your numeric Telegram user ID from `@userinfobot`

Create that bot on the phone before or during install. One bot token per Mac.

Non-interactive install:

```bash
TELEGRAM_BOT_TOKEN=PASTE_NEW_BOT_TOKEN TELEGRAM_ALLOWED_USERS=PASTE_NUMERIC_USER_ID ./install.sh
```

Then verify with section 11. The manual steps below are the same setup, if you prefer to do it by hand.

## 1. Install Ollama

Install from [https://ollama.com](https://ollama.com) or:

```bash
brew install ollama
```

Open the Ollama app once, then:

```bash
ollama --version
curl -sS http://127.0.0.1:11434/api/tags
```

The API must return JSON starting with `{"models":`.

Pull the base model and create the two context variants:

```bash
ollama pull qwen2.5:7b

cat > /tmp/Modelfile.qwen25-16k <<'EOF'
FROM qwen2.5:7b
PARAMETER num_ctx 16384
EOF
ollama create qwen2.5-16k -f /tmp/Modelfile.qwen25-16k

cat > /tmp/Modelfile.qwen25-64k <<'EOF'
FROM qwen2.5:7b
PARAMETER num_ctx 65536
EOF
ollama create qwen2.5-64k -f /tmp/Modelfile.qwen25-64k
```

Check:

```bash
ollama list
ollama show qwen2.5-16k --parameters
ollama show qwen2.5-64k --parameters
```

Expected:

- `qwen2.5-16k` has `num_ctx 16384`
- `qwen2.5-64k` has `num_ctx 65536`

Why these models:

- Plain `qwen2.5:7b` often loads at 4096 context and breaks Open Interpreter
- Hermes needs a window of at least 64,000 tokens
- Open Interpreter uses `qwen2.5-16k`
- Hermes uses `qwen2.5-64k`

Do not use a cloud model such as `deepseek-v4.1-flash:cloud` for this local setup.

## 2. Install Open Interpreter

```bash
curl -fsSL https://www.openinterpreter.com/install | sh
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
which i
i --version
```

Edit `~/.openinterpreter/config.toml` so the defaults are:

```toml
model_provider = "ollama"
model = "qwen2.5-16k:latest"
oss_provider = "ollama"
harness = "native"
```

If the file does not exist, run `i` once, type `/exit`, then edit it.

Do not leave the hosted default:

```toml
model_provider = "llama"
model = "llama-3.3-70b-instruct"
```

That default fails without `LLAMA_API_KEY`.

Quick check:

```bash
i doctor
i exec -s workspace-write --skip-git-repo-check "Reply with exactly: OLLAMA_OK. Do not run any tools."
i exec -s workspace-write --skip-git-repo-check "Run hostname and reply with only that hostname."
```

## 3. Create a Telegram bot

On the phone:

1. Open `@BotFather`
2. Send `/newbot`
3. Choose a name and a username ending in `bot`
4. Copy the token
5. Open `@userinfobot` and copy your numeric user ID

Rules:

- One bot token per Mac
- Allowlist uses the numeric user ID, never `@username`
- Do not reuse a token that is already running on another Mac
- Do not paste the token into GitHub, issues, or chat logs

## 4. Install Hermes Agent

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash -s -- --non-interactive --skip-browser --skip-computer-use --no-gateway-service
source ~/.zshrc
which hermes
hermes --version
hermes pm install --extra telegram
```

## 5. Configure Hermes

```bash
hermes config set model.provider custom
hermes config set model.base_url http://127.0.0.1:11434/v1
hermes config set model.default "qwen2.5-64k:latest"
hermes config set model.context_length 65536
hermes config set model.ollama_num_ctx 65536
hermes config set network.force_ipv4 true
hermes config set tools.tool_search.enabled off
```

Edit `~/.hermes/config.yaml` and set:

```yaml
agent:
  reasoning_effort: ""
```

Also ensure:

```yaml
platforms:
  telegram:
    enabled: true
```

Check:

```bash
hermes config get model.provider
hermes config get model.base_url
hermes config get model.default
hermes config get model.context_length
hermes config get model.ollama_num_ctx
hermes config get tools.tool_search.enabled
hermes config get network.force_ipv4
```

Expected:

| Key | Value |
|---|---|
| `model.provider` | `custom` |
| `model.base_url` | `http://127.0.0.1:11434/v1` |
| `model.default` | `qwen2.5-64k:latest` |
| `model.context_length` | `65536` |
| `model.ollama_num_ctx` | `65536` |
| `tools.tool_search.enabled` | `off` |
| `network.force_ipv4` | `true` |

Keep `tool_search` off. With it on, this 7B model often prints raw JSON and never runs the command.

Keep `reasoning_effort` empty. `qwen2.5` does not support thinking.

Local test:

```bash
hermes chat --oneshot -Q -q "Run a terminal command to get this Mac's LAN IP. Reply with only the IP address, nothing else."
```

The reply must be the real LAN IP.

## 6. Write Telegram secrets

Create `~/.hermes/.env`:

```bash
TELEGRAM_BOT_TOKEN=PASTE_NEW_BOT_TOKEN
TELEGRAM_ALLOWED_USERS=PASTE_NUMERIC_USER_ID
HERMES_API_TIMEOUT=1800
```

Then:

```bash
chmod 600 ~/.hermes/.env
```

Do not set `TELEGRAM_ALLOWED_USERS=*`.

## 7. Start Hermes

Foreground test:

```bash
hermes gateway
```

On the phone, open the bot and send:

```text
/new
hi
can you check the IP of my mac
```

Expected: a normal greeting, then the real LAN IP. No raw tool JSON.

Stop with `Ctrl+C`, then install the login service:

```bash
hermes gateway install --force --start-now --start-on-login
hermes gateway status
```

Optional: send `/sethome` in the bot after the first successful chat.

## 8. Install LAN Ops

If you already ran `./install.sh`, LAN Ops is installed. To install or refresh only LAN Ops:

```bash
./install.sh --lan-ops-only
source ~/.zshrc
which lan-ops
lan-ops doctor
lan-ops inventory
```

LAN Ops install:

1. Copies LAN Ops to `~/.lan-ops/app`
2. Installs `~/.local/bin/lan-ops`
3. Writes `~/.lan-ops/config.json` if missing
4. Installs `nmap` with Homebrew when possible
5. Copies the Hermes skill to `~/.hermes/skills/network/lan-ops/SKILL.md`
6. Runs a read-only LAN discovery
7. Installs launchd job `ai.lan-ops.learn` to refresh inventory every 30 minutes
8. Restarts Hermes if the gateway is already running

LAN Ops auto-detects the private LAN. It does not assume one subnet. If a VPN is the default route, discovery still uses Wi-Fi or Ethernet.

If macOS asks for Local Network permission, allow Terminal, Cursor, and Hermes.

Optional SNMP: edit `~/.lan-ops/config.json` and set `snmp_community` to the read-only community used on that LAN. Do not commit that file if the community is private.

## 9. Use it

On the Mac:

```bash
lan-ops inventory
lan-ops ask "what is on my LAN"
lan-ops ask "office pc cannot print"
lan-ops history
hermes gateway status
```

On Telegram:

```text
/new
what is on my LAN
is the gateway up
office pc cannot print
camera is offline
wifi is down
no internet
```

The agent must:

1. Run `lan-ops`
2. Show the real evidence
3. Suggest a solution
4. Ask `Fix now? Yes / No`
5. Run a fix only after Yes
6. Recheck

Useful commands:

```bash
lan-ops doctor
lan-ops net
lan-ops discover
lan-ops inventory
lan-ops status
lan-ops lookup printer
lan-ops ask "what is on my LAN"
lan-ops history
lan-ops playbooks
```

Current built-in fixes:

| Action | What it does |
|---|---|
| `local-clear-print-queue` | Clears this Mac print queue |
| `local-restart-cups` | Restarts this Mac print service |
| `local-flush-dns` | Flushes this Mac DNS cache |
| `recheck` | Read-only status refresh |

A fix without `--yes` is refused:

```bash
lan-ops fix local-clear-print-queue
```

After the user says Yes:

```bash
lan-ops fix local-clear-print-queue --yes
```

Router, switch, AP, and NVR config changes are diagnosed and suggested. They are not applied automatically.

## 10. How learning works

`lan-ops discover` finds devices by ping, ARP, ports, web titles, and optional SNMP.

Inventory keeps:

- IP, MAC, hostname, vendor
- role: router, switch, AP, printer, NVR, camera, NAS, PC, or unknown
- open ports
- first seen / last seen
- online / ARP-only / offline

Devices that block ping can still appear with state `arp`.

The 30-minute job refreshes inventory. Questions and suggestions are saved in `~/.lan-ops/incidents.jsonl`.

Learning is automatic. Changes wait for Yes.

## 11. Verification

Run all of these after setup:

```bash
which i interpreter hermes ollama lan-ops
i --version
hermes --version
ollama --version

curl -sS http://127.0.0.1:11434/api/tags
ollama list
ollama show qwen2.5-16k --parameters
ollama show qwen2.5-64k --parameters

i doctor
hermes config get model.provider
hermes config get model.default
hermes config get tools.tool_search.enabled
hermes doctor

hermes chat --oneshot -Q -q "Run a terminal command to get this Mac's LAN IP. Reply with only the IP address, nothing else."

lan-ops doctor
lan-ops net
lan-ops inventory
lan-ops ask "what is on my LAN"
lan-ops ask "no internet"
lan-ops fix local-clear-print-queue

hermes gateway status
launchctl list | grep lan-ops
```

Pass if:

| Check | Pass |
|---|---|
| Open Interpreter default | local Ollama `qwen2.5-16k:latest` |
| Hermes model | `qwen2.5-64k:latest` |
| Hermes tool search | `off` |
| Hermes IP test | real LAN IP |
| `lan-ops doctor` | finds the private LAN |
| `lan-ops inventory` | lists this Mac and usually the gateway |
| fix without `--yes` | refused |
| Gateway | launchd running, Telegram connected |
| Skill | `~/.hermes/skills/network/lan-ops/SKILL.md` exists |

Optional Hermes LAN test:

```bash
hermes chat --oneshot -Q -q "Use lan-ops. Ask: what is on my LAN. Reply with the real inventory summary from the command output."
```

The reply must come from `lan-ops` output.

## 12. Troubleshooting

**`i` asks for `LLAMA_API_KEY`**  
Set Open Interpreter `model_provider = "ollama"`.

**`request exceeds the available context size (4096 tokens)`**  
Use `qwen2.5-16k:latest`, not plain `qwen2.5:7b`.

**Hermes says context is below 64,000**  
Use `qwen2.5-64k:latest` and set both context values to `65536`.

**Telegram shows raw JSON**  
Set `tools.tool_search.enabled off`, restart the gateway, then send `/new`.

**`does not support thinking`**  
Set `agent.reasoning_effort: ""`.

**Bot silent**  
Check Ollama, `hermes gateway status`, `~/.hermes/.env`, the allowlisted user ID, and that this token is not running on another Mac.

**`lan-ops` not found**  
Run `source ~/.zshrc` and confirm `~/.local/bin` is on `PATH`. Re-run `./install.sh`.

**Discovery finds only this Mac**  
Run `lan-ops net`. The interface should be `en0` or another LAN NIC, not `utun`. Allow Local Network permission. Client isolation on guest Wi-Fi can hide other devices. Hosts that block ping may still appear as `arp`.

**Printer / NVR not classified**  
Power the device on, connect it to the same LAN, then run `lan-ops discover`.

**Need logs**

```bash
i doctor
hermes doctor
lan-ops doctor
tail -50 ~/.hermes/logs/gateway.log
tail -50 ~/.hermes/logs/agent.log
tail -50 ~/.lan-ops/learn.log
```

## 13. Uninstall LAN Ops

From the repo folder:

```bash
./uninstall.sh
```

This removes the `lan-ops` CLI, Hermes LAN skill, learn job, and `~/.lan-ops`. It does not uninstall Ollama, Hermes, Open Interpreter, or Telegram secrets.

## 14. Safety

This bot can run commands on the Mac.

- Keep `TELEGRAM_ALLOWED_USERS` limited to the owner
- Do not commit `~/.hermes/.env`
- Do not paste bot tokens into GitHub or shared chat
- If a token leaks, revoke it in `@BotFather` and create a new one
- LAN discovery is read-only
- Fixes require `--yes` after the user confirms
- Do not give the agent router or NVR admin passwords unless you intend confirmed changes later

## 15. GitHub publish checklist

Before the first push:

```bash
git status
git diff
```

Confirm the repo contains only project files:

- `README.md`
- `install.sh`
- `uninstall.sh`
- `.gitignore`
- `lan-ops/`
- `skills/`

Confirm it does **not** contain:

- bot tokens
- `~/.hermes/.env`
- `~/.lan-ops/inventory.json`
- API keys

Each new user or new Mac must create a **new** Telegram bot.

## 16. Notes for a Cursor agent

If a Cursor agent is setting this up on a new Mac:

1. Follow this README top to bottom
2. Ask the user for a new bot token and numeric Telegram user ID
3. Never copy secrets from another machine
4. Never print or commit the bot token
5. Keep Hermes `tool_search` off
6. Use `qwen2.5-16k` for Open Interpreter and `qwen2.5-64k` for Hermes
7. Prefer `./install.sh` for a full automatic setup
8. If Telegram secrets are missing, ask the user and rerun the installer
9. Run **Verification** before stopping
10. LAN discovery is read-only
11. Fixes wait for Yes

## 17. What not to change

- Telegram front door = Hermes
- Open Interpreter default = local Ollama `qwen2.5-16k:latest`
- Hermes default = local Ollama `qwen2.5-64k:latest`
- Hermes provider = `custom`
- `tools.tool_search.enabled = off`
- Gateway starts at login
- LAN questions go through `lan-ops`
- Fixes wait for Yes
