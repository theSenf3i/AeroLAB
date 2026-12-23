import json
import queue
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.schemas import (
    ActionMessageResponse,
    AuthCodeRequest,
    AuthStatusResponse,
    OpenUrlRequest,
    OpenUrlResponse,
    StartAuthRequest,
    StartAuthResponse,
)
from app.services.auth_flow_service import AuthFlowConflictError
from app.services.colab_service import ColabCliError

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _format_sse(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/status", response_model=AuthStatusResponse)
def get_auth_status(request: Request) -> AuthStatusResponse:
    ctx = request.app.state.ctx
    base = ctx.colab.get_auth_status_passive()
    snap = ctx.auth_flow.get_snapshot()
    return base.model_copy(update={**snap, "demo_mode": ctx.config.demo_mode})


@router.post("/start-switch", response_model=StartAuthResponse, status_code=status.HTTP_201_CREATED)
def start_switch(req: StartAuthRequest, request: Request) -> StartAuthResponse:
    ctx = request.app.state.ctx
    try:
        flow_id = ctx.auth_flow.start_flow(logout_first=req.logout_first)
    except AuthFlowConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return StartAuthResponse(flow_id=flow_id)


@router.get("/stream/{flow_id}")
def stream_auth_flow(flow_id: str, request: Request) -> StreamingResponse:
    ctx = request.app.state.ctx
    try:
        q, replay = ctx.auth_flow.subscribe(flow_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    def event_iter():
        try:
            for ev, data in replay:
                yield _format_sse(ev, data)
                if ev == "done":
                    return
            while True:
                try:
                    ev, data = q.get(timeout=15.0)
                except queue.Empty:
                    yield ": keep-alive\n\n"
                    continue
                yield _format_sse(ev, data)
                if ev == "done":
                    return
        finally:
            ctx.auth_flow.unsubscribe(flow_id, q)

    return StreamingResponse(event_iter(), media_type="text/event-stream")


@router.post("/open-url", response_model=OpenUrlResponse)
def open_auth_url(req: OpenUrlRequest, request: Request) -> OpenUrlResponse:
    ctx = request.app.state.ctx
    return ctx.auth_flow.open_auth_url(req.flow_id, auto=req.auto)


@router.post("/submit-code", response_model=ActionMessageResponse)
def submit_auth_code(req: AuthCodeRequest, request: Request) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    ok = ctx.auth_flow.submit_code(req.flow_id, req.code)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Nenhum processo aguardando codigo para este flow_id.",
        )
    return ActionMessageResponse(ok=True, message="Codigo enviado.")


@router.post("/cancel", response_model=ActionMessageResponse)
def cancel_auth(request: Request) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    ctx.auth_flow.cancel_flow()
    return ActionMessageResponse(ok=True, message="Fluxo cancelado.")


@router.post("/logout", response_model=ActionMessageResponse)
def logout(request: Request) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    try:
        return ctx.colab.logout()
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
