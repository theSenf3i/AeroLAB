import sys
import threading
import time
from unittest.mock import MagicMock

import pytest

from app.core.cli_runner import CliRunner
from app.services.auth_flow_service import AuthFlowConflictError, AuthFlowService
from tests.test_stream_parser import EXACT_COLAB_CLI_OUTPUT, SAMPLE_AUTH_URL


class TestAuthFlowService:
    def test_single_flight_and_one_tab_circuit_breaker(self) -> None:
        fake_cli = (
            "import sys\n"
            "cmd = sys.argv[1]\n"
            "if cmd == 'logout':\n"
            "    print('Logged out.')\n"
            "elif cmd == 'sessions':\n"
            f"    sys.stderr.write({EXACT_COLAB_CLI_OUTPUT[:-30]!r})\n"
            "    sys.stderr.flush()\n"
            "    sys.stdout.write('Enter the authorization code: ')\n"
            "    sys.stdout.flush()\n"
            "    code = sys.stdin.readline().strip()\n"
            "    assert code == 'CODE_VALID_999'\n"
            "    print('[colab] No active sessions found on server.')\n"
        )
        runner = CliRunner(base_cmd=[sys.executable, "-c", fake_cli])
        browser_opener = MagicMock()
        svc = AuthFlowService(runner=runner, browser_opener=browser_opener)

        flow_id = svc.start_flow(logout_first=True)
        with pytest.raises(AuthFlowConflictError):
            svc.start_flow(logout_first=True)

        q, replay = svc.subscribe(flow_id)
        events: list[tuple[str, dict[str, object]]] = list(replay)

        deadline = time.monotonic() + 5.0
        saw_prompt = any(ev == "prompt" for ev, _ in events)
        saw_url = any(ev == "url" for ev, _ in events)
        while not (saw_prompt and saw_url) and time.monotonic() < deadline:
            ev, data = q.get(timeout=2.0)
            events.append((ev, data))
            if ev == "prompt":
                saw_prompt = True
            if ev == "url":
                saw_url = True

        assert saw_prompt and saw_url

        # Auto-open circuit breaker: first succeeds, second is blocked
        r1 = svc.open_auth_url(flow_id, auto=True)
        r2 = svc.open_auth_url(flow_id, auto=True)
        assert r1.opened is True
        assert r2.opened is False
        assert r2.reason == "already_auto_opened"
        assert browser_opener.call_count == 1
        browser_opener.assert_called_once_with(SAMPLE_AUTH_URL)

        # Invalid flow id is rejected
        r_bad = svc.open_auth_url("missing-flow", auto=True)
        assert r_bad.opened is False
        assert r_bad.reason == "flow_not_found"

        assert svc.submit_code(flow_id, "CODE_VALID_999") is True

        done_ok = None
        while time.monotonic() < deadline:
            ev, data = q.get(timeout=2.0)
            if ev == "done":
                done_ok = bool(data.get("ok"))
                break
        assert done_ok is True
        svc.unsubscribe(flow_id, q)

    def test_cancel_flow_terminates_blocked_child(self) -> None:
        fake_cli = (
            "import sys\n"
            "sys.stdout.write('Enter the authorization code: ')\n"
            "sys.stdout.flush()\n"
            "sys.stdin.readline()\n"
        )
        runner = CliRunner(base_cmd=[sys.executable, "-c", fake_cli])
        svc = AuthFlowService(runner=runner, browser_opener=MagicMock())

        flow_id = svc.start_flow(logout_first=False)
        q, replay = svc.subscribe(flow_id)
        events = list(replay)
        deadline = time.monotonic() + 5.0
        while not any(ev == "prompt" for ev, _ in events) and time.monotonic() < deadline:
            events.append(q.get(timeout=2.0))

        t0 = time.monotonic()
        svc.cancel_flow()
        done_ok = None
        while time.monotonic() < deadline:
            ev, data = q.get(timeout=2.0)
            if ev == "done":
                done_ok = bool(data.get("ok"))
                break
        assert (time.monotonic() - t0) < 3.0
        assert done_ok is False
