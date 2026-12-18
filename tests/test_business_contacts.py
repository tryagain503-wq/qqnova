import json

import pytest

from business_contacts import load_business_contacts, save_business_contacts


def test_loads_local_business_contacts(tmp_path):
    contacts_path = tmp_path / "business_contacts.json"
    contacts_path.write_text(
        json.dumps({
            "contacts": [{
                "company": "Example Vendor",
                "category": "Office supplies",
                "relationship": "Research lead",
                "source_document": "vendor-list.xlsx",
                "phone": "09-123456789",
            }]
        }),
        encoding="utf-8",
    )

    contacts = load_business_contacts(contacts_path)

    assert contacts == [{
        "company": "Example Vendor",
        "category": "Office supplies",
        "relationship": "Research lead",
        "source_document": "vendor-list.xlsx",
        "contact_name": "",
        "role": "",
        "phone": "09-123456789",
        "email": "",
        "address": "",
        "source_url": "",
        "notes": "",
    }]


def test_missing_contacts_file_returns_empty_list(tmp_path):
    assert load_business_contacts(tmp_path / "missing.json") == []


def test_rejects_contacts_without_source_or_company(tmp_path):
    contacts_path = tmp_path / "business_contacts.json"
    contacts_path.write_text(
        json.dumps({"contacts": [{"company": "", "category": "Office supplies"}]}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="company, relationship, source_document"):
        load_business_contacts(contacts_path)


def test_saves_manual_business_contact(tmp_path):
    contacts_path = tmp_path / "business_contacts.json"

    save_business_contacts(contacts_path, [{
        "company": "Manual Vendor",
        "category": "Electrical",
        "relationship": "Manual entry",
        "source_document": "Manual entry",
        "contact_name": "U Test",
        "phone": "09-123456",
        "email": "test@example.com",
        "address": "Yangon",
    }])

    contacts = load_business_contacts(contacts_path)

    assert contacts[0]["company"] == "Manual Vendor"
    assert contacts[0]["phone"] == "09-123456"
    assert contacts[0]["address"] == "Yangon"
