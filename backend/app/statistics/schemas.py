import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AnalysisRequest(BaseModel):
    """Common fields. `version` defaults to the latest; the response always reports the
    exact version used so results can be reproduced."""

    model_config = ConfigDict(extra="forbid")
    dataset_id: uuid.UUID
    version: int | None = Field(None, ge=1)
    save: bool = Field(False, description="Persist this analysis to your account (requires login)")


class DescribeRequest(AnalysisRequest):
    columns: list[str] | None = Field(None, max_length=500)


class MissingRequest(DescribeRequest):
    pass


class FrequencyRequest(AnalysisRequest):
    column: str
    top_n: int = Field(20, ge=1, le=200)
    include_missing: bool = True


class HistogramRequest(AnalysisRequest):
    column: str
    bins: int | None = Field(None, ge=1, le=500, description="Omit for numpy's 'auto' rule")


class CorrelationRequest(AnalysisRequest):
    columns: list[str] | None = Field(None, max_length=500)
    method: Literal["pearson", "spearman", "kendall"] = "pearson"


class DatasetRef(BaseModel):
    id: uuid.UUID
    version: int
    sha256: str


class AnalysisRecord(BaseModel):
    analysis_id: uuid.UUID | None = None
    method: str
    dataset: DatasetRef
    parameters: dict[str, Any]
    environment: dict[str, str]
    created_at: datetime
    result: dict[str, Any]


class AnalysisSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    method: str
    dataset_version_id: uuid.UUID
    created_at: datetime
