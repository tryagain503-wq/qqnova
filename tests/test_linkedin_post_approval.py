import json

import pytest

from linkedin_post_approval import approve_request, create_request, load_requests, mark_posted


def test_request_requires_explicit_approval(tmp_path):
    queue = tmp_path / ".linkedin_post_approval.json"
    request = create_request(
        queue,
        "https://linkedin.example/groups/1",
        "Marathon Myanmar hiring now\nApply: zinminhtet@marathonmyanmar.com",
    )

    assert request["status"] == "awaiting_approval"
    assert request["draft_hash"]
    assert load_requests(queue)[0]["status"] == "awaiting_approval"


def test_exact_duplicate_request_is_reused(tmp_path):
    queue = tmp_path / ".linkedin_post_approval.json"
    draft = "Marathon Myanmar hiring now\nApply: zinminhtet@marathonmyanmar.com"
    first = create_request(queue, "https://linkedin.example/groups/1", draft)
    second = create_request(queue, "https://linkedin.example/groups/1", draft)

    assert first["id"] == second["id"]
    assert len(load_requests(queue)) == 1


def test_approval_unlocks_posting_and_posting_must_be_approved(tmp_path):
    queue = tmp_path / ".linkedin_post_approval.json"
    request = create_request(
        queue,
        "https://linkedin.example/groups/1",
        "Marathon Myanmar hiring now\nApply: zinminhtet@marathonmyanmar.com",
    )

    with pytest.raises(ValueError):
        mark_posted(queue, request["id"])

    approved = approve_request(queue, request["id"], "Zin Min Htet")
    assert approved["status"] == "approved"
    assert approved["approved_by"] == "Zin Min Htet"
    posted = mark_posted(queue, request["id"])
    assert posted["status"] == "posted"


def test_rejects_old_non_marathon_group_branding(tmp_path):
    queue = tmp_path / ".linkedin_post_approval.json"

    with pytest.raises(ValueError):
        create_request(
            queue,
            "https://linkedin.example/groups/1",
            "Recruitment Network is hiring",
        )
