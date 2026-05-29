# 📎 Agent Company Hub

OpenClaw + Hermes + Codex + Local Sandbox + External DB + Paperclip-style Management UI를 하나로 묶은 **로컬 VS Code / Streamlit용 에이전트 운영 허브**입니다.

이 프로젝트는 실제 Paperclip 서버를 복제하지 않습니다. 대신 Paperclip이 지향하는 방식인 **조직도, 예산, 티켓, 실행 로그, 감사 이벤트, 에이전트 heartbeat/event bridge**를 Python/Streamlit으로 구현한 “Paperclip Lite” 구조입니다. 실제 Paperclip은 별도 Node/React 앱으로 실행하고, 이 프로젝트는 필요 시 `PAPERCLIP_EVENT_URL`로 이벤트를 POST합니다.

## 구조

```text
agent_company_hub/
  app.py                         # Streamlit 관리 UI
  .env.example                   # 실행 설정
  requirements.txt
  docker-compose.yml             # 선택: Postgres
  src/
    config.py                    # 환경설정
    db.py                        # SQLite/Postgres DB 레이어
    orchestrator.py              # 티켓 실행 / 회사형 루틴
    paperclip_client.py          # Paperclip 이벤트 브리지
    adapters/
      base.py
      cli_template.py            # Codex/OpenClaw/Hermes CLI 템플릿 실행
      huggingface.py             # Hugging Face Router chat adapter
      openai_compatible.py       # 로컬 Gemma 4 26B 4-bit / OpenAI-compatible adapter
      mock.py                    # Planner dry-run 에이전트
      sandbox.py                 # 로컬 명령 샌드박스
  scripts/
    run_dev.ps1                  # Windows 실행
    run_dev.sh                   # Linux/macOS/WSL 실행
    install_agents_windows.ps1
    install_agents_linux_macos.sh
  data/
  workspace/
```

## 핵심 기능

- 에이전트 조직도: Planner, OpenClaw Operator, Hermes Memory Agent, Codex Engineer, Local Sandbox, HF Gemma Analyst, Gemma4 26B 4-bit Analyst
- 티켓 생성/배정/실행
- 회사형 루틴: Gemma4 26B 4-bit Analyst → Codex → Local Sandbox → OpenClaw → Hermes 순차 실행
- dry-run 기본값: 외부 CLI를 실제 실행하지 않고 실행 예정 명령과 프롬프트를 DB에 저장
- live 모드: Codex/OpenClaw/Hermes 로컬 CLI 호출
- SQLite 기본 DB, PostgreSQL 전환 가능
- 실행 로그와 감사 이벤트 저장
- Paperclip-compatible event bridge

## 1. Windows / VS Code 실행

PowerShell에서:

```powershell
cd agent_company_hub
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```

또는:

```powershell
cd agent_company_hub
.\scripts\run_dev.ps1
```

PowerShell 실행 정책 오류가 나면:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## 2. Linux / macOS / WSL 실행

```bash
cd agent_company_hub
./scripts/run_dev.sh
```

## 3. 외부 에이전트 CLI 설치

### Codex CLI

Windows:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
```

macOS/Linux:

```bash
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

또는 npm:

```bash
npm install -g @openai/codex
```

로그인/인증:

```bash
codex
```

비대화형 실행 테스트:

```bash
codex exec --sandbox read-only --skip-git-repo-check "현재 폴더 구조를 요약해줘"
```

### OpenClaw

```bash
npm install -g openclaw@latest
openclaw onboard --install-daemon
openclaw gateway status
openclaw agent --message "Ship checklist" --thinking high
```

### Hermes Agent

macOS/Linux/WSL:

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
hermes setup
hermes
```

Hermes는 설치 방식, Gateway, CLI 모드에 따라 비대화형 호출법이 달라질 수 있습니다. `.env`의 `HERMES_COMMAND_TEMPLATE`을 본인 환경에 맞게 교체하세요.

## 4. dry-run과 live 모드

기본값은 안전한 dry-run입니다.

```env
RUN_MODE=dry-run
```

실제 Codex/OpenClaw/Hermes CLI를 호출하려면:

```env
RUN_MODE=live
```

샌드박스 명령까지 실제 실행하려면 추가로:

```env
SANDBOX_ALLOW_LIVE_COMMANDS=true
```

## 5. 명령 템플릿 조정

`.env`에서 `{prompt}` 자리에 티켓 프롬프트가 삽입됩니다.

```env
CODEX_COMMAND_TEMPLATE=codex exec --sandbox workspace-write --skip-git-repo-check {prompt}
OPENCLAW_COMMAND_TEMPLATE=openclaw agent --message {prompt} --thinking high
HERMES_COMMAND_TEMPLATE=hermes {prompt}
```

Codex는 자동화용으로 `codex exec`가 가장 적합합니다. OpenClaw는 `openclaw agent --message ...` 형태를 기본값으로 넣었습니다. Hermes는 본인 설치/게이트웨이 방식에 맞게 템플릿을 바꾸세요.

## 6. Gemma 4 26B 4-bit 사용

이 프로젝트는 두 가지 Gemma 4 경로를 지원합니다.

### A. HF Router / Inference Provider 방식

Streamlit Cloud 같은 배포 환경에서는 로컬 4-bit 모델을 직접 띄우기 어렵기 때문에 HF Router를 사용합니다. `.env` 또는 Streamlit Secrets에 다음 값을 넣습니다.

```env
LLM_PROVIDER=hf
HF_TOKEN=hf_your_token_here
HF_MODEL_ID=google/gemma-4-26B-A4B-it
HF_ROUTER_URL=https://router.huggingface.co/v1/chat/completions
HF_API_BASE=https://router.huggingface.co/v1
HF_MAX_TOKENS=2048
HF_TEMPERATURE=0.2
```

티켓의 Assigned agent를 `HF Gemma Analyst`로 선택하면 이 경로를 사용합니다.

### B. 로컬 4-bit GGUF 방식

Windows/WSL/macOS/Linux에서 `llama.cpp`, LM Studio, vLLM, SGLang 중 하나로 OpenAI-compatible 서버를 먼저 띄운 뒤 앱이 그 서버를 호출합니다.

`llama.cpp` 예시:

```bash
llama-server -hf unsloth/gemma-4-26B-A4B-it-GGUF:UD-Q4_K_M --host 127.0.0.1 --port 8000
```

`.env` 설정:

```env
LOCAL_OPENAI_API_BASE=http://127.0.0.1:8000/v1
LOCAL_OPENAI_MODEL_ID=unsloth/gemma-4-26B-A4B-it-GGUF
LOCAL_OPENAI_API_KEY=
LOCAL_OPENAI_MAX_TOKENS=2048
LOCAL_OPENAI_TEMPERATURE=0.2
```

티켓의 Assigned agent를 `Gemma4 26B 4-bit Analyst`로 선택하면 이 경로를 사용합니다.

주의: Streamlit Community Cloud에서는 이 로컬 서버가 앱 컨테이너 바깥의 내 PC에 접근할 수 없습니다. 로컬 4-bit를 쓰려면 Streamlit도 같은 PC/VPS에서 실행하거나, 별도 공개 API/터널/Worker 구조를 사용하세요.

## 7. PostgreSQL 외부 DB 사용

Postgres 실행:

```bash
docker compose up -d postgres
```

추가 패키지 설치:

```bash
pip install psycopg2-binary
```

`.env` 수정:

```env
DATABASE_URL=postgresql+psycopg2://agent:agentpass@localhost:5432/agent_company
```

## 8. Paperclip과 같이 쓰는 방식

1. Paperclip을 별도 설치/실행합니다.
2. Paperclip 쪽에서 이벤트를 받을 수 있는 webhook/API 엔드포인트를 준비합니다.
3. `.env`에 URL과 토큰을 넣습니다.

```env
PAPERCLIP_EVENT_URL=http://localhost:3100/api/events
PAPERCLIP_API_TOKEN=your_token
```

이 프로젝트는 실행 완료 이벤트를 다음 형태로 POST합니다.

```json
{
  "type": "run_completed",
  "ticket_id": 1,
  "agent": "Codex Engineer",
  "adapter": "codex",
  "status": "success",
  "command_preview": "codex exec ...",
  "started_at": "...",
  "ended_at": "..."
}
```

Paperclip의 공개 API는 버전별로 바뀔 수 있으므로, 안정성을 위해 일반 webhook bridge로 분리했습니다.

## 9. 권장 운영 루틴

1. **Dashboard**에서 티켓 상태 확인
2. **Agents**에서 에이전트 역할/예산 확인
3. **Tickets**에서 단일 작업 생성 후 dry-run 실행
4. 명령 프리뷰가 안전한지 확인
5. `.env`를 live로 바꾸고 실제 실행
6. **Runs / Audit**에서 결과와 에러 로그 검토
7. 반복되는 작업은 Hermes 또는 OpenClaw skill/context로 승격
8. Codex가 만든 변경은 Git diff / 테스트 / PR 루틴으로 검증

## 10. 안전 주의

- `RUN_MODE=live`는 실제 로컬 CLI를 실행합니다.
- `SANDBOX_ALLOW_LIVE_COMMANDS=true`는 로컬 명령 실행을 허용합니다.
- 샌드박스는 기본적으로 위험 패턴과 일부 명령만 차단하는 “가벼운 안전장치”입니다. 강한 격리가 필요하면 Docker/VM/WSL 별도 환경에서 실행하세요.
- API 키, 토큰, 인증 파일은 Git에 올리지 마세요.
- 외부 메시징/브라우저 자동화는 반드시 allowlist와 승인 단계를 두세요.


## 9. LLM_PROVIDER / HF_ROUTER_URL 설정

이 버전은 다음 두 가지 Hugging Face 설정 방식을 모두 지원합니다.

```env
LLM_PROVIDER=hf
HF_TOKEN=hf_your_token_here
HF_MODEL_ID=google/gemma-4-26B-A4B-it
HF_ROUTER_URL=https://router.huggingface.co/v1/chat/completions
```

`HF_ROUTER_URL`을 비워두면 `HF_API_BASE + /chat/completions`로 자동 구성합니다. 예를 들어 `HF_API_BASE=https://router.huggingface.co/v1`이면 내부 호출 endpoint는 `https://router.huggingface.co/v1/chat/completions`가 됩니다.

보안상 실제 `HF_TOKEN`은 `.env`, `.streamlit/secrets.toml`, Streamlit Cloud Secrets에만 넣고 GitHub에는 올리지 마세요.
