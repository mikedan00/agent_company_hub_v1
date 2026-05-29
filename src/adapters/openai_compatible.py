from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

from .base import AgentResult


@dataclass
class OpenAICompatibleChatAdapter:
    """OpenAI-compatible chat adapter for local servers and hosted gateways.

    Typical local Gemma 4 26B 4-bit usage:
      llama-server -hf unsloth/gemma-4-26B-A4B-it-GGUF:UD-Q4_K_M --host 127.0.0.1 --port 8000
      base_url = http://127.0.0.1:8000/v1

    The adapter also works with vLLM/SGLang/Ollama-compatible OpenAI endpoints when
    they expose /v1/chat/completions.
    """

    api_base: str = 'http://127.0.0.1:8000/v1'
    model_id: str = 'unsloth/gemma-4-26B-A4B-it-GGUF'
    api_key: str = ''
    timeout_seconds: int = 600
    max_output_chars: int = 20000
    max_tokens: int = 2048
    temperature: float = 0.2
    system_prompt: str = 'You are a precise AI agent working inside Agent Company Hub.'

    kind: str = 'local_openai'

    def _payload(self, prompt: str) -> dict[str, Any]:
        return {
            'model': self.model_id,
            'messages': [
                {'role': 'system', 'content': self.system_prompt},
                {'role': 'user', 'content': prompt},
            ],
            'max_tokens': self.max_tokens,
            'temperature': self.temperature,
        }

    def run(self, prompt: str, workspace: Path, live: bool) -> AgentResult:
        endpoint = self.api_base.rstrip('/') + '/chat/completions'
        command_preview = f'OpenAI-compatible POST {endpoint} model={self.model_id}'

        if not live:
            return AgentResult(
                status='dry-run',
                output=(
                    '[local_openai] dry-run mode: 로컬/외부 OpenAI-compatible API를 호출하지 않았습니다.\n\n'
                    f'Endpoint: {endpoint}\n'
                    f'Model: {self.model_id}\n\n'
                    '로컬 Gemma 4 26B 4-bit 예시:\n'
                    'llama-server -hf unsloth/gemma-4-26B-A4B-it-GGUF:UD-Q4_K_M --host 127.0.0.1 --port 8000\n\n'
                    f'프롬프트:\n{prompt}'
                ),
                command_preview=command_preview,
            )

        headers = {'Content-Type': 'application/json'}
        if self.api_key.strip():
            headers['Authorization'] = f'Bearer {self.api_key.strip()}'

        try:
            response = requests.post(
                endpoint,
                headers=headers,
                json=self._payload(prompt),
                timeout=self.timeout_seconds,
            )
            if response.status_code >= 400:
                return AgentResult(
                    status='failed',
                    output='',
                    error=f'OpenAI-compatible API error {response.status_code}: {response.text[-self.max_output_chars:]}',
                    command_preview=command_preview,
                )

            data = response.json()
            message = data.get('choices', [{}])[0].get('message', {})
            content = message.get('content', '')
            if isinstance(content, list):
                content = '\n'.join(str(x) for x in content)
            if not content:
                content = str(data)
            return AgentResult(
                status='success',
                output=str(content)[-self.max_output_chars:],
                command_preview=command_preview,
            )
        except requests.Timeout:
            return AgentResult(
                status='timeout',
                output='',
                error=f'OpenAI-compatible API timeout after {self.timeout_seconds}s',
                command_preview=command_preview,
            )
        except Exception as exc:
            return AgentResult(status='failed', output='', error=str(exc), command_preview=command_preview)
