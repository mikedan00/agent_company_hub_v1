from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .base import AgentResult, quote_prompt, run_shell_command


@dataclass
class CliTemplateAdapter:
    kind: str
    command_template: str
    timeout_seconds: int = 600
    max_output_chars: int = 20000

    def render_command(self, prompt: str) -> str:
        return self.command_template.replace('{prompt}', quote_prompt(prompt))

    def run(self, prompt: str, workspace: Path, live: bool) -> AgentResult:
        command = self.render_command(prompt)
        if not live:
            return AgentResult(
                status='dry-run',
                output=(
                    f'[{self.kind}] dry-run mode: 외부 에이전트를 실행하지 않았습니다.\n\n'
                    f'실행 예정 명령:\n{command}\n\n'
                    f'프롬프트:\n{prompt}'
                ),
                command_preview=command,
            )
        return run_shell_command(command, workspace, self.timeout_seconds, self.max_output_chars)
