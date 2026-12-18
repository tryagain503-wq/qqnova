from linkedin_daily_sourcing import (
    approve_daily_item,
    create_daily_queue,
    load_queue,
    log_manual_action,
)


def test_daily_queue_is_created_once_per_day(tmp_path):
    queue_path = tmp_path / ".linkedin_daily_sourcing.json"

    first = create_daily_queue(queue_path, ["Cashier", "Driver", "Cashier"])
    second = create_daily_queue(queue_path, ["Cashier", "Driver"])

    assert first == second
    assert len(first["runs"]) == 1
    assert len(first["items"]) == 2
    assert all(item["status"] == "awaiting_manual_approval" for item in first["items"])


def test_candidate_action_requires_profile_approval(tmp_path):
    queue_path = tmp_path / ".linkedin_daily_sourcing.json"
    queue = create_daily_queue(queue_path, ["Cashier"])
    item = queue["items"][0]

    approved = approve_daily_item(
        queue_path,
        item["id"],
        "https://www.linkedin.com/in/example/",
        "Zin Min Htet",
    )
    assert approved["status"] == "approved_for_manual_action"

    logged = log_manual_action(queue_path, item["id"], "connect_sent")
    assert logged["action"] == "connect_sent"
    assert logged["status"] == "completed"
    assert load_queue(queue_path)["items"][0]["action_at"]
