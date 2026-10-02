from sqlalchemy.ext.asyncio import AsyncSession
from src.application.interfaces.audit import IAuditService, ReviewAuditEventData
from src.infrastructure.database.models import ReviewAuditEventModel


class AuditService(IAuditService):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def record_review_event_async(self, event: ReviewAuditEventData) -> None:
        model = ReviewAuditEventModel(
            id=event.id,
            dossier_id=event.dossier_id,
            actor_id=event.actor_id,
            action=event.action,
            field_name=event.field_name,
            old_value=event.old_value,
            new_value=event.new_value,
            timestamp=event.timestamp,
        )
        self.session.add(model)
        await self.session.commit()
