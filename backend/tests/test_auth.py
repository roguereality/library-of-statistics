import uuid

from tests.conftest import SECRET, make_token, upload


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_upload_requires_login(client):
    assert upload(client, headers={}).status_code == 401


def test_rejects_bad_tokens(client):
    for token in [
        make_token(secret="wrong-secret-wrong-secret-wrong-secret"),
        make_token(exp_in=-10),
        make_token(aud="something-else"),
        "garbage",
    ]:
        r = upload(client, {"Authorization": f"Bearer {token}"})
        assert r.status_code == 401, token


def test_user_row_created_on_first_use(client):
    uid = uuid.uuid4()
    r = upload(client, {"Authorization": f"Bearer {make_token(uid)}"})
    assert r.status_code == 201
    assert r.json()["owner_id"] == str(uid)
