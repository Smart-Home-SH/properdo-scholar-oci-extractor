from fastapi import APIRouter, HTTPException, Query, status
from src.api.security import create_dev_jwt_token
from src.config import settings

router = APIRouter(prefix="/dev", tags=["Dev Helpers"])


@router.get("/token")
async def get_dev_token(role: str = Query("staff")):
    """Dev-only endpoint to generate JWT tokens for Swagger/curl testing."""
    if settings.environment.lower() != "development" and not settings.debug:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dev endpoints disabled in production",
        )

    token = create_dev_jwt_token(role=role)
    return {"token": token}
