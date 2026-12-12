import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from app.config import AppConfig
from app.core.colab_parsers import normalize_remote_path
from app.schemas import RemoteImageItem, SyncImagesResponse
from app.services.colab_service import ColabService


def _safe_session_dir_name(session: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", session) or "session"
    digest = hashlib.sha256(session.encode("utf-8")).hexdigest()[:8]
    return f"{clean}_{digest}"


def _safe_filename(name: str) -> str:
    base = Path(name).name
    if not base or base in (".", "..") or "/" in name or "\\" in name:
        raise ValueError(f"Nome de arquivo invalido: {name!r}")
    return base


class ImageService:
    """Manages syncing, caching, metadata sidecars, and safe serving of Colab images and videos."""

    def __init__(self, config: AppConfig, colab_service: ColabService) -> None:
        self.config = config
        self.colab_service = colab_service

    def ensure_session_cache_dir(self, session: str) -> Path:
        return self._session_cache_dir(session)

    def _session_cache_dir(self, session: str) -> Path:
        self.config.ensure_dirs()
        target = (self.config.image_cache_dir / _safe_session_dir_name(session)).resolve()
        cache_root = self.config.image_cache_dir.resolve()
        if not target.is_relative_to(cache_root):
            raise ValueError("Diretorio de cache invalido.")
        target.mkdir(parents=True, exist_ok=True)
        return target

    def get_cached_image_path(self, session: str, filename: str) -> Path:
        safe_name = _safe_filename(filename)
        cache_dir = self._session_cache_dir(session)
        resolved = (cache_dir / safe_name).resolve()
        if not resolved.is_relative_to(cache_dir) or not resolved.is_file():
            raise FileNotFoundError(f"Midia nao encontrada no cache: {safe_name}")
        return resolved

    def sync_images(self, session: str, remote_dir: str) -> SyncImagesResponse:
        norm_dir = normalize_remote_path(remote_dir)
        entries = self.colab_service.list_files(session, norm_dir)
        cache_dir = self._session_cache_dir(session)

        entry_names = {item.name for item in entries}
        media_items: list[RemoteImageItem] = []

        for item in entries:
            if not (item.is_image or item.is_video):
                continue
            safe_name = _safe_filename(item.name)
            local_file = (cache_dir / safe_name).resolve()
            if not local_file.is_relative_to(cache_dir):
                continue

            if not local_file.is_file():
                self.colab_service.download_file(session, item.path, local_file)

            metadata = None
            stem = Path(safe_name).stem
            meta_name = f"{stem}.json"
            if meta_name in entry_names:
                local_meta = (cache_dir / meta_name).resolve()
                if local_meta.is_relative_to(cache_dir):
                    if not local_meta.is_file():
                        try:
                            meta_remote = f"{norm_dir.rstrip('/')}/{meta_name}"
                            self.colab_service.download_file(session, meta_remote, local_meta)
                        except Exception:
                            pass
                    if local_meta.is_file():
                        try:
                            loaded = json.loads(local_meta.read_text(encoding="utf-8"))
                            if isinstance(loaded, dict):
                                metadata = loaded
                        except (OSError, json.JSONDecodeError):
                            metadata = None

            stat = local_file.stat()
            media_items.append(
                RemoteImageItem(
                    name=safe_name,
                    remote_path=item.path,
                    local_url=f"/api/v1/images/file/{session}/{safe_name}",
                    size_bytes=stat.st_size,
                    synced_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(
                        timespec="seconds"
                    ),
                    media_type="video" if item.is_video else "image",
                    metadata=metadata,
                )
            )

        return SyncImagesResponse(remote_dir=norm_dir, images=media_items)
