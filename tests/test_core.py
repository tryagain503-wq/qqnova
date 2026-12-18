from candidate_matching import calculate_match
from cv_email_fetcher import walk_parts
from cv_search_engine import search_candidates
from candidate_database import HEADERS, save_candidate


class FakeSheet:
    def __init__(self):
        self.rows = []
        self.appended = None
        self.updated = []

    def row_values(self, row):
        return HEADERS if row == 1 else []

    def get_all_records(self):
        return []

    def append_row(self, row):
        self.appended = row
        self.rows.append(row)

    def update_cell(self, row, column, value):
        self.updated.append((row, column, value))


def test_save_candidate_appends_one_value_per_header(monkeypatch):
    sheet = FakeSheet()
    monkeypatch.setattr("candidate_database.get_sheet", lambda: sheet)

    candidate_id, duplicate = save_candidate({
        "name": "Aung",
        "email": "aung@example.com",
        "phone": "+95 123456",
        "education": "University",
        "experience": "5 years",
        "skills": "Python",
        "status": "NEW",
        "source_message_id": "message-1",
        "cv_path": "downloads/cv.pdf",
        "created_at": "2026-12-03T00:00:00Z",
        "review_note": "Check extracted details against the CV.",
    })

    assert duplicate is False
    assert candidate_id == "CAND-00001"
    assert len(sheet.appended) == len(HEADERS)
    assert sheet.appended[HEADERS.index("review_note")] == "Check extracted details against the CV."


def test_calculate_match_counts_required_and_preferred_skills():
    candidate = {"skills": "Python, SQL"}
    requirements = {
        "required_skills": ["python", "java"],
        "preferred_skills": ["sql"],
    }

    result = calculate_match(candidate, requirements)

    assert result["match_percentage"] == 67
    assert result["required_skills_matched"] == 1
    assert result["preferred_skills_matched"] == 1


def test_search_candidates_scores_name_and_skills():
    records = [{"name": "Aung", "skills": "Python"}]

    result = search_candidates(records, "Python")

    assert len(result) == 1
    assert result.iloc[0]["keyword_score"] == 1


def test_search_candidates_matches_cv_filename():
    records = [{"name": "Aung", "cv_path": "C:/CV/finance-manager.pdf"}]

    result = search_candidates(records, "finance-manager")

    assert result.iloc[0]["keyword_score"] == 1


def test_walk_parts_handles_payload_without_parts():
    payload = {"mimeType": "application/pdf", "filename": "cv.pdf"}

    assert list(walk_parts(payload)) == [payload]
