from abc import ABC, abstractmethod
from datetime import datetime, timezone
from uuid import UUID, uuid4
from pydantic import BaseModel, Field


class ReviewAuditEventData(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    dossier_id: UUID
    actor_id: str
    action: str
    field_name: str
    old_value: str | None = None
    new_value: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class IAuditService(ABC):
    @abstractmethod
    async def record_review_event_async(self, event: ReviewAuditEventData) -> None:
        pass
