# Optional helper. Run in PowerShell as needed.
# Codex CLI
powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"

# OpenClaw CLI
npm install -g openclaw@latest
# Then run interactively:
# openclaw onboard --install-daemon

# Hermes Agent
# Official site provides a shell installer. On Windows native, follow Hermes docs.
# If using WSL2, run inside WSL:
# curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
# hermes setup
