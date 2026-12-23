import io
import json
import os
import subprocess
from pathlib import Path

from app.core.cli_runner import CliRunner, CommandResult


def _simulate_demo_command(args: list[str], stdin_text: str | None) -> CommandResult:
    cmd = args[0] if args else ""
    if cmd == "whoami":
        return CommandResult(
            0,
            "Auth provider: oauth2\nEmail:         demo@example.com\nExpires in:    59m\n",
            "",
        )
    if cmd == "usage":
        return CommandResult(
            0,
            "Current balance: 92.40 compute units\nUsage rate: 1.85/hr\nActive assignments: 1\n",
            "",
        )
    if cmd == "sessions":
        return CommandResult(0, "[demo-gpu-l4] m-s-demo01 | Hardware: L4 | Shape: High-RAM | Variant: GPU\n", "")
    if cmd == "status":
        return CommandResult(
            0,
            "[demo-gpu-l4] m-s-demo01 | Hardware: L4 | Shape: High-RAM | Variant: GPU | Status: IDLE\n",
            "",
        )
    if cmd == "new":
        return CommandResult(0, "[demo] Session READY.\n", "")
    if cmd in ("restart-kernel", "stop", "rm", "upload", "logout"):
        return CommandResult(0, f"[demo] {cmd} OK.\n", "")
    if cmd == "url":
        return CommandResult(0, "https://colab.research.google.com/notebooks/empty.ipynb\n", "")
    if cmd == "ls":
        return CommandResult(0, "models/\noutputs/\nREADME.txt\n", "")
    if cmd == "download":
        Path(args[-1]).write_text("Demo preview file generated in --demo mode.", encoding="utf-8")
        return CommandResult(0, "", "")
    if cmd == "log":
        out = args[args.index("-o") + 1]
        Path(out).write_text('{"cells": []}', encoding="utf-8")
        return CommandResult(0, "", "")
    if cmd == "exec":
        code = stdin_text or ""
        if "nvidia-smi" in code:
            return CommandResult(0, json.dumps({"ok": True, "line": "NVIDIA L4, 23034, 1240, 21794, 42, 6"}) + "\n", "")
        if "11434/api/tags" in code:
            return CommandResult(0, '["sample-model:latest"]\n', "")
        if "snapshot_download" in code or "hf_hub_download" in code or "install_command" in code:
            return CommandResult(
                0,
                "[demo] Simulando download/setup via Hugging Face...\n[demo] Sincronizacao concluida com sucesso.\n",
                "",
            )
        if "SERVICO_DISPARADO" in code:
            return CommandResult(0, "SERVICO_DISPARADO\n", "")
        if "check_path" in code:
            return CommandResult(0, json.dumps({"installed": True, "running": False}) + "\n", "")
        return CommandResult(0, "DEMO_OK\n", "")
    return CommandResult(0, "", "")


class _InMemoryPipeProc:
    """Minimal Popen-compatible wrapper for streaming demo output without spawning python.exe."""

    def __init__(self, args: list[str]) -> None:
        self._args = args
        self._stdin_buf = io.BytesIO()
        self._read_fd: int | None = None
        self._write_fd: int | None = None
        self._returncode: int | None = None

        r_fd, w_fd = os.pipe()
        self._read_fd = r_fd
        self._write_fd = w_fd

        class _PipeReader:
            def __init__(self, fd: int) -> None:
                self._fd = fd

            def fileno(self) -> int:
                return self._fd

        class _PipeWriter:
            def __init__(self, owner: "_InMemoryPipeProc") -> None:
                self._owner = owner

            def write(self, data: bytes) -> int:
                return self._owner._stdin_buf.write(data)

            def flush(self) -> None:
                pass

            def close(self) -> None:
                self._owner._flush_response()

        self.stdout = _PipeReader(r_fd)
        self.stdin = _PipeWriter(self)

    def _flush_response(self) -> None:
        if self._write_fd is None:
            return
        stdin_text = self._stdin_buf.getvalue().decode("utf-8", errors="replace")
        res = _simulate_demo_command(self._args, stdin_text)
        self._returncode = res.returncode
        os.write(self._write_fd, res.stdout.encode("utf-8"))
        os.close(self._write_fd)
        self._write_fd = None

    def poll(self) -> int | None:
        return self._returncode

    def wait(self, timeout: float | None = None) -> int:
        if self._write_fd is not None:
            self._flush_response()
        if self._read_fd is not None:
            try:
                os.close(self._read_fd)
            except OSError:
                pass
            self._read_fd = None
        return self._returncode or 0

    def terminate(self) -> None:
        self.wait()

    def kill(self) -> None:
        self.wait()


class DemoCliRunner(CliRunner):
    """In-process simulated `colab` CLI runner (works both from source and frozen AeroLAB.exe)."""

    def __init__(self) -> None:
        super().__init__(base_cmd=["demo-colab"])

    def run_command(
        self,
        args: list[str],
        *,
        stdin_text: str | None = None,
        timeout: float = 30.0,
    ) -> CommandResult:
        return _simulate_demo_command(args, stdin_text)

    def spawn_streaming(
        self,
        args: list[str],
        *,
        stdin_pipe: bool = False,
    ) -> subprocess.Popen[bytes]:
        proc = _InMemoryPipeProc(args)
        if not stdin_pipe:
            proc._flush_response()
        return proc  # type: ignore[return-value]
