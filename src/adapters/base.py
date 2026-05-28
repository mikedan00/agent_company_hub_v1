from __future__ import annotations

import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass
class AgentResult:
    status: str
    output: str
    error: str = ''
    cost_estimate_usd: float = 0.0
    command_preview: str = ''


class AgentAdapter(Protocol):
    kind: str

    def run(self, prompt: str, workspace: Path, live: bool) -> AgentResult:
        ...


def quote_prompt(prompt: str) -> str:
    # Safe for shell=True command templates on Windows/macOS/Linux.
    # shlex.quote is POSIX-centric but still prevents breaking the template in common shells.
    return shlex.quote(prompt)


def run_shell_command(command: str, workspace: Path, timeout_seconds: int, max_output_chars: int = 20000) -> AgentResult:
    try:
        proc = subprocess.run(
            command,
            cwd=str(workspace),
            shell=True,
            text=True,
            capture_output=True,
            timeout=timeout_seconds,
        )
        stdout = (proc.stdout or '')[-max_output_chars:]
        stderr = (proc.stderr or '')[-max_output_chars:]
        status = 'success' if proc.returncode == 0 else 'failed'
        return AgentResult(status=status, output=stdout, error=stderr, command_preview=command)
    except subprocess.TimeoutExpired as exc:
        return AgentResult(status='timeout', output=exc.stdout or '', error=f'Timeout after {timeout_seconds}s', command_preview=command)
    except Exception as exc:
        return AgentResult(status='failed', output='', error=str(exc), command_preview=command)
