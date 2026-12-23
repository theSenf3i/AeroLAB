import json
import os
import threading
import webbrowser
from typing import Callable

from app.config import AppConfig
from app.schemas import HfTokenStatusResponse
from app.services.log_service import LogStreamService

HF_TOKENS_PORTAL_URL = "https://huggingface.co/settings/tokens"


def _mask_token(token: str) -> str:
    if len(token) <= 8:
        return "*" * len(token)
    return f"{token[:5]}...{token[-4:]}"


class HfSettingsService:
    """Stores user-supplied Hugging Face token locally inside data/ (never committed)."""

    def __init__(
        self,
        config: AppConfig,
        logs: LogStreamService | None = None,
        browser_opener: Callable[[str], object] | None = None,
    ) -> None:
        self.config = config
        self.logs = logs
        self._browser_opener = browser_opener or (lambda url: webbrowser.open(url, new=2))
        self._lock = threading.Lock()
        existing = self.get_raw_token()
        if existing and self.logs is not None:
            self.logs.register_secret(existing)

    def get_raw_token(self) -> str | None:
        with self._lock:
            path = self.config.hf_config_path
            if not path.is_file():
                return None
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                tok = data.get("token") if isinstance(data, dict) else None
                if isinstance(tok, str) and tok.strip():
                    return tok.strip()
            except (OSError, json.JSONDecodeError):
                return None
            return None

    def get_status(self) -> HfTokenStatusResponse:
        tok = self.get_raw_token()
        return HfTokenStatusResponse(
            configured=bool(tok),
            masked_token=_mask_token(tok) if tok else None,
            tokens_url=HF_TOKENS_PORTAL_URL,
        )

    def set_token(self, token: str) -> HfTokenStatusResponse:
        cleaned = token.strip()
        if len(cleaned) < 4:
            raise ValueError("Token Hugging Face invalido.")
        if self.logs is not None:
            self.logs.register_secret(cleaned)
        with self._lock:
            self.config.ensure_dirs()
            tmp = self.config.hf_config_path.with_suffix(".tmp")
            flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
            fd = os.open(tmp, flags, 0o600)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(json.dumps({"token": cleaned}, indent=2))
            except Exception:
                tmp.unlink(missing_ok=True)
                raise
            tmp.replace(self.config.hf_config_path)
        return self.get_status()

    def clear_token(self) -> HfTokenStatusResponse:
        with self._lock:
            self.config.hf_config_path.unlink(missing_ok=True)
        return self.get_status()

    def open_tokens_portal(self) -> str:
        self._browser_opener(HF_TOKENS_PORTAL_URL)
        return HF_TOKENS_PORTAL_URL
