import json
import queue
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.schemas import ActionMessageResponse

router = APIRouter(prefix="/api/v1/logs", tags=["logs"])


@router.get("")
def list_logs(request: Request) -> list[dict[str, str]]:
    return request.app.state.ctx.logs.list_entries()


@router.post("/clear", response_model=ActionMessageResponse)
def clear_logs(request: Request) -> ActionMessageResponse:
    request.app.state.ctx.logs.clear()
    return ActionMessageResponse(ok=True, message="Logs limpos.")


@router.get("/stream")
def stream_logs(request: Request) -> StreamingResponse:
    logs_svc = request.app.state.ctx.logs
    q, replay = logs_svc.subscribe()

    def event_iter():
        try:
            for item in replay:
                yield f"event: log\ndata: {json.dumps(item, ensure_ascii=False)}\n\n"
            while True:
                try:
                    item = q.get(timeout=15.0)
                except queue.Empty:
                    yield ": keep-alive\n\n"
                    continue
                yield f"event: log\ndata: {json.dumps(item, ensure_ascii=False)}\n\n"
        finally:
            logs_svc.unsubscribe(q)

    return StreamingResponse(event_iter(), media_type="text/event-stream")
