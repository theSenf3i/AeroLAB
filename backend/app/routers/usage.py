from fastapi import APIRouter, HTTPException, Request, status

from app.schemas import UsageResponse
from app.services.colab_service import ColabCliError

router = APIRouter(prefix="/api/v1/usage", tags=["usage"])


@router.get("", response_model=UsageResponse)
def get_usage(request: Request) -> UsageResponse:
    """Strictly read-only endpoint returning synchronized Colab compute-unit balance and rate."""
    ctx = request.app.state.ctx
    auth = ctx.colab.get_auth_status_passive()
    if not auth.authenticated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Conta Google Colab nao autenticada.",
        )
    try:
        return ctx.colab.get_usage(auth.email)
    except (ColabCliError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
