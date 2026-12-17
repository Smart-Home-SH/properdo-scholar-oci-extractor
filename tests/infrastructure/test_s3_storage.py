from unittest.mock import AsyncMock, MagicMock

import pytest
from botocore.exceptions import ClientError

from src.infrastructure.storage import s3_storage as s3_storage_module
from src.infrastructure.storage.s3_storage import S3FileStorageService


def _make_service(monkeypatch, service_url="http://seaweedfs:8333/", public_url=None, region="us-east-1"):
    monkeypatch.setattr(s3_storage_module.settings, "s3_service_url", service_url)
    monkeypatch.setattr(s3_storage_module.settings, "s3_public_url", public_url)
    monkeypatch.setattr(s3_storage_module.settings, "s3_bucket_name", "admissions-dossiers")
    monkeypatch.setattr(s3_storage_module.settings, "s3_region", region)
    return S3FileStorageService()


def _mock_s3_client(service, s3_client):
    ctx = AsyncMock()
    ctx.__aenter__.return_value = s3_client
    ctx.__aexit__.return_value = None
    service.session.client = MagicMock(return_value=ctx)


def test_get_public_url_uses_public_url_override_and_strips_slash(monkeypatch):
    service_with_override = _make_service(
        monkeypatch,
        service_url="http://seaweedfs:8333/",
        public_url="http://localhost:8333/",
    )
    assert (
        service_with_override.get_public_url("documents/doc.pdf")
        == "http://localhost:8333/admissions-dossiers/documents/doc.pdf"
    )

    service_without_override = _make_service(
        monkeypatch,
        service_url="http://seaweedfs:8333/",
        public_url=None,
    )
    assert service_without_override.get_public_url("documents/doc.pdf") is None

    service_empty_override = _make_service(
        monkeypatch,
        service_url="http://seaweedfs:8333/",
        public_url="",
    )
    assert service_empty_override.get_public_url("documents/doc.pdf") is None


@pytest.mark.asyncio
async def test_upload_succeeds_without_creating_bucket(monkeypatch):
    service = _make_service(monkeypatch)
    s3_client = AsyncMock()
    _mock_s3_client(service, s3_client)

    key = await service.upload_async(b"hello", "cccd.png", "image/png")

    assert key.startswith("documents/")
    assert key.endswith("_cccd.png")
    s3_client.put_object.assert_awaited_once()
    s3_client.create_bucket.assert_not_awaited()


@pytest.mark.asyncio
async def test_upload_auto_creates_bucket_on_no_such_bucket(monkeypatch):
    service = _make_service(monkeypatch)
    s3_client = AsyncMock()
    s3_client.put_object.side_effect = [
        ClientError({"Error": {"Code": "NoSuchBucket", "Message": "Not found"}}, "PutObject"),
        {},
    ]
    _mock_s3_client(service, s3_client)

    key = await service.upload_async(b"hello", "cccd.png", "image/png")

    assert key.endswith("_cccd.png")
    s3_client.create_bucket.assert_awaited_once_with(Bucket="admissions-dossiers")
    assert s3_client.put_object.await_count == 2


@pytest.mark.asyncio
async def test_upload_reraises_other_client_errors(monkeypatch):
    service = _make_service(monkeypatch)
    s3_client = AsyncMock()
    s3_client.put_object.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Forbidden"}},
        "PutObject",
    )
    _mock_s3_client(service, s3_client)

    with pytest.raises(ClientError):
        await service.upload_async(b"hello", "cccd.png", "image/png")

    s3_client.create_bucket.assert_not_awaited()


@pytest.mark.asyncio
async def test_r2_and_aws_s3_client_config_and_region(monkeypatch):
    aws_service = _make_service(
        monkeypatch,
        service_url="",
        public_url=None,
        region="ap-southeast-1",
    )
    assert aws_service.endpoint_url is None
    aws_client = AsyncMock()
    _mock_s3_client(aws_service, aws_client)
    await aws_service.upload_async(b"hello", "doc.pdf", "application/pdf")

    call_kwargs = aws_service.session.client.call_args.kwargs
    assert call_kwargs["endpoint_url"] is None
    assert call_kwargs["config"].request_checksum_calculation == "when_required"
    assert call_kwargs["config"].response_checksum_validation == "when_required"

    r2_service = _make_service(
        monkeypatch,
        service_url="https://acc123.r2.cloudflarestorage.com/",
        public_url=None,
        region="auto",
    )
    r2_client = AsyncMock()
    r2_client.put_object.side_effect = [
        ClientError({"Error": {"Code": "NoSuchBucket", "Message": "Not found"}}, "PutObject"),
        {},
    ]
    _mock_s3_client(r2_service, r2_client)

    await r2_service.upload_async(b"hello", "doc.pdf", "application/pdf")
    r2_client.create_bucket.assert_awaited_once_with(Bucket="admissions-dossiers")


@pytest.mark.asyncio
async def test_storage_sanitizes_traversal_filenames(monkeypatch, tmp_path):
    from src.infrastructure.storage.local_storage import LocalFileStorageService

    s3_service = _make_service(monkeypatch)
    s3_client = AsyncMock()
    _mock_s3_client(s3_service, s3_client)

    s3_key = await s3_service.upload_async(b"data", "../../etc/passwd", "text/plain")
    assert s3_key.startswith("documents/")
    assert s3_key.endswith("_passwd")
    assert ".." not in s3_key

    local_service = LocalFileStorageService(str(tmp_path))
    local_key = await local_service.upload_async(b"data", "../../etc/passwd", "text/plain")
    assert local_key.endswith("_passwd")
    assert ".." not in local_key
    assert (tmp_path / local_key).read_bytes() == b"data"

    with pytest.raises(ValueError):
        await local_service.download_async("../outside")
