import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_current_user, get_optional_principal
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.storage import Storage, get_storage
from app.daily_questions import services as svc
from app.daily_questions.schemas import (
    AnswerIn,
    AnswerOut,
    DailyQuestionCreate,
    DailyQuestionList,
    DailyQuestionOut,
    DailyQuestionUpdate,
    MyAnswerOut,
    OptionOut,
    ReleaseRequest,
    to_utc,
)
from app.datasets import services as dataset_services
from app.datasets.routes import _detail as dataset_detail
from app.datasets.schemas import DatasetDetail
from app.models.tables import (
    Dataset,
    DailyQuestion,
    DailyResponse,
    QuestionOption,
    ResponseSelection,
    User,
)

router = APIRouter(prefix="/daily-questions", tags=["daily questions"])

ParticipantToken = Header(None, alias="X-Participant-Token", description="Random 16-64 char id your browser keeps, for anonymous answers")


def require_admin(user: User = Depends(get_current_user), settings: Settings = Depends(get_settings)) -> User:
    if user.id not in settings.admin_user_ids:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admins only")
    return user


def _out(q: DailyQuestion) -> DailyQuestionOut:
    return DailyQuestionOut(
        id=q.id, prompt=q.prompt, description=q.description, question_type=q.question_type,
        options=[OptionOut.model_validate(o) for o in q.options],
        numeric_min=q.numeric_min, numeric_max=q.numeric_max, integer_only=q.integer_only,
        opens_at=svc.aware(q.opens_at), closes_at=svc.aware(q.closes_at), state=svc.state_of(q),
        published=q.published, allow_revision=q.allow_revision, allow_anonymous=q.allow_anonymous,
        results_visibility=q.results_visibility, dataset_id=q.dataset_id,
    )


def _get_question(db: Session, qid: uuid.UUID, principal: Principal | None, settings: Settings) -> DailyQuestion:
    q = db.get(DailyQuestion, qid)
    if q is None or (not q.published and not svc.is_admin(principal, settings)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")  # drafts are invisible
    return q


def _response_count(db: Session, q: DailyQuestion) -> int:
    return db.scalar(select(func.count()).select_from(DailyResponse).where(DailyResponse.question_id == q.id)) or 0


# ---------------------------------------------------------------- admin ----

@router.post("", response_model=DailyQuestionOut, status_code=status.HTTP_201_CREATED)
def create_question(body: DailyQuestionCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    q = DailyQuestion(
        id=uuid.uuid4(), prompt=body.prompt.strip(), description=body.description,
        question_type=body.question_type, numeric_min=body.numeric_min, numeric_max=body.numeric_max,
        integer_only=body.integer_only, opens_at=body.opens_at, closes_at=body.closes_at,
        published=body.published, allow_revision=body.allow_revision, allow_anonymous=body.allow_anonymous,
        results_visibility=body.results_visibility, created_by=admin.id,
        options=[QuestionOption(id=uuid.uuid4(), position=i, label=l) for i, l in enumerate(body.options, start=1)],
    )
    db.add(q)
    db.commit()
    return _out(q)


@router.patch("/{question_id}", response_model=DailyQuestionOut)
def update_question(
    question_id: uuid.UUID, body: DailyQuestionUpdate,
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    q = db.get(DailyQuestion, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    changes = body.model_dump(exclude_unset=True)
    if any(v is None for v in changes.values()):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Fields cannot be null")

    # The question the public answered must stay the question they answered.
    if {"prompt", "description", "allow_revision"} & changes.keys() and _response_count(db, q) > 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Text and revision rules are locked once answers exist")
    if q.dataset_id and {"opens_at", "closes_at"} & changes.keys():
        raise HTTPException(status.HTTP_409_CONFLICT, "This question was already released as a dataset")

    for field in ("opens_at", "closes_at"):
        if field in changes:
            changes[field] = to_utc(changes[field])
    opens = changes.get("opens_at", svc.aware(q.opens_at))
    closes = changes.get("closes_at", svc.aware(q.closes_at))
    if closes <= opens:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "closes_at must be after opens_at")
    for field, value in changes.items():
        setattr(q, field, value)
    db.commit()
    return _out(q)


@router.post("/{question_id}/publish-dataset", response_model=DatasetDetail, status_code=status.HTTP_201_CREATED)
def release_as_dataset(
    question_id: uuid.UUID, body: ReleaseRequest,
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage), settings: Settings = Depends(get_settings),
):
    """After a question closes, publish its anonymised answers to the Dataset Library."""
    q = db.get(DailyQuestion, question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    if svc.state_of(q) != "closed":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only a closed question can be released")
    if q.dataset_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Already released")
    n = _response_count(db, q)
    if n < settings.min_responses_for_release:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Needs at least {settings.min_responses_for_release} responses before release (has {n})",
        )

    data, descriptions = svc.build_release_csv(db, q)
    closes = svc.aware(q.closes_at)
    dataset = Dataset(
        id=uuid.uuid4(), owner_id=admin.id,
        title=f"Community Question {svc.aware(q.opens_at):%Y-%m-%d}: {q.prompt}"[:200],
        description=(
            f"Anonymised responses to the Statistical Question of the Day: \"{q.prompt}\" "
            f"({n} responses). {q.description}".strip()
        ),
        source="Library of Statistics: Statistical Question of the Day",
        methodology=(
            "Open community poll. Participants chose to respond, so this is a convenience sample, not a "
            "representative one. Signed-in answers are limited to one per person; anonymous answers rely on a "
            "browser token and may include duplicates (see participant_type). Identifiers were removed, "
            "timestamps rounded to the hour, and row order shuffled."
        ),
        collection_date=closes.date(), license=body.license.value, subject=body.subject.value,
        dataset_type="community", visibility="public", current_version=0, n_rows=0, n_columns=0,
    )
    try:
        dataset_services.create_version(
            db, storage, dataset, admin, data, f"community_question_{svc.aware(q.opens_at):%Y_%m_%d}.csv",
            "Initial release after question closed", descriptions, settings,
        )
    except dataset_services.CSVError as exc:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, f"Could not build dataset: {exc}")
    db.add(dataset)
    db.flush()
    q.dataset_id = dataset.id
    db.commit()
    return dataset_detail(dataset)


# --------------------------------------------------------------- reading ----

@router.get("", response_model=DailyQuestionList)
def list_questions(
    state: Literal["upcoming", "open", "closed"] | None = None,
    include_unpublished: bool = False,
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
    principal: Principal | None = Depends(get_optional_principal),
    settings: Settings = Depends(get_settings), db: Session = Depends(get_db),
):
    now = svc.now_utc()
    stmt = select(DailyQuestion)
    if include_unpublished:
        if not svc.is_admin(principal, settings):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Admins only")
    else:
        stmt = stmt.where(DailyQuestion.published.is_(True))
    if state == "upcoming":
        stmt = stmt.where(DailyQuestion.opens_at > now)
    elif state == "open":
        stmt = stmt.where(DailyQuestion.opens_at <= now, DailyQuestion.closes_at > now)
    elif state == "closed":
        stmt = stmt.where(DailyQuestion.closes_at <= now)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(DailyQuestion.opens_at.desc(), DailyQuestion.id).limit(limit).offset(offset)).all()
    return DailyQuestionList(items=[_out(q) for q in rows], total=total, limit=limit, offset=offset)


@router.get("/today", response_model=DailyQuestionOut)
def todays_question(db: Session = Depends(get_db)):
    now = svc.now_utc()
    q = db.scalar(
        select(DailyQuestion)
        .where(DailyQuestion.published.is_(True), DailyQuestion.opens_at <= now, DailyQuestion.closes_at > now)
        .order_by(DailyQuestion.opens_at.desc()).limit(1)
    )
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No question is open right now")
    return _out(q)


@router.get("/{question_id}", response_model=DailyQuestionOut)
def get_question(
    question_id: uuid.UUID, principal: Principal | None = Depends(get_optional_principal),
    settings: Settings = Depends(get_settings), db: Session = Depends(get_db),
):
    return _out(_get_question(db, question_id, principal, settings))


# ------------------------------------------------------------- answering ----

@router.post("/{question_id}/responses", response_model=AnswerOut)
def submit_answer(
    question_id: uuid.UUID, body: AnswerIn,
    x_participant_token: str | None = ParticipantToken,
    principal: Principal | None = Depends(get_optional_principal),
    settings: Settings = Depends(get_settings), db: Session = Depends(get_db),
):
    q = _get_question(db, question_id, principal, settings)
    if svc.state_of(q) != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "This question is not open for answers")
    if principal is None and not q.allow_anonymous:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Log in to answer this question")
    ident = svc.identify(q, principal, x_participant_token, settings)
    if ident is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Send an X-Participant-Token header or log in")
    key, ptype = ident

    option_ids, value = svc.validate_answer(q, body.option_ids, body.value)
    existing = svc.find_response(db, q, key)
    if existing is not None and not q.allow_revision:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already answered this question")
    try:
        svc.store_answer(db, q, existing, key, ptype, option_ids, value)
        db.commit()
    except IntegrityError:  # two simultaneous first answers from the same person
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already answered this question")
    return AnswerOut(status="revised" if existing else "recorded", participant_type=ptype)


@router.get("/{question_id}/responses/mine", response_model=MyAnswerOut)
def my_answer(
    question_id: uuid.UUID, x_participant_token: str | None = ParticipantToken,
    principal: Principal | None = Depends(get_optional_principal),
    settings: Settings = Depends(get_settings), db: Session = Depends(get_db),
):
    q = _get_question(db, question_id, principal, settings)
    ident = svc.identify(q, principal, x_participant_token, settings)
    resp = svc.find_response(db, q, ident[0]) if ident else None
    if resp is None:
        return MyAnswerOut(answered=False)
    option_ids = list(db.scalars(select(ResponseSelection.option_id).where(ResponseSelection.response_id == resp.id)))
    return MyAnswerOut(
        answered=True, option_ids=option_ids or None, value=resp.numeric_value, participant_type=resp.participant_type
    )


@router.delete("/{question_id}/responses/mine", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_answer(
    question_id: uuid.UUID, x_participant_token: str | None = ParticipantToken,
    principal: Principal | None = Depends(get_optional_principal),
    settings: Settings = Depends(get_settings), db: Session = Depends(get_db),
):
    q = _get_question(db, question_id, principal, settings)
    if q.dataset_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Answers were already released in an anonymised dataset")
    ident = svc.identify(q, principal, x_participant_token, settings)
    resp = svc.find_response(db, q, ident[0]) if ident else None
    if resp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You have not answered this question")
    db.execute(delete(ResponseSelection).where(ResponseSelection.response_id == resp.id))
    db.delete(resp)
    db.commit()


# --------------------------------------------------------------- results ----

@router.get("/{question_id}/results")
def results(
    question_id: uuid.UUID, verified_only: bool = False,
    x_participant_token: str | None = ParticipantToken,
    principal: Principal | None = Depends(get_optional_principal),
    settings: Settings = Depends(get_settings), db: Session = Depends(get_db),
):
    q = _get_question(db, question_id, principal, settings)
    state = svc.state_of(q)
    if state == "upcoming":
        raise HTTPException(status.HTTP_409_CONFLICT, "This question has not opened yet")

    allowed = state == "closed" or svc.is_admin(principal, settings) or q.results_visibility == "always"
    if not allowed and q.results_visibility == "after_answer":
        ident = svc.identify(q, principal, x_participant_token, settings)
        allowed = ident is not None and svc.find_response(db, q, ident[0]) is not None
        if not allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Answer the question to see live results")
    if not allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Results are shown after the question closes")
    return svc.compute_results(db, q, verified_only)
