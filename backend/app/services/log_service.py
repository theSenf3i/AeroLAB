import queue
import re
import threading
from datetime import datetime, timezone

_HF_TOKEN_RE = re.compile(r"\bhf_[A-Za-z0-9_]{10,}\b")


class LogStreamService:
    """Thread-safe in-memory log buffer with SSE fan-out and secret redaction."""

    def __init__(self, max_entries: int = 500) -> None:
        self._max_entries = max_entries
        self._lock = threading.Lock()
        self._entries: list[dict[str, str]] = []
        self._subscribers: list[queue.SimpleQueue[dict[str, str]]] = []
        self._secrets: set[str] = set()

    def register_secret(self, secret: str | None) -> None:
        if secret and len(secret.strip()) >= 4:
            with self._lock:
                self._secrets.add(secret.strip())

    def _redact(self, text: str) -> str:
        with self._lock:
            secrets = list(self._secrets)
        masked = text
        for sec in secrets:
            if sec in masked:
                masked = masked.replace(sec, "***REDACTED***")
        masked = _HF_TOKEN_RE.sub("***REDACTED***", masked)
        return masked

    def append(self, message: str, *, source: str = "system", level: str = "info") -> None:
        cleaned = self._redact(message.rstrip("\r\n"))
        if not cleaned:
            return
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": source,
            "level": level,
            "message": cleaned,
        }
        with self._lock:
            self._entries.append(entry)
            if len(self._entries) > self._max_entries:
                del self._entries[: -self._max_entries]
            subs = list(self._subscribers)
        for q in subs:
            q.put(entry)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            subs = list(self._subscribers)
        cleared_evt = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": "system",
            "level": "clear",
            "message": "",
        }
        for q in subs:
            q.put(cleared_evt)

    def list_entries(self) -> list[dict[str, str]]:
        with self._lock:
            return list(self._entries)

    def subscribe(self) -> tuple[queue.SimpleQueue[dict[str, str]], list[dict[str, str]]]:
        q: queue.SimpleQueue[dict[str, str]] = queue.SimpleQueue()
        with self._lock:
            replay = list(self._entries)
            self._subscribers.append(q)
        return q, replay

    def unsubscribe(self, q: queue.SimpleQueue[dict[str, str]]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)
