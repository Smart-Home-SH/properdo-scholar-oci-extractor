from pydantic import BaseModel


class CrmSyncResult(BaseModel):
    success: bool
    crm_record_id: str | None = None
    error_message: str | None = None
