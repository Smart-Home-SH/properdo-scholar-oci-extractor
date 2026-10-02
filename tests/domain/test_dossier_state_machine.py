import pytest
from src.domain.entities import AdmissionDossierEntity, SourceDocumentEntity
from src.domain.enums import DocumentType, ProcessingStatus
from src.domain.exceptions import DomainException


def test_dossier_initial_status():
    dossier = AdmissionDossierEntity(student_id="s123", student_email="student@test.com")
    assert dossier.status == ProcessingStatus.UPLOADED
    assert dossier.has_all_required_document_types() is False


def test_dossier_required_documents_validation():
    dossier = AdmissionDossierEntity(student_id="s123", student_email="student@test.com")

    # Only Birth Certificate -> False
    dossier.add_document(SourceDocumentEntity(dossier_id=dossier.id, document_type=DocumentType.BIRTH_CERTIFICATE))
    assert dossier.has_all_required_document_types() is False

    # Add National ID -> False (missing diploma)
    dossier.add_document(SourceDocumentEntity(dossier_id=dossier.id, document_type=DocumentType.NATIONAL_ID))
    assert dossier.has_all_required_document_types() is False

    # Add High School Diploma -> True!
    dossier.add_document(SourceDocumentEntity(dossier_id=dossier.id, document_type=DocumentType.HIGH_SCHOOL_DIPLOMA))
    assert dossier.has_all_required_document_types() is True


def test_dossier_transitions():
    dossier = AdmissionDossierEntity(student_id="s123", student_email="student@test.com")
    dossier.add_document(SourceDocumentEntity(dossier_id=dossier.id, document_type=DocumentType.BIRTH_CERTIFICATE))
    dossier.add_document(SourceDocumentEntity(dossier_id=dossier.id, document_type=DocumentType.NATIONAL_ID))
    dossier.add_document(SourceDocumentEntity(dossier_id=dossier.id, document_type=DocumentType.UNIVERSITY_DIPLOMA))

    # Step 1: Mark AI Processed
    dossier.mark_ai_processed()
    assert dossier.status == ProcessingStatus.AI_PROCESSED

    # Step 2: Confirm
    dossier.confirm("actor-123")
    assert dossier.status == ProcessingStatus.SUBMITTED

    # Step 3: Staff Verified
    dossier.mark_staff_verified("staff-1")
    assert dossier.status == ProcessingStatus.STAFF_VERIFIED

    # Step 4: Approve
    dossier.approve("staff-1")
    assert dossier.status == ProcessingStatus.APPROVED


def test_invalid_confirmation_without_required_docs():
    dossier = AdmissionDossierEntity(student_id="s123", student_email="student@test.com")
    dossier.mark_ai_processed()

    with pytest.raises(DomainException, match="missing required document types"):
        dossier.confirm("actor-123")
