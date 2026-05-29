from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def make_engine(database_url: str) -> Engine:
    if database_url.startswith('sqlite:///'):
        db_path = database_url.replace('sqlite:///', '', 1)
        if db_path and db_path != ':memory:':
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connect_args = {'check_same_thread': False} if database_url.startswith('sqlite') else {}
    return create_engine(database_url, future=True, connect_args=connect_args)


def init_db(engine: Engine) -> None:
    statements = [
        '''
        CREATE TABLE IF NOT EXISTS agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            kind TEXT NOT NULL,
            role TEXT NOT NULL,
            monthly_budget_usd REAL NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
        ''',
        '''
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            goal TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            priority TEXT NOT NULL DEFAULT 'normal',
            assigned_agent TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        ''',
        '''
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            agent_name TEXT NOT NULL,
            adapter TEXT NOT NULL,
            status TEXT NOT NULL,
            prompt TEXT NOT NULL,
            output TEXT,
            error TEXT,
            cost_estimate_usd REAL NOT NULL DEFAULT 0,
            started_at TEXT NOT NULL,
            ended_at TEXT NOT NULL,
            FOREIGN KEY(ticket_id) REFERENCES tickets(id)
        )
        ''',
        '''
        CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            payload TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        ''',
    ]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
        seed_agents(conn)


def seed_agents(conn: Any) -> None:
    rows = conn.execute(text('SELECT COUNT(*) AS n FROM agents')).mappings().first()
    if rows and rows['n']:
        return
    now = utc_now()
    defaults = [
        ('Planner', 'mock', '작업 분해 / 우선순위 / 승인 체크', 5.0, 1, now),
        ('OpenClaw Operator', 'openclaw', '브라우저/메시징/실행형 개인 비서', 20.0, 1, now),
        ('Hermes Memory Agent', 'hermes', '장기 메모리 / 스킬 생성 / 반복 업무', 20.0, 1, now),
        ('Codex Engineer', 'codex', '코드 작성 / 리팩토링 / 테스트 / PR 초안', 30.0, 1, now),
        ('Local Sandbox', 'sandbox', '허용된 로컬 명령 실행 / 로그 수집', 0.0, 1, now),
        ('HF Gemma Analyst', 'hf', 'Hugging Face Router 기반 Gemma 4 26B 분석 / 요약 / 코드 리뷰', 20.0, 1, now),
        ('Gemma4 26B 4-bit Analyst', 'local_openai', '로컬 llama.cpp/vLLM/SGLang/LM Studio의 Gemma 4 26B 4-bit OpenAI-compatible 서버 호출', 0.0, 1, now),
    ]
    conn.execute(
        text('INSERT INTO agents(name, kind, role, monthly_budget_usd, active, created_at) VALUES (:name, :kind, :role, :budget, :active, :created_at)'),
        [
            {'name': n, 'kind': k, 'role': r, 'budget': b, 'active': a, 'created_at': c}
            for n, k, r, b, a, c in defaults
        ],
    )


def fetch_all(engine: Engine, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    with engine.begin() as conn:
        return [dict(r) for r in conn.execute(text(query), params or {}).mappings().all()]


def fetch_one(engine: Engine, query: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    with engine.begin() as conn:
        row = conn.execute(text(query), params or {}).mappings().first()
        return dict(row) if row else None


def execute(engine: Engine, query: str, params: dict[str, Any] | Iterable[dict[str, Any]] | None = None) -> int | None:
    with engine.begin() as conn:
        result = conn.execute(text(query), params or {})
        try:
            return int(result.lastrowid) if result.lastrowid is not None else None
        except Exception:
            return None


def create_ticket(engine: Engine, title: str, goal: str, assigned_agent: str, priority: str = 'normal') -> int:
    now = utc_now()
    with engine.begin() as conn:
        res = conn.execute(
            text('''
                INSERT INTO tickets(title, goal, status, priority, assigned_agent, created_at, updated_at)
                VALUES (:title, :goal, 'queued', :priority, :assigned_agent, :created_at, :updated_at)
            '''),
            {
                'title': title,
                'goal': goal,
                'priority': priority,
                'assigned_agent': assigned_agent,
                'created_at': now,
                'updated_at': now,
            },
        )
        return int(res.lastrowid)


def update_ticket_status(engine: Engine, ticket_id: int, status: str) -> None:
    execute(
        engine,
        'UPDATE tickets SET status=:status, updated_at=:updated_at WHERE id=:id',
        {'status': status, 'updated_at': utc_now(), 'id': ticket_id},
    )


def create_run(engine: Engine, **kwargs: Any) -> int:
    keys = [
        'ticket_id', 'agent_name', 'adapter', 'status', 'prompt', 'output',
        'error', 'cost_estimate_usd', 'started_at', 'ended_at'
    ]
    values = {k: kwargs.get(k) for k in keys}
    with engine.begin() as conn:
        res = conn.execute(
            text('''
                INSERT INTO runs(ticket_id, agent_name, adapter, status, prompt, output, error,
                                 cost_estimate_usd, started_at, ended_at)
                VALUES (:ticket_id, :agent_name, :adapter, :status, :prompt, :output, :error,
                        :cost_estimate_usd, :started_at, :ended_at)
            '''),
            values,
        )
        return int(res.lastrowid)


def audit(engine: Engine, event_type: str, entity_type: str, entity_id: str | int, payload: str) -> None:
    execute(
        engine,
        'INSERT INTO audit_events(event_type, entity_type, entity_id, payload, created_at) VALUES (:event_type, :entity_type, :entity_id, :payload, :created_at)',
        {
            'event_type': event_type,
            'entity_type': entity_type,
            'entity_id': str(entity_id),
            'payload': payload,
            'created_at': utc_now(),
        },
    )
