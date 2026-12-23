from fastapi import APIRouter, HTTPException, Query, Request, status

from app.schemas import GpuManualConfigRequest, GpuTelemetryResponse
from app.services.colab_service import validate_session_name

router = APIRouter(prefix="/api/v1/gpu", tags=["gpu"])


@router.get("", response_model=GpuTelemetryResponse)
def get_gpu_status(request: Request) -> GpuTelemetryResponse:
    return request.app.state.ctx.gpu.get_status()


@router.put("/config", response_model=GpuTelemetryResponse)
def configure_gpu(req: GpuManualConfigRequest, request: Request) -> GpuTelemetryResponse:
    return request.app.state.ctx.gpu.configure_manual(req)


@router.post("/probe", response_model=GpuTelemetryResponse)
def probe_gpu(
    request: Request,
    session: str = Query(min_length=1),
) -> GpuTelemetryResponse:
    try:
        safe_session = validate_session_name(session)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return request.app.state.ctx.gpu.probe_vm_gpu(safe_session)


@router.delete("", response_model=GpuTelemetryResponse)
def reset_gpu(request: Request) -> GpuTelemetryResponse:
    return request.app.state.ctx.gpu.reset()
