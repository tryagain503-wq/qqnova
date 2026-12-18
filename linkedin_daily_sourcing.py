"""Daily approved LinkedIn Open-to-Work sourcing queue."""

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode


def search_url(position):
    query = f'"{position}" AND "#OpenToWork"'
    return (
        "https://www.linkedin.com/search/results/people/?"
        + urlencode({"keywords": query})
    )


def load_queue(path):
    path = Path(path)
    if not path.is_file():
        return {"runs": [], "items": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("LinkedIn daily sourcing queue must be a JSON object.")
    data.setdefault("runs", [])
    data.setdefault("items", [])
    return data


def save_queue(path, queue):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def create_daily_queue(path, positions):
    now = datetime.now(timezone.utc)
    run_key = now.date().isoformat()
    queue = load_queue(path)
    if any(run.get("date") == run_key for run in queue["runs"]):
        return queue

    normalized = sorted(
        {str(position).strip() for position in positions if str(position).strip()},
        key=str.casefold,
    )
    items = queue.setdefault("items", [])
    for position in normalized:
        items.append(
            {
                "id": f"{run_key}-{len(queue['items']) + len(items) + 1}",
                "date": run_key,
                "position": position,
                "search_url": search_url(position),
                "status": "awaiting_manual_approval",
                "profile_url": "",
                "approved_by": "",
                "approved_at": "",
                "action": "",
                "action_at": "",
            }
        )
    queue["runs"].append(
        {
            "date": run_key,
            "created_at": now.isoformat(),
            "position_count": len(normalized),
            "mode": "approved_manual_only",
        }
    )
    save_queue(path, queue)
    return queue


def approve_daily_item(path, item_id, profile_url, approver):
    profile_url = str(profile_url).strip()
    approver = str(approver).strip()
    if not profile_url.startswith("https://www.linkedin.com/"):
        raise ValueError("A public LinkedIn profile URL is required.")
    if not approver:
        raise ValueError("Approver name is required.")

    queue = load_queue(path)
    for item in queue["items"]:
        if item["id"] == item_id:
            item["profile_url"] = profile_url
            item["approved_by"] = approver
            item["approved_at"] = datetime.now(timezone.utc).isoformat()
            item["status"] = "approved_for_manual_action"
            save_queue(path, queue)
            return item
    raise KeyError("Daily sourcing item not found.")


def log_manual_action(path, item_id, action):
    action = str(action).strip().lower()
    if action not in {"connect_sent", "invite_sent", "message_sent", "skipped"}:
        raise ValueError("Unsupported LinkedIn manual action.")
    queue = load_queue(path)
    for item in queue["items"]:
        if item["id"] == item_id:
            if item["status"] != "approved_for_manual_action" and action != "skipped":
                raise ValueError("Candidate action requires approval.")
            item["action"] = action
            item["action_at"] = datetime.now(timezone.utc).isoformat()
            item["status"] = "completed" if action != "skipped" else "skipped"
            save_queue(path, queue)
            return item
    raise KeyError("Daily sourcing item not found.")
