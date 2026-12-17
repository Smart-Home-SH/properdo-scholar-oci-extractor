import hmac
from typing import Literal
from fastapi import APIRouter, Body, Header, HTTPException, status
from pydantic import BaseModel
from src.api.security import create_jwt_token
from src.config import settings

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


class TokenRequest(BaseModel):
    role: Literal["student", "staff", "internal"] = "staff"
    user_id: str | None = None
    email: str | None = None


@router.post("/token")
async def issue_token(
    request: TokenRequest = Body(default_factory=TokenRequest),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
):
    """Issue a JWT token. Protected by X-API-Key when AUTH_API_KEY is set (required in production)."""
    configured_key = (settings.auth_api_key or "").strip()
    is_dev = settings.environment.lower() == "development" or settings.debug

    if configured_key:
        if not x_api_key or not hmac.compare_digest(x_api_key, configured_key):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing X-API-Key",
            )
    elif not is_dev:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AUTH_API_KEY is not configured",
        )

    token = create_jwt_token(
        role=request.role,
        user_id=request.user_id,
        email=request.email,
    )
    return {"token": token, "token_type": "bearer", "expires_in": 8 * 3600}
