import pytest
from src.api.security import create_jwt_token


@pytest.mark.asyncio
async def test_auth_token_endpoint_in_dev(async_client):
    res = await async_client.post("/api/v1/auth/token", json={"user_id": "user-1"})
    assert res.status_code == 200
    body = res.json()
    assert body.get("token") is not None
    assert body.get("token_type") == "bearer"


@pytest.mark.asyncio
async def test_unauthorized_endpoints(async_client):
    res = await async_client.get("/api/v1/admissions/dossiers")
    assert res.status_code == 403 or res.status_code == 401


@pytest.mark.asyncio
async def test_dossier_upload_and_lifecycle(async_client):
    token = create_jwt_token(user_id="user-1")
    headers = {"Authorization": f"Bearer {token}"}

    # Upload files
    files = [
        ("files", ("gks.pdf", b"%PDF-1.4 test birth cert", "application/pdf")),
        ("files", ("cccd.png", b"\x89PNG test id card", "image/png")),
        ("files", ("diploma.pdf", b"%PDF-1.4 test diploma", "application/pdf")),
    ]

    res = await async_client.post(
        "/api/v1/admissions/dossiers/uploads",
        files=files,
        headers=headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    dossier_id = data["dossier_id"]
    assert dossier_id is not None

    # Get prefill
    prefill_res = await async_client.get(
        f"/api/v1/admissions/dossiers/{dossier_id}/prefill",
        headers=headers,
    )
    assert prefill_res.status_code == 200
    prefill_data = prefill_res.json()
    assert prefill_data["status"] in ("UPLOADED", "AI_PROCESSED")
    assert len(prefill_data["documents"]) == 3
    for doc_meta in prefill_data["documents"]:
        assert {
            "id",
            "file_name",
            "content_type",
            "file_size_bytes",
            "document_type",
            "extraction_stage",
            "uploaded_at",
        }.issubset(doc_meta.keys())

    # List dossiers
    list_res = await async_client.get(
        "/api/v1/admissions/dossiers",
        headers=headers,
    )
    assert list_res.status_code == 200
    dossiers_list = list_res.json()
    assert len(dossiers_list) >= 1


@pytest.mark.asyncio
async def test_prefill_returns_validation_status_without_confidence_score(async_client, test_session):
    from uuid import uuid4
    from src.domain.entities import AdmissionDossierEntity, ExtractedFieldEntity, SourceDocumentEntity
    from src.domain.enums import DocumentType, FieldLegibility, ProcessingStatus
    from src.infrastructure.database.repositories.dossier_repository import DossierRepository

    repo = DossierRepository(test_session)
    dossier = AdmissionDossierEntity(
        student_id="student-1",
        student_email="student-1@test.com",
        status=ProcessingStatus.AI_PROCESSED,
    )
    doc = SourceDocumentEntity(
        dossier_id=dossier.id,
        document_type=DocumentType.NATIONAL_ID,
        storage_key="cccd.png",
        original_file_name="cccd.png",
        content_type="image/png",
        file_size_bytes=123,
    )
    dossier.add_document(doc)
    await repo.add_async(dossier)

    await repo.add_extracted_field_async(
        ExtractedFieldEntity(
            dossier_id=dossier.id,
            source_document_id=doc.id,
            field_name="id_number",
            normalized_value="001204012345",
            legibility=FieldLegibility.CLEAR,
        )
    )
    await repo.add_extracted_field_async(
        ExtractedFieldEntity(
            dossier_id=dossier.id,
            source_document_id=doc.id,
            field_name="issue_date",
            normalized_value="bad-date",
            legibility=FieldLegibility.UNCERTAIN,
        )
    )
    await repo.save_changes_async()

    token = create_jwt_token(user_id="student-1")
    res = await async_client.get(
        f"/api/v1/admissions/dossiers/{dossier.id}/prefill",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200, res.text
    fields = {f["field_name"]: f for f in res.json()["fields"]}

    assert "confidence_score" not in fields["id_number"]
    assert "confidence_level" not in fields["id_number"]
    assert fields["id_number"]["legibility"] == "clear"
    assert fields["id_number"]["status"] == "valid"
    assert fields["id_number"]["needs_review"] is False
    assert fields["id_number"]["review_reasons"] == []

    assert fields["issue_date"]["legibility"] == "uncertain"
    assert fields["issue_date"]["status"] == "needs_review"
    assert fields["issue_date"]["needs_review"] is True
    assert set(fields["issue_date"]["review_reasons"]) == {
        "invalid_date_format",
        "uncertain_legibility",
    }


@pytest.mark.asyncio
async def test_docs_toggle_via_swagger_enable_setting(monkeypatch):
    from httpx import ASGITransport, AsyncClient
    from src.api import app as app_module

    monkeypatch.setattr(app_module.settings, "swagger_enable", False)
    disabled_app = app_module.create_app()
    async with AsyncClient(transport=ASGITransport(app=disabled_app), base_url="http://test") as client:
        assert (await client.get("/docs")).status_code == 404
        assert (await client.get("/redoc")).status_code == 404
        assert (await client.get("/openapi.json")).status_code == 404

    monkeypatch.setattr(app_module.settings, "swagger_enable", True)
    enabled_app = app_module.create_app()
    async with AsyncClient(transport=ASGITransport(app=enabled_app), base_url="http://test") as client:
        assert (await client.get("/docs")).status_code == 200


@pytest.mark.asyncio
async def test_cors_origins_restricted_in_production(monkeypatch):
    from httpx import ASGITransport, AsyncClient
    from src.api import app as app_module

    monkeypatch.setattr(app_module.settings, "environment", "production")
    monkeypatch.setattr(app_module.settings, "debug", False)
    monkeypatch.setattr(app_module.settings, "cors_allowed_origins", "")

    deny_app = app_module.create_app()
    async with AsyncClient(transport=ASGITransport(app=deny_app), base_url="http://test") as client:
        res = await client.options(
            "/healthz",
            headers={
                "Origin": "https://evil.example",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert "access-control-allow-origin" not in res.headers

    monkeypatch.setattr(app_module.settings, "cors_allowed_origins", "https://app.example.com")
    allow_app = app_module.create_app()
    async with AsyncClient(transport=ASGITransport(app=allow_app), base_url="http://test") as client:
        allowed_res = await client.options(
            "/healthz",
            headers={
                "Origin": "https://app.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert allowed_res.headers.get("access-control-allow-origin") == "https://app.example.com"

        blocked_res = await client.options(
            "/healthz",
            headers={
                "Origin": "https://evil.example",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert "access-control-allow-origin" not in blocked_res.headers


@pytest.mark.asyncio
async def test_auth_token_api_key_enforcement(async_client, monkeypatch):
    from src.api.routers import auth as auth_module

    monkeypatch.setattr(auth_module.settings, "environment", "production")
    monkeypatch.setattr(auth_module.settings, "debug", False)
    monkeypatch.setattr(auth_module.settings, "auth_api_key", None)

    unconfigured = await async_client.post("/api/v1/auth/token", json={})
    assert unconfigured.status_code == 503

    monkeypatch.setattr(auth_module.settings, "auth_api_key", "prod-secret")

    missing = await async_client.post("/api/v1/auth/token", json={})
    assert missing.status_code == 401

    wrong = await async_client.post(
        "/api/v1/auth/token",
        json={},
        headers={"X-API-Key": "wrong-key"},
    )
    assert wrong.status_code == 401

    valid = await async_client.post(
        "/api/v1/auth/token",
        json={"user_id": "api-client"},
        headers={"X-API-Key": "prod-secret"},
    )
    assert valid.status_code == 200
    token = valid.json()["token"]

    dossiers_res = await async_client.get(
        "/api/v1/admissions/dossiers",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert dossiers_res.status_code == 200


@pytest.mark.asyncio
async def test_confirm_persists_field_overrides(async_client, test_session, monkeypatch):
    from unittest.mock import AsyncMock
    from src.domain.entities import AdmissionDossierEntity, ExtractedFieldEntity, SourceDocumentEntity
    from src.domain.enums import DocumentType, FieldLegibility, ProcessingStatus
    from src.infrastructure.database.repositories.dossier_repository import DossierRepository

    monkeypatch.setattr("src.api.routers.dossiers.enqueue_crm_sync_job", AsyncMock())

    repo = DossierRepository(test_session)
    dossier = AdmissionDossierEntity(
        student_id="student-1",
        student_email="student-1@test.com",
        status=ProcessingStatus.AI_PROCESSED,
    )
    birth_doc = SourceDocumentEntity(
        dossier_id=dossier.id,
        document_type=DocumentType.BIRTH_CERTIFICATE,
        storage_key="gks.pdf",
        original_file_name="gks.pdf",
        content_type="application/pdf",
        file_size_bytes=100,
    )
    dossier.add_document(birth_doc)
    dossier.add_document(
        SourceDocumentEntity(
            dossier_id=dossier.id,
            document_type=DocumentType.NATIONAL_ID,
            storage_key="cccd.png",
            original_file_name="cccd.png",
            content_type="image/png",
            file_size_bytes=100,
        )
    )
    dossier.add_document(
        SourceDocumentEntity(
            dossier_id=dossier.id,
            document_type=DocumentType.HIGH_SCHOOL_DIPLOMA,
            storage_key="diploma.pdf",
            original_file_name="diploma.pdf",
            content_type="application/pdf",
            file_size_bytes=100,
        )
    )
    await repo.add_async(dossier)
    await repo.add_extracted_field_async(
        ExtractedFieldEntity(
            dossier_id=dossier.id,
            source_document_id=birth_doc.id,
            field_name="given_name",
            normalized_value="OLD",
            legibility=FieldLegibility.CLEAR,
        )
    )
    await repo.save_changes_async()

    token = create_jwt_token(user_id="reviewer-1")
    headers = {"Authorization": f"Bearer {token}"}

    confirm_res = await async_client.post(
        f"/api/v1/admissions/dossiers/{dossier.id}/confirm",
        json={"overrides": [{"field_name": "given_name", "new_value": "NEW"}]},
        headers=headers,
    )
    assert confirm_res.status_code == 200, confirm_res.text

    prefill_res = await async_client.get(
        f"/api/v1/admissions/dossiers/{dossier.id}/prefill",
        headers=headers,
    )
    assert prefill_res.status_code == 200
    fields = {f["field_name"]: f for f in prefill_res.json()["fields"]}
    assert fields["given_name"]["value"] == "NEW"
    assert fields["given_name"]["reviewer_override"] == "NEW"

    from sqlalchemy import select
    from src.infrastructure.database.models import ReviewAuditEventModel

    audit_rows = (
        await test_session.execute(
            select(ReviewAuditEventModel).where(ReviewAuditEventModel.dossier_id == dossier.id)
        )
    ).scalars().all()
    assert len(audit_rows) == 1
    assert audit_rows[0].field_name == "given_name"
    assert audit_rows[0].old_value == "OLD"
    assert audit_rows[0].new_value == "NEW"


@pytest.mark.asyncio
async def test_crm_sync_persists_success_and_is_idempotent(test_session):
    from unittest.mock import AsyncMock
    from src.application.dto.crm import CrmSyncResult
    from src.application.use_cases.crm_sync_use_cases import SyncDossierUseCase
    from src.domain.entities import AdmissionDossierEntity
    from src.domain.enums import CrmSyncStatus, ProcessingStatus
    from src.infrastructure.database.repositories.dossier_repository import DossierRepository

    repo = DossierRepository(test_session)
    dossier = AdmissionDossierEntity(
        student_id="student-1",
        student_email="student-1@test.com",
        status=ProcessingStatus.SUBMITTED,
    )
    await repo.add_async(dossier)
    await repo.save_changes_async()

    crm_adapter = AsyncMock()
    crm_adapter.sync_dossier_async.return_value = CrmSyncResult(
        success=True, crm_record_id="CRM-1"
    )

    use_case = SyncDossierUseCase(repo, crm_adapter)
    await use_case.execute(dossier.id)
    await use_case.execute(dossier.id)

    latest = await repo.get_latest_crm_sync_async(dossier.id)
    assert latest is not None
    assert latest.status == CrmSyncStatus.SUCCESS
    assert latest.crm_record_id == "CRM-1"
    assert latest.completed_at is not None
    crm_adapter.sync_dossier_async.assert_awaited_once()


@pytest.mark.asyncio
async def test_reextraction_downloads_once_and_replaces_fields(test_session):
    from unittest.mock import AsyncMock
    from src.application.interfaces.ai import ExtractedFieldData, ExtractionResult
    from src.application.use_cases.extraction_use_cases import TriggerExtractionUseCase
    from src.domain.entities import AdmissionDossierEntity, SourceDocumentEntity
    from src.domain.enums import DocumentType, FieldLegibility, ProcessingStatus
    from src.infrastructure.database.repositories.dossier_repository import DossierRepository

    repo = DossierRepository(test_session)
    dossier = AdmissionDossierEntity(
        student_id="student-1",
        student_email="student-1@test.com",
    )
    dossier.add_document(
        SourceDocumentEntity(
            dossier_id=dossier.id,
            storage_key="documents/cccd.png",
            original_file_name="cccd.png",
            content_type="image/png",
            file_size_bytes=100,
        )
    )
    await repo.add_async(dossier)
    await repo.save_changes_async()

    storage = AsyncMock()
    storage.download_async.return_value = b"\x89PNG fake"

    ai_provider = AsyncMock()
    ai_provider.classify_async.return_value = DocumentType.NATIONAL_ID
    ai_provider.extract_async.return_value = ExtractionResult(
        success=True,
        fields=[
            ExtractedFieldData(
                field_name="id_number",
                value="001204012345",
                legibility=FieldLegibility.CLEAR,
            )
        ],
    )

    use_case = TriggerExtractionUseCase(repo, ai_provider, storage)
    await use_case.execute(dossier.id)
    await use_case.execute(dossier.id)

    assert storage.download_async.await_count == 2
    fields = await repo.get_fields_by_dossier_id_async(dossier.id)
    assert len(fields) == 1
    assert fields[0].field_name == "id_number"

    updated_dossier = await repo.get_by_id_async(dossier.id)
    assert updated_dossier is not None
    assert updated_dossier.status == ProcessingStatus.AI_PROCESSED


@pytest.mark.asyncio
async def test_upload_all_invalid_files_returns_400_without_creating_dossier(async_client):
    token = create_jwt_token(user_id="user-1")
    headers = {"Authorization": f"Bearer {token}"}

    res = await async_client.post(
        "/api/v1/admissions/dossiers/uploads",
        files=[("files", ("note.docx", b"PK fake docx", "application/octet-stream"))],
        headers=headers,
    )
    assert res.status_code == 400
    assert "unsupported" in res.json()["detail"].lower()

    list_res = await async_client.get("/api/v1/admissions/dossiers", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json() == []


@pytest.mark.asyncio
async def test_confirm_override_updates_all_matching_fields_across_documents(async_client, test_session):
    from src.domain.entities import AdmissionDossierEntity, ExtractedFieldEntity, SourceDocumentEntity
    from src.domain.enums import DocumentType, FieldLegibility, ProcessingStatus
    from src.infrastructure.database.repositories.dossier_repository import DossierRepository

    repo = DossierRepository(test_session)
    dossier = AdmissionDossierEntity(
        student_id="student-1",
        student_email="student-1@test.com",
        status=ProcessingStatus.AI_PROCESSED,
    )
    cccd_doc = SourceDocumentEntity(
        dossier_id=dossier.id,
        document_type=DocumentType.NATIONAL_ID,
        storage_key="cccd.pdf",
        original_file_name="cccd.pdf",
        content_type="application/pdf",
        file_size_bytes=100,
    )
    gks_doc = SourceDocumentEntity(
        dossier_id=dossier.id,
        document_type=DocumentType.BIRTH_CERTIFICATE,
        storage_key="gks.pdf",
        original_file_name="gks.pdf",
        content_type="application/pdf",
        file_size_bytes=100,
    )
    diploma_doc = SourceDocumentEntity(
        dossier_id=dossier.id,
        document_type=DocumentType.HIGH_SCHOOL_DIPLOMA,
        storage_key="diploma.pdf",
        original_file_name="diploma.pdf",
        content_type="application/pdf",
        file_size_bytes=100,
    )
    dossier.add_document(cccd_doc)
    dossier.add_document(gks_doc)
    dossier.add_document(diploma_doc)
    await repo.add_async(dossier)
    await repo.add_extracted_field_async(
        ExtractedFieldEntity(
            dossier_id=dossier.id,
            source_document_id=cccd_doc.id,
            field_name="given_name",
            normalized_value="KHÁNH HUYỀN",
            legibility=FieldLegibility.CLEAR,
        )
    )
    await repo.add_extracted_field_async(
        ExtractedFieldEntity(
            dossier_id=dossier.id,
            source_document_id=gks_doc.id,
            field_name="given_name",
            normalized_value="KIỀN",
            legibility=FieldLegibility.CLEAR,
        )
    )
    await repo.save_changes_async()

    token = create_jwt_token(user_id="reviewer-1")
    headers = {"Authorization": f"Bearer {token}"}

    confirm_res = await async_client.post(
        f"/api/v1/admissions/dossiers/{dossier.id}/confirm",
        json={"overrides": [{"field_name": "given_name", "new_value": "NGUYỄN KHÁNH HUYỀN"}]},
        headers=headers,
    )
    assert confirm_res.status_code == 200, confirm_res.text

    prefill_res = await async_client.get(
        f"/api/v1/admissions/dossiers/{dossier.id}/prefill",
        headers=headers,
    )
    assert prefill_res.status_code == 200
    given_fields = [f for f in prefill_res.json()["fields"] if f["field_name"] == "given_name"]
    assert len(given_fields) == 2
    for field in given_fields:
        assert field["value"] == "NGUYỄN KHÁNH HUYỀN"
        assert field["reviewer_override"] == "NGUYỄN KHÁNH HUYỀN"
        assert field["status"] == "overridden"
        assert field["needs_review"] is False
        assert "cross_document_mismatch" not in field["review_reasons"]


@pytest.mark.asyncio
async def test_all_failed_extraction_marks_dossier_extraction_failed(test_session):
    from unittest.mock import AsyncMock
    from src.application.interfaces.ai import ExtractedFieldData, ExtractionResult
    from src.application.use_cases.extraction_use_cases import TriggerExtractionUseCase
    from src.domain.entities import AdmissionDossierEntity, SourceDocumentEntity
    from src.domain.enums import DocumentType, ExtractionStage, FieldLegibility, ProcessingStatus
    from src.infrastructure.database.repositories.dossier_repository import DossierRepository

    repo = DossierRepository(test_session)
    dossier = AdmissionDossierEntity(student_id="s-fail", student_email="fail@test.com")
    dossier.add_document(
        SourceDocumentEntity(
            dossier_id=dossier.id,
            storage_key="documents/empty.pdf",
            original_file_name="empty.pdf",
            content_type="application/pdf",
            file_size_bytes=0,
        )
    )
    await repo.add_async(dossier)
    await repo.save_changes_async()

    storage = AsyncMock()
    storage.download_async.return_value = b""
    ai_fail = AsyncMock()
    ai_fail.classify_async.return_value = DocumentType.UNKNOWN
    ai_fail.extract_async.return_value = ExtractionResult(success=False, fields=[], error_message="bad file")

    use_case = TriggerExtractionUseCase(repo, ai_fail, storage)
    await use_case.execute(dossier.id)

    failed_dossier = await repo.get_by_id_async(dossier.id)
    assert failed_dossier is not None
    assert failed_dossier.status == ProcessingStatus.EXTRACTION_FAILED
    assert failed_dossier.documents[0].extraction_stage == ExtractionStage.FAILED

    # Recover on successful re-extraction
    ai_ok = AsyncMock()
    ai_ok.classify_async.return_value = DocumentType.NATIONAL_ID
    ai_ok.extract_async.return_value = ExtractionResult(
        success=True,
        fields=[ExtractedFieldData(field_name="id_number", value="001204012345", legibility=FieldLegibility.CLEAR)],
    )
    await TriggerExtractionUseCase(repo, ai_ok, storage).execute(dossier.id)

    recovered = await repo.get_by_id_async(dossier.id)
    assert recovered is not None
    assert recovered.status == ProcessingStatus.AI_PROCESSED
    assert recovered.documents[0].extraction_stage == ExtractionStage.COMPLETE
