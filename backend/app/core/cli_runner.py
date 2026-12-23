import importlib.util
import os
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

from app.core.stream_parser import ANSI_RE


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


def resolve_colab_executable() -> list[str]:
    """Resolve the embedded or installed `google-colab-cli` executable cleanly on Windows."""
    # 1. Packaged AeroLAB.exe dispatches directly to embedded colab_cli
    if getattr(sys, "frozen", False):
        return [sys.executable, "--colab-cli"]

    # 2. Same virtualenv Scripts/colab(.exe) installed via pyproject.toml
    venv_bin = Path(sys.executable).resolve().parent
    for name in ("colab.exe", "colab"):
        candidate = venv_bin / name
        if candidate.is_file():
            return [str(candidate)]

    # 3. Embedded Python module fallback when running from source
    if importlib.util.find_spec("colab_cli") is not None:
        return [
            sys.executable,
            "-c",
            "import sys; from colab_cli.cli import main; sys.argv=['colab']+sys.argv[1:]; raise SystemExit(main())",
        ]

    # 4. External system / uv tool fallbacks
    exe = shutil.which("colab")
    if exe:
        return [exe]
    for fallback in (
        Path.home() / ".local" / "bin" / "colab.exe",
        Path(os.environ.get("APPDATA", "")) / "uv" / "tools" / "google-colab-cli" / "Scripts" / "colab.exe",
    ):
        if fallback.is_file():
            return [str(fallback)]

    raise FileNotFoundError(
        "google-colab-cli nao encontrado. Reinstale o AeroLAB ou execute: uv tool install google-colab-cli"
    )


def build_cli_env() -> dict[str, str]:
    """Return consistent unbuffered UTF-8 environment for `colab` subprocesses."""
    return {
        **os.environ,
        "PYTHONUNBUFFERED": "1",
        "PYTHONIOENCODING": "utf-8",
        "NO_COLOR": "1",
        "TERM": "dumb",
        "COLUMNS": "2000",
    }


class ProcessRegistry:
    """Thread-safe registry for active subprocesses so shutdown/cancel kills everything cleanly."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._procs: set[subprocess.Popen[bytes]] = set()

    def register(self, proc: subprocess.Popen[bytes]) -> None:
        with self._lock:
            self._procs.add(proc)

    def unregister(self, proc: subprocess.Popen[bytes]) -> None:
        with self._lock:
            self._procs.discard(proc)

    @staticmethod
    def terminate_proc(proc: subprocess.Popen[bytes]) -> None:
        if proc.poll() is not None:
            return
        try:
            if proc.stdin is not None:
                proc.stdin.close()
        except OSError:
            pass
        try:
            proc.terminate()
            proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
            except OSError:
                pass
        except OSError:
            pass

    def cancel_all(self) -> None:
        with self._lock:
            snapshot = list(self._procs)
        for proc in snapshot:
            self.terminate_proc(proc)


class CliRunner:
    """Safe subprocess runner for `google-colab-cli` commands."""

    def __init__(self, base_cmd: list[str] | None = None) -> None:
        self._base_cmd = base_cmd
        self.registry = ProcessRegistry()

    def get_base_cmd(self) -> list[str]:
        if self._base_cmd is not None:
            return list(self._base_cmd)
        return resolve_colab_executable()

    def run_command(
        self,
        args: list[str],
        *,
        stdin_text: str | None = None,
        timeout: float = 30.0,
    ) -> CommandResult:
        cmd = [*self.get_base_cmd(), *args]
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=build_cli_env(),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.registry.register(proc)
        try:
            in_bytes = stdin_text.encode("utf-8") if stdin_text is not None else None
            out_bytes, err_bytes = proc.communicate(input=in_bytes, timeout=timeout)
            return CommandResult(
                returncode=proc.returncode,
                stdout=ANSI_RE.sub("", out_bytes.decode("utf-8", errors="replace")),
                stderr=ANSI_RE.sub("", err_bytes.decode("utf-8", errors="replace")),
            )
        except subprocess.TimeoutExpired:
            self.registry.terminate_proc(proc)
            raise TimeoutError(f"Comando {' '.join(cmd)} excedeu o limite de {timeout}s.")
        finally:
            self.registry.unregister(proc)

    def spawn_streaming(
        self,
        args: list[str],
        *,
        stdin_pipe: bool = False,
    ) -> subprocess.Popen[bytes]:
        cmd = [*self.get_base_cmd(), *args]
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE if stdin_pipe else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
            env=build_cli_env(),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.registry.register(proc)
        return proc
