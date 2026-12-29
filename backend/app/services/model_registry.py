import json
import os
import queue
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import AppConfig
from app.core.cli_runner import CliRunner
from app.core.colab_parsers import normalize_remote_path
from app.schemas import (
    CreateModelPresetRequest,
    ModelManifest,
    ModelSyncResponse,
    ProbeModelsResponse,
)
from app.services.gpu_service import GpuService
from app.services.hf_service import HfSettingsService
from app.services.log_service import LogStreamService

MANIFEST_SUFFIX = ".colab-model.json"
_SLUG_RE = re.compile(r"[^a-z0-9._-]+")
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_WINDOWS_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slugify(name: str) -> str:
    base = _SLUG_RE.sub("-", name.strip().lower()).strip("-._")
    if not base:
        return f"model-{uuid.uuid4().hex[:8]}"
    if base.split(".")[0].upper() in _WINDOWS_RESERVED:
        base = f"model-{base}"
    return base[:56]


def _extract_json_block(raw: str) -> str:
    stripped = raw.strip()
    if stripped.startswith("```"):
        stripped = _FENCE_RE.sub("", stripped).strip()
    return stripped


class ModelRegistryService:
    """Manages open `.colab-model.json` manifests, file watching, SSE updates, and Colab VM sync."""

    def __init__(
        self,
        config: AppConfig,
        runner: CliRunner,
        *,
        logs: LogStreamService | None = None,
        hf: HfSettingsService | None = None,
        gpu: GpuService | None = None,
    ) -> None:
        self.config = config
        self.runner = runner
        self.logs = logs
        self.hf = hf
        self.gpu = gpu
        self._lock = threading.Lock()
        self._sync_states: dict[str, dict[str, object]] = {}
        self._subscribers: list[queue.SimpleQueue[tuple[str, dict[str, object]]]] = []
        self._watcher_stop = threading.Event()
        self._watcher_thread: threading.Thread | None = None
        self._last_snapshot: dict[str, float] = {}

    def start_watcher(self, interval_sec: float = 1.0) -> None:
        if self._watcher_thread is not None and self._watcher_thread.is_alive():
            return
        self._watcher_stop.clear()
        self._last_snapshot = self._scan_mtimes()
        self._watcher_thread = threading.Thread(
            target=self._watch_loop,
            args=(interval_sec,),
            daemon=True,
        )
        self._watcher_thread.start()

    def stop_watcher(self) -> None:
        self._watcher_stop.set()
        if self._watcher_thread is not None:
            self._watcher_thread.join(timeout=1.5)
            self._watcher_thread = None

    def _scan_mtimes(self) -> dict[str, float]:
        if not self.config.models_dir.is_dir():
            return {}
        snap: dict[str, float] = {}
        for item in self.config.models_dir.iterdir():
            if item.is_file() and item.name.endswith(MANIFEST_SUFFIX):
                try:
                    snap[item.name] = item.stat().st_mtime
                except OSError:
                    pass
        return snap

    def _watch_loop(self, interval_sec: float) -> None:
        while not self._watcher_stop.wait(interval_sec):
            current = self._scan_mtimes()
            if current != self._last_snapshot:
                self._last_snapshot = current
                self._notify_subscribers("models_changed", {"reason": "disk_watch", "at": _now_iso()})

    def subscribe_events(self) -> tuple[queue.SimpleQueue[tuple[str, dict[str, object]]], list[ModelManifest]]:
        q: queue.SimpleQueue[tuple[str, dict[str, object]]] = queue.SimpleQueue()
        with self._lock:
            self._subscribers.append(q)
        return q, self.list_presets()

    def unsubscribe_events(self, q: queue.SimpleQueue[tuple[str, dict[str, object]]]) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def _notify_subscribers(self, event: str, data: dict[str, object]) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            q.put((event, data))

    def _manifest_path(self, model_id: str) -> Path:
        clean_id = _slugify(model_id)
        root = self.config.models_dir.resolve()
        candidate = (root / f"{clean_id}{MANIFEST_SUFFIX}").resolve()
        if not candidate.is_relative_to(root):
            raise ValueError("Identificador de modelo invalido.")
        return candidate

    def list_presets(self) -> list[ModelManifest]:
        with self._lock:
            return self._load_all_locked()

    def get_preset(self, preset_id: str) -> ModelManifest | None:
        return next((p for p in self.list_presets() if p.id == preset_id), None)

    def add_preset(self, req: CreateModelPresetRequest) -> ModelManifest:
        model_id = _slugify(req.name)
        existing_ids = {m.id for m in self.list_presets()}
        if model_id in existing_ids:
            model_id = f"{model_id[:47]}-{uuid.uuid4().hex[:6]}"

        manifest = ModelManifest(
            id=model_id,
            name=req.name.strip(),
            kind=req.kind,
            model_id=req.model_id.strip() if req.model_id else (req.hf_repo.strip() if req.hf_repo else None),
            hf_repo=req.hf_repo,
            hf_files=[f.strip() for f in req.hf_files if f.strip()],
            requires_hf_token=req.requires_hf_token,
            gpu_target=req.gpu_target.strip() if req.gpu_target else None,
            vram_required_mib=req.vram_required_mib,
            remote_dir=normalize_remote_path(req.remote_dir or "/content/models"),
            install_command=req.install_command,
            start_command=req.start_command,
            script_template=req.script_template,
            port=req.port,
            health_url=req.health_url.strip() if req.health_url else None,
            check_path=normalize_remote_path(req.check_path) if req.check_path and req.check_path.strip() else None,
            description=req.description.strip(),
            tags=[t.strip() for t in req.tags if t.strip()],
            builtin=False,
        )
        return self._save_manifest(manifest, reason="created")

    def import_manifest_json(self, raw_json: str) -> ModelManifest:
        cleaned = _extract_json_block(raw_json)
        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON invalido: {exc}") from exc
        if not isinstance(payload, dict):
            raise ValueError("O manifest deve ser um objeto JSON.")

        manifest = ModelManifest.model_validate(payload)
        slug = _slugify(manifest.id or manifest.name)
        if not manifest.model_id and manifest.hf_repo:
            manifest.model_id = manifest.hf_repo
        manifest.id = slug
        manifest.remote_dir = normalize_remote_path(manifest.remote_dir or "/content/models")
        if manifest.check_path and manifest.check_path.strip():
            manifest.check_path = normalize_remote_path(manifest.check_path)
        else:
            manifest.check_path = None
        manifest.builtin = False

        saved = self._save_manifest(manifest, reason="imported")
        if self.gpu is not None and (saved.gpu_target is not None or saved.vram_required_mib is not None):
            self.gpu.apply_manifest_hint(saved.gpu_target, saved.vram_required_mib)
        return saved

    def export_manifest_json(self, preset_id: str) -> dict[str, object] | None:
        item = self.get_preset(preset_id)
        if item is None:
            return None
        data = item.model_dump(exclude={"sync_state", "sync_message", "last_synced_at", "builtin"})
        return data

    def delete_preset(self, preset_id: str) -> bool:
        path = self._manifest_path(preset_id)
        with self._lock:
            if not path.is_file():
                return False
            path.unlink(missing_ok=True)
            self._sync_states.pop(preset_id, None)
            self._last_snapshot = self._scan_mtimes()
        self._notify_subscribers("models_changed", {"reason": "deleted", "id": preset_id, "at": _now_iso()})
        return True

    def _save_manifest(self, manifest: ModelManifest, *, reason: str) -> ModelManifest:
        path = self._manifest_path(manifest.id)
        disk_payload = manifest.model_dump(exclude={"sync_state", "sync_message", "last_synced_at"})
        with self._lock:
            self.config.ensure_dirs()
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(disk_payload, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
            self._last_snapshot = self._scan_mtimes()
            merged = self._attach_sync_locked(manifest)
        self._notify_subscribers("models_changed", {"reason": reason, "id": manifest.id, "at": _now_iso()})
        return merged

    def _set_sync_state(
        self,
        model_id: str,
        *,
        state: str,
        message: str,
    ) -> ModelManifest | None:
        with self._lock:
            self._sync_states[model_id] = {
                "sync_state": state,
                "sync_message": message,
                "last_synced_at": _now_iso(),
            }
            items = self._load_all_locked()
            target = next((m for m in items if m.id == model_id), None)
        self._notify_subscribers("models_changed", {"reason": "sync", "id": model_id, "at": _now_iso()})
        return target

    def sync_model(
        self,
        preset_id: str,
        session: str,
        *,
        install_if_missing: bool = False,
        start_after_install: bool = False,
    ) -> ModelSyncResponse:
        model = self.get_preset(preset_id)
        if model is None:
            raise KeyError("Modelo nao encontrado.")

        self._set_sync_state(model.id, state="syncing", message=f"Sincronizando com {session}...")
        if self.logs is not None:
            self.logs.append(f"[{session}] Iniciando sync do modelo '{model.name}' ({model.id})", source="sync")

        if install_if_missing:
            ok_install, install_msg = self._install_on_vm(model, session)
            if not ok_install:
                updated = self._set_sync_state(model.id, state="error", message=install_msg) or model
                return ModelSyncResponse(model=updated, ok=False, message=install_msg)

        if start_after_install and model.start_command:
            ok_start, start_msg = self._start_on_vm(model, session)
            if not ok_start:
                updated = self._set_sync_state(model.id, state="error", message=start_msg) or model
                return ModelSyncResponse(model=updated, ok=False, message=start_msg)

        probe_ok, probe_state, probe_msg = self._probe_model_state_on_vm(model, session)
        updated = self._set_sync_state(model.id, state=probe_state, message=probe_msg) or model
        if self.logs is not None:
            self.logs.append(
                f"[{session}] Sync '{model.name}': {probe_state} - {probe_msg}",
                source="sync",
                level="info" if probe_ok else "error",
            )
        return ModelSyncResponse(model=updated, ok=probe_ok, message=probe_msg)

    def _build_remote_env_preamble(self) -> str:
        token = self.hf.get_raw_token() if self.hf is not None else None
        if not token:
            return ""
        return f"import os\nos.environ['HF_TOKEN'] = {token!r}\nos.environ['HUGGING_FACE_HUB_TOKEN'] = {token!r}\n"

    def _run_vm_script_streaming(self, session: str, script: str, *, source: str) -> int:
        proc = self.runner.spawn_streaming(["exec", "-s", session, "--timeout", "600"], stdin_pipe=True)
        assert proc.stdin is not None
        assert proc.stdout is not None
        try:
            proc.stdin.write(script.encode("utf-8"))
            proc.stdin.close()
        except OSError:
            pass

        buf = ""
        fd = proc.stdout.fileno()
        try:
            while True:
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk.decode("utf-8", errors="replace")
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    if self.logs is not None and line.strip():
                        self.logs.append(f"[{session}] {line}", source=source)
            if self.logs is not None and buf.strip():
                self.logs.append(f"[{session}] {buf}", source=source)
            return proc.wait()
        finally:
            self.runner.registry.unregister(proc)

    def _install_on_vm(self, model: ModelManifest, session: str) -> tuple[bool, str]:
        env_code = self._build_remote_env_preamble() if (model.requires_hf_token or model.hf_repo) else ""
        if model.requires_hf_token and not env_code:
            return False, "Este modelo exige um token do Hugging Face configurado no app."

        steps: list[str] = ["import os, subprocess, sys"]
        if model.hf_repo:
            repo_dir = model.check_path or f"{model.remote_dir.rstrip('/')}/{model.id}"
            steps.extend(
                [
                    env_code.strip(),
                    "try:",
                    "    import huggingface_hub",
                    "except ImportError:",
                    "    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'huggingface_hub'])",
                    "from huggingface_hub import hf_hub_download, snapshot_download",
                    f"target_dir = {repo_dir!r}",
                    "os.makedirs(target_dir, exist_ok=True)",
                    "tok = os.environ.get('HF_TOKEN') or None",
                ]
            )
            if model.hf_files:
                steps.extend(
                    [
                        f"for fname in {model.hf_files!r}:",
                        "    print(f'Baixando {fname}...')",
                        f"    hf_hub_download(repo_id={model.hf_repo!r}, filename=fname, local_dir=target_dir, token=tok)",
                    ]
                )
            else:
                steps.extend(
                    [
                        f"print('Sincronizando repositorio {model.hf_repo!r}...')",
                        f"snapshot_download(repo_id={model.hf_repo!r}, local_dir=target_dir, token=tok)",
                    ]
                )

        if model.install_command:
            install_env = "os.environ.copy()"
            steps.extend(
                [
                    "print('Executando install_command...')",
                    f"subprocess.check_call({model.install_command!r}, shell=True, env={install_env})",
                ]
            )

        if not model.hf_repo and not model.install_command:
            return True, "Nenhum comando de instalacao definido; checando estado na VM."

        script = "\n".join(s for s in steps if s) + "\n"
        rc = self._run_vm_script_streaming(session, script, source="hf-install")
        if rc != 0:
            return False, f"Falha na instalacao/download na VM (codigo {rc}). Veja Logs ao Vivo."
        return True, "Instalacao/download concluido na VM."

    def _start_on_vm(self, model: ModelManifest, session: str) -> tuple[bool, str]:
        if not model.start_command:
            return False, "Nenhum start_command configurado."
        env_code = self._build_remote_env_preamble() if model.requires_hf_token else ""
        log_file = f"/tmp/aerolab_{model.id}.log"
        script = (
            "import os, subprocess\n"
            f"{env_code}"
            f"start_cmd = {model.start_command!r}\n"
            f"log_file = {log_file!r}\n"
            "lf = open(log_file, 'ab')\n"
            "subprocess.Popen(['bash', '-lc', start_cmd], stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True, env=os.environ.copy())\n"
            "print('SERVICO_DISPARADO')\n"
        )
        res = self.runner.run_command(["exec", "-s", session, "--timeout", "20"], stdin_text=script, timeout=30.0)
        if res.returncode != 0:
            return False, (res.stderr or res.stdout).strip() or "Erro ao iniciar servico na VM."
        return True, f"Servico iniciado em background (log: {log_file})."

    def _probe_model_state_on_vm(self, model: ModelManifest, session: str) -> tuple[bool, str, str]:
        check_dir = model.check_path or (f"{model.remote_dir.rstrip('/')}/{model.id}" if model.hf_repo else None)
        probe_script = (
            "import json, os, socket, urllib.request\n"
            f"check_path = {check_dir!r}\n"
            f"health_url = {model.health_url!r}\n"
            f"port = {model.port!r}\n"
            "installed = bool(check_path and os.path.exists(check_path) and (not os.path.isdir(check_path) or len(os.listdir(check_path)) > 0))\n"
            "running = False\n"
            "if health_url:\n"
            "    try:\n"
            "        with urllib.request.urlopen(health_url, timeout=2) as r:\n"
            "            running = 200 <= r.status < 400\n"
            "    except Exception:\n"
            "        running = False\n"
            "elif port:\n"
            "    try:\n"
            "        with socket.create_connection(('127.0.0.1', int(port)), timeout=1.5):\n"
            "            running = True\n"
            "    except OSError:\n"
            "        running = False\n"
            "print(json.dumps({'installed': installed, 'running': running}))\n"
        )
        res = self.runner.run_command(["exec", "-s", session, "--timeout", "15"], stdin_text=probe_script, timeout=25.0)
        if res.returncode != 0:
            msg = (res.stderr or res.stdout).strip() or "Falha ao consultar estado na VM."
            return False, "error", msg

        data = None
        for ln in reversed(res.stdout.splitlines()):
            s = ln.strip()
            if s.startswith("{"):
                try:
                    data = json.loads(s)
                    break
                except json.JSONDecodeError:
                    pass
        if not isinstance(data, dict):
            return False, "error", "Resposta inesperada ao checar modelo na VM."

        running = bool(data.get("running"))
        installed = bool(data.get("installed"))
        if running:
            return True, "running", "Ativo e respondendo na VM."
        if installed:
            return True, "installed", "Arquivos presentes na VM."
        return True, "idle", "Aguardando download/sincronizacao na VM."

    def probe_vm_models(self, session: str) -> ProbeModelsResponse:
        probe_code = (
            "import json, urllib.request\n"
            "try:\n"
            "    with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=4) as r:\n"
            "        data = json.loads(r.read().decode('utf-8'))\n"
            "        print(json.dumps([m.get('name') for m in data.get('models', []) if m.get('name')]))\n"
            "except Exception:\n"
            "    print('[]')\n"
        )
        res = self.runner.run_command(
            ["exec", "-s", session, "--timeout", "15"],
            stdin_text=probe_code,
            timeout=25.0,
        )
        if res.returncode != 0:
            return ProbeModelsResponse(
                models=[],
                message=(res.stderr or res.stdout).strip() or "Nao foi possivel consultar a VM.",
            )
        try:
            lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
            models = json.loads(lines[-1]) if lines else []
            if not isinstance(models, list):
                models = []
        except json.JSONDecodeError:
            models = []

        if not models:
            return ProbeModelsResponse(
                models=[],
                message="Nenhum servico de modelos local detectado na porta 11434 desta VM.",
            )
        return ProbeModelsResponse(
            models=[str(m) for m in models],
            message=f"{len(models)} modelo(s) detectado(s) na VM.",
        )

    def _attach_sync_locked(self, manifest: ModelManifest) -> ModelManifest:
        st = self._sync_states.get(manifest.id)
        if not st:
            return manifest
        return manifest.model_copy(update=st)

    def _load_all_locked(self) -> list[ModelManifest]:
        models_dir = self.config.models_dir
        if not models_dir.is_dir():
            return []
        loaded: list[ModelManifest] = []
        for item in sorted(models_dir.iterdir(), key=lambda p: p.name.lower()):
            if not (item.is_file() and item.name.endswith(MANIFEST_SUFFIX)):
                continue
            try:
                raw = json.loads(item.read_text(encoding="utf-8"))
                if not isinstance(raw, dict):
                    continue
                if not raw.get("id"):
                    raw["id"] = item.name[: -len(MANIFEST_SUFFIX)]
                manifest = ModelManifest.model_validate(raw)
                loaded.append(self._attach_sync_locked(manifest))
            except (OSError, json.JSONDecodeError, ValueError):
                continue
        return loaded
