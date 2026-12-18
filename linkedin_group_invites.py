"""Approval-gated LinkedIn group member welcome and invite queue."""

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


WELCOME_NOTE = (
    "Welcome to the Marathon Myanmar Recruitment Group. "
    "Please follow the group vacancies and apply using "
    "zinminhtet@marathonmyanmar.com or https://tally.so/r/LDWAN1."
)


def load_queue(path):
    path = Path(path)
    if not path.is_file():
        return {"runs": [], "members": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("LinkedIn group invite queue must be a JSON object.")
    data.setdefault("runs", [])
    data.setdefault("members", [])
    return data


def save_queue(path, queue):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _linkedin_profile_url(value):
    value = str(value).strip()
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.netloc.casefold() not in {
        "linkedin.com",
        "www.linkedin.com",
    }:
        raise ValueError("Each member must be a public LinkedIn URL.")
    return value


def create_daily_member_queue(path, member_urls, limit=100):
    if limit < 1 or limit > 100:
        raise ValueError("Daily LinkedIn invite limit must be between 1 and 100.")

    today = datetime.now(timezone.utc).date().isoformat()
    queue = load_queue(path)
    if any(run["date"] == today for run in queue["runs"]):
        return queue

    existing = {
        member["profile_url"]
        for member in queue["members"]
    }
    members = []
    for raw_url in member_urls:
        if len(members) >= limit:
            break
        try:
            profile_url = _linkedin_profile_url(raw_url)
        except ValueError:
            continue
        if profile_url not in existing:
            members.append(
                {
                    "id": f"{today}-{len(queue['members']) + len(members) + 1}",
                    "date": today,
                    "profile_url": profile_url,
                    "welcome_note": WELCOME_NOTE,
                    "status": "awaiting_invite_approval",
                    "approved_by": "",
                    "approved_at": "",
                    "action": "",
                    "action_at": "",
                }
            )

    queue["members"].extend(members)
    queue["runs"].append(
        {
            "date": today,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "member_count": len(members),
            "limit": limit,
            "mode": "approved_manual_only",
        }
    )
    save_queue(path, queue)
    return queue


def approve_member_invite(path, member_id, approver):
    approver = str(approver).strip()
    if not approver:
        raise ValueError("Approver name is required.")
    queue = load_queue(path)
    for member in queue["members"]:
        if member["id"] == member_id:
            member["status"] = "approved"
            member["approved_by"] = approver
            member["approved_at"] = datetime.now(timezone.utc).isoformat()
            save_queue(path, queue)
            return member
    raise KeyError("LinkedIn member invite not found.")


def log_member_invite_action(path, member_id, action):
    action = str(action).strip().lower()
    if action not in {"invite_sent", "welcome_sent", "skipped", "failed"}:
        raise ValueError("Unsupported member invite action.")
    queue = load_queue(path)
    for member in queue["members"]:
        if member["id"] == member_id:
            if action != "skipped" and member["status"] != "approved":
                raise ValueError("Invite action requires approval.")
            member["action"] = action
            member["action_at"] = datetime.now(timezone.utc).isoformat()
            member["status"] = "completed" if action not in {"skipped", "failed"} else action
            save_queue(path, queue)
            return member
    raise KeyError("LinkedIn member invite not found.")
