"""Media storage backends: local disk (development) and Supabase Storage (production).

Clients never receive raw storage paths; they get short-lived signed URLs.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Protocol
from urllib.parse import quote, urlencode

import httpx

from app.core.config import settings
from app.core.security import sign_media_key

log = logging.getLogger("smartroad.storage")


class Storage(Protocol):
    def save(self, key: str, data: bytes, content_type: str) -> None: ...
    def read(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def signed_url(self, key: str) -> str: ...


class LocalStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if self.root not in path.parents:
            raise ValueError("invalid storage key")
        return path

    def save(self, key: str, data: bytes, content_type: str) -> None:
        path = self.path_for(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        return self.path_for(key).read_bytes()

    def delete(self, key: str) -> None:
        self.path_for(key).unlink(missing_ok=True)

    def signed_url(self, key: str) -> str:
        expires, sig = sign_media_key(key)
        query = urlencode({"key": key, "exp": expires, "sig": sig})
        return f"{settings.public_base_url}{settings.api_prefix}/media/file?{query}"


class SupabaseStorage:
    """Uses the Supabase Storage REST API with the service-role key (server side only)."""

    def __init__(self, url: str, service_key: str, bucket: str) -> None:
        self.base = url.rstrip("/") + "/storage/v1"
        self.bucket = bucket
        self.headers = {"Authorization": f"Bearer {service_key}", "apikey": service_key}
        self.client = httpx.Client(timeout=60)

    def _obj(self, key: str) -> str:
        return f"{self.base}/object/{self.bucket}/{quote(key)}"

    def save(self, key: str, data: bytes, content_type: str) -> None:
        r = self.client.post(self._obj(key), content=data,
                             headers={**self.headers, "Content-Type": content_type, "x-upsert": "true"})
        r.raise_for_status()

    def read(self, key: str) -> bytes:
        r = self.client.get(self._obj(key), headers=self.headers)
        r.raise_for_status()
        return r.content

    def delete(self, key: str) -> None:
        r = self.client.delete(f"{self.base}/object/{self.bucket}", headers=self.headers,
                               json={"prefixes": [key]})
        if r.status_code not in (200, 404):
            r.raise_for_status()

    def signed_url(self, key: str) -> str:
        r = self.client.post(f"{self.base}/object/sign/{self.bucket}/{quote(key)}", headers=self.headers,
                             json={"expiresIn": settings.media_url_ttl_s})
        r.raise_for_status()
        return self.base + r.json()["signedURL"]


_storage: Storage | None = None


def get_storage() -> Storage:
    global _storage
    if _storage is None:
        if settings.storage_backend == "supabase":
            _storage = SupabaseStorage(settings.supabase_url or "", settings.supabase_service_key or "",
                                       settings.supabase_bucket)
        else:
            _storage = LocalStorage(settings.local_media_dir)
    return _storage


def set_storage(storage: Storage | None) -> None:
    """For tests."""
    global _storage
    _storage = storage
