import hashlib

from tests.conftest import CSV, upload


def test_upload_and_detail(client, dataset):
    assert dataset["current_version"] == 1
    assert dataset["n_rows"] == 5 and dataset["n_columns"] == 3
    v = dataset["latest_version"]
    assert v["sha256"] == hashlib.sha256(CSV.encode()).hexdigest()
    by_name = {x["name"]: x for x in v["variables"]}
    assert by_name["height"]["dtype"] == "float"
    assert by_name["weight"]["dtype"] == "integer"
    assert by_name["species"]["dtype"] == "text"
    assert by_name["height"]["description"] == "Height in metres"


def test_validation_errors(client, alice):
    h = alice["headers"]
    cases = {
        "empty": "",
        "header only": "a,b\n",
        "duplicate columns": "a,a\n1,2\n",
        "blank header": "a,\n1,2\n",
        "too many columns": ",".join(f"c{i}" for i in range(25)) + "\n" + ",".join("1" for _ in range(25)) + "\n",
    }
    for name, text in cases.items():
        assert upload(client, h, text).status_code == 422, name


def test_non_utf8_rejected(client, alice):
    r = client.post(
        "/datasets",
        data={"title": "x", "license": "CC0-1.0"},
        files={"file": ("d.csv", "a,b\n\xe9,2\n".encode("latin-1"), "text/csv")},
        headers=alice["headers"],
    )
    assert r.status_code == 422


def test_oversized_upload(client, alice):
    big = "a,b\n" + "1,2\n" * 30_000
    assert upload(client, alice["headers"], big).status_code == 413


def test_unknown_variable_description(client, alice):
    r = upload(client, alice["headers"], variable_descriptions='{"nope": "x"}')
    assert r.status_code == 422


def test_semicolon_csv(client, alice):
    r = upload(client, alice["headers"], "a;b\n1;2\n3;4\n")
    assert r.status_code == 201
    assert r.json()["n_columns"] == 2


def test_versioning(client, dataset, alice):
    did = dataset["id"]
    new_csv = CSV + "6.0,60,dog\n"
    r = client.post(
        f"/datasets/{did}/versions",
        data={"change_note": "Added a row"},
        files={"file": ("d2.csv", new_csv.encode(), "text/csv")},
        headers=alice["headers"],
    )
    assert r.status_code == 201
    assert r.json()["version_number"] == 2 and r.json()["n_rows"] == 6

    detail = client.get(f"/datasets/{did}").json()
    assert detail["current_version"] == 2 and detail["n_rows"] == 6

    versions = client.get(f"/datasets/{did}/versions").json()
    assert [v["version_number"] for v in versions] == [2, 1]

    # old version still intact
    assert client.get(f"/datasets/{did}/versions/1").json()["n_rows"] == 5
    assert client.get(f"/datasets/{did}/versions/1/preview").json()["total_rows"] == 5


def test_identical_version_rejected(client, dataset, alice):
    r = client.post(
        f"/datasets/{dataset['id']}/versions",
        data={"change_note": "same"},
        files={"file": ("d.csv", CSV.encode(), "text/csv")},
        headers=alice["headers"],
    )
    assert r.status_code == 409


def test_only_owner_can_write(client, dataset, bob):
    r = client.post(
        f"/datasets/{dataset['id']}/versions",
        data={"change_note": "hijack"},
        files={"file": ("d.csv", (CSV + "9,9,x\n").encode(), "text/csv")},
        headers=bob["headers"],
    )
    assert r.status_code == 403
    assert client.patch(f"/datasets/{dataset['id']}", json={"title": "pwned"}, headers=bob["headers"]).status_code == 403


def test_patch_metadata(client, dataset, alice):
    r = client.patch(f"/datasets/{dataset['id']}", json={"title": "Renamed", "subject": "biology"}, headers=alice["headers"])
    assert r.status_code == 200
    assert r.json()["title"] == "Renamed" and r.json()["subject"] == "biology"
    assert client.patch(f"/datasets/{dataset['id']}", json={"title": None}, headers=alice["headers"]).status_code == 422
    assert client.patch(f"/datasets/{dataset['id']}", json={"bogus": 1}, headers=alice["headers"]).status_code == 422


def test_preview_and_download(client, dataset):
    did = dataset["id"]
    p = client.get(f"/datasets/{did}/versions/1/preview?rows=2").json()
    assert p["columns"] == ["height", "weight", "species"]
    assert p["shown_rows"] == 2 and p["total_rows"] == 5
    full = client.get(f"/datasets/{did}/versions/1/preview").json()
    assert full["rows"][4][2] is None  # NaN serialised as null

    d = client.get(f"/datasets/{did}/versions/1/download")
    assert d.status_code == 200
    assert d.content == CSV.encode()
    assert "attachment" in d.headers["content-disposition"]
    assert d.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/datasets/{did}/versions/9/download").status_code == 404


def test_visibility(client, alice, bob):
    pub = upload(client, alice["headers"], title="Public one").json()
    unl = upload(client, alice["headers"], title="Unlisted one", visibility="unlisted").json()
    res = upload(client, alice["headers"], title="Restricted one", visibility="restricted").json()

    listed = {d["title"] for d in client.get("/datasets").json()["items"]}
    assert listed == {"Public one"}

    # unlisted: reachable by link; restricted: hidden from everyone but the owner
    assert client.get(f"/datasets/{unl['id']}").status_code == 200
    assert client.get(f"/datasets/{res['id']}").status_code == 404
    assert client.get(f"/datasets/{res['id']}", headers=bob["headers"]).status_code == 404
    assert client.get(f"/datasets/{res['id']}", headers=alice["headers"]).status_code == 200
    assert client.get(f"/datasets/{res['id']}/versions/1/download").status_code == 404

    mine = {d["title"] for d in client.get("/datasets?mine=true", headers=alice["headers"]).json()["items"]}
    assert mine == {"Public one", "Unlisted one", "Restricted one"}
    assert client.get("/datasets?mine=true").status_code == 401
    assert pub["visibility"] == "public"


def test_search_filters_and_paging(client, alice):
    h = alice["headers"]
    upload(client, h, title="Pokemon stats", subject="entertainment", dataset_type="recreational", description="gotta catch them")
    upload(client, h, title="Soil 100% pH", subject="environmental_science", license="CC-BY-4.0")
    upload(client, h, "a\n" + "\n".join(str(i) for i in range(50)) + "\n", title="Long one")

    def titles(qs):
        return {d["title"] for d in client.get(f"/datasets?{qs}").json()["items"]}

    assert titles("q=pokemon") == {"Pokemon stats"}
    assert titles("q=catch") == {"Pokemon stats"}
    assert titles("q=100%25") == {"Soil 100% pH"}      # % is matched literally
    assert titles("q=%25") == {"Soil 100% pH"}
    assert titles("subject=entertainment") == {"Pokemon stats"}
    assert titles("dataset_type=recreational") == {"Pokemon stats"}
    assert titles("license=CC-BY-4.0") == {"Soil 100% pH"}
    assert titles("min_rows=10") == {"Long one"}
    assert titles("max_columns=1") == {"Long one"}

    page = client.get("/datasets?limit=2&offset=0&sort=title").json()
    assert page["total"] == 3 and len(page["items"]) == 2
    assert [d["title"] for d in page["items"]] == ["Long one", "Pokemon stats"]
    assert client.get("/datasets?limit=1000").status_code == 422
