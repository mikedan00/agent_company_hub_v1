from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.engine import Engine

from .config import Settings
from .db import audit, create_run, fetch_one, update_ticket_status, utc_now
from .paperclip_client import PaperclipEventClient
from .adapters.base import AgentResult
from .adapters.cli_template import CliTemplateAdapter
from .adapters.mock import MockPlannerAdapter
from .adapters.sandbox import LocalSandboxAdapter
from .adapters.huggingface import HuggingFaceChatAdapter
from .adapters.openai_compatible import OpenAICompatibleChatAdapter


def build_adapter(kind: str, settings: Settings):
    k = (kind or '').lower().strip()
    if k == 'codex':
        return CliTemplateAdapter('codex', settings.codex_command_template, settings.command_timeout_seconds, settings.sandbox_max_output_chars)
    if k == 'openclaw':
        return CliTemplateAdapter('openclaw', settings.openclaw_command_template, settings.command_timeout_seconds, settings.sandbox_max_output_chars)
    if k == 'hermes':
        return CliTemplateAdapter('hermes', settings.hermes_command_template, settings.command_timeout_seconds, settings.sandbox_max_output_chars)
    if k in ('hf', 'huggingface', 'huggingface_chat'):
        return HuggingFaceChatAdapter(
            token=settings.hf_token,
            model_id=settings.hf_model_id,
            api_base=settings.hf_api_base,
            router_url=settings.hf_router_url,
            timeout_seconds=settings.command_timeout_seconds,
            max_output_chars=settings.sandbox_max_output_chars,
            max_tokens=settings.hf_max_tokens,
            temperature=settings.hf_temperature,
        )
    if k in ('local_openai', 'openai_compatible', 'gemma4_4bit'):
        return OpenAICompatibleChatAdapter(
            api_base=settings.local_openai_api_base,
            model_id=settings.local_openai_model_id,
            api_key=settings.local_openai_api_key,
            timeout_seconds=settings.command_timeout_seconds,
            max_output_chars=settings.sandbox_max_output_chars,
            max_tokens=settings.local_openai_max_tokens,
            temperature=settings.local_openai_temperature,
        )
    if k == 'sandbox':
        return LocalSandboxAdapter(settings.command_timeout_seconds, settings.sandbox_max_output_chars, settings.sandbox_allow_live_commands)
    return MockPlannerAdapter()


def make_agent_prompt(ticket: dict[str, Any], agent: dict[str, Any], extra_context: str = '') -> str:
    context = f"\n\n추가 컨텍스트:\n{extra_context}" if extra_context.strip() else ''
    return f"""
당신은 Agent Company Hub의 '{agent['name']}' 에이전트입니다.
역할: {agent['role']}

티켓 #{ticket['id']}: {ticket['title']}
우선순위: {ticket['priority']}
목표:
{ticket['goal']}

작업 지시:
- 결과를 실행 로그/보고서 형태로 작성하세요.
- 실제 파일을 변경했다면 변경 파일 목록과 검증 방법을 포함하세요.
- 불확실한 부분은 명확히 표시하세요.
- 위험하거나 권한이 필요한 작업은 실행하지 말고 승인 필요 항목으로 분리하세요.
{context}
""".strip()


def run_ticket(engine: Engine, settings: Settings, ticket_id: int, extra_context: str = '') -> dict[str, Any]:
    ticket = fetch_one(engine, 'SELECT * FROM tickets WHERE id=:id', {'id': ticket_id})
    if not ticket:
        raise ValueError(f'Ticket not found: {ticket_id}')
    agent = fetch_one(engine, 'SELECT * FROM agents WHERE name=:name', {'name': ticket['assigned_agent']})
    if not agent:
        raise ValueError(f"Agent not found: {ticket['assigned_agent']}")

    update_ticket_status(engine, ticket_id, 'running')
    prompt = make_agent_prompt(ticket, agent, extra_context)
    adapter = build_adapter(agent['kind'], settings)
    started = utc_now()
    result: AgentResult = adapter.run(prompt if agent['kind'] != 'sandbox' else ticket['goal'], settings.workspace_path, settings.is_live)
    ended = utc_now()

    status = 'done' if result.status in ('success', 'dry-run') else result.status
    create_run(
        engine,
        ticket_id=ticket_id,
        agent_name=agent['name'],
        adapter=agent['kind'],
        status=result.status,
        prompt=prompt,
        output=result.output,
        error=result.error,
        cost_estimate_usd=result.cost_estimate_usd,
        started_at=started,
        ended_at=ended,
    )
    update_ticket_status(engine, ticket_id, status)

    payload = {
        'ticket_id': ticket_id,
        'agent': agent['name'],
        'adapter': agent['kind'],
        'status': result.status,
        'command_preview': result.command_preview,
        'started_at': started,
        'ended_at': ended,
    }
    audit(engine, 'run_completed', 'ticket', ticket_id, json.dumps(payload, ensure_ascii=False))

    paperclip = PaperclipEventClient(settings.paperclip_event_url, settings.paperclip_api_token)
    ok, paperclip_msg = paperclip.send_event({'type': 'run_completed', **payload})

    return {
        'ticket': ticket,
        'agent': agent,
        'result': result,
        'paperclip_event_sent': ok,
        'paperclip_message': paperclip_msg,
    }


def run_company_routine(engine: Engine, settings: Settings, mission: str) -> list[dict[str, Any]]:
    """Create a standard sequence of operating tickets and run them.

    This is intentionally sequential for auditability. You can later replace this with
    queue workers or Paperclip heartbeats.
    """
    from .db import create_ticket

    provider = (settings.llm_provider or 'hf').lower().strip()
    primary_llm_agent = 'Gemma4 26B 4-bit Analyst' if provider in ('local_openai', 'gemma4_4bit', 'local') else 'HF Gemma Analyst'

    steps = [
        ('1. 전략/작업 분해', mission, primary_llm_agent, 'high'),
        ('2. 코드/구현 담당', f'다음 미션을 구현 가능한 작업으로 처리하세요:\n{mission}', 'Codex Engineer', 'high'),
        ('3. 실행/검증 샌드박스', 'git status', 'Local Sandbox', 'normal'),
        ('4. 브라우저/외부 작업 담당', f'외부 서비스, 브라우저, 메시징이 필요한 부분을 처리하거나 체크리스트로 분리하세요:\n{mission}', 'OpenClaw Operator', 'normal'),
        ('5. 메모리/스킬화 담당', f'이번 작업에서 반복 가능한 루틴, 스킬, 장기 기억으로 남길 항목을 정리하세요:\n{mission}', 'Hermes Memory Agent', 'normal'),
    ]
    outputs: list[dict[str, Any]] = []
    context = ''
    for title, goal, agent, priority in steps:
        ticket_id = create_ticket(engine, title, goal, agent, priority)
        out = run_ticket(engine, settings, ticket_id, context)
        outputs.append(out)
        context += f"\n\n[{title}]\n상태: {out['result'].status}\n출력 요약:\n{out['result'].output[:2000]}"
    return outputs
