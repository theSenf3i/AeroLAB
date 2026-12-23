from fastapi import APIRouter, HTTPException, Request, status

from app.schemas import ActionMessageResponse, HfTokenStatusResponse, SetHfTokenRequest

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


@router.get("/huggingface", response_model=HfTokenStatusResponse)
def get_hf_status(request: Request) -> HfTokenStatusResponse:
    return request.app.state.ctx.hf.get_status()


@router.put("/huggingface", response_model=HfTokenStatusResponse)
def set_hf_token(req: SetHfTokenRequest, request: Request) -> HfTokenStatusResponse:
    try:
        return request.app.state.ctx.hf.set_token(req.token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete("/huggingface", response_model=HfTokenStatusResponse)
def clear_hf_token(request: Request) -> HfTokenStatusResponse:
    return request.app.state.ctx.hf.clear_token()


@router.post("/huggingface/open-portal", response_model=ActionMessageResponse)
def open_hf_tokens_portal(request: Request) -> ActionMessageResponse:
    url = request.app.state.ctx.hf.open_tokens_portal()
    return ActionMessageResponse(ok=True, message="Pagina de tokens do Hugging Face aberta no navegador.", url=url)
