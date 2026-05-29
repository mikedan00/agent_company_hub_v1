from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

from .base import AgentResult


@dataclass
class HuggingFaceChatAdapter:
    """Hugging Face Inference Providers / OpenAI-compatible chat adapter.

    Uses the HF Router endpoint by default:
    https://router.huggingface.co/v1/chat/completions
    """

    token: str
    model_id: str
    api_base: str = 'https://router.huggingface.co/v1'
    router_url: str = ''
    timeout_seconds: int = 600
    max_output_chars: int = 20000
    max_tokens: int = 1024
    temperature: float = 0.2
    system_prompt: str = 'You are a precise AI agent working inside Agent Company Hub.'

    kind: str = 'hf'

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

    def _endpoint(self) -> str:
        if self.router_url.strip():
            return self.router_url.strip()
        base = self.api_base.rstrip('/')
        if base.endswith('/chat/completions'):
            return base
        return base + '/chat/completions'

    def run(self, prompt: str, workspace: Path, live: bool) -> AgentResult:
        endpoint = self._endpoint()
        command_preview = f'HF Router POST {endpoint} model={self.model_id}'

        if not live:
            return AgentResult(
                status='dry-run',
                output=(
                    '[hf] dry-run mode: Hugging Face API를 호출하지 않았습니다.\n\n'
                    f'Endpoint: {endpoint}\n'
                    f'Model: {self.model_id}\n\n'
                    f'프롬프트:\n{prompt}'
                ),
                command_preview=command_preview,
            )

        if not self.token.strip():
            return AgentResult(
                status='failed',
                output='',
                error='HF_TOKEN이 설정되어 있지 않습니다. .env 또는 Streamlit Secrets에 HF_TOKEN을 추가하세요.',
                command_preview=command_preview,
            )

        try:
            response = requests.post(
                endpoint,
                headers={
                    'Authorization': f'Bearer {self.token}',
                    'Content-Type': 'application/json',
                },
                json=self._payload(prompt),
                timeout=self.timeout_seconds,
            )
            if response.status_code >= 400:
                return AgentResult(
                    status='failed',
                    output='',
                    error=f'Hugging Face API error {response.status_code}: {response.text[-self.max_output_chars:]}',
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
                error=f'Hugging Face API timeout after {self.timeout_seconds}s',
                command_preview=command_preview,
            )
        except Exception as exc:
            return AgentResult(status='failed', output='', error=str(exc), command_preview=command_preview)
