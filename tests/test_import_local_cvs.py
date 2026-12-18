import import_local_cvs


def test_ai_import_skips_oversized_cv_without_stopping_batch(tmp_path, monkeypatch):
    path = tmp_path / "long-cv.rtf"
    path.write_text(r"{\rtf1\ansi " + ("A" * 10001) + "}", encoding="utf-8")
    saved_candidates = []

    def unexpected_ai_call(*args, **kwargs):
        raise AssertionError("Oversized CV should not be sent to the local model")

    def capture_saved_candidate(candidate):
        saved_candidates.append(candidate)
        return "CAND-00001", False

    monkeypatch.setattr(import_local_cvs, "enrich_candidate", unexpected_ai_call)
    monkeypatch.setattr(import_local_cvs, "save_candidate", capture_saved_candidate)

    summary = import_local_cvs.import_local_cvs(tmp_path, use_ai=True)

    assert summary["ai_processed"] == 0
    assert summary["ai_skipped"] == 1
    assert summary["saved"] == 1
    assert saved_candidates[0]["status"] == "REVIEW_REQUIRED"
    assert "AI extraction skipped" in saved_candidates[0]["review_note"]
