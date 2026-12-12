import json
import queue
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.schemas import (
    ActionMessageResponse,
    CreateModelPresetRequest,
    ImportManifestRequest,
    ModelManifest,
    ModelSyncResponse,
    ProbeModelsRequest,
    ProbeModelsResponse,
    SyncModelRequest,
)

router = APIRouter(prefix="/api/v1/models", tags=["models"])


@router.get("", response_model=list[ModelManifest])
def list_models(request: Request) -> list[ModelManifest]:
    return request.app.state.ctx.models.list_presets()


@router.get("/events")
def stream_model_events(request: Request) -> StreamingResponse:
    registry = request.app.state.ctx.models
    q, snapshot = registry.subscribe_events()

    def event_iter():
        try:
            yield f"event: snapshot\ndata: {json.dumps([m.model_dump() for m in snapshot], ensure_ascii=False)}\n\n"
            while True:
                try:
                    ev, data = q.get(timeout=15.0)
                except queue.Empty:
                    yield ": keep-alive\n\n"
                    continue
                yield f"event: {ev}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
        finally:
            registry.unsubscribe_events(q)

    return StreamingResponse(event_iter(), media_type="text/event-stream")


@router.post("", response_model=ModelManifest, status_code=status.HTTP_201_CREATED)
def create_model_preset(req: CreateModelPresetRequest, request: Request) -> ModelManifest:
    try:
        return request.app.state.ctx.models.add_preset(req)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/import", response_model=ModelSyncResponse, status_code=status.HTTP_201_CREATED)
def import_model_manifest(req: ImportManifestRequest, request: Request) -> ModelSyncResponse:
    ctx = request.app.state.ctx
    try:
        saved = ctx.models.import_manifest_json(req.manifest_json)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if req.auto_sync and req.session:
        try:
            return ctx.models.sync_model(
                saved.id,
                req.session,
                install_if_missing=req.install_if_missing,
            )
        except KeyError:
            pass
    return ModelSyncResponse(model=saved, ok=True, message="Manifesto importado com sucesso.")


@router.get("/{preset_id}/export")
def export_model_manifest(preset_id: str, request: Request) -> dict[str, object]:
    exported = request.app.state.ctx.models.export_manifest_json(preset_id)
    if exported is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Modelo nao encontrado.")
    return exported


@router.post("/{preset_id}/sync", response_model=ModelSyncResponse)
def sync_model_with_vm(preset_id: str, req: SyncModelRequest, request: Request) -> ModelSyncResponse:
    try:
        return request.app.state.ctx.models.sync_model(
            preset_id,
            req.session,
            install_if_missing=req.install_if_missing,
            start_after_install=req.start_after_install,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/{preset_id}", response_model=ActionMessageResponse)
def delete_model_preset(preset_id: str, request: Request) -> ActionMessageResponse:
    deleted = request.app.state.ctx.models.delete_preset(preset_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Modelo nao encontrado.",
        )
    return ActionMessageResponse(ok=True, message="Modelo removido.")


@router.post("/probe-vm", response_model=ProbeModelsResponse)
def probe_vm_models(req: ProbeModelsRequest, request: Request) -> ProbeModelsResponse:
    return request.app.state.ctx.models.probe_vm_models(req.session)
