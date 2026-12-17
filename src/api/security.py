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
    role: str


def create_jwt_token(
    role: str = "staff",
    user_id: str | None = None,
    email: str | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    resolved_user_id = user_id or f"user-{role}"
    resolved_email = email or f"{resolved_user_id}@localhost"
    payload = {
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "sub": resolved_user_id,
        "nameidentifier": resolved_user_id,
        "email": resolved_email,
        "role": role,
        "iat": now,
        "exp": now + timedelta(hours=8),
    }
    return jwt.encode(payload, settings.jwt_key, algorithm=settings.jwt_algorithm)


def create_dev_jwt_token(role: str = "staff") -> str:
    return create_jwt_token(role=role, user_id=f"dev-{role}", email=f"dev-{role}@localhost")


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
        role = payload.get("role", "student")

        return UserTokenPayload(user_id=user_id, email=email, role=role)
    except jwt.PyJWTError as ex:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired JWT token: {str(ex)}",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_role(*allowed_roles: str):
    def role_checker(user: UserTokenPayload = Depends(get_current_user)) -> UserTokenPayload:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"User role '{user.role}' is not authorized. Required one of: {allowed_roles}",
            )
        return user

    return role_checker


# Policies
require_student_or_staff = require_role("student", "staff")
require_staff_only = require_role("staff")
require_internal_only = require_role("internal", "staff")
