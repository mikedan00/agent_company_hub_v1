#!/usr/bin/env bash
set -euo pipefail

# Codex CLI
curl -fsSL https://chatgpt.com/codex/install.sh | sh

# OpenClaw CLI
npm install -g openclaw@latest
# openclaw onboard --install-daemon

# Hermes Agent
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
# hermes setup
