import pytest
from src.api.security import create_dev_jwt_token


@pytest.mark.asyncio
async def test_auth_token_endpoint_in_dev(async_client):
    res = await async_client.post("/api/v1/auth/token", json={"role": "staff"})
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
    student_token = create_dev_jwt_token(role="student")
    staff_token = create_dev_jwt_token(role="staff")

    headers_student = {"Authorization": f"Bearer {student_token}"}
    headers_staff = {"Authorization": f"Bearer {staff_token}"}

    # Upload files
    files = [
        ("files", ("gks.pdf", b"%PDF-1.4 test birth cert", "application/pdf")),
        ("files", ("cccd.png", b"\x89PNG test id card", "image/png")),
        ("files", ("diploma.pdf", b"%PDF-1.4 test diploma", "application/pdf")),
    ]

    res = await async_client.post(
        "/api/v1/admissions/dossiers/uploads",
        files=files,
        headers=headers_student,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    dossier_id = data["dossier_id"]
    assert dossier_id is not None

    # Get prefill
    prefill_res = await async_client.get(
        f"/api/v1/admissions/dossiers/{dossier_id}/prefill",
        headers=headers_student,
    )
    assert prefill_res.status_code == 200
    prefill_data = prefill_res.json()
    assert prefill_data["status"] in ("UPLOADED", "AI_PROCESSED")

    # List dossiers (staff only)
    list_res = await async_client.get(
        "/api/v1/admissions/dossiers",
        headers=headers_staff,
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

    token = create_dev_jwt_token(role="student")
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

    unconfigured = await async_client.post("/api/v1/auth/token", json={"role": "staff"})
    assert unconfigured.status_code == 503

    monkeypatch.setattr(auth_module.settings, "auth_api_key", "prod-secret")

    missing = await async_client.post("/api/v1/auth/token", json={"role": "staff"})
    assert missing.status_code == 401

    wrong = await async_client.post(
        "/api/v1/auth/token",
        json={"role": "staff"},
        headers={"X-API-Key": "wrong-key"},
    )
    assert wrong.status_code == 401

    valid = await async_client.post(
        "/api/v1/auth/token",
        json={"role": "staff"},
        headers={"X-API-Key": "prod-secret"},
    )
    assert valid.status_code == 200
    token = valid.json()["token"]

    dossiers_res = await async_client.get(
        "/api/v1/admissions/dossiers",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert dossiers_res.status_code == 200

    invalid_role = await async_client.post(
        "/api/v1/auth/token",
        json={"role": "admin"},
        headers={"X-API-Key": "prod-secret"},
    )
    assert invalid_role.status_code == 422
