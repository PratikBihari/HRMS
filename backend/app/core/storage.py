import os
import re
import uuid
from pathlib import Path
from typing import Tuple

import boto3
from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

settings = get_settings()

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".csv",
    ".txt",
}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "file").name
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return clean[:120] or "upload.bin"


class StorageService:
    def __init__(self) -> None:
        self.driver = settings.STORAGE_DRIVER.lower()
        self.local_root = Path(settings.STORAGE_LOCAL_DIR).resolve()
        if self.driver == "local":
            self.local_root.mkdir(parents=True, exist_ok=True)

    def _s3_client(self):
        return boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
        )

    async def save_upload(self, tenant_id: str, category: str, file: UploadFile) -> Tuple[str, int, str]:
        safe_name = sanitize_filename(file.filename or "document.pdf")
        ext = Path(safe_name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            )
        content = await file.read()
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="File size exceeds 10 MB limit.",
            )
        return self.save_bytes(tenant_id, category, safe_name, content, file.content_type or "application/octet-stream")

    def save_bytes(
        self, tenant_id: str, category: str, filename: str, content: bytes, content_type: str = "application/octet-stream"
    ) -> Tuple[str, int, str]:
        safe_cat = re.sub(r"[^a-z0-9_-]", "", category.lower()) or "general"
        safe_name = sanitize_filename(filename)
        key = f"{tenant_id}/{safe_cat}/{uuid.uuid4().hex}_{safe_name}"

        if self.driver == "s3":
            client = self._s3_client()
            client.put_object(Bucket=settings.S3_BUCKET, Key=key, Body=content, ContentType=content_type)
            return key, len(content), content_type

        target = (self.local_root / key).resolve()
        if not str(target).startswith(str(self.local_root)):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return key, len(content), content_type

    def read_bytes(self, tenant_id: str, key: str) -> bytes:
        if not key.startswith(f"{tenant_id}/"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-tenant file access denied")
        if self.driver == "s3":
            resp = self._s3_client().get_object(Bucket=settings.S3_BUCKET, Key=key)
            return resp["Body"].read()
        target = (self.local_root / key).resolve()
        if not str(target).startswith(str(self.local_root)) or not target.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
        return target.read_bytes()

    def delete_file(self, tenant_id: str, key: str) -> None:
        if not key.startswith(f"{tenant_id}/"):
            return
        if self.driver == "s3":
            self._s3_client().delete_object(Bucket=settings.S3_BUCKET, Key=key)
            return
        target = (self.local_root / key).resolve()
        if str(target).startswith(str(self.local_root)) and target.exists():
            os.remove(target)


storage_service = StorageService()
