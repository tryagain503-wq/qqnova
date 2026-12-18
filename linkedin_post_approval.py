"""Local approval queue for LinkedIn group posts."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


FORBIDDEN_BRANDS = (
    "Recruitment Network",
    "recruitment network",
    "ကျွန်တော်တို့ Company",
    "ကျွန်ုပ်တို့သည် မြန်မာနိုင်ငံရှိ ကုမ္ပဏီများ",
)

MARATHON_APPLY_EMAIL = "zinminhtet@marathonmyanmar.com"


def validate_marathon_branding(draft):
    draft = str(draft).strip()
    forbidden = [term for term in FORBIDDEN_BRANDS if term in draft]
    if forbidden:
        raise ValueError(
            "LinkedIn draft must use Marathon Myanmar branding instead of: "
            + ", ".join(forbidden)
        )
    if "marathon myanmar" not in draft.casefold():
        raise ValueError("LinkedIn draft must name Marathon Myanmar.")
    if MARATHON_APPLY_EMAIL not in draft:
        raise ValueError(
            f"LinkedIn draft must include the Marathon apply email: {MARATHON_APPLY_EMAIL}"
        )
    return draft


def _now():
    return datetime.now(timezone.utc).isoformat()


def load_requests(path):
    path = Path(path)
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("LinkedIn post approval queue must contain a JSON list.")
    return data


def save_requests(path, requests):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(requests, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def create_request(path, source_url, draft, reached_by=""):
    draft = validate_marathon_branding(draft)
    requests = load_requests(path)
    draft_hash = hashlib.sha256(draft.encode("utf-8")).hexdigest()
    for request in requests:
        if (
            request.get("source_url") == source_url
            and request.get("draft_hash") == draft_hash
            and request.get("status") in {"awaiting_approval", "approved"}
        ):
            return request
    request = {
        "id": uuid4().hex,
        "source_url": source_url,
        "draft": draft,
        "draft_hash": draft_hash,
        "status": "awaiting_approval",
        "reached_by": reached_by,
        "created_at": _now(),
        "approved_at": "",
        "approved_by": "",
        "posted_at": "",
    }
    requests.append(request)
    save_requests(path, requests)
    return request


def approve_request(path, request_id, approver):
    approver = str(approver).strip()
    if not approver:
        raise ValueError("An approver name is required.")
    requests = load_requests(path)
    for request in requests:
        if request.get("id") == request_id:
            if request.get("status") != "awaiting_approval":
                return request
            request["status"] = "approved"
            request["approved_at"] = _now()
            request["approved_by"] = approver
            save_requests(path, requests)
            return request
    raise KeyError("LinkedIn post approval request not found.")


def mark_posted(path, request_id):
    requests = load_requests(path)
    for request in requests:
        if request.get("id") == request_id:
            if request.get("status") != "approved":
                raise ValueError("Only an approved LinkedIn post can be marked as posted.")
            request["status"] = "posted"
            request["posted_at"] = _now()
            save_requests(path, requests)
            return request
    raise KeyError("LinkedIn post approval request not found.")


def latest_request(path, source_url):
    requests = load_requests(path)
    matches = [request for request in requests if request.get("source_url") == source_url]
    return matches[-1] if matches else None
