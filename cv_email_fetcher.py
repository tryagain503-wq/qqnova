import os
import base64
import re
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
]


def get_gmail_service(credentials_file=None, token_file=None):
    credentials_file = credentials_file or os.getenv("GMAIL_CREDENTIALS_FILE", "credentials.json")
    token_file = token_file or os.getenv("GMAIL_TOKEN_FILE", "token.json")
    creds = None
    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_file, "w", encoding="utf-8") as handle:
            handle.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def fetch_cv_messages(max_results=50, query=None):
    service = get_gmail_service()
    query = query or "has:attachment (filename:pdf OR filename:docx)"
    response = service.users().messages().list(
        userId="me", q=query, maxResults=max_results
    ).execute()
    return response.get("messages", [])


def download_cv_attachments(output_dir="downloads", max_results=50, query=None):
    service = get_gmail_service()
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    saved = []

    for message_ref in fetch_cv_messages(max_results=max_results, query=query):
        message = service.users().messages().get(
            userId="me", id=message_ref["id"], format="full"
        ).execute()

        sender = ""
        for header in message["payload"].get("headers", []):
            if header["name"].lower() == "from":
                sender = header["value"]

        for part in walk_parts(message["payload"]):
            filename = part.get("filename", "")
            if not filename or not filename.lower().endswith((".pdf", ".docx")):
                continue
            body = part.get("body", {})
            attachment_id = body.get("attachmentId")
            if not attachment_id:
                continue
            attachment = service.users().messages().attachments().get(
                userId="me", messageId=message_ref["id"], id=attachment_id
            ).execute()
            data = base64.urlsafe_b64decode(attachment["data"])
            safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename)
            path = output / f"{message_ref['id']}_{safe_name}"
            path.write_bytes(data)
            saved.append({"message_id": message_ref["id"], "sender": sender, "path": str(path)})
    return saved


def walk_parts(payload):
    yield payload
    for part in payload.get("parts", []):
        yield from walk_parts(part)
