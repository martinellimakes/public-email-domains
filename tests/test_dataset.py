from copy import deepcopy
from datetime import date
import json
import shutil

import pytest

from build import render
from validate import CATEGORIES, ROOT, load_records, normalize_domain


@pytest.fixture
def dataset(tmp_path):
    (tmp_path / "data").mkdir()
    shutil.copytree(ROOT / "schema", tmp_path / "schema")
    for category in CATEGORIES:
        (tmp_path / "data" / f"{category}.json").write_text("[]")
    return tmp_path


def record(**fields):
    return {
        "domain": "mail.example.com",
        "provider": "Example",
        "category": "freemail",
        "status": "active",
        "registration": "legacy",
        "countries": ["GB"],
        "sources": [{"type": "provider", "url": "https://provider.co.uk/help"}],
        "first_added": "2025-01-01",
        "last_verified": "2025-02-01",
        **fields,
    }


def write(root, items, category="freemail"):
    (root / "data" / f"{category}.json").write_text(json.dumps(items))


@pytest.mark.parametrize(("fields", "problem"), [
    ({"domain": "a..com"}, "Empty Label"),
    ({"domain": "UPPER.example.com"}, "canonical"),
    ({"domain": "one-label"}, "multi-label"),
    ({"domain": "127.0.0.1"}, "multi-label"),
    ({"domain": "example.com."}, "multi-label"),
    ({"domain": "bücher.de"}, "canonical"),
    ({"sources": []}, "minItems"),
    ({"category": "other"}, "enum"),
    ({"category": "isp"}, "filename"),
    ({"countries": ["ZZ"]}, "ISO"),
    ({"first_added": "2025-02-29"}, "format"),
    ({"last_verified": "2099-01-01"}, "current UTC date"),
    ({"provider": "=1+1"}, "Unsafe"),
    ({"provider": "＝1+1"}, "Unsafe"),
    ({"provider": "Example\u202e"}, "Unsafe"),
    ({"sources": [{"type": "provider", "url": "https://user@website.com/"}]}, "credentials"),
    ({"sources": [{"type": "registry", "url": "https://registry.com/site"}]}, "contains"),
    ({"unknown": True}, "additionalProperties"),
])
def test_invalid_records(dataset, fields, problem):
    write(dataset, [record(**fields)])
    with pytest.raises(ValueError, match=problem):
        load_records(dataset, date(2025, 3, 1))


def test_duplicate_across_categories(dataset):
    write(dataset, [record()])
    write(dataset, [record(category="isp")], "isp")
    with pytest.raises(ValueError, match="Duplicate domain"):
        load_records(dataset)


def test_duplicate_json_key(dataset):
    (dataset / "data/freemail.json").write_text('[{"domain":"a.com","domain":"b.com"}]')
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        load_records(dataset)


def test_order(dataset):
    write(dataset, [record(domain="z.example.com"), record(domain="a.example.com")])
    with pytest.raises(ValueError, match="sorted"):
        load_records(dataset)


def test_internationalized_domain(dataset):
    domain = normalize_domain("BÜCHER.de")
    assert domain == "xn--bcher-kva.de"
    write(dataset, [record(domain=domain)])
    assert domain in load_records(dataset)


def test_filter_and_determinism(dataset):
    write(dataset, [
        record(domain="active.example.com"),
        record(domain="retired.example.com", status="retired"),
        record(domain="uncertain.example.com", status="uncertain"),
    ])
    write(dataset, [record(domain="temp.example.com", category="disposable")], "disposable")
    files = render(load_records(dataset))
    assert files == render(deepcopy(load_records(dataset)))
    assert len(files) == 9
    assert files["domains.txt"] == b"active.example.com\ntemp.example.com\n"
    assert files["freemail.txt"] == files["personal.txt"] == b"active.example.com\n"
    assert files["disposable.txt"] == b"temp.example.com\n"
    for name in ("domains.json", "domains.csv"):
        assert b"retired.example.com" not in files[name]
        assert b"uncertain.example.com" not in files[name]
    assert json.loads(files["metadata.json"])["canonical_by_status"] == {
        "active": 2, "uncertain": 1, "retired": 1,
    }
