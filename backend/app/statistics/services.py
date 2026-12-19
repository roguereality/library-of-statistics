"""Pure statistics functions: DataFrame in, JSON-safe dict out. No web or DB code here,
so they are easy to test and to reuse later (e.g. in background jobs)."""
import math
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as pdt
from scipy import stats


class StatsError(ValueError):
    """Bad request for the data (unknown column, non-numeric column, ...)."""


def clean(value: Any) -> Any:
    """Make a value JSON-safe: numpy -> python, NaN/inf -> None."""
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        f = float(value)
        return f if math.isfinite(f) else None
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    return value


def select_columns(df: pd.DataFrame, columns: list[str] | None, numeric_only: bool = False) -> list[str]:
    if columns:
        missing = [c for c in columns if c not in df.columns]
        if missing:
            raise StatsError(f"Unknown columns: {', '.join(missing)}")
        chosen = list(dict.fromkeys(columns))
    else:
        chosen = list(df.columns)
    if numeric_only:
        bad = [c for c in chosen if not _is_numeric(df[c])]
        if columns and bad:
            raise StatsError(f"Columns are not numeric: {', '.join(bad)}")
        chosen = [c for c in chosen if c not in bad]
        if not chosen:
            raise StatsError("No numeric columns available for this analysis")
    return chosen


def _is_numeric(s: pd.Series) -> bool:
    return pdt.is_numeric_dtype(s) and not pdt.is_bool_dtype(s)


def describe(df: pd.DataFrame, columns: list[str] | None) -> dict:
    with np.errstate(all="ignore"):  # inf values legitimately yield nan stats; clean() maps them to null
        return _describe(df, columns)


def _describe(df: pd.DataFrame, columns: list[str] | None) -> dict:
    out: dict[str, Any] = {}
    for col in select_columns(df, columns):
        s = df[col]
        n_missing = int(s.isna().sum())
        base = {"count": int(s.notna().sum()), "missing": n_missing}
        if _is_numeric(s):
            x = s.dropna().astype(float)
            if len(x):
                q1, med, q3 = x.quantile([0.25, 0.5, 0.75]).tolist()
                modes = x.mode().sort_values().tolist()
                base.update(
                    kind="numeric",
                    mean=x.mean(),
                    median=med,
                    mode=modes[:5],
                    mode_count=len(modes),  # >5 means "effectively no mode"
                    std=x.std(ddof=1) if len(x) > 1 else None,
                    variance=x.var(ddof=1) if len(x) > 1 else None,
                    min=x.min(),
                    q1=q1,
                    q3=q3,
                    iqr=q3 - q1,
                    max=x.max(),
                    skewness=stats.skew(x, bias=False) if len(x) > 2 and x.nunique() > 1 else None,
                )
            else:
                base["kind"] = "numeric"
        else:
            x = s.dropna()
            vc = x.value_counts()
            base.update(
                kind="categorical",
                unique=int(x.nunique()),
                top=vc.index[0] if len(vc) else None,
                top_frequency=int(vc.iloc[0]) if len(vc) else None,
            )
        out[col] = base
    return clean({
        "columns": out,
        "notes": ["std and variance use the sample formula (ddof=1)", "quartiles use linear interpolation"],
    })


def missing(df: pd.DataFrame, columns: list[str] | None) -> dict:
    cols = select_columns(df, columns)
    n = len(df)
    per_col = {
        c: {"missing": int(df[c].isna().sum()), "percent": float(df[c].isna().mean() * 100) if n else 0.0}
        for c in cols
    }
    sub = df[cols]
    return clean({
        "n_rows": n,
        "columns": per_col,
        "rows_with_any_missing": int(sub.isna().any(axis=1).sum()),
        "complete_rows": int(sub.notna().all(axis=1).sum()),
    })


def frequency(df: pd.DataFrame, column: str, top_n: int, include_missing: bool) -> dict:
    (col,) = select_columns(df, [column])
    s = df[col]
    vc = s.value_counts(dropna=not include_missing)
    total = int(vc.sum())
    items = [
        {"value": None if pd.isna(v) else (v.item() if hasattr(v, "item") else v), "count": int(c), "proportion": c / total}
        for v, c in vc.head(top_n).items()
    ]
    return clean({
        "column": col,
        "total": total,
        "unique": int(s.nunique()),
        "shown": len(items),
        "values": items,
        "other_count": int(vc.iloc[top_n:].sum()) if len(vc) > top_n else 0,
    })


def histogram(df: pd.DataFrame, column: str, bins: int | None) -> dict:
    (col,) = select_columns(df, [column], numeric_only=True)
    x = df[col].dropna().astype(float).to_numpy()
    if len(x) == 0:
        raise StatsError(f"Column '{col}' has no non-missing values")
    counts, edges = np.histogram(x, bins=bins if bins else "auto")
    return clean({
        "column": col,
        "n": len(x),
        "bin_edges": edges.tolist(),
        "counts": counts.tolist(),
        "notes": ["bins are half-open [a, b) except the last, which is closed"],
    })


def correlation(df: pd.DataFrame, columns: list[str] | None, method: str, max_columns: int) -> dict:
    cols = select_columns(df, columns, numeric_only=True)
    if len(cols) < 2:
        raise StatsError("Correlation needs at least two numeric columns")
    if len(cols) > max_columns:
        raise StatsError(f"Too many columns ({len(cols)}); the limit is {max_columns}")

    func = {"pearson": stats.pearsonr, "spearman": stats.spearmanr, "kendall": stats.kendalltau}[method]
    k = len(cols)
    r = [[None] * k for _ in range(k)]
    p = [[None] * k for _ in range(k)]
    n = [[0] * k for _ in range(k)]

    for i in range(k):
        r[i][i], p[i][i] = 1.0, 0.0
        n[i][i] = int(df[cols[i]].notna().sum())
    for i, j in combinations(range(k), 2):
        pair = df[[cols[i], cols[j]]].dropna().astype(float)  # pairwise-complete
        n[i][j] = n[j][i] = len(pair)
        if len(pair) < 3 or pair.iloc[:, 0].nunique() < 2 or pair.iloc[:, 1].nunique() < 2:
            continue  # undefined: too few pairs or a constant column -> stays None
        res = func(pair.iloc[:, 0], pair.iloc[:, 1])
        r[i][j] = r[j][i] = float(res[0])
        p[i][j] = p[j][i] = float(res[1])

    return clean({
        "method": method,
        "columns": cols,
        "r": r,
        "p_values": p,
        "n_pairs": n,
        "notes": [
            "pairwise-complete observations: each pair uses rows where both values are present",
            "p-values are NOT adjusted for multiple comparisons; many pairs means many chances for false positives",
            "null means the coefficient is undefined (fewer than 3 pairs or a constant column)",
            "correlation does not imply causation",
        ],
    })
