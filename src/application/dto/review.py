from datetime import datetime
from uuid import UUID
from pydantic import BaseModel


class FieldOverrideInput(BaseModel):
    field_name: str
    new_value: str


class ConfirmDossierRequest(BaseModel):
    overrides: list[FieldOverrideInput] = []


class ExtractedFieldResponse(BaseModel):
    field_name: str
    value: str | None = None
    confidence_score: float
    confidence_level: str
    needs_review: bool
    source_document_id: str
    reviewer_override: str | None = None


class PrefillResponse(BaseModel):
    dossier_id: UUID
    status: str
    fields: list[ExtractedFieldResponse]
    missing_document_types: list[str]
    missing_required_fields: list[str]


class DossierSummaryResponse(BaseModel):
    id: UUID
    student_id: str
    student_email: str
    status: str
    created_at: datetime
    updated_at: datetime
    document_count: int
