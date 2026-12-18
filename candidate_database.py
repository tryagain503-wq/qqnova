import os
import re
import json
from google.oauth2.service_account import Credentials
import gspread

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
]

HEADERS = [
    "candidate_id", "name", "email", "phone", "education", "experience",
    "skills", "status", "source_message_id", "cv_path", "created_at", "review_note",
    "source_platform", "source_url", "consent_confirmed_at", "consent_confirmed_by",
]


def get_sheet():
    try:
        import streamlit as st
        secrets = st.secrets
    except Exception:
        secrets = {}

    credentials_file = os.getenv(
        "GOOGLE_SERVICE_ACCOUNT_FILE",
        secrets.get("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json"),
    )
    sheet_name = os.getenv(
        "GOOGLE_SHEET_NAME",
        secrets.get("GOOGLE_SHEET_NAME", "Marathon Myanmar CV Database"),
    )
    sheet_id = os.getenv("GOOGLE_SHEET_ID")
    if sheet_id is None:
        sheet_id = secrets.get("GOOGLE_SHEET_ID")
    credentials_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
    if credentials_json is None:
        credentials_json = secrets.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if credentials_json:
        if not isinstance(credentials_json, dict):
            credentials_json = json.loads(credentials_json)
        credentials = Credentials.from_service_account_info(
            credentials_json,
            scopes=SCOPES,
        )
    else:
        credentials = Credentials.from_service_account_file(credentials_file, scopes=SCOPES)
    client = gspread.authorize(credentials)
    if sheet_id:
        return client.open_by_key(sheet_id).sheet1
    return client.open(sheet_name).sheet1


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def ensure_headers(sheet):
    if not sheet.row_values(1):
        sheet.append_row(HEADERS)
        return

    headers = sheet.row_values(1)
    missing = [header for header in HEADERS if header not in headers]
    if missing:
        sheet.add_cols(len(missing))
        for header in missing:
            column = len(headers) + 1
            sheet.update_cell(1, column, header)
            headers.append(header)


def save_candidate(candidate):
    sheet = get_sheet()
    ensure_headers(sheet)
    records = sheet.get_all_records()
    email_key = normalize(candidate.get("email", ""))
    phone_key = normalize(candidate.get("phone", ""))

    for index, record in enumerate(records, start=2):
        duplicate = bool(email_key and email_key == normalize(record.get("email", "")))
        duplicate = duplicate or bool(phone_key and phone_key == normalize(record.get("phone", "")))
        if duplicate:
            for field in (
                "cv_path", "source_platform", "source_url",
                "consent_confirmed_at", "consent_confirmed_by",
            ):
                if candidate.get(field):
                    sheet.update_cell(index, HEADERS.index(field) + 1, candidate[field])
            return normalize(record.get("candidate_id", "")), True

    candidate_id = f"CAND-{len(records) + 1:05d}"
    row = [
        candidate_id,
        candidate.get("name", ""),
        candidate.get("email", ""),
        candidate.get("phone", ""),
        candidate.get("education", ""),
        candidate.get("experience", ""),
        candidate.get("skills", ""),
        candidate.get("status", "NEW"),
        candidate.get("source_message_id", ""),
        candidate.get("cv_path", ""),
        candidate.get("created_at", ""),
        candidate.get("review_note", ""),
        candidate.get("source_platform", ""),
        candidate.get("source_url", ""),
        candidate.get("consent_confirmed_at", ""),
        candidate.get("consent_confirmed_by", ""),
    ]
    sheet.append_row(row)
    return candidate_id, False
