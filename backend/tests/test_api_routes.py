import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.config import AppConfig
from app.context import build_context
from app.core.cli_runner import CliRunner
from app.main import create_app


def _make_fake_cli_app(tmp_path: Path, script_body: str) -> tuple[TestClient, AppConfig]:
    cli_script = tmp_path / "fake_colab.py"
    cli_script.write_text(script_body, encoding="utf-8")

    cfg = AppConfig(root_dir=tmp_path)
    ctx = build_context(cfg)
    runner = CliRunner(base_cmd=[sys.executable, str(cli_script)])
    ctx.runner = runner
    ctx.colab.runner = runner
    ctx.auth_flow.runner = runner
    ctx.auth_flow._browser_opener = MagicMock()
    ctx.models.runner = runner

    app = create_app(cfg, custom_ctx=ctx)
    return TestClient(app), cfg


class TestApiRoutes:
    def test_health_and_unauthenticated_guards(self, tmp_path: Path) -> None:
        script = "import sys\nsys.exit(1)\n"
        client, _ = _make_fake_cli_app(tmp_path, script)
        with client:
            r_health = client.get("/api/v1/health", headers={"Origin": "null"})
            assert r_health.status_code == 200
            assert r_health.headers.get("access-control-allow-origin") != "null"
            assert r_health.json()["app"] == "AeroLAB"

            # Unauthenticated option-injection attempt on session query must be rejected
            assert client.post("/api/v1/gpu/probe", params={"session": "--all"}).status_code == 400

            r_auth = client.get("/api/v1/auth/status")
            assert r_auth.status_code == 200
            assert r_auth.json()["authenticated"] is False

            # Polling endpoints must reject cleanly when unauthenticated
            assert client.get("/api/v1/usage").status_code == 401
            assert client.get("/api/v1/sessions").status_code == 401

    def test_usage_is_strictly_readonly_and_tracks_peak_per_account(self, tmp_path: Path) -> None:
        state_file = tmp_path / "bal.txt"
        state_file.write_text("84.50", encoding="utf-8")
        script = (
            "import sys\n"
            "from pathlib import Path\n"
            "cmd = sys.argv[1]\n"
            "if cmd == 'whoami':\n"
            "    print('Auth provider: oauth2')\n"
            "    print('Email:         user1@example.com')\n"
            "    print('Expires in:    55m')\n"
            "elif cmd == 'usage':\n"
            f"    bal = Path({str(state_file)!r}).read_text(encoding='utf-8').strip()\n"
            "    print(f'Current balance: {bal} compute units')\n"
            "    print('Usage rate: 2.00/hr')\n"
            "    print('Active assignments: 1')\n"
        )
        client, _ = _make_fake_cli_app(tmp_path, script)
        with client:
            # No write methods allowed on usage
            assert client.put("/api/v1/usage", json={"peak_balance": 999}).status_code == 405
            assert client.post("/api/v1/usage", json={"peak_balance": 999}).status_code == 405

            r1 = client.get("/api/v1/usage")
            assert r1.status_code == 200
            d1 = r1.json()
            assert d1["balance"] == 84.5
            assert d1["peak_balance"] == 84.5
            assert d1["fill_percent"] == 100.0
            assert d1["estimated_hours_remaining"] == 42.25

            # Lower balance keeps synced peak 84.5
            state_file.write_text("42.25", encoding="utf-8")
            d2 = client.get("/api/v1/usage").json()
            assert d2["balance"] == 42.25
            assert d2["peak_balance"] == 84.5
            assert d2["fill_percent"] == 50.0

            # Higher balance (top-up) raises synced peak automatically
            state_file.write_text("120.00", encoding="utf-8")
            d3 = client.get("/api/v1/usage").json()
            assert d3["peak_balance"] == 120.0
            assert d3["fill_percent"] == 100.0
            assert len(d3["history"]) == 3

    def test_sessions_models_chat_sse_and_images_contracts(self, tmp_path: Path) -> None:
        args_log = tmp_path / "args.json"
        script = (
            "import json, sys\n"
            "from pathlib import Path\n"
            "cmd = sys.argv[1]\n"
            "if cmd == 'whoami':\n"
            "    print('Auth provider: oauth2')\n"
            "    print('Email:         user1@example.com')\n"
            "elif cmd == 'sessions':\n"
            "    print('[main-t4] ep-1 | Hardware: T4 | Shape: Standard | Variant: GPU')\n"
            "elif cmd == 'status':\n"
            "    print('[main-t4] ep-1 | Hardware: T4 | Shape: Standard | Variant: GPU | Status: IDLE')\n"
            "elif cmd == 'new':\n"
            f"    Path({str(args_log)!r}).write_text(json.dumps(sys.argv[1:]), encoding='utf-8')\n"
            "    print('[colab] Session READY.')\n"
            "elif cmd == 'exec':\n"
            "    code = sys.stdin.read()\n"
            "    if '--output-image' in sys.argv:\n"
            "        idx = sys.argv.index('--output-image')\n"
            "        Path(sys.argv[idx + 1]).write_bytes(b'\\x89PNG\\r\\n\\x1a\\nFAKE')\n"
            "    print('EXEC_OK:' + code.strip())\n"
            "elif cmd == 'ls':\n"
            "    print('sub/')\n"
            "    print('render.png')\n"
            "    print('render.json')\n"
            "elif cmd == 'download':\n"
            "    remote, local = sys.argv[-2], sys.argv[-1]\n"
            "    if remote.endswith('.json'):\n"
            "        Path(local).write_text(json.dumps({'prompt': 'aero sky'}), encoding='utf-8')\n"
            "    else:\n"
            "        Path(local).write_bytes(b'PNGDATA')\n"
        )
        client, _ = _make_fake_cli_app(tmp_path, script)
        with client:
            r_sess = client.get("/api/v1/sessions")
            assert r_sess.status_code == 200
            assert r_sess.json()[0]["name"] == "main-t4"
            assert r_sess.json()[0]["status"] == "IDLE"

            # V5E1 ignores high_mem automatically
            r_new = client.post(
                "/api/v1/sessions",
                json={"name": "tpu-job", "accelerator": "V5E1", "high_mem": True},
            )
            assert r_new.status_code == 201
            recorded = json.loads(args_log.read_text(encoding="utf-8"))
            assert "--tpu" in recorded and "V5E1" in recorded
            assert "--high-mem" not in recorded

            # Images sync + serve + path traversal defense
            r_sync = client.get("/api/v1/images/sync", params={"session": "main-t4", "remote_dir": "/content/outputs"})
            assert r_sync.status_code == 200
            imgs = r_sync.json()["images"]
            assert len(imgs) == 1
            assert imgs[0]["metadata"] == {"prompt": "aero sky"}
            assert client.get(imgs[0]["local_url"]).status_code == 200
            assert client.get("/api/v1/images/file/main-t4/../../secret.txt").status_code in (400, 404)

            r_gen = client.post(
                "/api/v1/images/generate",
                json={"session": "main-t4", "prompt": "frutiger aero glass"},
            )
            assert r_gen.status_code == 501

            # Models CRUD starts completely empty
            r_m = client.get("/api/v1/models")
            assert r_m.status_code == 200
            assert r_m.json() == []
            r_add = client.post(
                "/api/v1/models",
                json={"name": "Sample Model", "kind": "huggingface", "model_id": "org/my-model"},
            )
            assert r_add.status_code == 201
            pid = r_add.json()["id"]
            assert client.delete(f"/api/v1/models/{pid}").status_code == 200
            assert client.delete(f"/api/v1/models/{pid}").status_code == 404

    def test_extra_routes_sessions_files_probe_auth_and_spa(self, tmp_path: Path) -> None:
        script = (
            "import json, sys\n"
            "from pathlib import Path\n"
            "cmd = sys.argv[1]\n"
            "if cmd == 'whoami':\n"
            "    print('Auth provider: oauth2')\n"
            "    print('Email:         user2@example.com')\n"
            "elif cmd == 'restart-kernel':\n"
            "    print('Kernel restarted')\n"
            "elif cmd == 'stop':\n"
            "    print('Stopped')\n"
            "elif cmd == 'url':\n"
            "    print('https://colab.research.google.com/notebooks/empty.ipynb?dbu=%2Ftun%2Fm%2Fep1')\n"
            "elif cmd == 'log':\n"
            "    out = sys.argv[sys.argv.index('-o') + 1]\n"
            "    Path(out).write_text('{\"cells\": []}', encoding='utf-8')\n"
            "elif cmd == 'logout':\n"
            "    print('[colab] Logged out.')\n"
            "elif cmd == 'exec':\n"
            "    print('[\"sample-model:latest\", \"custom-model:7b\"]')\n"
            "elif cmd == 'ls':\n"
            "    print('sub/')\n"
            "    print('a.png')\n"
            "elif cmd == 'upload':\n"
            "    print('Uploaded')\n"
            "elif cmd == 'rm':\n"
            "    print('Deleted')\n"
            "elif cmd == 'download':\n"
            "    remote, local = sys.argv[-2], sys.argv[-1]\n"
            "    Path(local).write_bytes(b'\\x89PNG\\r\\n\\x1a\\nPREVIEW')\n"
        )
        dist = tmp_path / "frontend" / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text("<html><body>AeroLAB</body></html>", encoding="utf-8")

        client, cfg = _make_fake_cli_app(tmp_path, script)
        with client:
            assert client.get("/").status_code == 200
            assert client.get("/api/v1/images/adapter-status").json()["configured"] is False
            assert client.post("/api/v1/sessions/main-t4/restart").status_code == 200
            assert client.delete("/api/v1/sessions/main-t4").status_code == 200
            assert client.delete("/api/v1/sessions/all").status_code == 200
            assert client.get("/api/v1/sessions/main-t4/log-export?fmt=ipynb").status_code == 200
            assert client.get("/api/v1/sessions/main-t4/log-export?fmt=exe").status_code == 400

            r_files = client.get("/api/v1/images/files", params={"session": "main-t4", "path": "/content"})
            assert r_files.status_code == 200
            assert len(r_files.json()) == 2

            r_up = client.post(
                "/api/v1/images/upload",
                data={"session": "main-t4", "remote_dir": "/content/outputs"},
                files={"file": ("test.png", b"PNG", "image/png")},
            )
            assert r_up.status_code == 201
            assert client.delete(
                "/api/v1/images/remote",
                params={"session": "main-t4", "remote_path": "/content/outputs/a.png"},
            ).status_code == 200
            assert client.delete(
                "/api/v1/images/remote",
                params={"session": "main-t4", "remote_path": "/content/../bad"},
            ).status_code == 400

            r_dl_inline = client.get(
                "/api/v1/images/download",
                params={"session": "main-t4", "remote_path": "/content/outputs/a.png", "download": "false"},
            )
            assert r_dl_inline.status_code == 200
            assert r_dl_inline.content.endswith(b"PREVIEW")
            assert "attachment" not in r_dl_inline.headers.get("content-disposition", "")

            r_dl_attach = client.get(
                "/api/v1/images/download",
                params={"session": "main-t4", "remote_path": "/content/outputs/a.png", "download": "true"},
            )
            assert r_dl_attach.status_code == 200
            assert "attachment" in r_dl_attach.headers.get("content-disposition", "")

            assert client.get(
                "/api/v1/images/download",
                params={"session": "main-t4", "remote_path": "/content/../secret.png"},
            ).status_code == 400

            r_probe = client.post("/api/v1/models/probe-vm", json={"session": "main-t4"})
            assert r_probe.status_code == 200
            assert r_probe.json()["models"] == ["sample-model:latest", "custom-model:7b"]

            assert client.post("/api/v1/auth/logout").status_code == 200
            assert client.post("/api/v1/auth/cancel").status_code == 200
            assert client.get("/v1/nonexistent").status_code == 404
            assert client.get("/api/v1/nonexistent").status_code == 404

    def test_cookie_csrf_cross_port_defense_and_log_export_redaction(self, tmp_path: Path) -> None:
        script = (
            "import sys\n"
            "from pathlib import Path\n"
            "cmd = sys.argv[1]\n"
            "if cmd == 'log':\n"
            "    out = sys.argv[sys.argv.index('-o') + 1]\n"
            "    tok = 'hf_' + ('Z' * 24)\n"
            "    Path(out).write_text('token=' + tok, encoding='utf-8')\n"
            "elif cmd == 'logout':\n"
            "    print('[colab] Logged out.')\n"
        )
        cli_script = tmp_path / "fake_colab_sec.py"
        cli_script.write_text(script, encoding="utf-8")

        cfg = AppConfig(root_dir=tmp_path, api_token="local-secret-token-123")
        ctx = build_context(cfg)
        runner = CliRunner(base_cmd=[sys.executable, str(cli_script)])
        ctx.runner = runner
        ctx.colab.runner = runner
        app = create_app(cfg, custom_ctx=ctx)

        with TestClient(app) as client:
            client.cookies.set("aerolab_token", "local-secret-token-123")

            # Cross-port localhost Origin must be rejected on state-changing cookie auth
            r_cross_port = client.post(
                "/api/v1/auth/logout",
                headers={"Origin": "http://127.0.0.1:3000"},
            )
            assert r_cross_port.status_code == 403

            # Cross-site Sec-Fetch-Site must be rejected on state-changing cookie auth
            r_cross_site = client.post(
                "/api/v1/auth/logout",
                headers={"Sec-Fetch-Site": "cross-site"},
            )
            assert r_cross_site.status_code == 403

            # Same-origin cookie mutation succeeds
            r_same_origin = client.post(
                "/api/v1/auth/logout",
                headers={"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"},
            )
            assert r_same_origin.status_code == 200

            # Exported log file scrubs hf_... secrets
            r_exp = client.get("/api/v1/sessions/main-t4/log-export?fmt=txt")
            assert r_exp.status_code == 200
            assert "hf_" not in r_exp.text
            assert "***REDACTED***" in r_exp.text

