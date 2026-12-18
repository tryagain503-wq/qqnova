from linkedin_sourcing_agent import (
    build_connection_note,
    build_linkedin_people_search_url,
    build_linkedin_query,
)


def test_builds_people_search_url_for_manual_review():
    url = build_linkedin_people_search_url('"Cashier" AND "#OpenToWork"')

    assert url.startswith("https://www.linkedin.com/search/results/people/?")
    assert "Cashier" in url
    assert "OpenToWork" in url


def test_connection_note_requires_consent_and_application_channel():
    note = build_connection_note("Cashier")

    assert "consent" in note
    assert "zinminhtet@marathonmyanmar.com" in note
    assert "https://tally.so/r/LDWAN1" in note


def test_query_supports_open_to_work():
    result = build_linkedin_query(
        ["Cashier"],
        required_skills="",
        public_open_to_work=True,
    )

    assert "#OpenToWork" in result["query"]
