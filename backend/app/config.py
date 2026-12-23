from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    """Runtime configuration for the AeroLAB local backend."""

    host: str = "127.0.0.1"
    port: int = 8765
    root_dir: Path = Path(__file__).resolve().parents[2]
    dist_dir: Path | None = None
    active_poll_sec: int = 15
    idle_poll_sec: int = 60
    demo_mode: bool = False
    api_token: str | None = None

    @property
    def data_dir(self) -> Path:
        return self.root_dir / "data"

    @property
    def models_dir(self) -> Path:
        return self.root_dir / "models"

    @property
    def image_cache_dir(self) -> Path:
        return self.data_dir / "image_cache"

    @property
    def exports_dir(self) -> Path:
        return self.data_dir / "exports"

    @property
    def quota_baseline_path(self) -> Path:
        return self.data_dir / "quota_baseline.json"

    @property
    def models_registry_path(self) -> Path:
        return self.data_dir / "models.json"

    @property
    def hf_config_path(self) -> Path:
        return self.data_dir / "hf_config.json"

    @property
    def gpu_config_path(self) -> Path:
        return self.data_dir / "gpu_config.json"

    @property
    def frontend_dist_dir(self) -> Path:
        return self.dist_dir if self.dist_dir is not None else (self.root_dir / "frontend" / "dist")

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.image_cache_dir.mkdir(parents=True, exist_ok=True)
        self.exports_dir.mkdir(parents=True, exist_ok=True)
