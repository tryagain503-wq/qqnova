from access_control import is_authorized_user
from import_local_cvs import import_local_cvs, supported_cv_files


def test_authorizes_verified_company_email_case_insensitively():
    assert is_authorized_user("Recruiter@MarathonMyanmar.com", True)


def test_rejects_unverified_or_missing_email():
    assert not is_authorized_user("recruiter@marathonmyanmar.com", False)
    assert not is_authorized_user("", True)
    assert not is_authorized_user(None, True)


def test_rejects_lookalike_domains_and_empty_local_part():
    assert not is_authorized_user("recruiter@marathonmyanmar.com.attacker.net", True)
    assert not is_authorized_user("@marathonmyanmar.com", True)


def test_supported_cv_files_only_includes_pdf_and_docx(tmp_path):
    (tmp_path / "resume.PDF").touch()
    (tmp_path / "profile.docx").touch()
    (tmp_path / "photo.jpg").touch()
    (tmp_path / "bundle.zip").touch()

    assert [path.name for path in supported_cv_files(tmp_path)] == ["profile.docx", "resume.PDF"]


def test_ai_dry_run_does_not_write_to_google_sheets(tmp_path, monkeypatch):
    cv_path = tmp_path / "candidate.pdf"
    cv_path.touch()
    candidate = {
        "raw_text": "Synthetic CV text",
        "name": "",
        "email": "",
        "phone": "",
        "education": "",
        "experience": "",
        "skills": "",
    }
    monkeypatch.setattr("import_local_cvs.parse_candidate", lambda path: candidate.copy())
    monkeypatch.setattr(
        "import_local_cvs.enrich_candidate",
        lambda parsed, model: {**parsed, "name": "Synthetic Candidate"},
    )

    def fail_if_saved(candidate):
        raise AssertionError("Dry-run must not write to Google Sheets.")

    monkeypatch.setattr("import_local_cvs.save_candidate", fail_if_saved)

    summary = import_local_cvs(tmp_path, use_ai=True, dry_run=True)

    assert summary["ai_processed"] == 1
    assert summary["previewed"] == 1
    assert summary["saved"] == 0


def test_ai_import_flags_candidate_for_human_review(tmp_path, monkeypatch):
    cv_path = tmp_path / "candidate.pdf"
    cv_path.touch()
    parsed = {
        "raw_text": "Synthetic CV text",
        "name": "",
        "email": "",
        "phone": "",
        "education": "",
        "experience": "",
        "skills": "",
    }
    saved = []
    monkeypatch.setattr("import_local_cvs.parse_candidate", lambda path: parsed.copy())
    monkeypatch.setattr(
        "import_local_cvs.enrich_candidate",
        lambda candidate, model: {**candidate, "name": "Synthetic Candidate"},
    )
    monkeypatch.setattr(
        "import_local_cvs.save_candidate",
        lambda candidate: (saved.append(candidate) or ("CAND-00001", False)),
    )

    summary = import_local_cvs(tmp_path, use_ai=True)

    assert summary["saved"] == 1
    assert saved[0]["status"] == "REVIEW_REQUIRED"
    assert "verify every field" in saved[0]["review_note"]
