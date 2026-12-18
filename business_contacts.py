"""Load the local admin and business contact directory."""

import json
from pathlib import Path


REQUIRED_FIELDS = ("company", "category", "relationship", "source_document")
OPTIONAL_FIELDS = (
    "contact_name",
    "role",
    "phone",
    "email",
    "address",
    "source_url",
    "notes",
)


def load_business_contacts(path):
    """Return validated contacts from a local JSON file."""
    path = Path(path)
    if not path.is_file():
        return []

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{path.name} is not valid JSON: {exc.msg} (line {exc.lineno})."
        ) from exc

    if isinstance(data, dict):
        data = data.get("contacts")
    if not isinstance(data, list):
        raise ValueError('business_contacts.json must contain a "contacts" list.')

    contacts = []
    for index, record in enumerate(data, start=1):
        if not isinstance(record, dict):
            raise ValueError(f"Business contact {index} must be an object.")
        missing = [
            field
            for field in REQUIRED_FIELDS
            if not isinstance(record.get(field), str) or not record[field].strip()
        ]
        if missing:
            raise ValueError(
                f"Business contact {index} needs {', '.join(missing)}."
            )

        contact = {
            field: record[field].strip()
            for field in REQUIRED_FIELDS
        }
        for field in OPTIONAL_FIELDS:
            value = record.get(field, "")
            if not isinstance(value, str):
                raise ValueError(
                    f"{field} for business contact {index} must be text."
                )
            contact[field] = value.strip()
        contacts.append(contact)

    return contacts


def save_business_contacts(path, contacts):
    """Save and validate a business contact directory."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    normalized = []
    for index, record in enumerate(contacts, start=1):
        if not isinstance(record, dict):
            raise ValueError(f"Business contact {index} must be an object.")
        missing = [
            field
            for field in REQUIRED_FIELDS
            if not isinstance(record.get(field), str) or not record[field].strip()
        ]
        if missing:
            raise ValueError(
                f"Business contact {index} needs {', '.join(missing)}."
            )

        contact = {
            field: record[field].strip()
            for field in REQUIRED_FIELDS
        }
        for field in OPTIONAL_FIELDS:
            value = record.get(field, "")
            if not isinstance(value, str):
                raise ValueError(
                    f"{field} for business contact {index} must be text."
                )
            contact[field] = value.strip()
        normalized.append(contact)

    path.write_text(
        json.dumps({"contacts": normalized}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
