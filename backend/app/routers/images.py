from pathlib import Path
import mimetypes
from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse

from app.adapters.image_generator import ADAPTER_TEMPLATE_SNIPPET, GeneratorNotConfiguredError
from app.core.colab_parsers import normalize_remote_path
from app.schemas import (
    ActionMessageResponse,
    GenerateImageRequest,
    GenerateVideoRequest,
    RemoteFileItem,
    RemoteImageItem,
    SyncImagesResponse,
)
from app.services.colab_service import ColabCliError

router = APIRouter(prefix="/api/v1/images", tags=["images"])


@router.get("/files", response_model=list[RemoteFileItem])
def list_remote_files(
    request: Request,
    session: str = Query(min_length=1),
    path: str = Query(default="/content"),
) -> list[RemoteFileItem]:
    ctx = request.app.state.ctx
    try:
        return ctx.colab.list_files(session, path)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/sync", response_model=SyncImagesResponse)
def sync_images(
    request: Request,
    session: str = Query(min_length=1),
    remote_dir: str = Query(default="/content/outputs"),
) -> SyncImagesResponse:
    ctx = request.app.state.ctx
    try:
        return ctx.images.sync_images(session, remote_dir)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/file/{session}/{filename:path}")
def serve_cached_image(session: str, filename: str, request: Request) -> FileResponse:
    ctx = request.app.state.ctx
    try:
        path = ctx.images.get_cached_image_path(session, filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    media_type, _ = mimetypes.guess_type(path.name)
    return FileResponse(path, filename=path.name, media_type=media_type or "application/octet-stream")


@router.get("/download")
def download_remote_file(
    request: Request,
    session: str = Query(min_length=1),
    remote_path: str = Query(min_length=1),
    download: bool = Query(default=False),
) -> FileResponse:
    ctx = request.app.state.ctx
    try:
        norm = normalize_remote_path(remote_path)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    safe_name = Path(norm).name
    if not safe_name or safe_name in (".", ".."):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Caminho remoto invalido.")

    cache_dir = ctx.images.ensure_session_cache_dir(session).resolve()
    local_file = (cache_dir / safe_name).resolve()
    if not local_file.is_relative_to(cache_dir):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Caminho local invalido.")

    try:
        ctx.colab.download_file(session, norm, local_file)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    if not local_file.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arquivo nao encontrado apos download.")

    media_type, _ = mimetypes.guess_type(safe_name)
    if media_type is None and safe_name.lower().endswith((".log", ".json", ".jsonl", ".md", ".txt", ".yaml", ".yml")):
        media_type = "text/plain; charset=utf-8"
    return FileResponse(
        local_file,
        filename=safe_name if download else None,
        media_type=media_type or "application/octet-stream",
    )


@router.post("/upload", response_model=ActionMessageResponse, status_code=status.HTTP_201_CREATED)
async def upload_remote_file(
    request: Request,
    session: str = Form(...),
    remote_dir: str = Form(default="/content/outputs"),
    file: UploadFile = File(...),
) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    content = await file.read()
    try:
        remote_path = ctx.colab.upload_bytes(session, remote_dir, file.filename or "upload.bin", content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    return ActionMessageResponse(ok=True, message=f"Enviado para {remote_path}.")


@router.delete("/remote", response_model=ActionMessageResponse)
def delete_remote_file(
    request: Request,
    session: str = Query(min_length=1),
    remote_path: str = Query(min_length=1),
) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    try:
        return ctx.colab.delete_file(session, remote_path)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/adapter-status")
def get_adapter_status(request: Request) -> dict[str, object]:
    adapter = request.app.state.ctx.image_adapter
    return {
        "configured": adapter.is_configured(),
        "adapter_path": "backend/app/adapters/image_generator.py",
        "template_snippet": ADAPTER_TEMPLATE_SNIPPET,
    }


@router.post("/generate", response_model=RemoteImageItem)
def generate_image(req: GenerateImageRequest, request: Request) -> RemoteImageItem:
    adapter = request.app.state.ctx.image_adapter
    try:
        return adapter.generate(req)
    except GeneratorNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail={
                "message": str(exc),
                "adapter_path": "backend/app/adapters/image_generator.py",
            },
        ) from exc
    except (ColabCliError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/generate-video", response_model=RemoteImageItem)
def generate_video(req: GenerateVideoRequest, request: Request) -> RemoteImageItem:
    adapter = request.app.state.ctx.image_adapter
    try:
        return adapter.generate_video(req)
    except GeneratorNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail={
                "message": str(exc),
                "adapter_path": "backend/app/adapters/image_generator.py",
            },
        ) from exc
    except (ColabCliError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
