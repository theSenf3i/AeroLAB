import webbrowser
from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import FileResponse

from app.schemas import ActionMessageResponse, CreateSessionRequest, SessionInfo
from app.services.colab_service import ColabCliError

router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])


@router.get("", response_model=list[SessionInfo])
def list_sessions(request: Request) -> list[SessionInfo]:
    ctx = request.app.state.ctx
    auth = ctx.colab.get_auth_status_passive()
    if not auth.authenticated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Conta Google Colab nao autenticada.",
        )
    try:
        return ctx.colab.list_sessions()
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("", response_model=ActionMessageResponse, status_code=status.HTTP_201_CREATED)
def create_session(req: CreateSessionRequest, request: Request) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    try:
        return ctx.colab.create_session(req)
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/{name}/restart", response_model=ActionMessageResponse)
def restart_kernel(name: str, request: Request) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    try:
        return ctx.colab.restart_kernel(name)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/{name}/open-web", response_model=ActionMessageResponse)
def open_session_in_browser(name: str, request: Request) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    try:
        url = ctx.colab.get_colab_web_url(name)
        webbrowser.open(url, new=2)
        return ActionMessageResponse(ok=True, message="Sessao aberta no navegador.", url=url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete("/all", response_model=ActionMessageResponse)
def stop_all_sessions(request: Request) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    try:
        return ctx.colab.stop_all_sessions()
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete("/{name}", response_model=ActionMessageResponse)
def stop_session(name: str, request: Request) -> ActionMessageResponse:
    ctx = request.app.state.ctx
    try:
        return ctx.colab.stop_session(name)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{name}/log-export")
def export_session_log(
    name: str,
    request: Request,
    fmt: str = Query(default="ipynb"),
) -> FileResponse:
    ctx = request.app.state.ctx
    try:
        out_path = ctx.colab.export_log(name, fmt)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ColabCliError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return FileResponse(out_path, filename=out_path.name)
