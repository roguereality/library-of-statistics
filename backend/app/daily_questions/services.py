import hashlib
import hmac
import math
import random
import re
import uuid
from datetime import datetime, timezone

import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.auth import Principal
from app.core.config import Settings
from app.models.tables import DailyQuestion, DailyResponse, ResponseSelection
from app.statistics import services as calc

TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")

LIMITATIONS = [
    "This is an open community poll: people chose to respond, so results do not represent any wider population.",
    "Anonymous answers are only weakly protected against duplicates. Use verified_only=true to see signed-in answers only.",
    "Confidence intervals are deliberately omitted: they assume random sampling, which this is not.",
]


def aware(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; everything we store is UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def state_of(q: DailyQuestion, now: datetime | None = None) -> str:
    now = now or now_utc()
    if not q.published:
        return "draft"
    if now < aware(q.opens_at):
        return "upcoming"
    if now >= aware(q.closes_at):
        return "closed"
    return "open"


def is_admin(principal: Principal | None, settings: Settings) -> bool:
    return principal is not None and principal.id in settings.admin_user_ids


# ---- who is answering ---------------------------------------------------

def identify(q: DailyQuestion, principal: Principal | None, token: str | None, settings: Settings):
    """Return (respondent_key, participant_type) or None if the caller gave no identity."""
    if not settings.respondent_secret:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Daily questions are not configured")
    if principal is not None:
        kind, subject = "account", str(principal.id)
    elif token:
        if not TOKEN_RE.match(token):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "X-Participant-Token must be 16-64 letters, digits, - or _")
        kind, subject = "anonymous", token
    else:
        return None
    # Per-question key: the same person gets unrelated keys on different days.
    digest = hmac.new(settings.respondent_secret.encode(), f"{q.id}:{kind}:{subject}".encode(), hashlib.sha256)
    return digest.hexdigest(), kind


def find_response(db: Session, q: DailyQuestion, key: str) -> DailyResponse | None:
    return db.scalar(select(DailyResponse).where(DailyResponse.question_id == q.id, DailyResponse.respondent_key == key))


# ---- validating an answer ----------------------------------------------

def validate_answer(q: DailyQuestion, option_ids, value) -> tuple[list[uuid.UUID] | None, float | None]:
    def bad(msg):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, msg)

    if q.question_type in ("single_choice", "multi_choice"):
        if value is not None:
            bad("This question takes option_ids, not a value")
        ids = option_ids or []
        if len(set(ids)) != len(ids) or not ids:
            bad("Choose at least one option, without repeats")
        if q.question_type == "single_choice" and len(ids) != 1:
            bad("Choose exactly one option")
        if not set(ids) <= {o.id for o in q.options}:
            bad("Unknown option for this question")
        return ids, None

    if option_ids:
        bad("This question takes a numeric value, not options")
    if value is None:
        bad("A value is required")
    if q.question_type == "rating" or q.integer_only:
        if value != math.floor(value):
            bad("Value must be a whole number")
    if q.numeric_min is not None and value < q.numeric_min:
        bad(f"Value must be at least {q.numeric_min:g}")
    if q.numeric_max is not None and value > q.numeric_max:
        bad(f"Value must be at most {q.numeric_max:g}")
    return None, float(value)


def store_answer(db: Session, q: DailyQuestion, existing: DailyResponse | None, key, ptype, option_ids, value) -> DailyResponse:
    if existing is None:
        existing = DailyResponse(id=uuid.uuid4(), question_id=q.id, respondent_key=key, participant_type=ptype)
        db.add(existing)
    existing.numeric_value = value
    existing.updated_at = now_utc()
    db.flush()
    db.execute(delete(ResponseSelection).where(ResponseSelection.response_id == existing.id))
    for oid in option_ids or []:
        db.add(ResponseSelection(response_id=existing.id, option_id=oid))
    return existing


# ---- results --------------------------------------------------------------

def compute_results(db: Session, q: DailyQuestion, verified_only: bool) -> dict:
    where = [DailyResponse.question_id == q.id]
    if verified_only:
        where.append(DailyResponse.participant_type == "account")

    by_type = dict(db.execute(
        select(DailyResponse.participant_type, func.count()).where(*where).group_by(DailyResponse.participant_type)
    ).all())
    n = sum(by_type.values())

    out: dict = {
        "question_id": q.id,
        "question_type": q.question_type,
        "state": state_of(q),
        "final": state_of(q) == "closed",
        "verified_only": verified_only,
        "n_responses": n,
        "by_participant_type": {"account": by_type.get("account", 0), "anonymous": by_type.get("anonymous", 0)},
        "limitations": list(LIMITATIONS),
    }

    def pct(c):
        return None if n == 0 else c / n * 100

    if q.question_type in ("single_choice", "multi_choice"):
        counts = dict(db.execute(
            select(ResponseSelection.option_id, func.count())
            .join(DailyResponse, DailyResponse.id == ResponseSelection.response_id)
            .where(*where).group_by(ResponseSelection.option_id)
        ).all())
        out["options"] = [
            {"option_id": o.id, "label": o.label, "count": counts.get(o.id, 0), "percent": pct(counts.get(o.id, 0))}
            for o in q.options
        ]
        if q.question_type == "multi_choice":
            out["notes"] = ["Percentages are shares of respondents who picked each option, so they can add up to more than 100."]
    else:
        values = [v for v in db.scalars(select(DailyResponse.numeric_value).where(*where)) if v is not None]
        if values:
            df = pd.DataFrame({"value": values})
            out["numeric"] = calc.describe(df, ["value"])["columns"]["value"]
            if q.question_type == "rating":
                lo, hi = int(q.numeric_min), int(q.numeric_max)
                out["distribution"] = [{"value": v, "count": values.count(v)} for v in range(lo, hi + 1)]
            else:
                out["histogram"] = calc.histogram(df, "value", None)
        else:
            out["numeric"] = None
    return calc.clean(out)


# ---- release as a dataset ---------------------------------------------------

def build_release_csv(db: Session, q: DailyQuestion) -> tuple[bytes, dict[str, str]]:
    """Anonymised CSV: no ids, timestamps rounded to the hour, rows shuffled (fixed seed)."""
    responses = db.scalars(select(DailyResponse).where(DailyResponse.question_id == q.id)).all()
    sel: dict[uuid.UUID, set[uuid.UUID]] = {}
    for r_id, o_id in db.execute(
        select(ResponseSelection.response_id, ResponseSelection.option_id)
        .join(DailyResponse, DailyResponse.id == ResponseSelection.response_id)
        .where(DailyResponse.question_id == q.id)
    ):
        sel.setdefault(r_id, set()).add(o_id)

    descriptions = {
        "participant_type": "'account' = signed-in participant, 'anonymous' = answered without an account (weaker duplicate protection)",
        "submitted_hour_utc": "Submission time rounded down to the hour, UTC",
    }
    rows = []
    for r in responses:
        row = {
            "submitted_hour_utc": aware(r.created_at).strftime("%Y-%m-%dT%H:00Z"),
            "participant_type": r.participant_type,
        }
        if q.question_type == "single_choice":
            (oid,) = sel[r.id]
            row["answer"] = next(o.label for o in q.options if o.id == oid)
        elif q.question_type == "multi_choice":
            for o in q.options:
                row[f"choice_{o.position}"] = o.id in sel.get(r.id, set())
        else:
            row["value"] = r.numeric_value
        rows.append(row)

    if q.question_type == "single_choice":
        descriptions["answer"] = "The option the participant selected"
    elif q.question_type == "multi_choice":
        for o in q.options:
            descriptions[f"choice_{o.position}"] = f"True if the participant selected: {o.label}"
    else:
        descriptions["value"] = "The submitted number" + (
            f" (scale {q.numeric_min:g} to {q.numeric_max:g})" if q.question_type == "rating" else ""
        )

    random.Random(str(q.id)).shuffle(rows)  # submission order must not leak
    df = pd.DataFrame(rows)
    ordered = [c for c in ["answer", "value"] if c in df.columns] + [c for c in df.columns if c.startswith("choice_")]
    df = df[ordered + ["participant_type", "submitted_hour_utc"]]
    return df.to_csv(index=False).encode("utf-8"), descriptions
