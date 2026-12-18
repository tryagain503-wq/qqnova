"""Persistence for candidate consent confirmations."""

import json
from datetime import datetime, timezone
from pathlib import Path


def _now():
    return datetime.now(timezone.utc).isoformat()


def load_confirmations(path):
    path = Path(path)
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Candidate consent confirmation file must contain a JSON object.")
    return data


def save_confirmations(path, confirmations):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(confirmations, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def confirm_candidate(path, record_id, confirmed_by):
    record_id = str(record_id).strip()
    confirmed_by = str(confirmed_by).strip()
    if not record_id:
        raise ValueError("A candidate record ID is required.")
    if not confirmed_by:
        raise ValueError("The consent confirmer name is required.")
    confirmations = load_confirmations(path)
    confirmations[record_id] = {
        "status": "Consent confirmed",
        "confirmed_at": _now(),
        "confirmed_by": confirmed_by,
    }
    save_confirmations(path, confirmations)
    return confirmations[record_id]


def get_confirmation(path, record_id):
    return load_confirmations(path).get(str(record_id).strip())
