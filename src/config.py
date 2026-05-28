from __future__ import annotations

from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    run_mode: str = Field(default='dry-run')
    database_url: str = Field(default='sqlite:///./data/agent_company.db')
    workspace_root: str = Field(default='./workspace')
    command_timeout_seconds: int = Field(default=600)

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
