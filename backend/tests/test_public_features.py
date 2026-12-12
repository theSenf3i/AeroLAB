import json
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.config import AppConfig
from app.context import build_context
from app.core.cli_runner import CliRunner
from app.main import create_app


def _make_app(tmp_path: Path, script_body: str = "", *, demo_mode: bool = False) -> tuple[TestClient, AppConfig]:
    cfg = AppConfig(root_dir=tmp_path, demo_mode=demo_mode)
    ctx = build_context(cfg)
    if not demo_mode:
        cli_script = tmp_path / "fake_colab.py"
        cli_script.write_text(script_body or "import sys\nsys.exit(0)\n", encoding="utf-8")
        runner = CliRunner(base_cmd=[sys.executable, str(cli_script)])
        ctx.runner = runner
        ctx.colab.runner = runner
        ctx.auth_flow.runner = runner
        ctx.gpu.runner = runner
        ctx.models.runner = runner
    ctx.auth_flow._browser_opener = MagicMock()
    ctx.hf._browser_opener = MagicMock()
    app = create_app(cfg, custom_ctx=ctx)
    return TestClient(app), cfg


class TestHfAndGpuAndOpenModels:
    def test_hf_token_lifecycle_and_secret_redaction(self, tmp_path: Path) -> None:
        secret = "hf_test_secret_token_987654"
        script = (
            "import sys\n"
            "cmd = sys.argv[1]\n"
            "if cmd == 'exec':\n"
            "    _ = sys.stdin.read()\n"
            f"    print('debug leak check: {secret}')\n"
            "    print('{\"installed\": true, \"running\": false}')\n"
        )
        client, _ = _make_app(tmp_path, script)
        with client:
            r0 = client.get("/api/v1/settings/huggingface")
            assert r0.status_code == 200
            assert r0.json()["configured"] is False
            assert r0.json()["masked_token"] is None
            assert r0.json()["tokens_url"] == "https://huggingface.co/settings/tokens"

            r_set = client.put("/api/v1/settings/huggingface", json={"token": secret})
            assert r_set.status_code == 200
            assert r_set.json()["configured"] is True
            assert secret not in json.dumps(r_set.json())
            assert r_set.json()["masked_token"] == "hf_te...7654"

            r_open = client.post("/api/v1/settings/huggingface/open-portal")
            assert r_open.status_code == 200
            assert r_open.json()["url"] == "https://huggingface.co/settings/tokens"

            # Import manifest with markdown fences and sync with install_if_missing
            manifest = {
                "name": "Example HF Model",
                "kind": "huggingface",
                "hf_repo": "example-org/sample-weights",
                "requires_hf_token": True,
                "gpu_target": "L4",
                "vram_required_mib": 12000,
                "check_path": "/content/models/example-hf-model",
            }
            fenced = f"```json\n{json.dumps(manifest)}\n```"
            r_imp = client.post(
                "/api/v1/models/import",
                json={
                    "manifest_json": fenced,
                    "session": "demo-sess",
                    "auto_sync": True,
                    "install_if_missing": True,
                },
            )
            assert r_imp.status_code == 201
            body = r_imp.json()
            assert body["ok"] is True
            assert body["model"]["sync_state"] == "installed"
            assert (tmp_path / "models" / f"{body['model']['id']}.colab-model.json").is_file()

            # Logs must redact the HF token
            logs = client.get("/api/v1/logs").json()
            joined = "\n".join(item["message"] for item in logs)
            assert secret not in joined
            assert "***REDACTED***" in joined

            # GPU hint was applied while live VRAM metrics remain null until probed
            gpu = client.get("/api/v1/gpu").json()
            assert gpu["configured"] is True
            assert gpu["source"] == "manifest"
            assert gpu["gpu_name"] == "L4"
            assert gpu["vram_required_mib"] == 12000
            assert gpu["vram_used_mib"] is None

            # Export clean manifest
            exp = client.get(f"/api/v1/models/{body['model']['id']}/export")
            assert exp.status_code == 200
            assert "sync_state" not in exp.json()

            assert client.delete("/api/v1/settings/huggingface").json()["configured"] is False

    def test_gpu_starts_all_null_and_updates_via_manual_and_nvidia_smi(self, tmp_path: Path) -> None:
        script = (
            "import json, sys\n"
            "if sys.argv[1] == 'exec':\n"
            "    _ = sys.stdin.read()\n"
            "    print(json.dumps({'ok': True, 'line': 'Tesla T4, 15360, 2048, 13312, 48, 12'}))\n"
        )
        client, _ = _make_app(tmp_path, script)
        with client:
            g0 = client.get("/api/v1/gpu").json()
            assert g0["configured"] is False
            assert g0["source"] == "unconfigured"
            assert g0["gpu_name"] is None
            assert g0["vram_total_mib"] is None
            assert g0["vram_used_mib"] is None
            assert g0["vram_free_mib"] is None
            assert g0["temp_c"] is None
            assert g0["util_pct"] is None

            g1 = client.put(
                "/api/v1/gpu/config",
                json={"gpu_name": "T4", "vram_total_mib": 15360, "vram_required_mib": 8192},
            ).json()
            assert g1["configured"] is True
            assert g1["source"] == "manual"
            assert g1["vram_total_mib"] == 15360
            assert g1["vram_used_mib"] is None

            g2 = client.post("/api/v1/gpu/probe", params={"session": "main-t4"}).json()
            assert g2["source"] == "nvidia-smi"
            assert g2["gpu_name"] == "Tesla T4"
            assert g2["vram_total_mib"] == 15360
            assert g2["vram_used_mib"] == 2048
            assert g2["vram_free_mib"] == 13312
            assert g2["temp_c"] == 48
            assert g2["util_pct"] == 12

            g3 = client.delete("/api/v1/gpu").json()
            assert g3["configured"] is False
            assert g3["gpu_name"] is None

    def test_disk_watcher_detects_new_manifest_file(self, tmp_path: Path) -> None:
        client, cfg = _make_app(tmp_path)
        with client:
            ctx = client.app.state.ctx
            q, snapshot = ctx.models.subscribe_events()
            assert snapshot == []
            ctx.models.stop_watcher()
            ctx.models.start_watcher(interval_sec=0.05)

            manifest_file = cfg.models_dir / "disk-added.colab-model.json"
            manifest_file.write_text(
                json.dumps({"name": "Disk Added Model", "kind": "custom_script"}),
                encoding="utf-8",
            )
            ev, data = q.get(timeout=2.0)
            assert ev == "models_changed"
            assert data["reason"] == "disk_watch"
            ctx.models.unsubscribe_events(q)

            models = client.get("/api/v1/models").json()
            assert len(models) == 1
            assert models[0]["id"] == "disk-added"

    def test_demo_mode_end_to_end(self, tmp_path: Path) -> None:
        client, _ = _make_app(tmp_path, demo_mode=True)
        with client:
            auth = client.get("/api/v1/auth/status").json()
            assert auth["demo_mode"] is True
            assert auth["authenticated"] is True
            assert auth["email"] == "demo@example.com"

            usage = client.get("/api/v1/usage").json()
            assert usage["balance"] == 92.4

            sessions = client.get("/api/v1/sessions").json()
            assert sessions[0]["name"] == "demo-gpu-l4"

            # GPU still starts null until user probes or configures
            assert client.get("/api/v1/gpu").json()["gpu_name"] is None
            probed = client.post("/api/v1/gpu/probe", params={"session": "demo-gpu-l4"}).json()
            assert probed["gpu_name"] == "NVIDIA L4"
            assert probed["vram_total_mib"] == 23034

    def test_resolve_colab_executable_frozen_and_embedded(self, monkeypatch) -> None:
        from app.core.cli_runner import resolve_colab_executable

        # Embedded in current venv / module should resolve cleanly without external PATH
        cmd = resolve_colab_executable()
        assert len(cmd) >= 1

        # Frozen PyInstaller binary dispatches to [sys.executable, "--colab-cli"]
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        assert resolve_colab_executable() == [sys.executable, "--colab-cli"]
