import threading
from dataclasses import dataclass, field

from app.adapters.image_generator import ImageGeneratorAdapter, UnconfiguredImageGeneratorAdapter
from app.config import AppConfig
from app.core.cli_runner import CliRunner
from app.core.demo_runner import DemoCliRunner
from app.services.auth_flow_service import AuthFlowService
from app.services.colab_service import ColabService
from app.services.gpu_service import GpuService
from app.services.hf_service import HfSettingsService
from app.services.image_service import ImageService
from app.services.log_service import LogStreamService
from app.services.model_registry import ModelRegistryService


@dataclass
class AppContext:
    """Shared dependency container attached to FastAPI app.state."""

    config: AppConfig
    runner: CliRunner
    colab: ColabService
    auth_flow: AuthFlowService
    images: ImageService
    logs: LogStreamService
    hf: HfSettingsService
    gpu: GpuService
    models: ModelRegistryService
    image_adapter: ImageGeneratorAdapter
    active_runs_lock: threading.Lock = field(default_factory=threading.Lock)
    active_runs: dict[str, dict[str, object]] = field(default_factory=dict)


def build_context(config: AppConfig | None = None) -> AppContext:
    cfg = config or AppConfig()
    cfg.ensure_dirs()
    runner: CliRunner = DemoCliRunner() if cfg.demo_mode else CliRunner()
    logs = LogStreamService()
    colab = ColabService(cfg, runner, logs=logs)
    auth_flow = AuthFlowService(runner)
    images = ImageService(cfg, colab)
    hf = HfSettingsService(cfg, logs=logs)
    gpu = GpuService(cfg, runner, logs=logs)
    models = ModelRegistryService(cfg, runner, logs=logs, hf=hf, gpu=gpu)
    adapter = UnconfiguredImageGeneratorAdapter()
    if cfg.demo_mode:
        logs.append("AeroLAB iniciado em modo --demo (dados simulados).", source="system")
    return AppContext(
        config=cfg,
        runner=runner,
        colab=colab,
        auth_flow=auth_flow,
        images=images,
        logs=logs,
        hf=hf,
        gpu=gpu,
        models=models,
        image_adapter=adapter,
    )
