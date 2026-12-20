import time
import uuid

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.db import Base, get_db
from app.main import app
from app.models import tables  # noqa: F401  (registers models)

SECRET = "test-secret-test-secret-test-secret"
ADMIN_ID = uuid.UUID("00000000-0000-4000-8000-0000000000ad")

CSV = "height,weight,species\n1.0,10,cat\n2.0,20,cat\n3.0,30,dog\n4.0,40,dog\n5.0,50,\n"


@pytest.fixture
def client(tmp_path):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    settings = Settings(
        storage_dir=str(tmp_path / "storage"),
        supabase_jwt_secret=SECRET,
        max_upload_bytes=50_000,
        max_rows=1000,
        max_columns=20,
        respondent_secret="test-respondent-pepper",
        admin_user_ids=[ADMIN_ID],
        min_responses_for_release=3,
    )
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def make_token(user_id: uuid.UUID | None = None, *, secret: str = SECRET, aud: str = "authenticated", exp_in: int = 3600) -> str:
    return jwt.encode(
        {"sub": str(user_id or uuid.uuid4()), "aud": aud, "exp": int(time.time()) + exp_in, "email": "a@example.com"},
        secret,
        algorithm="HS256",
    )


@pytest.fixture
def alice():
    uid = uuid.uuid4()
    return {"id": uid, "headers": {"Authorization": f"Bearer {make_token(uid)}"}}


@pytest.fixture
def admin():
    return {"id": ADMIN_ID, "headers": {"Authorization": f"Bearer {make_token(ADMIN_ID)}"}}


@pytest.fixture
def bob():
    uid = uuid.uuid4()
    return {"id": uid, "headers": {"Authorization": f"Bearer {make_token(uid)}"}}


def upload(client, headers, csv_text=CSV, **fields):
    data = {"title": "Test data", "license": "CC0-1.0", **fields}
    return client.post("/datasets", data=data, files={"file": ("data.csv", csv_text.encode(), "text/csv")}, headers=headers)


@pytest.fixture
def dataset(client, alice):
    r = upload(client, alice["headers"], variable_descriptions='{"height": "Height in metres"}')
    assert r.status_code == 201, r.text
    return r.json()
