import os
import queue
import threading
import time
import uuid
import webbrowser
from dataclasses import dataclass, field
from typing import Callable

from app.core.cli_runner import CliRunner
from app.core.stream_parser import StreamAuthDetector, validate_google_oauth_url
from app.schemas import OpenUrlResponse


@dataclass
class AuthFlowState:
    flow_id: str
    active: bool = True
    auth_url: str | None = None
    awaiting_code: bool = False
    succeeded: bool | None = None
    logs: list[str] = field(default_factory=list)
    subscribers: list[queue.SimpleQueue[tuple[str, dict[str, object]]]] = field(default_factory=list)


class AuthFlowConflictError(RuntimeError):
    """Raised when an interactive login flow is already running."""


class AuthFlowService:
    """Single-flight OAuth2 manager with strict 1-tab auto-open circuit breaker."""

    def __init__(
        self,
        runner: CliRunner,
        browser_opener: Callable[[str], object] | None = None,
    ) -> None:
        self.runner = runner
        self._browser_opener = browser_opener or (lambda url: webbrowser.open(url, new=2))
        self._lock = threading.Lock()
        self._flow: AuthFlowState | None = None
        self._current_proc = None
        self._cancelled = False
        self._auto_opened_flows: set[str] = set()
        self._last_manual_open_ts: dict[str, float] = {}

    def get_snapshot(self) -> dict[str, object]:
        with self._lock:
            if self._flow is None:
                return {
                    "flow_active": False,
                    "flow_id": None,
                    "auth_url": None,
                    "awaiting_code": False,
                }
            return {
                "flow_active": self._flow.active,
                "flow_id": self._flow.flow_id,
                "auth_url": self._flow.auth_url,
                "awaiting_code": self._flow.awaiting_code,
            }

    def start_flow(self, *, logout_first: bool = True) -> str:
        with self._lock:
            if self._flow is not None and self._flow.active:
                raise AuthFlowConflictError("Ja existe um fluxo de autenticacao em andamento.")
            flow_id = uuid.uuid4().hex[:12]
            self._flow = AuthFlowState(flow_id=flow_id, active=True)
            self._cancelled = False

        threading.Thread(
            target=self._worker,
            args=(flow_id, logout_first),
            daemon=True,
        ).start()
        return flow_id

    def subscribe(self, flow_id: str) -> tuple[queue.SimpleQueue[tuple[str, dict[str, object]]], list[tuple[str, dict[str, object]]]]:
        q: queue.SimpleQueue[tuple[str, dict[str, object]]] = queue.SimpleQueue()
        replay: list[tuple[str, dict[str, object]]] = []
        with self._lock:
            flow = self._flow
            if flow is None or flow.flow_id != flow_id:
                raise KeyError("Fluxo de autenticacao nao encontrado.")
            if flow.logs:
                replay.append(("log", {"text": "".join(flow.logs)}))
            if flow.auth_url:
                replay.append(("url", {"url": flow.auth_url}))
            if flow.awaiting_code:
                replay.append(("prompt", {"awaiting_code": True}))
            if not flow.active:
                replay.append(("done", {"ok": bool(flow.succeeded)}))
            else:
                flow.subscribers.append(q)
        return q, replay

    def unsubscribe(self, flow_id: str, q: queue.SimpleQueue[tuple[str, dict[str, object]]]) -> None:
        with self._lock:
            flow = self._flow
            if flow is not None and flow.flow_id == flow_id and q in flow.subscribers:
                flow.subscribers.remove(q)

    def open_auth_url(self, flow_id: str, *, auto: bool) -> OpenUrlResponse:
        with self._lock:
            flow = self._flow
            if flow is None or flow.flow_id != flow_id:
                return OpenUrlResponse(opened=False, reason="flow_not_found")
            if not flow.auth_url:
                return OpenUrlResponse(opened=False, reason="url_not_ready")

            valid_url = validate_google_oauth_url(flow.auth_url)
            if valid_url is None:
                return OpenUrlResponse(opened=False, reason="invalid_url")

            if auto:
                if flow_id in self._auto_opened_flows:
                    return OpenUrlResponse(opened=False, reason="already_auto_opened")
                self._auto_opened_flows.add(flow_id)
            else:
                now = time.monotonic()
                prev = self._last_manual_open_ts.get(flow_id, 0.0)
                if now - prev < 1.5:
                    return OpenUrlResponse(opened=False, reason="cooldown")
                self._last_manual_open_ts[flow_id] = now

        self._browser_opener(valid_url)
        return OpenUrlResponse(opened=True, reason=None)

    def submit_code(self, flow_id: str, code: str) -> bool:
        cleaned = code.strip()
        if not cleaned:
            return False
        with self._lock:
            flow = self._flow
            proc = self._current_proc
            if flow is None or flow.flow_id != flow_id or not flow.active:
                return False
            if proc is None or proc.stdin is None or proc.poll() is not None:
                return False
            try:
                proc.stdin.write((cleaned + "\n").encode("utf-8"))
                proc.stdin.flush()
                flow.awaiting_code = False
            except OSError:
                return False
        self._publish(flow_id, "log", {"text": "\n[codigo enviado para validacao]\n"})
        return True

    def cancel_flow(self) -> None:
        with self._lock:
            self._cancelled = True
            proc = self._current_proc
        if proc is not None:
            self.runner.registry.terminate_proc(proc)

    def _publish(self, flow_id: str, event: str, data: dict[str, object]) -> None:
        with self._lock:
            flow = self._flow
            if flow is None or flow.flow_id != flow_id:
                return
            if event == "log":
                flow.logs.append(str(data.get("text", "")))
            elif event == "url":
                flow.auth_url = str(data.get("url", ""))
            elif event == "prompt":
                flow.awaiting_code = True
            elif event == "done":
                flow.active = False
                flow.succeeded = bool(data.get("ok", False))
            subs = list(flow.subscribers)
        for q in subs:
            q.put((event, data))

    def _worker(self, flow_id: str, logout_first: bool) -> None:
        ok = False
        try:
            commands = [["logout"], ["sessions"]] if logout_first else [["sessions"]]
            for args in commands:
                with self._lock:
                    if self._cancelled:
                        break
                self._publish(flow_id, "log", {"text": f"\n> colab {' '.join(args)}\n"})
                proc = self.runner.spawn_streaming(args, stdin_pipe=(args[0] == "sessions"))
                with self._lock:
                    self._current_proc = proc

                assert proc.stdout is not None
                fd = proc.stdout.fileno()
                detector = StreamAuthDetector()

                try:
                    while True:
                        try:
                            chunk = os.read(fd, 4096)
                        except OSError:
                            break
                        if not chunk:
                            break
                        ev = detector.feed(chunk)
                        if ev.text:
                            self._publish(flow_id, "log", {"text": ev.text})
                        if ev.auth_url is not None:
                            self._publish(flow_id, "url", {"url": ev.auth_url})
                        if ev.awaiting_code:
                            self._publish(flow_id, "prompt", {"awaiting_code": True})

                    tail = detector.flush()
                    if tail.text:
                        self._publish(flow_id, "log", {"text": tail.text})
                    if tail.auth_url is not None:
                        self._publish(flow_id, "url", {"url": tail.auth_url})
                    if tail.awaiting_code:
                        self._publish(flow_id, "prompt", {"awaiting_code": True})

                    rc = proc.wait()
                finally:
                    self.runner.registry.unregister(proc)
                    with self._lock:
                        self._current_proc = None

                with self._lock:
                    was_cancelled = self._cancelled
                if was_cancelled:
                    self._publish(flow_id, "log", {"text": "\n[fluxo cancelado]\n"})
                    ok = False
                    break
                if rc != 0:
                    self._publish(flow_id, "log", {"text": f"\n[erro] colab retornou codigo {rc}\n"})
                    ok = False
                    break
            else:
                ok = True
        except Exception as exc:
            self._publish(flow_id, "log", {"text": f"\n[erro] {exc}\n"})
            ok = False
        finally:
            self._publish(flow_id, "done", {"ok": ok})
