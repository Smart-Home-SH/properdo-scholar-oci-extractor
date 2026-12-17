import os
import uuid
from typing import BinaryIO
import aioboto3
from botocore.config import Config
from botocore.exceptions import ClientError
from src.application.interfaces.storage import IFileStorageService
from src.config import settings


class S3FileStorageService(IFileStorageService):
    def __init__(self):
        self.session = aioboto3.Session(
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )
        self.bucket = settings.s3_bucket_name
        self.region = settings.s3_region
        raw_endpoint = (settings.s3_service_url or "").strip()
        self.endpoint_url: str | None = raw_endpoint.rstrip("/") if raw_endpoint else None
        raw_public = (settings.s3_public_url or "").strip()
        self.public_url: str | None = raw_public.rstrip("/") if raw_public else None
        self.client_config = Config(
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        )

    async def _create_bucket(self, s3) -> None:
        kwargs: dict = {"Bucket": self.bucket}
        if self.region and self.region not in ("us-east-1", "auto"):
            kwargs["CreateBucketConfiguration"] = {"LocationConstraint": self.region}
        try:
            await s3.create_bucket(**kwargs)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") not in (
                "BucketAlreadyOwnedByYou",
                "BucketAlreadyExists",
            ):
                raise

    async def upload_async(
        self, content: bytes | BinaryIO, file_name: str, content_type: str
    ) -> str:
        safe_name = os.path.basename(file_name) or "file"
        key = f"documents/{uuid.uuid4()}_{safe_name}"
        content_bytes = content if isinstance(content, bytes) else content.read()

        async with self.session.client(
            "s3", endpoint_url=self.endpoint_url, config=self.client_config
        ) as s3:
            put_kwargs = {
                "Bucket": self.bucket,
                "Key": key,
                "Body": content_bytes,
                "ContentType": content_type,
            }
            try:
                await s3.put_object(**put_kwargs)
            except ClientError as exc:
                if exc.response.get("Error", {}).get("Code") not in ("NoSuchBucket", "404"):
                    raise
                await self._create_bucket(s3)
                await s3.put_object(**put_kwargs)

        return key

    async def download_async(self, storage_key: str) -> bytes:
        async with self.session.client(
            "s3", endpoint_url=self.endpoint_url, config=self.client_config
        ) as s3:
            resp = await s3.get_object(Bucket=self.bucket, Key=storage_key)
            async with resp["Body"] as stream:
                return await stream.read()

    def get_public_url(self, storage_key: str) -> str | None:
        if not self.public_url:
            return None
        return f"{self.public_url}/{self.bucket}/{storage_key}"
