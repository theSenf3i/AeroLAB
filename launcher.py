import argparse
import os
import secrets
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

# Fast-path embedded `google-colab-cli` dispatch (used by AeroLAB.exe subprocesses)
if len(sys.argv) >= 2 and sys.argv[1] == "--colab-cli":
    sys.argv = ["colab", *sys.argv[2:]]
    from colab_cli.cli import main as _colab_cli_main

    raise SystemExit(_colab_cli_main())

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import uvicorn  # noqa: E402

from app.config import AppConfig  # noqa: E402
from app.main import create_app  # noqa: E402


def find_available_port(host: str = "127.0.0.1", preferred: int = 8765) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, preferred))
            return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


def wait_for_health(url: str, timeout_sec: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="AeroLAB desktop launcher")
    parser.add_argument("--headless-server", action="store_true", help="Run HTTP server only without opening pywebview")
    parser.add_argument("--demo", action="store_true", help="Run with simulated Colab CLI responses (no Google account needed)")
    parser.add_argument("--port", type=int, default=8765, help="Preferred localhost port")
    args = parser.parse_args()

    base_root = Path(getattr(sys, "_MEIPASS", ROOT_DIR)) if getattr(sys, "frozen", False) else ROOT_DIR
    data_root = Path.home() / ".aerolab" if getattr(sys, "frozen", False) else ROOT_DIR
    cfg = AppConfig(
        root_dir=data_root,
        dist_dir=base_root / "frontend" / "dist",
        demo_mode=bool(args.demo),
        api_token=secrets.token_urlsafe(32),
    )
    port = args.port if args.headless_server else find_available_port(cfg.host, args.port)
    app = create_app(cfg)

    if args.headless_server:
        uvicorn.run(app, host=cfg.host, port=port, log_level="warning", log_config=None)
        return 0

    import webview

    server = uvicorn.Server(uvicorn.Config(app, host=cfg.host, port=port, log_level="warning", log_config=None))
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    base_url = f"http://{cfg.host}:{port}"
    if not wait_for_health(f"{base_url}/api/v1/health", timeout_sec=10.0):
        server.should_exit = True
        return 1

    ico_path = base_root / "assets" / "aerolab.ico"
    window = webview.create_window(
        "AeroLAB",
        base_url,
        width=1280,
        height=820,
        min_size=(960, 640),
        background_color="#D9F1FF",
        text_select=True,
    )

    def _shutdown() -> None:
        server.should_exit = True
        ctx = getattr(app.state, "ctx", None)
        if ctx is not None:
            ctx.auth_flow.cancel_flow()
            ctx.runner.registry.cancel_all()

    if window is not None:
        window.events.closing += _shutdown

    try:
        webview.start(
            gui="edgechromium",
            icon=str(ico_path) if ico_path.is_file() else None,
            private_mode=False,
            storage_path=str(cfg.data_dir / "webview_profile"),
        )
    finally:
        _shutdown()
        server_thread.join(timeout=2.0)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
