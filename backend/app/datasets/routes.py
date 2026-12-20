import json
import re
import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_current_user, get_optional_principal
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.storage import Storage, get_storage
from app.datasets import services
from app.datasets.access import get_owned_dataset, get_version, get_visible_dataset
from app.datasets.schemas import (
    DatasetDetail,
    DatasetList,
    DatasetOut,
    DatasetUpdate,
    PreviewOut,
    VersionOut,
    VersionSummary,
)
from app.models.enums import DatasetType, License, Subject, Visibility
from app.models.tables import Dataset, User

router = APIRouter(prefix="/datasets", tags=["datasets"])


def _detail(dataset: Dataset) -> DatasetDetail:
    out = DatasetDetail.model_validate(dataset)
    if dataset.versions:
        out.latest_version = VersionOut.model_validate(dataset.versions[-1])
    return out


def _csv_error_to_http(exc: services.CSVError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))


@router.post("", response_model=DatasetDetail, status_code=status.HTTP_201_CREATED)
def create_dataset(
    title: str = Form(..., min_length=1, max_length=200),
    license: License = Form(...),
    description: str = Form("", max_length=10000),
    source: str = Form("", max_length=500),
    methodology: str = Form("", max_length=10000),
    collection_date: date | None = Form(None),
    subject: Subject = Form(Subject.other),
    dataset_type: DatasetType = Form(DatasetType.research),
    visibility: Visibility = Form(Visibility.public),
    variable_descriptions: str | None = Form(None, description='JSON object: {"column": "description"}'),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    data = services.read_upload(file, settings.max_upload_bytes)
    dataset = Dataset(
        id=uuid.uuid4(),
        owner_id=user.id,
        title=title.strip(),
        description=description,
        source=source,
        methodology=methodology,
        collection_date=collection_date,
        license=license.value,
        subject=subject.value,
        dataset_type=dataset_type.value,
        visibility=visibility.value,
        current_version=0,
        n_rows=0,
        n_columns=0,
    )
    try:
        services.create_version(
            db, storage, dataset, user, data, file.filename or "data.csv",
            change_note="Initial version",
            variable_descriptions=services.parse_variable_descriptions(variable_descriptions),
            settings=settings,
        )
    except services.CSVError as exc:
        raise _csv_error_to_http(exc)
    db.add(dataset)
    db.commit()
    return _detail(dataset)


@router.get("", response_model=DatasetList)
def list_datasets(
    q: str | None = Query(None, max_length=200, description="Search title and description"),
    subject: Subject | None = None,
    dataset_type: DatasetType | None = None,
    license: License | None = None,
    min_rows: int | None = Query(None, ge=0),
    max_rows: int | None = Query(None, ge=0),
    min_columns: int | None = Query(None, ge=0),
    max_columns: int | None = Query(None, ge=0),
    mine: bool = Query(False, description="Only my datasets, including unlisted and restricted"),
    sort: Literal["newest", "oldest", "title", "rows"] = "newest",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
):
    stmt = select(Dataset)
    if mine:
        if principal is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required")
        stmt = stmt.where(Dataset.owner_id == principal.id)
    else:
        stmt = stmt.where(Dataset.visibility == Visibility.public.value)

    if q:
        escaped = re.sub(r"([\\%_])", r"\\\1", q.strip())
        like = f"%{escaped}%"
        stmt = stmt.where(Dataset.title.ilike(like, escape="\\") | Dataset.description.ilike(like, escape="\\"))
    if subject:
        stmt = stmt.where(Dataset.subject == subject.value)
    if dataset_type:
        stmt = stmt.where(Dataset.dataset_type == dataset_type.value)
    if license:
        stmt = stmt.where(Dataset.license == license.value)
    if min_rows is not None:
        stmt = stmt.where(Dataset.n_rows >= min_rows)
    if max_rows is not None:
        stmt = stmt.where(Dataset.n_rows <= max_rows)
    if min_columns is not None:
        stmt = stmt.where(Dataset.n_columns >= min_columns)
    if max_columns is not None:
        stmt = stmt.where(Dataset.n_columns <= max_columns)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {
        "newest": Dataset.created_at.desc(),
        "oldest": Dataset.created_at.asc(),
        "title": Dataset.title.asc(),
        "rows": Dataset.n_rows.desc(),
    }[sort]
    items = db.scalars(stmt.order_by(order, Dataset.id).limit(limit).offset(offset)).all()
    return DatasetList(items=[DatasetOut.model_validate(d) for d in items], total=total, limit=limit, offset=offset)


@router.get("/{dataset_id}", response_model=DatasetDetail)
def get_dataset(
    dataset_id: uuid.UUID,
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
):
    return _detail(get_visible_dataset(db, dataset_id, principal))


@router.patch("/{dataset_id}", response_model=DatasetDetail)
def update_dataset(
    dataset_id: uuid.UUID,
    body: DatasetUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_owned_dataset(db, dataset_id, user_principal(user))
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is None and field in {"title", "license", "subject", "dataset_type", "visibility"}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"{field} cannot be null")
        setattr(dataset, field, getattr(value, "value", value))
    db.commit()
    return _detail(dataset)


def user_principal(user: User) -> Principal:
    return Principal(id=user.id, email=user.email)


@router.post("/{dataset_id}/versions", response_model=VersionOut, status_code=status.HTTP_201_CREATED)
def upload_new_version(
    dataset_id: uuid.UUID,
    change_note: str = Form(..., min_length=1, max_length=5000, description="What changed and why"),
    variable_descriptions: str | None = Form(None),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    dataset = get_owned_dataset(db, dataset_id, user_principal(user))
    data = services.read_upload(file, settings.max_upload_bytes)
    try:
        version = services.create_version(
            db, storage, dataset, user, data, file.filename or "data.csv",
            change_note=change_note,
            variable_descriptions=services.parse_variable_descriptions(variable_descriptions),
            settings=settings,
        )
    except services.CSVError as exc:
        raise _csv_error_to_http(exc)
    db.commit()
    return VersionOut.model_validate(version)


@router.get("/{dataset_id}/versions", response_model=list[VersionSummary])
def list_versions(
    dataset_id: uuid.UUID,
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
):
    dataset = get_visible_dataset(db, dataset_id, principal)
    return [VersionSummary.model_validate(v) for v in reversed(dataset.versions)]


@router.get("/{dataset_id}/versions/{number}", response_model=VersionOut)
def get_dataset_version(
    dataset_id: uuid.UUID,
    number: int,
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
):
    dataset = get_visible_dataset(db, dataset_id, principal)
    return VersionOut.model_validate(get_version(dataset, number))


@router.get("/{dataset_id}/versions/{number}/preview", response_model=PreviewOut)
def preview_version(
    dataset_id: uuid.UUID,
    number: int,
    rows: int = Query(50, ge=1, le=500),
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    dataset = get_visible_dataset(db, dataset_id, principal)
    version = get_version(dataset, number)
    head = services.load_dataframe(version, storage, nrows=rows)
    split = json.loads(head.to_json(orient="split", date_format="iso"))  # NaN -> null
    return PreviewOut(
        dataset_id=dataset.id,
        version_number=version.version_number,
        columns=split["columns"],
        rows=split["data"],
        total_rows=version.n_rows,
        shown_rows=len(split["data"]),
    )


@router.get("/{dataset_id}/versions/{number}/download")
def download_version(
    dataset_id: uuid.UUID,
    number: int,
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    dataset = get_visible_dataset(db, dataset_id, principal)
    version = get_version(dataset, number)
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", dataset.title).strip("_")[:60] or "dataset"
    return Response(
        content=storage.read(version.file_key),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{slug}_v{version.version_number}.csv"',
            "X-Content-Type-Options": "nosniff",
        },
    )
