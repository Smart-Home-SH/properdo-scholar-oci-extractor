import pytest
from src.api.security import create_dev_jwt_token


@pytest.mark.asyncio
async def test_dev_token_endpoint(async_client):
    res = await async_client.get("/dev/token?role=staff")
    assert res.status_code == 200
    token = res.json().get("token")
    assert token is not None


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
