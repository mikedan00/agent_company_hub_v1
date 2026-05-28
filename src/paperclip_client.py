from __future__ import annotations

import json
from typing import Any

import requests


class PaperclipEventClient:
    """Optional bridge to a Paperclip-compatible event/heartbeat endpoint.

    Paperclip itself is a Node/React control plane. Public docs emphasize BYO agents and
    heartbeats, but API surface can change. Therefore this project keeps the bridge loose:
    set PAPERCLIP_EVENT_URL to any endpoint you expose, and this client will POST events.
    """

    def __init__(self, url: str = '', token: str = '', timeout: int = 10):
        self.url = (url or '').strip()
        self.token = (token or '').strip()
        self.timeout = timeout

    def enabled(self) -> bool:
        return bool(self.url)

    def send_event(self, event: dict[str, Any]) -> tuple[bool, str]:
        if not self.enabled():
            return False, 'PAPERCLIP_EVENT_URL is empty; event kept only in local DB.'
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        try:
            resp = requests.post(self.url, headers=headers, data=json.dumps(event), timeout=self.timeout)
            if 200 <= resp.status_code < 300:
                return True, resp.text[:1000]
            return False, f'HTTP {resp.status_code}: {resp.text[:1000]}'
        except Exception as exc:
            return False, str(exc)
