import json

import pytest

from interview_pass import build_interview_pass_rows, load_interview_pass_list


def test_loads_candidate_cv_files_and_allows_pending_cv(tmp_path):
    data_root = tmp_path / "data"
    cv_path = data_root / "CV" / "Sales" / "candidate.pdf"
    cv_path.parent.mkdir(parents=True)
    cv_path.write_bytes(b"cv")
    config_path = tmp_path / "interview_pass_list.json"
    config_path.write_text(
        json.dumps({
            "candidates": [
                {"name": "Candidate One", "cv_files": ["CV/Sales/candidate.pdf"]},
                {"name": "Pending Candidate", "cv_files": []},
            ]
        }),
        encoding="utf-8",
    )

    entries = load_interview_pass_list(config_path, data_root)

    assert entries == [
        {"name": "Candidate One", "cv_files": [cv_path.resolve()]},
        {"name": "Pending Candidate", "cv_files": []},
    ]


def test_rejects_cv_paths_outside_data_root(tmp_path):
    data_root = tmp_path / "data"
    data_root.mkdir()
    config_path = tmp_path / "interview_pass_list.json"
    config_path.write_text(
        json.dumps({"candidates": [{"name": "Candidate", "cv_files": ["../outside.pdf"]}]}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="stay inside"):
        load_interview_pass_list(config_path, data_root)


def test_builds_rows_for_selected_people_and_pending_cv(tmp_path):
    cv_path = (tmp_path / "candidate.pdf").resolve()
    entries = [
        {"name": "Candidate One", "cv_files": [cv_path]},
        {"name": "Pending Candidate", "cv_files": []},
    ]
    candidates = [{
        "cv_path": cv_path,
        "position": "Sales",
        "email": "candidate@example.com",
        "phone": "123",
        "education": "",
        "experience": "Sales experience",
        "skills": "Communication",
    }]

    rows = build_interview_pass_rows(entries, candidates)

    assert [row["name"] for row in rows] == ["Candidate One", "Pending Candidate"]
    assert rows[0]["status"] == "Interview Pass"
    assert rows[0]["cv_status"] == "CV available"
    assert rows[0]["email"] == "candidate@example.com"
    assert rows[1]["status"] == "Interview Pass"
    assert rows[1]["cv_status"] == "CV pending"


def test_rejects_duplicate_candidate_names(tmp_path):
    config_path = tmp_path / "interview_pass_list.json"
    config_path.write_text(
        json.dumps({
            "candidates": [
                {"name": "Candidate One"},
                {"name": " candidate one ", "cv_files": []},
            ]
        }),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Duplicate"):
        load_interview_pass_list(config_path, tmp_path)
