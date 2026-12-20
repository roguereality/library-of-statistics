"""File storage behind a tiny interface: save(key, bytes) and read(key) -> bytes.

- LocalStorage: files on disk. For development and tests.
- SupabaseStorage: a *private* Supabase Storage bucket, accessed from the server only
  with a secret key. Browsers never get direct access to the files.

Pick one with STORAGE_BACKEND=local|supabase.
"""
from functools import lru_cache
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

import httpx
from fastapi import Depends

from app.core.config import Settings, get_settings


class StorageError(RuntimeError):
    """Storage backend failed. Message is for logs, not for end users."""


class Storage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...
    def read(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        # Keys are generated server-side, but guard against traversal anyway.
        p = (self.root / key).resolve()
        if self.root not in p.parents:
            raise StorageError("Invalid storage key")
        return p

    def save(self, key: str, data: bytes) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def read(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except FileNotFoundError:
            raise StorageError(f"Missing object: {key}")


class SupabaseStorage:
    def __init__(self, url: str, secret_key: str, bucket: str, client: httpx.Client | None = None):
        self.base = f"{url.rstrip('/')}/storage/v1/object"
        self.bucket = bucket
        headers = {"apikey": secret_key}
        # New-style keys (sb_secret_...) are not JWTs and go in `apikey` only.
        # Legacy JWT keys (service_role) must also be sent as a Bearer token.
        if not secret_key.startswith(("sb_secret_", "sb_publishable_")):
            headers["Authorization"] = f"Bearer {secret_key}"
        self.client = client or httpx.Client(timeout=60.0, headers=headers, follow_redirects=False)
        if client is not None:
            self.client.headers.update(headers)

    def _url(self, prefix: str, key: str) -> str:
        return f"{self.base}/{prefix}{quote(self.bucket)}/{quote(key, safe='/')}"

    def save(self, key: str, data: bytes) -> None:
        r = self.client.post(
            self._url("", key), content=data,
            headers={"Content-Type": "application/octet-stream", "x-upsert": "false"},
        )
        if r.status_code >= 300:
            raise StorageError(f"Upload failed ({r.status_code}): {r.text[:200]}")

    def read(self, key: str) -> bytes:
        r = self.client.get(self._url("authenticated/", key))
        if r.status_code >= 300:
            raise StorageError(f"Download failed ({r.status_code}): {r.text[:200]}")
        return r.content


@lru_cache
def _supabase(url: str, key: str, bucket: str) -> SupabaseStorage:
    return SupabaseStorage(url, key, bucket)


def build_storage(settings: Settings) -> Storage:
    if settings.storage_backend == "supabase":
        if not (settings.supabase_url and settings.supabase_secret_key):
            raise StorageError("STORAGE_BACKEND=supabase needs SUPABASE_URL and SUPABASE_SECRET_KEY")
        return _supabase(settings.supabase_url, settings.supabase_secret_key, settings.supabase_bucket)
    return LocalStorage(settings.storage_dir)


def get_storage(settings: Settings = Depends(get_settings)) -> Storage:
    return build_storage(settings)
