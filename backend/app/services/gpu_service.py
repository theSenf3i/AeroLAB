import json
import threading
from datetime import datetime, timezone

from app.config import AppConfig
from app.core.cli_runner import CliRunner
from app.schemas import GpuManualConfigRequest, GpuTelemetryResponse
from app.services.log_service import LogStreamService


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class GpuService:
    """Generic GPU/VRAM monitor starting at null until configured or probed via nvidia-smi."""

    def __init__(
        self,
        config: AppConfig,
        runner: CliRunner,
        logs: LogStreamService | None = None,
    ) -> None:
        self.config = config
        self.runner = runner
        self.logs = logs
        self._lock = threading.Lock()

    def get_status(self) -> GpuTelemetryResponse:
        with self._lock:
            return self._load_locked()

    def configure_manual(self, req: GpuManualConfigRequest) -> GpuTelemetryResponse:
        with self._lock:
            cur = self._load_locked()
            gpu_name = req.gpu_name.strip() if req.gpu_name and req.gpu_name.strip() else cur.gpu_name
            vram_total = req.vram_total_mib if req.vram_total_mib is not None else cur.vram_total_mib
            vram_req = req.vram_required_mib if req.vram_required_mib is not None else cur.vram_required_mib
            configured = any(v is not None for v in (gpu_name, vram_total, vram_req, cur.vram_used_mib))
            updated = cur.model_copy(
                update={
                    "configured": configured,
                    "source": "manual" if configured else "unconfigured",
                    "gpu_name": gpu_name,
                    "vram_total_mib": vram_total,
                    "vram_required_mib": vram_req,
                    "updated_at": _now_iso() if configured else None,
                    "message": "Configuracao manual salva." if configured else None,
                }
            )
            self._save_locked(updated)
            return updated

    def apply_manifest_hint(self, gpu_target: str | None, vram_required_mib: int | None) -> GpuTelemetryResponse:
        with self._lock:
            cur = self._load_locked()
            if gpu_target is None and vram_required_mib is None:
                return cur
            next_gpu = cur.gpu_name or (gpu_target.strip() if gpu_target and gpu_target.strip() else None)
            next_req = vram_required_mib if vram_required_mib is not None else cur.vram_required_mib
            next_source = cur.source if cur.source == "nvidia-smi" else "manifest"
            updated = cur.model_copy(
                update={
                    "configured": True,
                    "source": next_source,
                    "gpu_name": next_gpu,
                    "vram_required_mib": next_req,
                    "updated_at": _now_iso(),
                }
            )
            self._save_locked(updated)
            return updated

    def reset(self) -> GpuTelemetryResponse:
        with self._lock:
            self.config.gpu_config_path.unlink(missing_ok=True)
            return GpuTelemetryResponse()

    def probe_vm_gpu(self, session: str) -> GpuTelemetryResponse:
        probe_code = (
            "import subprocess, json\n"
            "try:\n"
            "    out = subprocess.check_output([\n"
            "        'nvidia-smi',\n"
            "        '--query-gpu=name,memory.total,memory.used,memory.free,temperature.gpu,utilization.gpu',\n"
            "        '--format=csv,noheader,nounits'\n"
            "    ], text=True, timeout=6).strip()\n"
            "    line = out.splitlines()[0] if out else ''\n"
            "    print(json.dumps({'ok': bool(line), 'line': line}))\n"
            "except Exception as exc:\n"
            "    print(json.dumps({'ok': False, 'error': str(exc)}))\n"
        )
        res = self.runner.run_command(
            ["exec", "-s", session, "--timeout", "15"],
            stdin_text=probe_code,
            timeout=25.0,
        )
        if res.returncode != 0:
            msg = (res.stderr or res.stdout).strip() or "Nao foi possivel consultar nvidia-smi na VM."
            if self.logs is not None:
                self.logs.append(f"[{session}] GPU probe falhou: {msg}", source="gpu", level="error")
            with self._lock:
                cur = self._load_locked()
                return cur.model_copy(update={"session": session, "message": msg})

        parsed_line = ""
        error_msg = None
        for raw_ln in reversed(res.stdout.splitlines()):
            ln = raw_ln.strip()
            if not ln.startswith("{"):
                continue
            try:
                payload = json.loads(ln)
                if payload.get("ok"):
                    parsed_line = str(payload.get("line", ""))
                else:
                    error_msg = str(payload.get("error", "nvidia-smi indisponivel."))
                break
            except json.JSONDecodeError:
                continue

        if not parsed_line:
            msg = error_msg or "Nenhuma GPU NVIDIA detectada nesta sessao."
            with self._lock:
                cur = self._load_locked()
                return cur.model_copy(update={"session": session, "message": msg})

        parts = [p.strip() for p in parsed_line.split(",")]
        if len(parts) < 6:
            msg = f"Saida inesperada do nvidia-smi: {parsed_line}"
            with self._lock:
                cur = self._load_locked()
                return cur.model_copy(update={"session": session, "message": msg})

        def _to_int(val: str) -> int | None:
            try:
                return int(float(val))
            except ValueError:
                return None

        with self._lock:
            cur = self._load_locked()
            updated = GpuTelemetryResponse(
                configured=True,
                source="nvidia-smi",
                gpu_name=parts[0] or None,
                vram_total_mib=_to_int(parts[1]),
                vram_used_mib=_to_int(parts[2]),
                vram_free_mib=_to_int(parts[3]),
                temp_c=_to_int(parts[4]),
                util_pct=_to_int(parts[5]),
                vram_required_mib=cur.vram_required_mib,
                session=session,
                updated_at=_now_iso(),
                message="Telemetria sincronizada via nvidia-smi.",
            )
            self._save_locked(updated)

        if self.logs is not None:
            self.logs.append(
                f"[{session}] GPU: {updated.gpu_name} | VRAM {updated.vram_used_mib}/{updated.vram_total_mib} MiB",
                source="gpu",
                level="info",
            )
        return updated

    def _load_locked(self) -> GpuTelemetryResponse:
        path = self.config.gpu_config_path
        if not path.is_file():
            return GpuTelemetryResponse()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return GpuTelemetryResponse.model_validate(raw)
        except (OSError, json.JSONDecodeError, ValueError):
            return GpuTelemetryResponse()

    def _save_locked(self, data: GpuTelemetryResponse) -> None:
        self.config.ensure_dirs()
        tmp = self.config.gpu_config_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data.model_dump(), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.config.gpu_config_path)
