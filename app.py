from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.config import load_settings
from src.db import (
    audit,
    create_ticket,
    execute,
    fetch_all,
    fetch_one,
    init_db,
    make_engine,
    utc_now,
)
from src.orchestrator import run_company_routine, run_ticket

st.set_page_config(page_title='Agent Company Hub', page_icon='📎', layout='wide')

settings = load_settings()
engine = make_engine(settings.database_url)
init_db(engine)

st.title('📎 Agent Company Hub')
st.caption('OpenClaw + Hermes + Codex + Local Sandbox + External DB + Paperclip-style Management UI')

with st.sidebar:
    st.header('Runtime')
    st.write(f'**Mode:** `{settings.run_mode}`')
    st.write(f'**LLM Provider:** `{settings.llm_provider}`')
    st.write(f'**DB:** `{settings.database_url}`')
    st.write(f'**Workspace:** `{settings.workspace_path}`')
    if settings.run_mode != 'live':
        st.info('현재 dry-run 모드입니다. 외부 CLI는 실제 실행하지 않고 명령 미리보기만 저장합니다.')
    else:
        st.warning('live 모드입니다. 로컬 CLI/샌드박스 명령이 실행될 수 있습니다.')
    st.divider()
    st.markdown('**기본 CLI / API 설정**')
    hf_status = 'set' if settings.hf_token else 'missing'
    st.code(
        f'Codex: {settings.codex_command_template}\n'
        f'OpenClaw: {settings.openclaw_command_template}\n'
        f'Hermes: {settings.hermes_command_template}\n'
        f'LLM_PROVIDER: {settings.llm_provider}\n'
        f'HF_MODEL_ID: {settings.hf_model_id}\n'
        f'HF_ROUTER_URL: {settings.hf_router_url or settings.hf_api_base.rstrip("/") + "/chat/completions"}\n'
        f'HF_TOKEN: {hf_status}\n'
        f'LOCAL_OPENAI_API_BASE: {settings.local_openai_api_base}\n'
        f'LOCAL_OPENAI_MODEL_ID: {settings.local_openai_model_id}',
        language='bash'
    )


def df_or_empty(rows):
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def show_kpis():
    c1, c2, c3, c4 = st.columns(4)
    agents = fetch_one(engine, 'SELECT COUNT(*) AS n FROM agents WHERE active=1') or {'n': 0}
    tickets = fetch_one(engine, 'SELECT COUNT(*) AS n FROM tickets') or {'n': 0}
    running = fetch_one(engine, "SELECT COUNT(*) AS n FROM tickets WHERE status='running'") or {'n': 0}
    runs = fetch_one(engine, 'SELECT COUNT(*) AS n FROM runs') or {'n': 0}
    c1.metric('Active Agents', agents['n'])
    c2.metric('Tickets', tickets['n'])
    c3.metric('Running', running['n'])
    c4.metric('Runs', runs['n'])


show_kpis()

tab_dashboard, tab_agents, tab_tickets, tab_routine, tab_runs, tab_settings = st.tabs([
    'Dashboard', 'Agents', 'Tickets', 'Company Routine', 'Runs / Audit', 'Setup Guide'
])

with tab_dashboard:
    st.subheader('운영 현황')
    tickets = fetch_all(engine, 'SELECT status, COUNT(*) AS count FROM tickets GROUP BY status ORDER BY count DESC')
    if tickets:
        fig = px.pie(pd.DataFrame(tickets), names='status', values='count', title='Ticket Status')
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info('아직 생성된 티켓이 없습니다.')

    latest = fetch_all(engine, 'SELECT * FROM tickets ORDER BY id DESC LIMIT 10')
    st.dataframe(df_or_empty(latest), use_container_width=True, hide_index=True)

with tab_agents:
    st.subheader('에이전트 조직도')
    agents = fetch_all(engine, 'SELECT * FROM agents ORDER BY id')
    st.dataframe(df_or_empty(agents), use_container_width=True, hide_index=True)

    with st.expander('새 에이전트 추가'):
        with st.form('add_agent'):
            name = st.text_input('Agent name', placeholder='Research Analyst')
            kind = st.selectbox('Adapter kind', ['mock', 'hf', 'local_openai', 'codex', 'openclaw', 'hermes', 'sandbox'])
            role = st.text_area('Role', placeholder='시장 조사, 리포트 작성, 티켓 요약')
            budget = st.number_input('Monthly budget USD', min_value=0.0, value=5.0, step=1.0)
            submitted = st.form_submit_button('Add agent')
            if submitted:
                if not name.strip() or not role.strip():
                    st.error('name과 role은 필수입니다.')
                else:
                    try:
                        execute(
                            engine,
                            'INSERT INTO agents(name, kind, role, monthly_budget_usd, active, created_at) VALUES (:name, :kind, :role, :budget, 1, :created_at)',
                            {
                                'name': name.strip(),
                                'kind': kind,
                                'role': role.strip(),
                                'budget': budget,
                                'created_at': utc_now(),
                            },
                        )
                        audit(engine, 'agent_created', 'agent', name.strip(), json.dumps({'kind': kind, 'role': role}, ensure_ascii=False))
                        st.success('에이전트를 추가했습니다. 새로고침하면 목록에 표시됩니다.')
                    except Exception as exc:
                        st.error(f'추가 실패: {exc}')

with tab_tickets:
    st.subheader('티켓 생성 및 실행')
    agent_names = [r['name'] for r in fetch_all(engine, 'SELECT name FROM agents WHERE active=1 ORDER BY id')]
    with st.form('new_ticket'):
        title = st.text_input('Title', placeholder='뉴스 수집 에이전트 버그 수정')
        goal = st.text_area('Goal / Prompt', height=180, placeholder='해야 할 일을 구체적으로 적으세요.')
        assigned = st.selectbox('Assigned agent', agent_names or ['Planner'])
        priority = st.selectbox('Priority', ['low', 'normal', 'high', 'urgent'], index=1)
        submitted = st.form_submit_button('Create ticket')
        if submitted:
            if not title.strip() or not goal.strip():
                st.error('Title과 Goal은 필수입니다.')
            else:
                ticket_id = create_ticket(engine, title.strip(), goal.strip(), assigned, priority)
                audit(engine, 'ticket_created', 'ticket', ticket_id, json.dumps({'title': title, 'assigned': assigned}, ensure_ascii=False))
                st.success(f'Ticket #{ticket_id} 생성 완료')

    st.divider()
    tickets = fetch_all(engine, 'SELECT * FROM tickets ORDER BY id DESC LIMIT 50')
    st.dataframe(df_or_empty(tickets), use_container_width=True, hide_index=True)

    if tickets:
        ticket_id = st.number_input('Run ticket ID', min_value=1, value=int(tickets[0]['id']), step=1)
        extra_context = st.text_area('Extra context for this run', height=100)
        if st.button('Run selected ticket', type='primary'):
            try:
                out = run_ticket(engine, settings, int(ticket_id), extra_context)
                st.success(f"실행 완료: {out['result'].status}")
                st.code(out['result'].command_preview or '(no command)', language='bash')
                st.text_area('Output', out['result'].output, height=260)
                if out['result'].error:
                    st.error(out['result'].error)
                if out['paperclip_message']:
                    st.caption(f"Paperclip bridge: {out['paperclip_message']}")
            except Exception as exc:
                st.error(f'실행 실패: {exc}')

with tab_routine:
    st.subheader('회사형 루틴 실행')
    st.markdown('하나의 미션을 Planner → Codex → Local Sandbox → OpenClaw → Hermes 순서로 실행하고 결과를 누적 컨텍스트로 전달합니다.')
    mission = st.text_area('Mission', height=180, placeholder='예: 내 Streamlit 주식 분석 앱에 종목명 입력 기능을 추가하고, 테스트 후 배포 체크리스트까지 작성해줘.')
    if st.button('Run company routine', type='primary'):
        if not mission.strip():
            st.error('Mission을 입력하세요.')
        else:
            try:
                outputs = run_company_routine(engine, settings, mission.strip())
                st.success(f'{len(outputs)}개 단계 실행 완료')
                for idx, item in enumerate(outputs, start=1):
                    with st.expander(f"{idx}. {item['agent']['name']} / {item['result'].status}", expanded=idx == 1):
                        st.code(item['result'].command_preview or '(no command)', language='bash')
                        st.text_area('Output', item['result'].output, height=220, key=f'out_{idx}')
                        if item['result'].error:
                            st.error(item['result'].error)
            except Exception as exc:
                st.error(f'루틴 실행 실패: {exc}')

with tab_runs:
    st.subheader('실행 기록')
    runs = fetch_all(engine, 'SELECT * FROM runs ORDER BY id DESC LIMIT 100')
    st.dataframe(df_or_empty(runs), use_container_width=True, hide_index=True)
    if runs:
        run_id = st.number_input('Run ID 상세보기', min_value=1, value=int(runs[0]['id']), step=1)
        run = fetch_one(engine, 'SELECT * FROM runs WHERE id=:id', {'id': int(run_id)})
        if run:
            st.markdown(f"**Run #{run['id']} / {run['agent_name']} / {run['status']}**")
            st.text_area('Prompt', run['prompt'], height=160)
            st.text_area('Output', run.get('output') or '', height=240)
            if run.get('error'):
                st.error(run['error'])

    st.divider()
    st.subheader('Audit events')
    events = fetch_all(engine, 'SELECT * FROM audit_events ORDER BY id DESC LIMIT 100')
    st.dataframe(df_or_empty(events), use_container_width=True, hide_index=True)

with tab_settings:
    st.subheader('설치 / 실행 가이드')
    st.markdown('''
### 1) 로컬 VS Code 실행
```powershell
cd agent_company_hub
python -m venv .venv
.\\.venv\\Scripts\\activate
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```

### 2) Hugging Face API 사용
`.env` 또는 Streamlit Secrets에 다음 값을 추가합니다.
```env
LLM_PROVIDER=hf
HF_TOKEN=hf_your_token_here
HF_MODEL_ID=google/gemma-4-26B-A4B-it
HF_ROUTER_URL=https://router.huggingface.co/v1/chat/completions
HF_API_BASE=https://router.huggingface.co/v1
HF_MAX_TOKENS=2048
HF_TEMPERATURE=0.2
```

티켓을 만들 때 Assigned agent를 `HF Gemma Analyst`로 선택하면 Hugging Face Router를 호출합니다.

### 2-1) 로컬 Gemma 4 26B 4-bit 사용
`llama.cpp` 서버 또는 LM Studio/vLLM/SGLang의 OpenAI-compatible 서버를 먼저 켭니다.
```bash
llama-server -hf unsloth/gemma-4-26B-A4B-it-GGUF:UD-Q4_K_M --host 127.0.0.1 --port 8000
```
`.env` 또는 Streamlit Secrets에는 다음 값을 둡니다.
```env
LOCAL_OPENAI_API_BASE=http://127.0.0.1:8000/v1
LOCAL_OPENAI_MODEL_ID=unsloth/gemma-4-26B-A4B-it-GGUF
LOCAL_OPENAI_API_KEY=
LOCAL_OPENAI_MAX_TOKENS=2048
LOCAL_OPENAI_TEMPERATURE=0.2
```
티켓을 만들 때 Assigned agent를 `Gemma4 26B 4-bit Analyst`로 선택하면 로컬 4-bit 서버를 호출합니다.

### 3) live 모드 전환
`.env`에서 다음처럼 변경합니다.
```env
RUN_MODE=live
```

### 4) 외부 CLI 설치 후 확인
```bash
codex --version
openclaw --version
hermes --version
```

### 5) 실제 샌드박스 명령 허용
기본값은 안전을 위해 false입니다.
```env
SANDBOX_ALLOW_LIVE_COMMANDS=true
```

### 6) PostgreSQL 사용
```env
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/agent_company
```
이 경우 `pip install psycopg2-binary`가 추가로 필요할 수 있습니다.

### 7) Paperclip 연동
Paperclip 자체를 별도 실행한 뒤, 이벤트 수신용 API 또는 webhook을 노출했다면:
```env
PAPERCLIP_EVENT_URL=http://localhost:3100/api/your-event-endpoint
PAPERCLIP_API_TOKEN=your_token
```
현재 프로젝트는 Paperclip 공개 API 변화에 대비해 느슨한 POST bridge만 제공합니다.
''')
