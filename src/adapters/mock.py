from __future__ import annotations

from pathlib import Path
from textwrap import dedent

from .base import AgentResult


class MockPlannerAdapter:
    kind = 'mock'

    def run(self, prompt: str, workspace: Path, live: bool) -> AgentResult:
        plan = dedent(f'''
        [Planner] 실행 계획 초안

        1. 목표를 티켓 단위로 분해합니다.
        2. 위험도가 낮은 작업은 Codex Engineer 또는 Local Sandbox에 배정합니다.
        3. 브라우저/메시징/외부 서비스 작업은 OpenClaw Operator에 배정합니다.
        4. 반복 업무/장기 기억/스킬화 대상은 Hermes Memory Agent에 배정합니다.
        5. 모든 실행 결과는 DB runs/audit_events에 저장합니다.

        원본 요청:
        {prompt}
        ''').strip()
        return AgentResult(status='success', output=plan, cost_estimate_usd=0.0)
