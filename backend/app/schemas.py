from typing import Literal
from urllib.parse import urlsplit
from pydantic import BaseModel, Field, field_validator


AcceleratorName = Literal["CPU", "T4", "L4", "G4", "A100", "H100", "V5E1", "V6E1"]
ModelKind = Literal["huggingface", "ollama_vm", "openai_compat", "custom_script"]
ModelState = Literal["unconfigured", "idle", "syncing", "installed", "running", "error"]


class AuthStatusResponse(BaseModel):
    authenticated: bool
    email: str | None = None
    provider: str | None = None
    expires_in: str | None = None
    flow_active: bool = False
    flow_id: str | None = None
    auth_url: str | None = None
    awaiting_code: bool = False
    demo_mode: bool = False


class StartAuthRequest(BaseModel):
    logout_first: bool = True


class StartAuthResponse(BaseModel):
    flow_id: str


class AuthCodeRequest(BaseModel):
    flow_id: str = Field(min_length=1)
    code: str = Field(min_length=1)


class OpenUrlRequest(BaseModel):
    flow_id: str = Field(min_length=1)
    auto: bool = False


class OpenUrlResponse(BaseModel):
    opened: bool
    reason: str | None = None


class UsagePoint(BaseModel):
    timestamp: str
    balance: float
    rate_hourly: float


class UsageResponse(BaseModel):
    """Strictly read-only quota telemetry synced from `colab usage`."""

    balance: float
    rate_hourly: float
    assignments_count: int
    estimated_hours_remaining: float | None
    peak_balance: float
    fill_percent: float
    synced_at: str
    history: list[UsagePoint] = Field(default_factory=list)


class SessionInfo(BaseModel):
    name: str
    endpoint: str
    hardware: str
    shape: str
    variant: str
    status: str = "UNKNOWN"
    last_execution: str | None = None
    is_orphan: bool = False


class CreateSessionRequest(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")
    accelerator: AcceleratorName = "L4"
    high_mem: bool = False


class ModelManifest(BaseModel):
    """Open, user-owned model manifest stored as `models/<id>.colab-model.json`."""

    schema_version: str = "1.0"
    id: str = Field(default="", max_length=64)
    name: str = Field(min_length=1, max_length=80)
    kind: ModelKind = "huggingface"
    model_id: str | None = Field(default=None, max_length=160)
    hf_repo: str | None = Field(default=None, max_length=160)
    hf_files: list[str] = Field(default_factory=list)
    requires_hf_token: bool = False
    gpu_target: str | None = Field(default=None, max_length=32)
    vram_required_mib: int | None = Field(default=None, ge=0)
    remote_dir: str = Field(default="/content/models", max_length=240)
    install_command: str | None = None
    start_command: str | None = None
    script_template: str | None = None
    port: int | None = Field(default=None, ge=1, le=65535)
    health_url: str | None = Field(default=None, max_length=240)
    check_path: str | None = Field(default=None, max_length=240)
    description: str = Field(default="", max_length=400)
    tags: list[str] = Field(default_factory=list)
    builtin: bool = False

    # Runtime sync status fields (populated dynamically, not required in disk JSON)
    sync_state: ModelState = "idle"
    sync_message: str | None = None
    last_synced_at: str | None = None

    @field_validator("hf_repo")
    @classmethod
    def validate_hf_repo(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if any(ch in cleaned for ch in ("\n", "\r", ";", "&", "|", "`", "$", " ")):
            raise ValueError("hf_repo contem caracteres invalidos.")
        return cleaned


    @field_validator("hf_files")
    @classmethod
    def validate_hf_files(cls, files: list[str]) -> list[str]:
        cleaned: list[str] = []
        for entry in files:
            s = entry.strip().replace("\\", "/")
            if not s:
                continue
            if s.startswith("/") or ".." in s.split("/") or any(ord(ch) < 32 for ch in s):
                raise ValueError(f"hf_files contem caminho invalido: {entry!r}")
            cleaned.append(s)
        return cleaned

    @field_validator("health_url")
    @classmethod
    def validate_health_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = urlsplit(cleaned)
        if parsed.scheme not in ("http", "https") or parsed.hostname not in ("127.0.0.1", "localhost"):
            raise ValueError("health_url deve usar http/https apontando para 127.0.0.1 ou localhost.")
        return cleaned


class CreateModelPresetRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    kind: ModelKind = "huggingface"
    model_id: str | None = Field(default=None, max_length=160)
    hf_repo: str | None = Field(default=None, max_length=160)
    hf_files: list[str] = Field(default_factory=list)
    requires_hf_token: bool = False
    gpu_target: str | None = Field(default=None, max_length=32)
    vram_required_mib: int | None = Field(default=None, ge=0)
    remote_dir: str = Field(default="/content/models", max_length=240)
    install_command: str | None = None
    start_command: str | None = None
    script_template: str | None = None
    port: int | None = Field(default=None, ge=1, le=65535)
    health_url: str | None = Field(default=None, max_length=240)
    check_path: str | None = Field(default=None, max_length=240)
    description: str = Field(default="", max_length=400)
    tags: list[str] = Field(default_factory=list)


class ImportManifestRequest(BaseModel):
    manifest_json: str = Field(min_length=2)
    session: str | None = None
    auto_sync: bool = False
    install_if_missing: bool = False


class SyncModelRequest(BaseModel):
    session: str = Field(min_length=1)
    install_if_missing: bool = False
    start_after_install: bool = False


class ModelSyncResponse(BaseModel):
    model: ModelManifest
    ok: bool
    message: str


class ProbeModelsRequest(BaseModel):
    session: str = Field(min_length=1)


class ProbeModelsResponse(BaseModel):
    models: list[str] = Field(default_factory=list)
    message: str


class HfTokenStatusResponse(BaseModel):
    configured: bool
    masked_token: str | None = None
    tokens_url: str = "https://huggingface.co/settings/tokens"


class SetHfTokenRequest(BaseModel):
    token: str = Field(min_length=4, max_length=300)


class GpuTelemetryResponse(BaseModel):
    """Starts completely null until configured manually, by manifest, or probed via nvidia-smi."""

    configured: bool = False
    source: Literal["unconfigured", "manual", "manifest", "nvidia-smi"] = "unconfigured"
    gpu_name: str | None = None
    vram_total_mib: int | None = None
    vram_used_mib: int | None = None
    vram_free_mib: int | None = None
    temp_c: int | None = None
    util_pct: int | None = None
    vram_required_mib: int | None = None
    session: str | None = None
    updated_at: str | None = None
    message: str | None = None


class GpuManualConfigRequest(BaseModel):
    gpu_name: str | None = Field(default=None, max_length=80)
    vram_total_mib: int | None = Field(default=None, ge=0, le=1048576)
    vram_required_mib: int | None = Field(default=None, ge=0, le=1048576)


class RemoteFileItem(BaseModel):
    name: str
    path: str
    is_dir: bool
    is_image: bool
    is_video: bool = False


class RemoteImageItem(BaseModel):
    name: str
    remote_path: str
    local_url: str
    size_bytes: int
    synced_at: str
    media_type: Literal["image", "video"] = "image"
    metadata: dict | None = None


class SyncImagesResponse(BaseModel):
    remote_dir: str
    images: list[RemoteImageItem] = Field(default_factory=list)


class GenerateImageRequest(BaseModel):
    session: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    negative_prompt: str = ""
    model_preset: str = ""
    width: int = Field(default=1024, ge=512, le=1536)
    height: int = Field(default=1024, ge=512, le=1536)
    steps: int = Field(default=26, ge=1, le=100)
    cfg_scale: float = Field(default=3.8, ge=1.0, le=20.0)
    seed: int = -1
    init_image_name: str | None = None
    denoise: float = Field(default=0.68, ge=0.2, le=0.98)
    output_dir: str = "/content/outputs"


class GenerateVideoRequest(BaseModel):
    session: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    negative_prompt: str = ""
    mode: Literal["t2v", "i2v"] = "t2v"
    init_image_name: str | None = None
    i2v_strength: float = Field(default=0.7, ge=0.1, le=1.0)
    width: int = Field(default=768, ge=512, le=1280)
    height: int = Field(default=512, ge=384, le=1280)
    duration_sec: float = Field(default=4.0, ge=1.0, le=8.0)
    fps: int = Field(default=24, ge=12, le=30)
    seed: int = -1
    output_dir: str = "/content/outputs"


class ActionMessageResponse(BaseModel):
    ok: bool
    message: str
    url: str | None = None
