import base64
import json
from pathlib import Path

import pandas as pd
from docx import Document
from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[1] / "local_hr_app.py"


def create_minimal_pdf():
    content = b"BT /F1 14 Tf 20 100 Td (Electrical plan preview) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n"
        + content
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    document = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(document))
        document.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref_offset = len(document)
    document.extend(f"xref\n0 {len(offsets)}\n".encode())
    document.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        document.extend(f"{offset:010d} 00000 n \n".encode())
    document.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(document)


def create_dashboard_data_root(root):
    root.mkdir(parents=True)
    (root / "CV").mkdir()
    recruitment = root / "04_Recruitment"
    (recruitment / "JD_JR_All_Positions").mkdir(parents=True)
    employee_dir = root / "02_Employee_Data"
    employee_dir.mkdir()
    employee_columns = [
        "Employee ID",
        "Employee Name",
        "Myanmar Name",
        "Status",
        "Designation",
        "Department",
        "Branch / Location",
        "Joined Date",
        "Exit Date",
        "Personal Phone",
        "CSV phone",
        "NRC No.",
        "Manpower Department",
        "Manpower Designation",
        "CSV department",
        "CSV position",
        "New Joiner Position",
        "New Joiner Department",
        "Work Email",
    ]
    pd.DataFrame([{
        "Employee ID": "MM-0001",
        "Employee Name": "Okkar Phyo",
        "Myanmar Name": "ဥက္ကာဖြိုး",
        "Status": "Active",
        "Designation": "CEO",
        "Department": "HQ",
        "Branch / Location": "Yangon HQ",
        "Joined Date": "2016-03-01",
        "Exit Date": None,
        "Personal Phone": "09-123456789",
        "NRC No.": "12/ABC(N)123456",
        "Work Email": "okkarphyo@marathonmyanmar.com",
    }], columns=employee_columns).to_excel(
        employee_dir / "ManpowerList-MasterData-ZHTE-MERGED-FINAL.xlsx",
        sheet_name="Employment Master",
        index=False,
    )

    vacancy_document = Document()
    vacancy_table = vacancy_document.add_table(rows=1, cols=3)
    for cell, value in zip(vacancy_table.rows[0].cells, ["Department", "Position", "Open posts"]):
        cell.text = value
    vacancy_document.save(
        recruitment / "Marathon - All Position JD JR Master - ZMH - Finance Manager Updated.docx"
    )
    (recruitment / "interview_pass_list.json").write_text(
        '{"candidates": []}',
        encoding="utf-8",
    )
    (recruitment / "data.csv").write_text(
        "Full Name,Position,Public Post Excerpt,HR Review Status,CV or Public Link,"
        "Source Platform,Applied or Found Date,HR Notes,Source Record ID\n"
        "Public Only Candidate,Recruiter,,,https://example.test,Public,2026-01-01,,public-1\n",
        encoding="utf-8",
    )
    contacts_dir = root / "12_Admin_Facilities"
    contacts_dir.mkdir()
    (contacts_dir / "business_contacts.json").write_text(
        '{"contacts":[{"company":"Test Vendor","category":"Office supplies",'
        '"relationship":"Research lead","source_document":"test.xlsx",'
        '"contact_name":"Test Contact","role":"Sales","phone":"09-123456789",'
        '"email":"","address":"Test address","source_url":"https://example.test",'
        '"notes":"Synthetic test record"}]}',
        encoding="utf-8",
    )
    electrical_plans_dir = contacts_dir / "Office_Electrical_Plans"
    electrical_plans_dir.mkdir()
    (electrical_plans_dir / "01 GF 3.8.26.dwg").write_bytes(b"synthetic DWG test data")


def test_overview_shows_employee_id_name_position_department_nrc_and_phone(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    create_dashboard_data_root(data_root)
    monkeypatch.setenv("MARATHON_MYANMAR_ROOT", str(data_root))

    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    employees_tab = next(tab for tab in app.tabs if tab.label == "Employees")
    employee_table = employees_tab.dataframe[0]

    employee_text = employee_table.value.to_string()
    assert "MM-0001" in employee_text
    assert "Okkar Phyo" in employee_text
    assert "CEO" in employee_text
    assert "HQ" in employee_text
    assert "12/ABC(N)123456" in employee_text
    assert "09-123456789" in employee_text
    assert employees_tab.metric[0].value == "1"
    assert not app.exception


def test_candidate_applications_only_show_tally_submissions(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    create_dashboard_data_root(data_root)
    monkeypatch.setenv("MARATHON_MYANMAR_ROOT", str(data_root))

    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    applications_tab = next(tab for tab in app.tabs if tab.label == "Candidate Applications")
    public_tab = next(tab for tab in app.tabs if tab.label == "Public CV Search")
    contacts_tab = next(tab for tab in app.tabs if tab.label == "Admin Contacts")

    assert applications_tab.info
    assert "Tally CSV" in applications_tab.info[0].value
    assert not applications_tab.dataframe
    assert not applications_tab.metric
    assert "Public Only Candidate" in public_tab.dataframe[0].value.to_string()
    assert "Test Vendor" in contacts_tab.dataframe[0].value.to_string()

    applications_tab.file_uploader(key="tally-submissions-upload").set_value(
        ("tally-export.csv", b"Candidate,Position\nQA Candidate,Recruiter\n", "text/csv")
    )
    app.run(timeout=30)

    applications_tab = next(tab for tab in app.tabs if tab.label == "Candidate Applications")
    public_tab = next(tab for tab in app.tabs if tab.label == "Public CV Search")
    tally_rows = applications_tab.dataframe[0].value.to_string()

    assert any(
        metric.label == "Tally CV submissions" and metric.value == "1"
        for metric in applications_tab.metric
    )
    assert "QA Candidate" in tally_rows
    assert "Public Only Candidate" not in tally_rows
    assert "Public Only Candidate" in public_tab.dataframe[0].value.to_string()


def test_admin_contacts_can_be_added_manually(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    create_dashboard_data_root(data_root)
    monkeypatch.setenv("MARATHON_MYANMAR_ROOT", str(data_root))

    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    app.text_input(key="manual-business-company").set_value("Manual Electric Co")
    app.text_input(key="manual-business-category").set_value("Electrician")
    app.text_input(key="manual-business-phone").set_value("09-987654321")
    app.button(key="manual-business-contact-save").click().run()

    contacts_file = data_root / "12_Admin_Facilities" / "business_contacts.json"
    import json
    saved = json.loads(contacts_file.read_text(encoding="utf-8"))["contacts"]

    assert any(
        contact["company"] == "Manual Electric Co"
        and contact["phone"] == "09-987654321"
        for contact in saved
    )
    assert not app.exception


def test_car_drivers_tab_replaces_employee_match_and_saves_locally(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    create_dashboard_data_root(data_root)
    monkeypatch.setenv("MARATHON_MYANMAR_ROOT", str(data_root))

    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    driver_tab = next(tab for tab in app.tabs if tab.label == "Car Drivers")
    assert not any(tab.label == "Employee Match" for tab in app.tabs)
    assert any("Driver စာရင်းမရှိသေးပါ" in element.value for element in driver_tab.info)

    app.text_input(key="car-driver-name-0").set_value("Test Driver")
    app.text_input(key="car-driver-phone-0").set_value("09-123456789")
    app.button(
        key="FormSubmitter:car-driver-details-form-Save driver information"
    ).click().run()

    directory_path = data_root / "12_Admin_Facilities" / "car_driver_directory.json"
    saved_data = json.loads(directory_path.read_text(encoding="utf-8"))
    assert saved_data["drivers"][0]["name"] == "Test Driver"
    assert saved_data["drivers"][0]["phone"] == "09-123456789"
    driver_tab = next(tab for tab in app.tabs if tab.label == "Car Drivers")
    assert "Test Driver" in driver_tab.dataframe[0].value.to_string()


def test_electrical_plans_tab_lists_and_downloads_local_dwg(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    create_dashboard_data_root(data_root)
    monkeypatch.setenv("MARATHON_MYANMAR_ROOT", str(data_root))

    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    plans_tab = next(tab for tab in app.tabs if tab.label == "Electrical Plans")

    assert "Ground Floor" in plans_tab.dataframe[0].value.to_string()
    assert "01 GF 3.8.26.dwg" in plans_tab.dataframe[0].value.to_string()
    download_button = next(
        button
        for button in app.get("download_button")
        if button.key == "electrical-plan-download-0"
    )
    assert download_button.label == "Download DWG: 01 GF 3.8.26.dwg"


def test_electrical_plan_pdf_preview_upload_is_saved_and_shown(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    create_dashboard_data_root(data_root)
    monkeypatch.setenv("MARATHON_MYANMAR_ROOT", str(data_root))

    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    app.file_uploader(key="electrical-plan-preview-upload").set_value(
        (
            "ground-floor.pdf",
            create_minimal_pdf(),
            "application/pdf",
        )
    )
    app.button(
        key="FormSubmitter:electrical-plan-preview-form-Save and show preview"
    ).click().run()

    preview_path = (
        data_root
        / "12_Admin_Facilities"
        / "Office_Electrical_Plans"
        / "01 GF 3.8.26.pdf"
    )
    assert preview_path.is_file()
    assert not app.exception
    assert app.get("image")


def test_electrical_plan_png_preview_upload_is_saved_and_shown(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    create_dashboard_data_root(data_root)
    monkeypatch.setenv("MARATHON_MYANMAR_ROOT", str(data_root))

    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    app.file_uploader(key="electrical-plan-preview-upload").set_value(
        (
            "ground-floor.png",
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADUlEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
            ),
            "image/png",
        )
    )
    app.button(
        key="FormSubmitter:electrical-plan-preview-form-Save and show preview"
    ).click().run()

    preview_path = (
        data_root
        / "12_Admin_Facilities"
        / "Office_Electrical_Plans"
        / "01 GF 3.8.26.png"
    )
    assert preview_path.is_file()
    assert not app.exception
    assert app.get("image")


def test_mkt_single_line_replaces_unverified_summary(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    create_dashboard_data_root(data_root)
    plans_dir = (
        data_root
        / "12_Admin_Facilities"
        / "Office_Electrical_Plans"
    )
    (plans_dir / "Executive Summary.pdf").write_bytes(create_minimal_pdf())
    (plans_dir / "MKT Single Line.dwg").write_bytes(b"synthetic DWG drawing")
    monkeypatch.setenv("MARATHON_MYANMAR_ROOT", str(data_root))

    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    plans_tab = next(tab for tab in app.tabs if tab.label == "Electrical Plans")

    assert any(
        button.key == "mkt-single-line-dwg-download"
        for button in app.get("download_button")
    )
    assert not any(
        button.key == "electrical-plan-executive-summary-download"
        for button in app.get("download_button")
    )
    assert any("MKT Single Line DWG preview မရှိသေးပါ" in item.value for item in plans_tab.info)
    assert not app.exception


def test_floor_plan_dashboard_shows_corrected_plan_and_original_download(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    create_dashboard_data_root(data_root)
    plans_dir = data_root / "12_Admin_Facilities" / "Office_Electrical_Plans"
    (plans_dir / "Mya_Kan_Thar_Master_Floor_Plan_A0_Room_Areas_Estimated.pdf").write_bytes(
        create_minimal_pdf()
    )
    (plans_dir / "Mya_Kan_Thar_Master_Floor_Plan_Meeting_Room_Corrected.pdf").write_bytes(
        create_minimal_pdf()
    )
    (plans_dir / "Mya_Kan_Thar_Master_Floor_Plan_Meeting_Room_Corrected.png").write_bytes(
        base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADUlEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
        )
    )
    monkeypatch.setenv("MARATHON_MYANMAR_ROOT", str(data_root))

    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    floor_plan_tab = next(tab for tab in app.tabs if tab.label == "Floor Plan Dashboard")

    assert floor_plan_tab.get("image")
    assert not floor_plan_tab.warning
    assert not any("Meeting Room label ကို Reception" in item.value for item in floor_plan_tab.caption)
    assert any(
        button.key == "original-floor-plan-pdf-download"
        for button in app.get("download_button")
    )
    room_filter = next(
        widget
        for widget in app.get("selectbox")
        if widget.key == "floor-plan-room-filter"
    )
    room_filter.select("Meeting Room").run()
    floor_plan_tab = next(tab for tab in app.tabs if tab.label == "Floor Plan Dashboard")
    assert len(floor_plan_tab.get("image")) == 2
    assert not app.exception
