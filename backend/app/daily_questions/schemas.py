import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import License, Subject

QuestionType = Literal["single_choice", "multi_choice", "numeric", "rating"]
ResultsVisibility = Literal["always", "after_answer", "after_close"]


def to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        raise ValueError("Include a timezone, e.g. 2026-12-20T00:00:00Z")
    return dt.astimezone(timezone.utc)


class DailyQuestionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(..., min_length=1, max_length=300)
    description: str = Field("", max_length=2000)
    question_type: QuestionType
    options: list[str] = Field(default_factory=list, max_length=12)
    numeric_min: float | None = Field(None, allow_inf_nan=False)
    numeric_max: float | None = Field(None, allow_inf_nan=False)
    integer_only: bool = False
    opens_at: datetime
    closes_at: datetime
    allow_revision: bool = False
    allow_anonymous: bool = True
    results_visibility: ResultsVisibility = "after_answer"
    published: bool = False

    @model_validator(mode="after")
    def _check(self):
        self.opens_at, self.closes_at = to_utc(self.opens_at), to_utc(self.closes_at)
        if self.closes_at <= self.opens_at:
            raise ValueError("closes_at must be after opens_at")

        labels = [o.strip() for o in self.options]
        if self.question_type in ("single_choice", "multi_choice"):
            if not 2 <= len(labels) <= 12:
                raise ValueError("Choice questions need between 2 and 12 options")
            if any(not l or len(l) > 200 for l in labels):
                raise ValueError("Options must be 1-200 characters")
            if len({l.lower() for l in labels}) != len(labels):
                raise ValueError("Options must be unique")
            if self.numeric_min is not None or self.numeric_max is not None or self.integer_only:
                raise ValueError("Numeric bounds do not apply to choice questions")
            self.options = labels
        else:
            if self.options:
                raise ValueError("Only choice questions have options")
            lo, hi = self.numeric_min, self.numeric_max
            if lo is not None and hi is not None and lo >= hi:
                raise ValueError("numeric_min must be less than numeric_max")
            if self.question_type == "rating":
                if lo is None or hi is None or lo != int(lo) or hi != int(hi) or not 1 <= hi - lo <= 10:
                    raise ValueError("Rating needs whole-number numeric_min and numeric_max, 1-10 steps apart")
                self.integer_only = True
        return self


class DailyQuestionUpdate(BaseModel):
    """Structure (type, options, bounds) can never change. Text can change only before the first answer."""

    model_config = ConfigDict(extra="forbid")
    published: bool | None = None
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    results_visibility: ResultsVisibility | None = None
    prompt: str | None = Field(None, min_length=1, max_length=300)
    description: str | None = Field(None, max_length=2000)
    allow_revision: bool | None = None


class OptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    label: str


class DailyQuestionOut(BaseModel):
    id: uuid.UUID
    prompt: str
    description: str
    question_type: str
    options: list[OptionOut]
    numeric_min: float | None
    numeric_max: float | None
    integer_only: bool
    opens_at: datetime
    closes_at: datetime
    state: Literal["draft", "upcoming", "open", "closed"]
    published: bool
    allow_revision: bool
    allow_anonymous: bool
    results_visibility: str
    dataset_id: uuid.UUID | None


class DailyQuestionList(BaseModel):
    items: list[DailyQuestionOut]
    total: int
    limit: int
    offset: int


class AnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    option_ids: list[uuid.UUID] | None = Field(None, max_length=12)
    value: float | None = Field(None, allow_inf_nan=False)


class AnswerOut(BaseModel):
    status: Literal["recorded", "revised"]
    participant_type: Literal["account", "anonymous"]


class MyAnswerOut(BaseModel):
    answered: bool
    option_ids: list[uuid.UUID] | None = None
    value: float | None = None
    participant_type: str | None = None


class ReleaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    license: License = License.cc0
    subject: Subject = Subject.social_sciences
