from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from pydantic import BaseModel
from src.config import settings

security = HTTPBearer()


class UserTokenPayload(BaseModel):
    user_id: str
    email: str


def create_jwt_token(
    user_id: str | None = None,
    email: str | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    resolved_user_id = user_id or "user"
    resolved_email = email or f"{resolved_user_id}@localhost"
    payload = {
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "sub": resolved_user_id,
        "nameidentifier": resolved_user_id,
        "email": resolved_email,
        "iat": now,
        "exp": now + timedelta(hours=8),
    }
    return jwt.encode(payload, settings.jwt_key, algorithm=settings.jwt_algorithm)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> UserTokenPayload:
    token = credentials.credentials
    try:
        payload = jwt.decode(
            token,
            settings.jwt_key,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"verify_exp": True},
        )

        user_id = payload.get("sub") or payload.get("nameidentifier") or "unknown"
        email = payload.get("email", f"{user_id}@localhost")

        return UserTokenPayload(user_id=user_id, email=email)
    except jwt.PyJWTError as ex:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired JWT token: {str(ex)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
