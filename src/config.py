from __future__ import annotations

from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    run_mode: str = Field(default='dry-run')
    # Global default LLM provider for company routines: hf, local_openai, mock.
    llm_provider: str = Field(default='hf')
    database_url: str = Field(default='sqlite:///./data/agent_company.db')
    workspace_root: str = Field(default='./workspace')
    command_timeout_seconds: int = Field(default=600)

    # Hugging Face Inference Providers / Router settings
    hf_token: str = Field(default='')
    # HF Router default: hosted Gemma 4 26B. For true local 4-bit, use local_openai settings below.
    hf_model_id: str = Field(default='google/gemma-4-26B-A4B-it')
    hf_api_base: str = Field(default='https://router.huggingface.co/v1')
    # Optional full endpoint. If set, this wins over HF_API_BASE.
    # Example: https://router.huggingface.co/v1/chat/completions
    hf_router_url: str = Field(default='')
    hf_max_tokens: int = Field(default=1024)
    hf_temperature: float = Field(default=0.2)

    # Local/OpenAI-compatible endpoint for Gemma 4 26B 4-bit GGUF via llama.cpp, vLLM, SGLang, LM Studio, etc.
    local_openai_api_base: str = Field(default='http://127.0.0.1:8000/v1')
    local_openai_model_id: str = Field(default='unsloth/gemma-4-26B-A4B-it-GGUF')
    local_openai_api_key: str = Field(default='')
    local_openai_max_tokens: int = Field(default=2048)
    local_openai_temperature: float = Field(default=0.2)

    codex_command_template: str = Field(default='codex exec --sandbox workspace-write --skip-git-repo-check {prompt}')
    openclaw_command_template: str = Field(default='openclaw agent --message {prompt} --thinking high')
    hermes_command_template: str = Field(default='hermes {prompt}')

    paperclip_event_url: str = Field(default='')
    paperclip_api_token: str = Field(default='')

    sandbox_allow_live_commands: bool = Field(default=False)
    sandbox_max_output_chars: int = Field(default=20000)

    @property
    def workspace_path(self) -> Path:
        p = Path(self.workspace_root).expanduser().resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def is_live(self) -> bool:
        return self.run_mode.lower().strip() == 'live'


def load_settings() -> Settings:
    return Settings()
