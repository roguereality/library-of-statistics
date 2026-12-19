import math

import numpy as np
import pandas as pd
import pytest

from app.statistics import services as calc
from tests.conftest import CSV, upload


def run(client, method, dataset_id, headers=None, **body):
    return client.post(f"/analytics/{method}", json={"dataset_id": dataset_id, **body}, headers=headers or {})


# ---- pure functions -------------------------------------------------------

def test_describe_numeric_values():
    df = pd.DataFrame({"x": [1, 2, 3, 4, 5]})
    c = calc.describe(df, None)["columns"]["x"]
    assert c["mean"] == 3 and c["median"] == 3
    assert c["variance"] == pytest.approx(2.5) and c["std"] == pytest.approx(math.sqrt(2.5))
    assert (c["q1"], c["q3"], c["iqr"]) == (2, 4, 2)
    assert c["mode_count"] == 5  # all values tie, so no meaningful mode


def test_describe_edge_cases():
    df = pd.DataFrame({"allnan": [np.nan, np.nan], "one": [7.0, np.nan], "inf": [1.0, np.inf], "s": ["a", None]})
    out = calc.describe(df, None)["columns"]
    assert out["allnan"]["count"] == 0 and out["allnan"]["missing"] == 2
    assert out["one"]["std"] is None and out["one"]["mean"] == 7
    assert out["s"]["unique"] == 1 and out["s"]["missing"] == 1
    # whole result must be JSON-safe (no NaN/inf)
    import json
    json.dumps(calc.describe(df, None), allow_nan=False)


def test_unknown_and_non_numeric_columns():
    df = pd.DataFrame({"x": [1, 2, 3], "s": ["a", "b", "c"]})
    with pytest.raises(calc.StatsError):
        calc.describe(df, ["nope"])
    with pytest.raises(calc.StatsError):
        calc.histogram(df, "s", None)
    with pytest.raises(calc.StatsError):
        calc.correlation(df, ["x", "s"], "pearson", 50)
    with pytest.raises(calc.StatsError):
        calc.correlation(df, None, "pearson", 50)  # only one numeric column


def test_correlation_known_values_and_pairwise_handling():
    rng = np.random.default_rng(0)
    x = rng.normal(size=200)
    df = pd.DataFrame({"x": x, "y": 2 * x + 1, "neg": -x, "const": 1.0})
    df.loc[:9, "neg"] = np.nan
    res = calc.correlation(df, None, "pearson", 50)
    i = {c: k for k, c in enumerate(res["columns"])}
    assert res["r"][i["x"]][i["y"]] == pytest.approx(1.0)
    assert res["r"][i["x"]][i["neg"]] == pytest.approx(-1.0)
    assert res["n_pairs"][i["x"]][i["neg"]] == 190       # pairwise-complete
    assert res["r"][i["x"]][i["const"]] is None          # undefined, not NaN
    assert res["p_values"][i["x"]][i["y"]] == pytest.approx(0.0, abs=1e-12)


def test_correlation_methods_differ_on_nonlinear_data():
    x = np.arange(1, 31, dtype=float)
    df = pd.DataFrame({"x": x, "y": np.exp(x / 5)})
    pearson = calc.correlation(df, None, "pearson", 50)["r"][0][1]
    spearman = calc.correlation(df, None, "spearman", 50)["r"][0][1]
    assert spearman == pytest.approx(1.0) and pearson < 0.99


def test_frequency_and_histogram():
    df = pd.DataFrame({"s": ["a", "a", "b", None], "x": [1, 2, 3, 4]})
    f = calc.frequency(df, "s", top_n=1, include_missing=True)
    assert f["total"] == 4 and f["values"][0] == {"value": "a", "count": 2, "proportion": 0.5}
    assert f["other_count"] == 2
    assert calc.frequency(df, "s", 10, include_missing=False)["total"] == 3
    h = calc.histogram(df, "x", bins=2)
    assert h["counts"] == [2, 2] and h["n"] == 4


def test_missing_report():
    df = pd.DataFrame({"a": [1, None, 3], "b": [None, None, 3]})
    m = calc.missing(df, None)
    assert m["rows_with_any_missing"] == 2 and m["complete_rows"] == 1
    assert m["columns"]["b"]["percent"] == pytest.approx(200 / 3)


# ---- endpoints ------------------------------------------------------------

def test_describe_endpoint_is_reproducible_record(client, dataset):
    r = run(client, "describe", dataset["id"], columns=["height"])
    assert r.status_code == 200, r.text
    rec = r.json()
    assert rec["dataset"]["version"] == 1
    assert rec["dataset"]["sha256"] == dataset["latest_version"]["sha256"]
    assert rec["parameters"] == {"columns": ["height"]}
    assert {"pandas", "numpy", "scipy", "python"} <= set(rec["environment"])
    assert rec["result"]["columns"]["height"]["mean"] == 3
    assert rec["analysis_id"] is None  # not saved


def test_endpoints_happy_paths(client, dataset):
    did = dataset["id"]
    assert run(client, "missing", did).json()["result"]["rows_with_any_missing"] == 1
    freq = run(client, "frequency", did, column="species").json()["result"]
    assert freq["total"] == 5 and freq["unique"] == 2
    hist = run(client, "histogram", did, column="height", bins=2).json()["result"]
    assert hist["counts"] == [2, 3]
    corr = run(client, "correlation", did, columns=["height", "weight"]).json()["result"]
    assert corr["r"][0][1] == pytest.approx(1.0)


def test_endpoint_errors(client, dataset):
    did = dataset["id"]
    assert run(client, "describe", did, columns=["nope"]).status_code == 422
    assert run(client, "histogram", did, column="species").status_code == 422
    assert run(client, "correlation", did, columns=["height", "species"]).status_code == 422
    assert run(client, "describe", did, bogus=1).status_code == 422              # unknown field
    assert run(client, "describe", did, version=9).status_code == 404
    assert run(client, "describe", "00000000-0000-0000-0000-000000000000").status_code == 404


def test_version_pinning(client, dataset, alice):
    did = dataset["id"]
    client.post(
        f"/datasets/{did}/versions",
        data={"change_note": "more"},
        files={"file": ("d.csv", (CSV + "6.0,60,dog\n").encode(), "text/csv")},
        headers=alice["headers"],
    )
    latest = run(client, "describe", did, columns=["height"]).json()
    pinned = run(client, "describe", did, columns=["height"], version=1).json()
    assert latest["dataset"]["version"] == 2 and latest["result"]["columns"]["height"]["count"] == 6
    assert pinned["dataset"]["version"] == 1 and pinned["result"]["columns"]["height"]["count"] == 5


def test_save_and_retrieve(client, dataset, alice, bob):
    did = dataset["id"]
    assert run(client, "describe", did, save=True).status_code == 401      # must log in to save

    saved = run(client, "describe", did, headers=alice["headers"], save=True, columns=["weight"]).json()
    aid = saved["analysis_id"]
    assert aid

    got = client.get(f"/analytics/saved/{aid}", headers=alice["headers"]).json()
    assert got["result"] == saved["result"] and got["dataset"]["version"] == 1
    assert [a["id"] for a in client.get("/analytics/saved", headers=alice["headers"]).json()] == [aid]

    # private to the author
    assert client.get(f"/analytics/saved/{aid}", headers=bob["headers"]).status_code == 404
    assert client.get("/analytics/saved").status_code == 401


def test_analytics_respect_dataset_visibility(client, alice, bob):
    res = upload(client, alice["headers"], visibility="restricted").json()
    assert run(client, "describe", res["id"]).status_code == 404
    assert run(client, "describe", res["id"], headers=bob["headers"]).status_code == 404
    assert run(client, "describe", res["id"], headers=alice["headers"]).status_code == 200
