import csv
import hashlib
import io
import json
import uuid
from dataclasses import dataclass

import pandas as pd
from fastapi import HTTPException, UploadFile, status
from pandas.api import types as pdt
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.storage import Storage
from app.models.tables import Dataset, DatasetVariable, DatasetVersion, User

ALLOWED_DELIMITERS = ",;\t|"


class CSVError(ValueError):
    """The uploaded file is not an acceptable CSV. Message is safe to show the user."""


@dataclass
class ParsedCSV:
    df: pd.DataFrame
    delimiter: str
    dtypes: dict[str, str]


def read_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks so an oversized file is rejected without loading it all."""
    chunks, total = [], 0
    while chunk := file.file.read(1024 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE,
                f"File exceeds the {max_bytes // (1024 * 1024)} MB upload limit",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def infer_dtype(series: pd.Series) -> str:
    if pdt.is_bool_dtype(series):
        return "boolean"
    if pdt.is_integer_dtype(series):
        return "integer"
    if pdt.is_float_dtype(series):
        return "float"
    return "text"


def _sniff_delimiter(text: str) -> str:
    try:
        return csv.Sniffer().sniff(text[:8192], delimiters=ALLOWED_DELIMITERS).delimiter
    except csv.Error:
        return ","


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CSVError("File must be UTF-8 encoded text. Re-save it as 'CSV UTF-8' and try again.")


def read_dataframe(data: bytes, delimiter: str | None = None, nrows: int | None = None) -> pd.DataFrame:
    text = _decode(data)
    return pd.read_csv(io.StringIO(text), sep=delimiter or _sniff_delimiter(text), nrows=nrows)


def parse_csv(data: bytes, settings: Settings) -> ParsedCSV:
    text = _decode(data)
    if not text.strip():
        raise CSVError("The file is empty")

    delimiter = _sniff_delimiter(text)
    try:
        header = next(csv.reader(io.StringIO(text), delimiter=delimiter))
    except (StopIteration, csv.Error):
        raise CSVError("Could not read a header row")

    if any(not h.strip() for h in header):
        raise CSVError("Every column needs a header name; found an empty one")
    dupes = sorted({h for h in header if header.count(h) > 1})
    if dupes:
        raise CSVError(f"Duplicate column names: {', '.join(dupes)}")
    if len(header) > settings.max_columns:
        raise CSVError(f"Too many columns ({len(header)}); the limit is {settings.max_columns}")

    try:
        df = pd.read_csv(io.StringIO(text), sep=delimiter)
    except pd.errors.EmptyDataError:
        raise CSVError("The file contains no data")
    except (pd.errors.ParserError, ValueError) as exc:
        raise CSVError(f"Could not parse the CSV: {exc}")

    if len(df) == 0:
        raise CSVError("The file has a header but no data rows")
    if len(df) > settings.max_rows:
        raise CSVError(f"Too many rows ({len(df):,}); the limit is {settings.max_rows:,}")

    return ParsedCSV(df=df, delimiter=delimiter, dtypes={c: infer_dtype(df[c]) for c in df.columns})


def parse_variable_descriptions(raw: str | None) -> dict[str, str]:
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        raise CSVError("variable_descriptions must be a JSON object like {\"column\": \"description\"}")
    if not isinstance(value, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in value.items()):
        raise CSVError("variable_descriptions must map column names to text descriptions")
    return value


def create_version(
    db: Session,
    storage: Storage,
    dataset: Dataset,
    user: User,
    data: bytes,
    filename: str,
    change_note: str,
    variable_descriptions: dict[str, str],
    settings: Settings,
) -> DatasetVersion:
    parsed = parse_csv(data, settings)

    unknown = sorted(set(variable_descriptions) - set(parsed.df.columns))
    if unknown:
        raise CSVError(f"variable_descriptions refers to columns not in the file: {', '.join(unknown)}")

    sha = hashlib.sha256(data).hexdigest()
    latest = dataset.versions[-1] if dataset.versions else None
    if latest and latest.sha256 == sha:
        raise HTTPException(status.HTTP_409_CONFLICT, "This file is identical to the current version")

    number = (dataset.current_version or 0) + 1
    key = f"datasets/{dataset.id}/v{number}-{sha[:12]}.csv"
    storage.save(key, data)

    version = DatasetVersion(
        id=uuid.uuid4(),
        dataset_id=dataset.id,
        version_number=number,
        file_key=key,
        original_filename=(filename or "data.csv")[:300],
        delimiter=parsed.delimiter,
        size_bytes=len(data),
        sha256=sha,
        n_rows=len(parsed.df),
        n_columns=parsed.df.shape[1],
        change_note=change_note,
        created_by=user.id,
        variables=[
            DatasetVariable(
                position=i,
                name=str(col),
                dtype=parsed.dtypes[col],
                description=variable_descriptions.get(col, ""),
            )
            for i, col in enumerate(parsed.df.columns)
        ],
    )
    dataset.versions.append(version)
    dataset.current_version = number
    dataset.n_rows = version.n_rows
    dataset.n_columns = version.n_columns
    return version


def load_dataframe(version: DatasetVersion, storage: Storage, nrows: int | None = None) -> pd.DataFrame:
    return read_dataframe(storage.read(version.file_key), delimiter=version.delimiter, nrows=nrows)
