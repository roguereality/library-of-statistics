from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import uuid

import pytest

from app.core.config import Settings
from app.daily_questions import services as svc
from app.models.tables import DailyResponse
from tests.conftest import ADMIN_ID


def iso(dt):
    return dt.isoformat()


def qbody(**kw):
    now = datetime.now(timezone.utc)
    body = dict(
        prompt="Which season do you prefer?", question_type="single_choice",
        options=["Spring", "Summer", "Autumn", "Winter"],
        opens_at=iso(now - timedelta(hours=1)), closes_at=iso(now + timedelta(hours=1)),
        published=True, results_visibility="always",
    )
    body.update(kw)
    return body


def make_q(client, admin, **kw):
    r = client.post("/daily-questions", json=qbody(**kw), headers=admin["headers"])
    assert r.status_code == 201, r.text
    return r.json()


def tok(i):
    return f"anon-token-{i:08d}"


def answer(client, qid, i=1, headers=None, **body):
    h = {"X-Participant-Token": tok(i)} if headers is None else headers
    return client.post(f"/daily-questions/{qid}/responses", json=body, headers=h)


def opts(q):
    return {o["label"]: o["id"] for o in q["options"]}


def close_now(client, admin, qid):
    past = iso(datetime.now(timezone.utc) - timedelta(minutes=1))
    r = client.patch(f"/daily-questions/{qid}", json={"closes_at": past}, headers=admin["headers"])
    assert r.status_code == 200, r.text
    return r.json()


# ---- creating & validating questions ----------------------------------------

def test_only_admins_create(client, alice, admin):
    assert client.post("/daily-questions", json=qbody()).status_code == 401
    assert client.post("/daily-questions", json=qbody(), headers=alice["headers"]).status_code == 403
    q = make_q(client, admin)
    assert q["state"] == "open" and [o["label"] for o in q["options"]] == ["Spring", "Summer", "Autumn", "Winter"]


@pytest.mark.parametrize("bad", [
    dict(options=["Only one"]),
    dict(options=["Same", "same"]),
    dict(options=[]),
    dict(question_type="numeric"),                                   # numeric must not have options
    dict(question_type="rating", options=[], numeric_min=1),          # rating needs both bounds
    dict(question_type="rating", options=[], numeric_min=1, numeric_max=40),
    dict(question_type="numeric", options=[], numeric_min=5, numeric_max=1),
    dict(opens_at="2026-12-20T00:00:00"),                             # no timezone
    dict(closes_at="2020-01-01T00:00:00Z"),                           # before opens_at
    dict(numeric_min=1),                                              # bounds on choice question
    dict(bogus=True),
])
def test_creation_validation(client, admin, bad):
    assert client.post("/daily-questions", json=qbody(**bad), headers=admin["headers"]).status_code == 422


def test_drafts_are_invisible_and_today_picks_open(client, admin):
    draft = make_q(client, admin, published=False, prompt="Draft")
    live = make_q(client, admin, prompt="Live")
    assert client.get(f"/daily-questions/{draft['id']}").status_code == 404
    assert client.get(f"/daily-questions/{draft['id']}", headers=admin["headers"]).status_code == 200
    assert client.get("/daily-questions/today").json()["id"] == live["id"]
    assert {q["prompt"] for q in client.get("/daily-questions").json()["items"]} == {"Live"}
    assert client.get("/daily-questions?include_unpublished=true").status_code == 403
    both = client.get("/daily-questions?include_unpublished=true", headers=admin["headers"]).json()
    assert both["total"] == 2


def test_state_filters_and_no_question_today(client, admin):
    assert client.get("/daily-questions/today").status_code == 404
    now = datetime.now(timezone.utc)
    make_q(client, admin, prompt="Past", opens_at=iso(now - timedelta(days=2)), closes_at=iso(now - timedelta(days=1)))
    make_q(client, admin, prompt="Future", opens_at=iso(now + timedelta(days=1)), closes_at=iso(now + timedelta(days=2)))
    make_q(client, admin, prompt="Now")
    titles = lambda s: {q["prompt"] for q in client.get(f"/daily-questions?state={s}").json()["items"]}
    assert titles("closed") == {"Past"} and titles("upcoming") == {"Future"} and titles("open") == {"Now"}


# ---- answering ---------------------------------------------------------------

def test_single_choice_answer_rules(client, admin):
    q = make_q(client, admin)
    o = opts(q)
    r = answer(client, q["id"], 1, option_ids=[o["Spring"]])
    assert r.status_code == 200 and r.json() == {"status": "recorded", "participant_type": "anonymous"}
    assert answer(client, q["id"], 1, option_ids=[o["Summer"]]).status_code == 409        # no revisions by default
    assert answer(client, q["id"], 2, option_ids=[o["Spring"], o["Summer"]]).status_code == 422
    assert answer(client, q["id"], 2, option_ids=[str(uuid.uuid4())]).status_code == 422
    assert answer(client, q["id"], 2, value=3).status_code == 422
    assert answer(client, q["id"], 2).status_code == 422
    assert answer(client, q["id"], 2, headers={}, option_ids=[o["Spring"]]).status_code == 400   # no identity
    assert answer(client, q["id"], 2, headers={"X-Participant-Token": "short"}, option_ids=[o["Spring"]]).status_code == 400


def test_multi_choice(client, admin):
    q = make_q(client, admin, question_type="multi_choice")
    o = opts(q)
    assert answer(client, q["id"], 1, option_ids=[o["Spring"], o["Winter"]]).status_code == 200
    assert answer(client, q["id"], 2, option_ids=[o["Spring"], o["Spring"]]).status_code == 422   # repeats
    assert answer(client, q["id"], 2, option_ids=[]).status_code == 422
    res = client.get(f"/daily-questions/{q['id']}/results").json()
    pct = {x["label"]: x["percent"] for x in res["options"]}
    assert pct["Spring"] == 100 and pct["Winter"] == 100 and pct["Summer"] == 0
    assert "more than 100" in res["notes"][0]


def test_numeric_and_rating_validation(client, admin):
    n = make_q(client, admin, question_type="numeric", options=[], numeric_min=0, numeric_max=24, prompt="Hours?")
    assert answer(client, n["id"], 1, value=2.5).status_code == 200
    assert answer(client, n["id"], 2, value=25).status_code == 422
    assert answer(client, n["id"], 3, value=-1).status_code == 422
    assert answer(client, n["id"], 4, option_ids=[str(uuid.uuid4())]).status_code == 422
    i = make_q(client, admin, question_type="numeric", options=[], integer_only=True, prompt="How many?")
    assert answer(client, i["id"], 1, value=2.5).status_code == 422
    assert answer(client, i["id"], 1, value=2).status_code == 200
    r = make_q(client, admin, question_type="rating", options=[], numeric_min=1, numeric_max=5, prompt="Rate it")
    assert r["integer_only"] is True
    assert answer(client, r["id"], 1, value=3.5).status_code == 422
    assert answer(client, r["id"], 1, value=6).status_code == 422
    assert answer(client, r["id"], 1, value=4).status_code == 200


def test_closed_and_upcoming_reject_answers(client, admin):
    now = datetime.now(timezone.utc)
    past = make_q(client, admin, opens_at=iso(now - timedelta(days=2)), closes_at=iso(now - timedelta(days=1)))
    future = make_q(client, admin, opens_at=iso(now + timedelta(days=1)), closes_at=iso(now + timedelta(days=2)))
    for q in (past, future):
        assert answer(client, q["id"], 1, option_ids=[q["options"][0]["id"]]).status_code == 409
    assert client.get(f"/daily-questions/{future['id']}/results").status_code == 409


def test_revision_when_allowed(client, admin):
    q = make_q(client, admin, allow_revision=True)
    o = opts(q)
    assert answer(client, q["id"], 1, option_ids=[o["Spring"]]).json()["status"] == "recorded"
    assert answer(client, q["id"], 1, option_ids=[o["Winter"]]).json()["status"] == "revised"
    res = client.get(f"/daily-questions/{q['id']}/results").json()
    assert res["n_responses"] == 1
    assert {x["label"]: x["count"] for x in res["options"]} == {"Spring": 0, "Summer": 0, "Autumn": 0, "Winter": 1}
    mine = client.get(f"/daily-questions/{q['id']}/responses/mine", headers={"X-Participant-Token": tok(1)}).json()
    assert mine["answered"] and mine["option_ids"] == [o["Winter"]]


def test_anonymous_can_be_disallowed(client, admin, alice):
    q = make_q(client, admin, allow_anonymous=False)
    o = opts(q)
    assert answer(client, q["id"], 1, option_ids=[o["Spring"]]).status_code == 401
    r = answer(client, q["id"], headers=alice["headers"], option_ids=[o["Spring"]])
    assert r.status_code == 200 and r.json()["participant_type"] == "account"


def test_my_answer_and_delete(client, admin):
    q = make_q(client, admin)
    h = {"X-Participant-Token": tok(1)}
    url = f"/daily-questions/{q['id']}/responses/mine"
    assert client.get(url, headers=h).json() == {"answered": False, "option_ids": None, "value": None, "participant_type": None}
    answer(client, q["id"], 1, option_ids=[q["options"][0]["id"]])
    assert client.get(url, headers=h).json()["answered"] is True
    assert client.delete(url, headers={"X-Participant-Token": tok(2)}).status_code == 404
    assert client.delete(url, headers=h).status_code == 204
    assert client.get(f"/daily-questions/{q['id']}/results").json()["n_responses"] == 0
    assert answer(client, q["id"], 1, option_ids=[q["options"][0]["id"]]).status_code == 200   # can answer again


# ---- results ------------------------------------------------------------------

def test_results_visibility_rules(client, admin):
    after_answer = make_q(client, admin, results_visibility="after_answer", prompt="A")
    after_close = make_q(client, admin, results_visibility="after_close", prompt="B")
    url = lambda q: f"/daily-questions/{q['id']}/results"
    h1, h2 = {"X-Participant-Token": tok(1)}, {"X-Participant-Token": tok(2)}

    assert client.get(url(after_answer), headers=h1).status_code == 403        # hasn't answered
    answer(client, after_answer["id"], 1, option_ids=[after_answer["options"][0]["id"]])
    assert client.get(url(after_answer), headers=h1).status_code == 200
    assert client.get(url(after_answer), headers=h2).status_code == 403        # someone else still locked out
    assert client.get(url(after_answer)).status_code == 403
    assert client.get(url(after_answer), headers=admin["headers"]).status_code == 200

    answer(client, after_close["id"], 1, option_ids=[after_close["options"][0]["id"]])
    assert client.get(url(after_close), headers=h1).status_code == 403          # even for answerers
    close_now(client, admin, after_close["id"])
    assert client.get(url(after_close)).status_code == 200                      # public once closed
    assert client.get(url(after_close)).json()["final"] is True


def test_choice_results_and_verified_filter(client, admin, alice):
    q = make_q(client, admin)
    o = opts(q)
    answer(client, q["id"], 1, option_ids=[o["Spring"]])
    answer(client, q["id"], 2, option_ids=[o["Spring"]])
    answer(client, q["id"], headers=alice["headers"], option_ids=[o["Summer"]])
    res = client.get(f"/daily-questions/{q['id']}/results").json()
    assert res["n_responses"] == 3 and res["by_participant_type"] == {"account": 1, "anonymous": 2}
    counts = {x["label"]: x["count"] for x in res["options"]}
    assert counts == {"Spring": 2, "Summer": 1, "Autumn": 0, "Winter": 0}
    assert res["options"][0]["percent"] == pytest.approx(200 / 3)
    assert any("wider population" in l for l in res["limitations"])

    v = client.get(f"/daily-questions/{q['id']}/results?verified_only=true").json()
    assert v["n_responses"] == 1 and {x["label"]: x["count"] for x in v["options"]}["Summer"] == 1


def test_numeric_and_rating_results(client, admin):
    n = make_q(client, admin, question_type="numeric", options=[], prompt="Hours?")
    for i, v in enumerate([1, 2, 3, 4, 5], start=1):
        answer(client, n["id"], i, value=v)
    res = client.get(f"/daily-questions/{n['id']}/results").json()
    assert res["numeric"]["mean"] == 3 and res["numeric"]["median"] == 3
    assert sum(res["histogram"]["counts"]) == 5

    r = make_q(client, admin, question_type="rating", options=[], numeric_min=1, numeric_max=3, prompt="Rate")
    for i, v in enumerate([1, 3, 3], start=1):
        answer(client, r["id"], i, value=v)
    dist = client.get(f"/daily-questions/{r['id']}/results").json()["distribution"]
    assert dist == [{"value": 1, "count": 1}, {"value": 2, "count": 0}, {"value": 3, "count": 2}]

    empty = make_q(client, admin, question_type="numeric", options=[], prompt="Empty")
    assert client.get(f"/daily-questions/{empty['id']}/results").json()["numeric"] is None


# ---- editing ------------------------------------------------------------------

def test_updates_and_locks(client, admin):
    q = make_q(client, admin)
    h = admin["headers"]
    ok = client.patch(f"/daily-questions/{q['id']}", json={"prompt": "Better wording"}, headers=h)
    assert ok.status_code == 200 and ok.json()["prompt"] == "Better wording"

    answer(client, q["id"], 1, option_ids=[q["options"][0]["id"]])
    assert client.patch(f"/daily-questions/{q['id']}", json={"prompt": "Changed!"}, headers=h).status_code == 409
    assert client.patch(f"/daily-questions/{q['id']}", json={"allow_revision": True}, headers=h).status_code == 409
    assert client.patch(f"/daily-questions/{q['id']}", json={"question_type": "numeric"}, headers=h).status_code == 422
    assert client.patch(f"/daily-questions/{q['id']}", json={"published": None}, headers=h).status_code == 422
    bad = iso(datetime.now(timezone.utc) - timedelta(days=5))
    assert client.patch(f"/daily-questions/{q['id']}", json={"closes_at": bad}, headers=h).status_code == 422
    assert client.patch(f"/daily-questions/{q['id']}", json={"prompt": "x"}).status_code == 401


# ---- release as dataset -------------------------------------------------------

def test_release_dataset_flow(client, admin, alice):
    q = make_q(client, admin, results_visibility="always")
    o = opts(q)
    url = f"/daily-questions/{q['id']}/publish-dataset"

    assert client.post(url, json={}, headers=admin["headers"]).status_code == 409        # still open
    for i, label in enumerate(["Spring", "Spring", "Winter"], start=1):
        answer(client, q["id"], i, option_ids=[o[label]])
    close_now(client, admin, q["id"])

    assert client.post(url, json={}, headers=alice["headers"]).status_code == 403
    r = client.post(url, json={"license": "CC-BY-4.0"}, headers=admin["headers"])
    assert r.status_code == 201, r.text
    ds = r.json()
    assert ds["dataset_type"] == "community" and ds["license"] == "CC-BY-4.0" and ds["n_rows"] == 3
    assert "representative" in ds["methodology"]

    csv = client.get(f"/datasets/{ds['id']}/versions/1/download").text
    header, *rows = csv.strip().splitlines()
    assert header == "answer,participant_type,submitted_hour_utc"
    assert sorted(r.split(",")[0] for r in rows) == ["Spring", "Spring", "Winter"]
    assert all(r.split(",")[2].endswith(":00Z") for r in rows)                          # rounded to the hour
    assert all(tok(1) not in r for r in rows)                                           # no identifiers

    assert client.get(f"/daily-questions/{q['id']}").json()["dataset_id"] == ds["id"]
    assert client.post(url, json={}, headers=admin["headers"]).status_code == 409        # only once
    assert client.delete(f"/daily-questions/{q['id']}/responses/mine",
                         headers={"X-Participant-Token": tok(1)}).status_code == 409     # already released

    # the released data is immediately usable in the statistics workspace
    freq = client.post("/analytics/frequency", json={"dataset_id": ds["id"], "column": "answer"}).json()
    assert freq["result"]["total"] == 3


def test_release_needs_enough_responses(client, admin):
    q = make_q(client, admin)
    answer(client, q["id"], 1, option_ids=[q["options"][0]["id"]])
    close_now(client, admin, q["id"])
    r = client.post(f"/daily-questions/{q['id']}/publish-dataset", json={}, headers=admin["headers"])
    assert r.status_code == 409 and "at least 3" in r.json()["detail"]


def test_release_multi_choice_columns(client, admin):
    q = make_q(client, admin, question_type="multi_choice")
    o = opts(q)
    answer(client, q["id"], 1, option_ids=[o["Spring"], o["Summer"]])
    answer(client, q["id"], 2, option_ids=[o["Winter"]])
    answer(client, q["id"], 3, option_ids=[o["Spring"]])
    close_now(client, admin, q["id"])
    ds = client.post(f"/daily-questions/{q['id']}/publish-dataset", json={}, headers=admin["headers"]).json()
    v = client.get(f"/datasets/{ds['id']}/versions/1").json()
    names = [x["name"] for x in v["variables"]]
    assert names[:4] == ["choice_1", "choice_2", "choice_3", "choice_4"]
    assert "Spring" in v["variables"][0]["description"]


# ---- privacy & configuration ------------------------------------------------------

def test_respondent_keys_are_per_question_and_not_user_ids():
    s = Settings(respondent_secret="pepper")
    q1, q2 = SimpleNamespace(id=uuid.uuid4()), SimpleNamespace(id=uuid.uuid4())
    p = SimpleNamespace(id=ADMIN_ID)
    k1, t1 = svc.identify(q1, p, None, s)
    assert t1 == "account" and svc.identify(q1, p, None, s)[0] == k1          # stable
    assert svc.identify(q2, p, None, s)[0] != k1                              # unlinkable across questions
    assert str(ADMIN_ID) not in k1 and len(k1) == 64
    assert not hasattr(DailyResponse, "user_id")                              # schema cannot store who answered


def test_unconfigured_secret_is_a_clear_error(client, admin):
    from app.core.config import get_settings
    from app.main import app

    q = make_q(client, admin)
    base = app.dependency_overrides[get_settings]()
    app.dependency_overrides[get_settings] = lambda: base.model_copy(update={"respondent_secret": ""})
    assert answer(client, q["id"], 1, option_ids=[q["options"][0]["id"]]).status_code == 503
