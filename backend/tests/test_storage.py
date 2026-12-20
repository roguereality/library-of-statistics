import httpx
import pytest

from app.core.config import Settings
from app.core.storage import LocalStorage, StorageError, SupabaseStorage, build_storage


def make(secret, handler):
    return SupabaseStorage(
        "https://abc.supabase.co/", secret, "datasets",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_supabase_save_and_read_requests():
    seen = []

    def handler(req: httpx.Request):
        seen.append(req)
        if req.method == "POST":
            return httpx.Response(200, json={"Key": "datasets/x"})
        return httpx.Response(200, content=b"a,b\n1,2\n")

    s = make("sb_secret_abc", handler)
    s.save("datasets/id/v1 file.csv", b"a,b\n1,2\n")
    assert s.read("datasets/id/v1 file.csv") == b"a,b\n1,2\n"

    up, down = seen
    assert str(up.url) == "https://abc.supabase.co/storage/v1/object/datasets/datasets/id/v1%20file.csv"
    assert str(down.url) == "https://abc.supabase.co/storage/v1/object/authenticated/datasets/datasets/id/v1%20file.csv"
    assert up.headers["apikey"] == "sb_secret_abc"
    assert "authorization" not in up.headers          # new-style keys are not JWTs
    assert up.headers["x-upsert"] == "false"          # never silently overwrite a version


def test_legacy_jwt_key_also_sent_as_bearer():
    seen = []
    s = make("eyJ.legacy.jwt", lambda req: (seen.append(req), httpx.Response(200))[1])
    s.save("k", b"x")
    assert seen[0].headers["authorization"] == "Bearer eyJ.legacy.jwt"


def test_supabase_errors_raise():
    s = make("sb_secret_abc", lambda req: httpx.Response(400, text="bad"))
    with pytest.raises(StorageError):
        s.save("k", b"x")
    with pytest.raises(StorageError):
        s.read("k")


def test_local_storage_blocks_traversal_and_missing(tmp_path):
    s = LocalStorage(str(tmp_path))
    s.save("a/b.csv", b"1")
    assert s.read("a/b.csv") == b"1"
    with pytest.raises(StorageError):
        s.read("../outside")
    with pytest.raises(StorageError):
        s.read("nope.csv")


def test_build_storage_requires_config():
    with pytest.raises(StorageError):
        build_storage(Settings(storage_backend="supabase"))
    assert isinstance(build_storage(Settings(storage_backend="local", storage_dir="/tmp/x-los")), LocalStorage)
