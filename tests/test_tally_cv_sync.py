import csv
import json
import os
import time

import pytest

from tally_cv_sync import (
    destination,
    find_latest_export,
    original_filename,
    pick_column,
    resolve_position,
    split_urls,
    sync,
)


def write_csv(path, headers, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def test_resolve_position_uses_existing_folder_names():
    assert resolve_position("Cashier (5 posts)") == "Cashier"
    assert resolve_position("Executive Secretary") == "Secretary"
    assert resolve_position("Assistant Manager (Business Operations)") == "AM"
    assert resolve_position("Regional Accountant - Nay Pyi Taw") == \
        "Regional Accountant"


def test_resolve_position_handles_blank_answer():
    assert resolve_position("") == "Unsorted"
    assert resolve_position(None) == "Unsorted"


def test_pick_column_prefers_specific_header():
    headers = ["Name", "Full Name", "Position", "CV Upload"]
    assert pick_column(headers, ["full name", "name"]) == "Full Name"
    assert pick_column(headers, ["position"]) == "Position"


def test_split_urls_reads_multiple_links():
    cell = "https://a.test/1.pdf, https://b.test/2.docx"
    expected = ["https://a.test/1.pdf", "https://b.test/2.docx"]
    assert split_urls(cell) == expected
    assert split_urls("") == []


def test_original_filename_decodes_and_sanitizes():
    url = "https://storage.tally.so/x/Aung%20Aung-CV.pdf?token=1"
    assert original_filename(url) == "Aung Aung-CV.pdf"
    assert original_filename("https://storage.tally.so/x/") == "cv.pdf"


def test_destination_sits_under_position_folder(tmp_path):
    target = destination(tmp_path, "Aung Aung", "Cashier", "cv.pdf")
    assert target.parent == tmp_path / "CV" / "Cashier"
    assert target.name == "Aung Aung - cv.pdf"


def test_destination_accepts_the_cv_folder_directly(tmp_path):
    cv_root = tmp_path / "CV"
    cv_root.mkdir()
    target = destination(cv_root, "Su Su", "Driver", "my cv.docx")
    assert target.parent == cv_root / "Driver"
    assert target.name == "Su Su - my cv.docx"


def test_sync_dry_run_maps_rows_to_folders(tmp_path):
    csv_path = tmp_path / "export.csv"
    write_csv(
        csv_path,
        ["Full Name", "Position", "CV Upload"],
        [
            {
                "Full Name": "Aung Aung",
                "Position": "Cashier",
                "CV Upload": "https://storage.tally.so/a/cv.pdf",
            },
            {
                "Full Name": "Su Su",
                "Position": "Finance Manager",
                "CV Upload": "https://storage.tally.so/b/cv.pdf",
            },
        ],
    )
    summary = sync(csv_path, tmp_path, tmp_path / "state.json", dry_run=True)
    assert summary["rows"] == 2
    assert summary["missing"] == 0
    assert not (tmp_path / "CV").exists()


def test_sync_skips_links_already_downloaded(tmp_path):
    csv_path = tmp_path / "export.csv"
    write_csv(
        csv_path,
        ["Full Name", "Position", "CV Upload"],
        [{
            "Full Name": "Aung Aung",
            "Position": "Driver",
            "CV Upload": "https://storage.tally.so/a/cv.pdf",
        }],
    )
    state = tmp_path / "state.json"
    state.write_text(json.dumps(["https://storage.tally.so/a/cv.pdf"]),
                     encoding="utf-8")
    summary = sync(csv_path, tmp_path, state, dry_run=True)
    assert summary["skipped"] == 1
    assert summary["downloaded"] == 0


def test_sync_requires_a_file_column(tmp_path):
    csv_path = tmp_path / "export.csv"
    write_csv(csv_path, ["Full Name"], [{"Full Name": "Aung Aung"}])
    with pytest.raises(ValueError):
        sync(csv_path, tmp_path, tmp_path / "state.json", dry_run=True)


def test_find_latest_export_ignores_unrelated_csv(tmp_path):
    old = tmp_path / "tally-export.csv"
    old.write_text("a", encoding="utf-8")
    os.utime(old, (time.time() - 60, time.time() - 60))
    new = tmp_path / "Tally CV export.csv"
    new.write_text("b", encoding="utf-8")
    (tmp_path / "Recruitment Tracker.csv").write_text("c", encoding="utf-8")
    assert find_latest_export(tmp_path) == new


def test_find_latest_export_raises_without_export(tmp_path):
    (tmp_path / "Unrelated.csv").write_text("x", encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        find_latest_export(tmp_path)
