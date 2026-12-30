from datetime import datetime, timezone
from uuid import UUID, uuid4
from pydantic import BaseModel, Field, ConfigDict
from src.domain.enums import DocumentType, ProcessingStatus, ExtractionStage, FieldLegibility
from src.domain.exceptions import DomainException

REQUIRED_TYPES = {
    DocumentType.BIRTH_CERTIFICATE,
    DocumentType.NATIONAL_ID,
}

DIPLOMA_TYPES = {
    DocumentType.HIGH_SCHOOL_DIPLOMA,
    DocumentType.COLLEGE_DIPLOMA,
    DocumentType.UNIVERSITY_DIPLOMA,
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SourceDocumentEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(default_factory=uuid4)
    dossier_id: UUID
    document_type: DocumentType = DocumentType.UNKNOWN
    storage_key: str = ""
    original_file_name: str = ""
    content_type: str = ""
    file_size_bytes: int = 0
    extraction_stage: ExtractionStage = ExtractionStage.PENDING
    uploaded_at: datetime = Field(default_factory=utc_now)


class DossierStatusTransitionEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(default_factory=uuid4)
    dossier_id: UUID
    from_status: ProcessingStatus
    to_status: ProcessingStatus
    actor_id: str
    reason: str | None = None
    occurred_at: datetime = Field(default_factory=utc_now)


class ExtractedFieldEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(default_factory=uuid4)
    dossier_id: UUID
    source_document_id: UUID
    field_name: str
    normalized_value: str | None = None
    legibility: FieldLegibility = FieldLegibility.CLEAR
    source_page: str | None = None
    reviewer_override: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    extracted_at: datetime = Field(default_factory=utc_now)


class AdmissionDossierEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(default_factory=uuid4)
    student_id: str
    student_email: str
    status: ProcessingStatus = ProcessingStatus.UPLOADED
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    documents: list[SourceDocumentEntity] = Field(default_factory=list)
    transitions: list[DossierStatusTransitionEntity] = Field(default_factory=list)

    def add_document(self, doc: SourceDocumentEntity) -> None:
        self.documents.append(doc)
        self.updated_at = utc_now()

    def has_all_required_document_types(self) -> bool:
        present = {d.document_type for d in self.documents}
        return REQUIRED_TYPES.issubset(present) and bool(present.intersection(DIPLOMA_TYPES))

    def mark_ai_processed(self) -> None:
        if self.status not in (ProcessingStatus.UPLOADED, ProcessingStatus.EXTRACTION_FAILED):
            raise DomainException(
                f"MarkAiProcessed requires Uploaded or ExtractionFailed status, current: {self.status.name}"
            )
        self._transition(ProcessingStatus.AI_PROCESSED, "system")

    def mark_extraction_failed(self, reason: str = "All documents failed extraction") -> None:
        self._ensure_status(ProcessingStatus.UPLOADED, "MarkExtractionFailed requires Uploaded status")
        self._transition(ProcessingStatus.EXTRACTION_FAILED, "system", reason)

    def mark_student_reviewed(self, student_id: str) -> None:
        self._ensure_status(ProcessingStatus.AI_PROCESSED, "StudentReviewed requires AiProcessed status")
        self._transition(ProcessingStatus.STUDENT_REVIEWED, student_id)

    def confirm(self, actor_id: str) -> None:
        if self.status not in (ProcessingStatus.AI_PROCESSED, ProcessingStatus.STUDENT_REVIEWED):
            raise DomainException(f"Confirm requires AiProcessed or StudentReviewed status, current: {self.status.name}")
        if not self.has_all_required_document_types():
            raise DomainException("Cannot confirm dossier: missing required document types")
        self._transition(ProcessingStatus.SUBMITTED, actor_id)

    def mark_staff_verified(self, staff_id: str) -> None:
        self._ensure_status(ProcessingStatus.SUBMITTED, "StaffVerified requires Submitted status")
        self._transition(ProcessingStatus.STAFF_VERIFIED, staff_id)

    def approve(self, staff_id: str) -> None:
        self._ensure_status(ProcessingStatus.STAFF_VERIFIED, "Approve requires StaffVerified status")
        self._transition(ProcessingStatus.APPROVED, staff_id)

    def reject(self, actor_id: str, reason: str) -> None:
        if self.status in (ProcessingStatus.APPROVED, ProcessingStatus.UPLOADED):
            raise DomainException(f"Cannot reject dossier in status {self.status.name}")
        self._transition(ProcessingStatus.REJECTED, actor_id, reason)

    def _transition(self, next_status: ProcessingStatus, actor_id: str, reason: str | None = None) -> None:
        self.transitions.append(
            DossierStatusTransitionEntity(
                dossier_id=self.id,
                from_status=self.status,
                to_status=next_status,
                actor_id=actor_id,
                reason=reason,
                occurred_at=utc_now(),
            )
        )
        self.status = next_status
        self.updated_at = utc_now()

    def _ensure_status(self, expected: ProcessingStatus, message: str) -> None:
        if self.status != expected:
            raise DomainException(f"{message}, current: {self.status.name}")
