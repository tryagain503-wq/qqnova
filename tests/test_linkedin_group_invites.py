import pytest

from linkedin_group_invites import (
    approve_member_invite,
    create_daily_member_queue,
    log_member_invite_action,
)


def test_daily_member_queue_caps_invites_at_100(tmp_path):
    queue_path = tmp_path / ".linkedin_group_invites.json"
    urls = [
        f"https://www.linkedin.com/in/member-{index}/"
        for index in range(125)
    ]

    queue = create_daily_member_queue(queue_path, urls)

    assert len(queue["members"]) == 100
    assert queue["runs"][0]["limit"] == 100


def test_member_invite_requires_approval(tmp_path):
    queue_path = tmp_path / ".linkedin_group_invites.json"
    queue = create_daily_member_queue(
        queue_path,
        ["https://www.linkedin.com/in/member-1/"],
    )
    member = queue["members"][0]

    approved = approve_member_invite(
        queue_path,
        member["id"],
        "Zin Min Htet",
    )
    assert approved["status"] == "approved"

    logged = log_member_invite_action(queue_path, member["id"], "invite_sent")
    assert logged["action"] == "invite_sent"
    assert logged["status"] == "completed"


def test_invalid_profile_url_is_rejected(tmp_path):
    queue_path = tmp_path / ".linkedin_group_invites.json"

    queue = create_daily_member_queue(
        queue_path,
        ["https://example.com/in/member-1/"],
    )
    assert queue["members"] == []
