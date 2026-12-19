"""File storage behind a tiny interface.

Local disk for development. For production, add a SupabaseStorage class with the
same three methods and return it from get_storage().
"""
from pathlib import Path
from typing import Protocol

from fastapi import Depends

from app.core.config import Settings, get_settings


class Storage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...
    def read(self, key: str) -> bytes: ...
    def path(self, key: str) -> Path: ...


class LocalStorage:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, key: str) -> Path:
        # Keys are generated server-side, but guard against traversal anyway.
        p = (self.root / key).resolve()
        if self.root not in p.parents:
            raise ValueError("Invalid storage key")
        return p

    def save(self, key: str, data: bytes) -> None:
        p = self.path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def read(self, key: str) -> bytes:
        return self.path(key).read_bytes()


def get_storage(settings: Settings = Depends(get_settings)) -> Storage:
    return LocalStorage(settings.storage_dir)
