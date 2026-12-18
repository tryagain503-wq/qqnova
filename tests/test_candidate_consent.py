from candidate_consent import confirm_candidate, get_confirmation, load_confirmations


def test_consent_starts_unconfirmed(tmp_path):
    queue = tmp_path / ".candidate_consent.json"
    assert get_confirmation(queue, "FORM|123") is None


def test_confirm_candidate_consent(tmp_path):
    queue = tmp_path / ".candidate_consent.json"
    confirmation = confirm_candidate(queue, "FORM|123", "Zin Min Htet")

    assert confirmation["status"] == "Consent confirmed"
    assert confirmation["confirmed_by"] == "Zin Min Htet"
    assert load_confirmations(queue)["FORM|123"]["status"] == "Consent confirmed"
