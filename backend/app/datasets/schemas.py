import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DatasetType, License, Subject, Visibility


class VariableOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    position: int
    name: str
    dtype: str
    description: str


class VersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    version_number: int
    original_filename: str
    size_bytes: int
    sha256: str
    n_rows: int
    n_columns: int
    change_note: str
    created_at: datetime


class VersionOut(VersionSummary):
    variables: list[VariableOut]


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    owner_id: uuid.UUID
    title: str
    description: str
    source: str
    methodology: str
    collection_date: date | None
    license: str
    subject: str
    dataset_type: str
    visibility: str
    current_version: int
    n_rows: int
    n_columns: int
    created_at: datetime
    updated_at: datetime


class DatasetDetail(DatasetOut):
    latest_version: VersionOut | None = None


class DatasetList(BaseModel):
    items: list[DatasetOut]
    total: int
    limit: int
    offset: int


class DatasetUpdate(BaseModel):
    """Metadata only. Changing the data itself always creates a new version."""

    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=10000)
    source: str | None = Field(None, max_length=500)
    methodology: str | None = Field(None, max_length=10000)
    collection_date: date | None = None
    license: License | None = None
    subject: Subject | None = None
    dataset_type: DatasetType | None = None
    visibility: Visibility | None = None


class PreviewOut(BaseModel):
    dataset_id: uuid.UUID
    version_number: int
    columns: list[str]
    rows: list[list]
    total_rows: int
    shown_rows: int
