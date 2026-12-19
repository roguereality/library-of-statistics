import platform
import uuid
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import scipy
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_current_user, get_optional_principal
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.storage import Storage, get_storage
from app.datasets.access import get_version, get_visible_dataset
from app.datasets.services import load_dataframe
from app.models.tables import Analysis, DatasetVersion, User
from app.statistics import services as calc
from app.statistics.schemas import (
    AnalysisRecord,
    AnalysisRequest,
    AnalysisSummary,
    CorrelationRequest,
    DescribeRequest,
    FrequencyRequest,
    HistogramRequest,
    MissingRequest,
)

router = APIRouter(prefix="/analytics", tags=["statistics"])


def _environment(settings: Settings) -> dict[str, str]:
    return {
        "app": settings.app_version,
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
    }


def _run(method: str, body: AnalysisRequest, compute, principal, db, storage, settings) -> AnalysisRecord:
    dataset = get_visible_dataset(db, body.dataset_id, principal)
    version = get_version(dataset, body.version)

    user: User | None = None
    if body.save:
        if principal is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Log in to save analyses")
        user = get_current_user(principal, db)

    df = load_dataframe(version, storage)
    try:
        result = compute(df)
    except calc.StatsError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))

    params = body.model_dump(mode="json", exclude={"dataset_id", "version", "save"})
    env = _environment(settings)
    record = AnalysisRecord(
        method=method,
        dataset={"id": dataset.id, "version": version.version_number, "sha256": version.sha256},
        parameters=params,
        environment=env,
        created_at=datetime.now(timezone.utc),
        result=result,
    )
    if user is not None:
        row = Analysis(
            id=uuid.uuid4(), user_id=user.id, dataset_version_id=version.id,
            method=method, parameters=params, result=result, environment=env,
        )
        db.add(row)
        db.commit()
        record.analysis_id = row.id
    return record


@router.post("/describe", response_model=AnalysisRecord)
def describe(
    body: DescribeRequest,
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    return _run("describe", body, lambda df: calc.describe(df, body.columns), principal, db, storage, settings)


@router.post("/missing", response_model=AnalysisRecord)
def missing_values(
    body: MissingRequest,
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    return _run("missing", body, lambda df: calc.missing(df, body.columns), principal, db, storage, settings)


@router.post("/frequency", response_model=AnalysisRecord)
def frequency(
    body: FrequencyRequest,
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    return _run(
        "frequency", body,
        lambda df: calc.frequency(df, body.column, body.top_n, body.include_missing),
        principal, db, storage, settings,
    )


@router.post("/histogram", response_model=AnalysisRecord)
def histogram(
    body: HistogramRequest,
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    return _run("histogram", body, lambda df: calc.histogram(df, body.column, body.bins), principal, db, storage, settings)


@router.post("/correlation", response_model=AnalysisRecord)
def correlation(
    body: CorrelationRequest,
    principal: Principal | None = Depends(get_optional_principal),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
):
    return _run(
        "correlation", body,
        lambda df: calc.correlation(df, body.columns, body.method, settings.max_correlation_columns),
        principal, db, storage, settings,
    )


@router.get("/saved", response_model=list[AnalysisSummary])
def list_saved(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Analysis).where(Analysis.user_id == user.id).order_by(Analysis.created_at.desc()).limit(200))
    return [AnalysisSummary.model_validate(r) for r in rows]


@router.get("/saved/{analysis_id}", response_model=AnalysisRecord)
def get_saved(analysis_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(Analysis, analysis_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Analysis not found")
    version = db.get(DatasetVersion, row.dataset_version_id)
    return AnalysisRecord(
        analysis_id=row.id, method=row.method,
        dataset={"id": version.dataset_id, "version": version.version_number, "sha256": version.sha256},
        parameters=row.parameters, environment=row.environment, created_at=row.created_at, result=row.result,
    )
