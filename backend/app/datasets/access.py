"""Permission checks shared by the datasets and statistics modules.

Rule of thumb: anything a caller may not see returns 404, not 403, so the API
never confirms that a restricted dataset exists.
"""
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import Principal
from app.models.enums import Visibility
from app.models.tables import Dataset, DatasetVersion


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")


def get_visible_dataset(db: Session, dataset_id: uuid.UUID, principal: Principal | None) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise _not_found()
    is_owner = principal is not None and principal.id == dataset.owner_id
    if dataset.visibility == Visibility.restricted.value and not is_owner:
        raise _not_found()
    return dataset


def get_owned_dataset(db: Session, dataset_id: uuid.UUID, principal: Principal) -> Dataset:
    dataset = get_visible_dataset(db, dataset_id, principal)
    if dataset.owner_id != principal.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the dataset owner can do this")
    return dataset


def get_version(dataset: Dataset, number: int | None) -> DatasetVersion:
    """Resolve a version number; None means the latest."""
    if not dataset.versions:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset has no versions")
    if number is None:
        return dataset.versions[-1]
    for v in dataset.versions:
        if v.version_number == number:
            return v
    raise HTTPException(status.HTTP_404_NOT_FOUND, f"Version {number} not found")
