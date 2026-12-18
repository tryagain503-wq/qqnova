import json

import pytest

from sourcing_sources import load_sourcing_sources


def test_missing_file_returns_no_sources(tmp_path):
    assert load_sourcing_sources(tmp_path / "missing.json") == []


def test_loads_sources_and_fills_defaults(tmp_path):
    path = tmp_path / "sourcing_sources.json"
    path.write_text(
        json.dumps({"sources": [{"name": "Group", "url": "https://example.com/groups/1/"}]}),
        encoding="utf-8",
    )

    assert load_sourcing_sources(path) == [
        {
            "name": "Group",
            "url": "https://example.com/groups/1/",
            "platform": "",
            "note": "",
            "reach_plan": "",
            "post_approval_required": False,
            "positions": [],
        }
    ]


def test_rejects_source_without_url(tmp_path):
    path = tmp_path / "sourcing_sources.json"
    path.write_text(json.dumps({"sources": [{"name": "Group"}]}), encoding="utf-8")

    with pytest.raises(ValueError):
        load_sourcing_sources(path)


def test_rejects_invalid_json(tmp_path):
    path = tmp_path / "sourcing_sources.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(ValueError):
        load_sourcing_sources(path)


def test_repository_sources_file_is_valid():
    sources = load_sourcing_sources()

    assert any("linkedin.com/groups/40992319" in source["url"] for source in sources)
