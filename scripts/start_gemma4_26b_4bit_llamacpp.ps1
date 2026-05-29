# Requires llama.cpp / llama-server installed and available in PATH.
# On Windows, WSL is usually easier for llama.cpp. If using native Windows llama-server.exe, run this from PowerShell.

llama-server `
  -hf unsloth/gemma-4-26B-A4B-it-GGUF:UD-Q4_K_M `
  --host 127.0.0.1 `
  --port 8000
