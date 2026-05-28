from __future__ import annotations

import re
from pathlib import Path

from .base import AgentResult, run_shell_command

DANGEROUS_PATTERNS = [
    r'\brm\s+-rf\b',
    r'\bdel\s+/s\b',
    r'\bformat\b',
    r'\bshutdown\b',
    r'\breboot\b',
    r'\bmkfs\b',
    r'\bdd\s+if=',
    r'\bcurl\b.*\|\s*(sh|bash|powershell)',
    r'\bInvoke-Expression\b',
]

ALLOWED_PREFIXES = (
    'python ', 'python3 ', 'pytest', 'git status', 'git diff', 'git log',
    'dir', 'ls', 'echo', 'type ', 'cat ', 'pip freeze'
)


class LocalSandboxAdapter:
    kind = 'sandbox'

    def __init__(self, timeout_seconds: int = 300, max_output_chars: int = 20000, allow_live_commands: bool = False):
        self.timeout_seconds = timeout_seconds
        self.max_output_chars = max_output_chars
        self.allow_live_commands = allow_live_commands

    def _is_allowed(self, command: str) -> tuple[bool, str]:
        stripped = command.strip()
        if not stripped:
            return False, '빈 명령은 실행할 수 없습니다.'
        for pattern in DANGEROUS_PATTERNS:
            if re.search(pattern, stripped, flags=re.IGNORECASE):
                return False, f'위험 패턴 차단: {pattern}'
        if not stripped.startswith(ALLOWED_PREFIXES):
            return False, '기본 샌드박스는 python/pytest/git status/git diff/ls/dir/echo/cat/type/pip freeze만 허용합니다.'
        return True, ''

    def run(self, prompt: str, workspace: Path, live: bool) -> AgentResult:
        command = prompt.strip()
        allowed, reason = self._is_allowed(command)
        if not allowed:
            return AgentResult(status='blocked', output='', error=reason, command_preview=command)
        if not live or not self.allow_live_commands:
            return AgentResult(
                status='dry-run',
                output=f'[Local Sandbox] dry-run: 명령을 실행하지 않았습니다.\n실행 예정 명령: {command}',
                command_preview=command,
            )
        return run_shell_command(command, workspace, self.timeout_seconds, self.max_output_chars)
