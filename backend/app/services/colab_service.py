import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from app.config import AppConfig
from app.core.cli_runner import CliRunner
from app.core.colab_parsers import (
    merge_sessions_and_status,
    normalize_remote_path,
    parse_ls,
    parse_sessions,
    parse_usage,
    parse_whoami,
)
from app.schemas import (
    ActionMessageResponse,
    AcceleratorName,
    AuthStatusResponse,
    CreateSessionRequest,
    RemoteFileItem,
    SessionInfo,
    UsagePoint,
    UsageResponse,
)
from app.services.log_service import LogStreamService, _HF_TOKEN_RE

TPU_ACCELERATORS = frozenset({"V5E1", "V6E1"})
HIGH_MEM_ONLY_ACCELERATORS = frozenset({"L4", "V5E1", "V6E1"})
_COLAB_WEB_URL_RE = re.compile(r"https://colab\.research\.google\.com/\S+")
_WINDOWS_RESERVED = frozenset({"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))})
_SESSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")


def validate_session_name(session: str, *, allow_orphan: bool = False) -> str:
    cleaned = session.strip()
    if allow_orphan and cleaned == "?":
        return cleaned
    if not _SESSION_RE.match(cleaned):
        raise ValueError("Nome de sessao invalido.")
    return cleaned


def _sanitize_upload_filename(filename: str) -> str:
    base = Path(filename.replace("\\", "/")).name
    base = re.sub(r'[<>:"|?*\x00-\x1f]', "_", base).strip(" .")
    if not base or base in (".", ".."):
        raise ValueError("Nome de arquivo invalido.")
    stem = Path(base).stem.upper()
    if stem in _WINDOWS_RESERVED:
        base = f"_{base}"
    return base


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ColabCliError(RuntimeError):
    """Raised when an official `colab` CLI command returns an error."""


class ColabService:
    """Service layer wrapping official `colab` CLI operations."""

    def __init__(
        self,
        config: AppConfig,
        runner: CliRunner,
        *,
        logs: LogStreamService | None = None,
    ) -> None:
        self.config = config
        self.runner = runner
        self.logs = logs
        self._lock = threading.Lock()
        self._usage_history: dict[str, list[UsagePoint]] = {}

    def get_auth_status_passive(self) -> AuthStatusResponse:
        """Passively check current `colab` credentials without opening any browser flow."""
        res = self.runner.run_command(["whoami"], stdin_text=None, timeout=15.0)
        if res.returncode != 0:
            return AuthStatusResponse(authenticated=False)
        parsed = parse_whoami(res.stdout)
        if not parsed.get("email") and not parsed.get("provider"):
            return AuthStatusResponse(authenticated=False)
        return AuthStatusResponse(
            authenticated=True,
            email=parsed.get("email"),
            provider=parsed.get("provider"),
            expires_in=parsed.get("expires_in"),
        )

    def _load_baselines(self) -> dict[str, dict[str, object]]:
        path = self.config.quota_baseline_path
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_baselines(self, data: dict[str, dict[str, object]]) -> None:
        self.config.ensure_dirs()
        tmp = self.config.quota_baseline_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        tmp.replace(self.config.quota_baseline_path)

    def _update_peak_and_history(
        self, account_key: str, balance: float, rate_hourly: float
    ) -> tuple[float, float, list[UsagePoint]]:
        now = _now_iso()
        with self._lock:
            baselines = self._load_baselines()
            entry = baselines.get(account_key)
            prev_peak = float(entry.get("peak_balance", 0.0)) if isinstance(entry, dict) else 0.0
            peak = max(prev_peak, balance)
            if peak != prev_peak or account_key not in baselines:
                baselines[account_key] = {"peak_balance": round(peak, 4), "updated_at": now}
                self._save_baselines(baselines)

            hist = self._usage_history.setdefault(account_key, [])
            hist.append(UsagePoint(timestamp=now, balance=balance, rate_hourly=rate_hourly))
            if len(hist) > 60:
                del hist[:-60]
            history_copy = list(hist)

        fill_percent = round(min(100.0, max(0.0, (balance / peak) * 100.0)), 1) if peak > 0 else 0.0
        return peak, fill_percent, history_copy

    def get_usage(self, account_email: str | None) -> UsageResponse:
        res = self.runner.run_command(["usage"], stdin_text=None, timeout=20.0)
        if res.returncode != 0:
            detail = (res.stderr or res.stdout).strip() or "Falha ao consultar `colab usage`."
            raise ColabCliError(detail)

        balance, rate_hourly, assignments_count = parse_usage(res.stdout)
        account_key = account_email or "default-account"
        peak_balance, fill_percent, history = self._update_peak_and_history(
            account_key, balance, rate_hourly
        )
        est_hours = round(balance / rate_hourly, 2) if rate_hourly > 0 else None
        return UsageResponse(
            balance=balance,
            rate_hourly=rate_hourly,
            assignments_count=assignments_count,
            estimated_hours_remaining=est_hours,
            peak_balance=peak_balance,
            fill_percent=fill_percent,
            synced_at=_now_iso(),
            history=history,
        )

    def list_sessions(self) -> list[SessionInfo]:
        sess_res = self.runner.run_command(["sessions"], stdin_text=None, timeout=25.0)
        if sess_res.returncode != 0:
            detail = (sess_res.stderr or sess_res.stdout).strip() or "Falha ao listar sessoes."
            raise ColabCliError(detail)
        sessions = parse_sessions(sess_res.stdout)

        status_res = self.runner.run_command(["status"], stdin_text=None, timeout=25.0)
        statuses = parse_sessions(status_res.stdout) if status_res.returncode == 0 else []
        return merge_sessions_and_status(sessions, statuses)

    def create_session(self, req: CreateSessionRequest) -> ActionMessageResponse:
        args = ["new", "-s", req.name]
        accel: AcceleratorName = req.accelerator
        if accel in TPU_ACCELERATORS:
            args.extend(["--tpu", accel])
        elif accel != "CPU":
            args.extend(["--gpu", accel])
        if req.high_mem and accel not in HIGH_MEM_ONLY_ACCELERATORS:
            args.append("--high-mem")

        res = self.runner.run_command(args, stdin_text=None, timeout=120.0)
        combined = (res.stdout + "\n" + res.stderr).strip()
        if res.returncode != 0:
            raise ColabCliError(combined or f"Erro ao criar sessao '{req.name}'.")
        return ActionMessageResponse(ok=True, message=combined or f"Sessao '{req.name}' pronta.")

    def restart_kernel(self, session: str) -> ActionMessageResponse:
        session = validate_session_name(session, allow_orphan=True)
        res = self.runner.run_command(["restart-kernel", "-s", session], stdin_text=None, timeout=45.0)
        combined = (res.stdout + "\n" + res.stderr).strip()
        if res.returncode != 0:
            raise ColabCliError(combined or f"Erro ao reiniciar kernel de '{session}'.")
        return ActionMessageResponse(ok=True, message=combined or "Kernel reiniciado.")

    def stop_session(self, session: str) -> ActionMessageResponse:
        session = validate_session_name(session, allow_orphan=True)
        res = self.runner.run_command(["stop", "-s", session], stdin_text=None, timeout=45.0)
        combined = (res.stdout + "\n" + res.stderr).strip()
        if res.returncode != 0:
            raise ColabCliError(combined or f"Erro ao encerrar sessao '{session}'.")
        return ActionMessageResponse(ok=True, message=combined or f"Sessao '{session}' encerrada.")

    def stop_all_sessions(self) -> ActionMessageResponse:
        res = self.runner.run_command(["stop", "--all"], stdin_text=None, timeout=60.0)
        combined = (res.stdout + "\n" + res.stderr).strip()
        if res.returncode != 0:
            raise ColabCliError(combined or "Erro ao encerrar todas as sessoes.")
        return ActionMessageResponse(ok=True, message=combined or "Sessoes encerradas.")

    def get_colab_web_url(self, session: str) -> str:
        session = validate_session_name(session, allow_orphan=True)
        res = self.runner.run_command(["url", "-s", session], stdin_text=None, timeout=20.0)
        combined = (res.stdout + "\n" + res.stderr).strip()
        if res.returncode != 0:
            raise ColabCliError(combined or f"Erro ao obter URL da sessao '{session}'.")
        match = _COLAB_WEB_URL_RE.search(combined)
        if not match:
            raise ColabCliError(f"URL do Colab nao encontrada na saida: {combined!r}")
        url = match.group(0).rstrip(".,);'\"")
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc != "colab.research.google.com":
            raise ColabCliError(f"URL do Colab invalida: {url!r}")
        return url

    def logout(self) -> ActionMessageResponse:
        res = self.runner.run_command(["logout"], stdin_text=None, timeout=20.0)
        combined = (res.stdout + "\n" + res.stderr).strip()
        if res.returncode != 0:
            raise ColabCliError(combined or "Erro ao executar `colab logout`.")
        return ActionMessageResponse(ok=True, message=combined or "Sessao local encerrada.")

    def list_files(self, session: str, remote_dir: str) -> list[RemoteFileItem]:
        session = validate_session_name(session)
        norm = normalize_remote_path(remote_dir)
        res = self.runner.run_command(["ls", "-s", session, norm], stdin_text=None, timeout=30.0)
        if res.returncode != 0:
            detail = (res.stdout + "\n" + res.stderr).strip()
            raise ColabCliError(detail or f"Erro ao listar '{norm}'.")
        return parse_ls(res.stdout, norm)

    def upload_bytes(self, session: str, remote_dir: str, filename: str, content: bytes) -> str:
        session = validate_session_name(session)
        safe_name = _sanitize_upload_filename(filename)
        norm_dir = normalize_remote_path(remote_dir).rstrip("/")
        remote_target = f"{norm_dir}/{safe_name}"

        self.config.ensure_dirs()
        tmp_path = self.config.data_dir / f"upload_{uuid.uuid4().hex}_{safe_name}"
        tmp_path.write_bytes(content)
        try:
            os.chmod(tmp_path, 0o600)
        except OSError:
            pass
        try:
            res = self.runner.run_command(
                ["upload", "-s", session, str(tmp_path), remote_target],
                stdin_text=None,
                timeout=90.0,
            )
            if res.returncode != 0:
                detail = (res.stdout + "\n" + res.stderr).strip()
                raise ColabCliError(detail or f"Erro ao enviar '{safe_name}'.")
            return remote_target
        finally:
            tmp_path.unlink(missing_ok=True)

    def download_file(self, session: str, remote_path: str, local_dest: Path) -> None:
        session = validate_session_name(session)
        norm = normalize_remote_path(remote_path)
        local_dest.parent.mkdir(parents=True, exist_ok=True)
        res = self.runner.run_command(
            ["download", "-s", session, norm, str(local_dest)],
            stdin_text=None,
            timeout=90.0,
        )
        if res.returncode != 0:
            detail = (res.stdout + "\n" + res.stderr).strip()
            raise ColabCliError(detail or f"Erro ao baixar '{norm}'.")

    def delete_file(self, session: str, remote_path: str) -> ActionMessageResponse:
        session = validate_session_name(session)
        norm = normalize_remote_path(remote_path)
        res = self.runner.run_command(["rm", "-s", session, norm], stdin_text=None, timeout=30.0)
        combined = (res.stdout + "\n" + res.stderr).strip()
        if res.returncode != 0:
            raise ColabCliError(combined or f"Erro ao remover '{norm}'.")
        return ActionMessageResponse(ok=True, message=combined or f"Removido '{norm}'.")

    def export_log(self, session: str, fmt: str) -> Path:
        session = validate_session_name(session, allow_orphan=True)
        allowed = {"ipynb", "md", "txt", "jsonl"}
        clean_fmt = fmt.lower().lstrip(".")
        if clean_fmt not in allowed:
            raise ValueError(f"Formato invalido '{fmt}'. Use: ipynb, md, txt ou jsonl.")
        self.config.ensure_dirs()
        safe_sess = re.sub(r"[^A-Za-z0-9._-]", "_", session)
        out_path = self.config.exports_dir / f"{safe_sess}_{uuid.uuid4().hex[:8]}.{clean_fmt}"
        res = self.runner.run_command(
            ["log", "-s", session, "-o", str(out_path)],
            stdin_text=None,
            timeout=30.0,
        )
        if res.returncode != 0 or not out_path.is_file():
            detail = (res.stdout + "\n" + res.stderr).strip()
            raise ColabCliError(detail or f"Falha ao exportar log de '{session}'.")
        raw_log = out_path.read_text(encoding="utf-8", errors="replace")
        scrubbed = self.logs._redact(raw_log) if self.logs is not None else raw_log
        scrubbed = _HF_TOKEN_RE.sub("***REDACTED***", scrubbed)
        if scrubbed != raw_log:
            out_path.write_text(scrubbed, encoding="utf-8")
        try:
            os.chmod(out_path, 0o600)
        except OSError:
            pass
        return out_path
