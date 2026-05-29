#!/usr/bin/env bash
set -euo pipefail

# Requires llama.cpp with llama-server available in PATH.
# macOS: brew install llama.cpp
# Linux/WSL: build/install llama.cpp, then ensure llama-server is in PATH.

llama-server \
  -hf unsloth/gemma-4-26B-A4B-it-GGUF:UD-Q4_K_M \
  --host 127.0.0.1 \
  --port 8000
