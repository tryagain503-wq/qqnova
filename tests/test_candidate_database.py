import sys
from types import SimpleNamespace

import candidate_database


def test_get_sheet_uses_sheet_id_when_configured(monkeypatch):
    worksheet = object()

    class FakeCredentials:
        @staticmethod
        def from_service_account_info(info, scopes):
            assert info == {"type": "service_account"}
            assert scopes == candidate_database.SCOPES
            return object()

    class FakeClient:
        def open_by_key(self, sheet_id):
            assert sheet_id == "private-sheet-id"
            return type("Spreadsheet", (), {"sheet1": worksheet})()

        def open(self, sheet_name):
            raise AssertionError("Should use the sheet ID when one is configured")

    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_JSON", '{"type":"service_account"}')
    monkeypatch.setenv("GOOGLE_SHEET_ID", "private-sheet-id")
    monkeypatch.setitem(sys.modules, "streamlit", SimpleNamespace(secrets={}))
    monkeypatch.setattr(candidate_database, "Credentials", FakeCredentials)
    monkeypatch.setattr(candidate_database.gspread, "authorize", lambda credentials: FakeClient())

    assert candidate_database.get_sheet() is worksheet
