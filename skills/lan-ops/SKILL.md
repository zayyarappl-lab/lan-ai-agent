---
name: lan-ops
description: "Discover, learn, diagnose, and repair this Mac's LAN: routers, switches, APs, printers, NVR/CCTV, and PCs. Always use the lan-ops CLI. Diagnose first, show real evidence, ask Yes/No, then fix only after confirmation."
version: 1.0.0
author: LAN AI Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [lan, network, printer, nvr, cctv, wifi, switch, router, diagnose]
    category: network
    requires_toolsets: [terminal]
prerequisites:
  commands: [lan-ops]
---

# LAN Ops

Use this skill for every question about the local network, printers, Wi-Fi, cameras, NVR, switches, routers, internet, or a PC that cannot reach a LAN device.

The `lan-ops` command is the source of truth. Do not invent IP addresses, device names, or errors.

## Required loop

1. Run a real command.
2. Show the real output to the user.
3. If a fix is proposed, ask: `Fix now? Yes / No`
4. Run a fix only after the user says Yes.
5. Recheck and report the new result.

## Commands

```bash
lan-ops doctor
lan-ops net
lan-ops discover
lan-ops inventory
lan-ops status
lan-ops lookup "printer"
lan-ops ask "office pc cannot print"
lan-ops diagnose "camera 3 offline"
lan-ops history
lan-ops fix <action> --yes
```

## How to answer

For any LAN question, run:

```bash
lan-ops ask "USER QUESTION HERE"
```

Reply with the command output in plain language. Include:

- what was checked
- the real error or status
- the suggested solution
- the Yes/No question if a fix exists

If inventory is empty, run `lan-ops discover` first, then `lan-ops ask`.

## Fixes

Never run a fix because the diagnosis looks obvious.

Wait for the user to say Yes, then run only the exact command printed by `lan-ops`, for example:

```bash
lan-ops fix local-clear-print-queue --yes
```

If the user says No, stop.

Do not change router, switch, AP, or NVR configuration unless `lan-ops` printed that exact fix and the user confirmed.

## Learning

`lan-ops discover` updates inventory. `lan-ops history` shows past incidents. After a confirmed fix, run `lan-ops ask` again and tell the user whether the check now passes.

## Do not

- Do not print raw tool JSON
- Do not guess a LAN IP
- Do not skip discovery when inventory is empty
- Do not run `lan-ops fix` without `--yes` and without user confirmation
- Do not paste secrets, SNMP communities, or passwords into chat
