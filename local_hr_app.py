"""Local-only HR CV dashboard for the Marathon Myanmar Dropbox folders."""

import os
import re
import unicodedata
import hashlib
from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path

import pandas as pd
import pypdfium2 as pdfium
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.oxml.ns import qn

from cv_parser import parse_candidate
from business_contacts import load_business_contacts, save_business_contacts
from car_driver_directory import load_car_drivers, save_car_drivers
from candidate_consent import confirm_candidate, get_confirmation
from linkedin_daily_sourcing import (
    approve_daily_item,
    create_daily_queue,
    load_queue,
    log_manual_action,
)
from linkedin_group_invites import (
    approve_member_invite,
    create_daily_member_queue,
    load_queue as load_member_invite_queue,
    log_member_invite_action,
)
from linkedin_sourcing_agent import build_connection_note, build_linkedin_people_search_url
from linkedin_post_approval import approve_request, create_request, latest_request, mark_posted
from interview_pass import build_interview_pass_rows, load_interview_pass_list
from sourcing_sources import load_sourcing_sources


ROOT = Path(os.environ["MARATHON_MYANMAR_ROOT"]) if os.environ.get("MARATHON_MYANMAR_ROOT") else None
TALLY_FORM_URL = "https://tally.so/r/LDWAN1"
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".rtf", ".jpg", ".jpeg", ".png"}
NAME_TITLES = {"mg", "ma", "u", "daw", "ko", "mr", "mrs", "ms", "miss", "dr"}
MANUAL_CV_NAME_OVERRIDES = {
    "CV/20261118 - U Si Thu Phyo - CV.pdf": "Mg Nyi Lwin Moe",
    "CV/Programs & Partnership Manager.pdf": "Thu Zar Aung",
    "CV/Sale and Admin/May Lwin Thwe.png": "May Lwin Thew",
}
EMPLOYEE_COLUMNS = [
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
FLOOR_PLAN_REFERENCE_SIZE = (3371, 2384)
FLOOR_PLAN_ROOM_CENTERS = {
    "Meeting Room": (360, 530),
    "Reception": (480, 780),
    "Board Room": (418, 1220),
    "M-Kitchen": (805, 1051),
    "Office Car Location": (1145, 1140),
    "Finance Room": (402, 1385),
    "Main Server & Ko Myo Room": (1035, 1348),
    "Kitchen": (857, 1380),
    "Products Loading & Unloading Location": (1155, 1405),
    "Admin Warehouse": (844, 1515),
    "Warehouse": (280, 1635),
    "Government Room": (633, 1896),
    "Zabu Aye Room": (850, 1948),
    "HR & Admin Room": (1143, 1908),
    "Management Lunch Area": (2265, 333),
    "Prayer Room": (2112, 715),
    "M-Trading": (2426, 657),
    "BODs Room": (2125, 909),
    "CEO Room": (2690, 883),
    "BD Room": (2455, 1048),
    "Shwe Zay": (2136, 1725),
    "M-Trading Oil": (2450, 1710),
    "Finance": (2465, 1878),
    "M-Teach": (2100, 1998),
}
FLOOR_PLAN_ACCESS_POINTS = (
    ("AP-01", "Reception"),
    ("AP-02", "Board Room"),
    ("AP-03", "Finance Room"),
    ("AP-04", "M-Kitchen"),
    ("AP-05", "Government Room"),
    ("AP-06", "HR & Admin Room"),
    ("AP-07", "M-Trading"),
    ("AP-08", "BODs Room"),
    ("AP-09", "CEO Room"),
    ("AP-10", "BD Room"),
    ("AP-11", "Finance"),
)


def source_signature(sources):
    """Return a cheap fingerprint for files that can change the dashboard."""
    entries = []
    for source in sources:
        if source.is_dir():
            paths = sorted(path for path in source.rglob("*") if path.is_file())
        elif source.is_file():
            paths = [source]
        else:
            paths = []
        for path in paths:
            try:
                stat = path.stat()
            except OSError:
                continue
            entries.append((str(path), stat.st_size, stat.st_mtime_ns))
    return hash(tuple(entries))


def display_pdf_preview(pdf_data, document_label, max_pages=20, max_dimension=1600):
    try:
        document = pdfium.PdfDocument(pdf_data)
    except pdfium.PdfiumError as exc:
        st.error(f"PDF preview ဖတ်မရပါ: {exc}")
        return

    try:
        page_count = len(document)
        if page_count == 0:
            st.info("PDF ထဲတွင် ပြရန်စာမျက်နှာမရှိပါ။")
            return

        for page_index in range(min(page_count, max_pages)):
            page = None
            bitmap = None
            try:
                page = document[page_index]
                page_width, page_height = page.get_size()
                scale = min(1.0, max_dimension / max(page_width, page_height))
                bitmap = page.render(scale=scale)
                preview_image = bitmap.to_pil()
            except pdfium.PdfiumError as exc:
                st.error(f"PDF page {page_index + 1} ကို render မလုပ်နိုင်ပါ: {exc}")
                return
            finally:
                if bitmap is not None:
                    bitmap.close()
                if page is not None:
                    page.close()

            st.image(
                preview_image,
                caption=f"{document_label} · page {page_index + 1} of {page_count}",
                width="stretch",
            )

        if page_count > max_pages:
            st.warning(
                f"Preview တွင် ပထမ {max_pages} စာမျက်နှာသာပြထားပါတယ်။ "
                "ကျန်စာမျက်နှာများအတွက် PDF အပြည့်အစုံကို download လုပ်ပါ။"
            )
    finally:
        document.close()


def crop_floor_plan_room(image_path, room_name, crop_size=(520, 420)):
    reference_x, reference_y = FLOOR_PLAN_ROOM_CENTERS[room_name]
    reference_width, reference_height = FLOOR_PLAN_REFERENCE_SIZE
    if isinstance(image_path, Image.Image):
        plan = image_path
        center_x = round(reference_x * plan.width / reference_width)
        center_y = round(reference_y * plan.height / reference_height)
        crop_width = min(crop_size[0], plan.width)
        crop_height = min(crop_size[1], plan.height)
        left = max(0, min(plan.width - crop_width, center_x - crop_width // 2))
        top = max(0, min(plan.height - crop_height, center_y - crop_height // 2))
        return plan.crop((left, top, left + crop_width, top + crop_height))

    with Image.open(image_path) as plan:
        center_x = round(reference_x * plan.width / reference_width)
        center_y = round(reference_y * plan.height / reference_height)
        crop_width = min(crop_size[0], plan.width)
        crop_height = min(crop_size[1], plan.height)
        left = max(0, min(plan.width - crop_width, center_x - crop_width // 2))
        top = max(0, min(plan.height - crop_height, center_y - crop_height // 2))
        return plan.crop((left, top, left + crop_width, top + crop_height))


def annotate_floor_plan_access_points(image_path):
    """Return a copy of the floor plan with the 11 AP locations labelled."""
    reference_width, reference_height = FLOOR_PLAN_REFERENCE_SIZE
    with Image.open(image_path) as plan:
        annotated = plan.convert("RGB")
        draw = ImageDraw.Draw(annotated)
        scale = min(annotated.width / reference_width, annotated.height / reference_height)
        radius = max(12, round(24 * scale))
        label_size = max(14, round(28 * scale))
        try:
            font = ImageFont.truetype("arial.ttf", label_size)
        except OSError:
            font = ImageFont.load_default()

        for ap_name, room_name in FLOOR_PLAN_ACCESS_POINTS:
            reference_x, reference_y = FLOOR_PLAN_ROOM_CENTERS[room_name]
            center_x = round(reference_x * annotated.width / reference_width)
            center_y = round(reference_y * annotated.height / reference_height)
            draw.ellipse(
                (
                    center_x - radius,
                    center_y - radius,
                    center_x + radius,
                    center_y + radius,
                ),
                fill="#d92d20",
                outline="#ffffff",
                width=max(2, round(4 * scale)),
            )
            bbox = draw.textbbox((0, 0), ap_name, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            label_left = center_x - text_width // 2
            label_top = center_y - radius - text_height - max(8, round(10 * scale))
            padding = max(4, round(7 * scale))
            draw.rounded_rectangle(
                (
                    label_left - padding,
                    label_top - padding,
                    label_left + text_width + padding,
                    label_top + text_height + padding,
                ),
                radius=max(3, round(5 * scale)),
                fill="#fff7ed",
                outline="#d92d20",
                width=max(1, round(2 * scale)),
            )
            draw.text((label_left, label_top), ap_name, fill="#991b1b", font=font)
        return annotated


def normalize_name(value):
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    words = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    while words and words[0].rstrip(".") in NAME_TITLES:
        words.pop(0)
    while words and words[-1] in {"cv", "resume"}:
        words.pop()
    return "".join(words)


def clean_candidate_name(value):
    text = unicodedata.normalize("NFKC", str(value or "")).strip()
    text = re.split(r"(?i)\b(?:objective|professional summary|profile|curriculum vitae|resume)\b", text, maxsplit=1)[0]
    text = re.split(r"(?i)\b(?:phone|mobile|email|address)\b", text, maxsplit=1)[0]
    text = re.split(r"@", text, maxsplit=1)[0]
    if len(text) > 60 or sum(character.isdigit() for character in text) > 2:
        return ""
    text = re.sub(r"[^A-Za-z\u1000-\u109f\u102a\s'-]", " ", text)
    text = " ".join(text.split()).strip(" -'")
    if len(text.split()) > 6 or normalize_name(text) in {"", "professionalsummary", "curriculumvitae"}:
        return ""
    return text


def candidate_name_from_filename(path):
    value = path.stem
    value = re.sub(r"^\d{8}\s*[-_ ]*", "", value)
    value = re.sub(r"(?i)^cv[_ -]*form[_ -]*", "", value)
    value = re.sub(r"(?i)[_ -]*cv(?:[_ -].*)?$", "", value)
    value = re.sub(r"(?i)[_ -]*resume(?:[_ -].*)?$", "", value)
    value = re.sub(
        r"(?i)[_ -]+(?:sale and admin|sales admin|procurement manager|assistant manager|cashier|executive secretary|driver)$",
        "",
        value,
    )
    if re.match(r"(?i)^(?:viber|screenshot|img|image|photo)[_ -]*", value):
        return ""
    return clean_candidate_name(value.replace("_", " "))


def _is_blank(value):
    if value is None or pd.isna(value):
        return True
    return str(value).strip().casefold() in {"", "-", "—", "n/a", "na", "none", "null"}


def load_employee_roster(path):
    # Read the consolidated Employment Master and retain the fields used in the dashboard.
    frame = pd.read_excel(
        path,
        sheet_name="Employment Master",
        header=0,
        usecols=EMPLOYEE_COLUMNS,
        engine="openpyxl",
    )

    def value(row, *names):
        for name in names:
            if name in frame.columns and not _is_blank(row[name]):
                return str(row[name]).strip()
        return ""

    employees = []
    for _, row in frame.iterrows():
        name = value(row, "Employee Name")
        myanmar_name = value(row, "Myanmar Name")
        if not name and not myanmar_name:
            continue
        employees.append({
            "employee_id": value(row, "Employee ID"),
            "name": name,
            "myanmar_name": myanmar_name,
            "status": value(row, "Status"),
            "designation": value(
                row,
                "Designation",
                "Manpower Designation",
                "New Joiner Position",
                "CSV position",
            ),
            "department": value(
                row,
                "Department",
                "Manpower Department",
                "New Joiner Department",
                "CSV department",
            ),
            "location": value(row, "Branch / Location"),
            "joined_date": row["Joined Date"] if "Joined Date" in frame.columns else None,
            "exit_date": row["Exit Date"] if "Exit Date" in frame.columns else None,
            "nrc": value(row, "NRC No."),
            "phone": value(row, "Personal Phone", "CSV phone"),
            "work_email": value(row, "Work Email"),
        })
    return employees


def load_public_intake_data(recruitment_csv, tracking_cv_file):
    """Load public/intake records into one filterable, review-only table."""
    rows = []
    errors = []

    def text_frame(frame):
        # Convert to object before replacing blanks so pandas does not warn about
        # inserting strings into numeric columns.
        return frame.astype(object).where(pd.notna(frame), "")

    if recruitment_csv.is_file():
        try:
            frame = text_frame(pd.read_csv(recruitment_csv, encoding="utf-8-sig"))
            for _, source in frame.iterrows():
                rows.append({
                    "name": str(source.get("Full Name", "")).strip(),
                    "position": str(source.get("Position", "")).strip(),
                    "experience_skills": str(source.get("Public Post Excerpt", "")).strip(),
                    "education": "",
                    "location": "",
                    "status": str(source.get("HR Review Status", "")).strip(),
                    "public_link": str(source.get("CV or Public Link", "")).strip(),
                    "source": str(source.get("Source Platform", "")).strip(),
                    "post_date": str(source.get("Applied or Found Date", "")).strip(),
                    "review_status": str(source.get("HR Review Status", "")).strip(),
                    "contact_status": "",
                    "notes": str(source.get("HR Notes", "")).strip(),
                    "record_id": str(source.get("Source Record ID", "")).strip(),
                })
        except Exception as exc:
            errors.append((recruitment_csv.name, type(exc).__name__))

    if tracking_cv_file.is_file():
        try:
            frame = text_frame(pd.read_excel(tracking_cv_file, sheet_name="Cashier Candidates", engine="openpyxl"))
            for _, source in frame.iterrows():
                rows.append({
                    "name": str(source.get("Candidate Name", "")).strip(),
                    "position": "Cashier",
                    "experience_skills": str(source.get("Experience / Skills", "")).strip(),
                    "education": "",
                    "location": str(source.get("Location (as stated)", "")).strip(),
                    "status": str(source.get("Job-seeking confirmed?", "")).strip(),
                    "public_link": str(source.get("CV Link", "")).strip(),
                    "source": "Cashier tracking CV",
                    "post_date": "",
                    "review_status": str(source.get("Job-seeking confirmed?", "")).strip(),
                    "contact_status": str(source.get("Contacted?", "")).strip(),
                    "notes": str(source.get("Notes", "")).strip(),
                    "record_id": "",
                })
        except Exception as exc:
            errors.append((tracking_cv_file.name, type(exc).__name__))

    cleaned = []
    seen = set()
    for row in rows:
        if not any(row[field] for field in ("name", "public_link", "notes")):
            continue
        key = (normalize_name(row["name"]), row["position"].casefold(), row["public_link"], row["source"])
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(row)
    return cleaned, errors


def employee_record_key(employee):
    if employee["employee_id"]:
        return ("id", employee["employee_id"].casefold())
    return (
        normalize_name(employee["name"]),
        normalize_name(employee["designation"]),
        normalize_name(employee["department"]),
        str(employee["joined_date"] or ""),
    )


def match_employee(candidate_names, employee_index, position=""):
    matches = []
    for candidate_name in candidate_names:
        key = normalize_name(candidate_name)
        if key:
            matches.extend(employee_index.get(key, []))
    unique_matches = {}
    for employee in matches:
        unique_matches.setdefault(employee_record_key(employee), employee)
    matches = list(unique_matches.values())
    if len(matches) == 1:
        employee = matches[0]
        return "Matched by name", employee
    if len(matches) > 1:
        wanted_role = role_key(position)
        role_matches = [
            row for row in matches
            if role_key(row["designation"])
            and wanted_role
            and (
                role_key(row["designation"]) == wanted_role
                or wanted_role.startswith(role_key(row["designation"]))
            )
        ]
        if len(role_matches) == 1:
            return "Review needed · duplicate name; role suggests this record", role_matches[0]
        return "Review needed · duplicate employee name", matches
    return "No Master File match", None


def scan_cv_folders(roots, employee_rows):
    employee_index = {}
    for employee in employee_rows:
        for employee_name in (employee["name"], employee["myanmar_name"]):
            key = normalize_name(employee_name)
            if key:
                bucket = employee_index.setdefault(key, [])
                if all(employee_record_key(row) != employee_record_key(employee) for row in bucket):
                    bucket.append(employee)

    candidates = []
    unsupported = []
    errors = []
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                unsupported.append(path)
                continue

            parsed = {}
            if path.suffix.lower() in {".pdf", ".docx", ".rtf"}:
                try:
                    parsed = parse_candidate(path)
                except Exception as exc:  # Keep a damaged file visible for manual follow-up.
                    errors.append((path, type(exc).__name__))

            relative = path.relative_to(ROOT).as_posix()
            manual_name = MANUAL_CV_NAME_OVERRIDES.get(relative)
            filename_name = candidate_name_from_filename(path)
            parsed_name = clean_candidate_name(parsed.get("name", ""))
            if manual_name:
                name = manual_name
                name_source = "Manually checked against CV"
                name_options = [manual_name]
            else:
                name = parsed_name or filename_name or "Name needs manual review"
                name_source = "CV text" if parsed_name else ("Filename only" if filename_name else "Name needs manual review")
                name_options = list(dict.fromkeys(
                    candidate_name for candidate_name in (name, filename_name) if candidate_name
                ))

            relative_to_root = path.relative_to(root)
            position = (
                relative_to_root.parts[0]
                if len(relative_to_root.parts) > 1
                else f"Unsorted ({root.name})"
            )
            employee_state, employee = match_employee(name_options, employee_index, position)
            candidates.append({
                "name": name,
                "name_source": name_source,
                "position": position,
                "email": parsed.get("email", ""),
                "phone": parsed.get("phone", ""),
                "education": parsed.get("education", ""),
                "experience": parsed.get("experience", ""),
                "skills": parsed.get("skills", ""),
                "employee_state": employee_state,
                "employee": employee,
                "cv_path": path,
            })
    return candidates, unsupported, errors


def role_key(value):
    words = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", str(value or "")).casefold())
    if words[:2] == ["shwe", "zay"]:
        words = words[2:]
    aliases = {"and": "", "junior": "jr", "sale": "sales"}
    return "".join(aliases.get(word, word) for word in words)


def find_jd_file(position, jd_files):
    target = role_key(position)
    matches = [path for path in jd_files if role_key(path.stem) == target]
    return matches[0] if len(matches) == 1 else None


def extract_cell_images(document, cell):
    images = []
    for blip in cell._tc.xpath(".//a:blip"):
        relation_id = blip.get(qn("r:embed"))
        part = document.part.related_parts.get(relation_id)
        if part and part.content_type.startswith("image/"):
            images.append(part.blob)
    return images


def load_recruitment_dashboard(path):
    document = Document(path)
    paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    prepared = next((re.search(r"Prepared date:\s*(.+)", line, re.I).group(1) for line in paragraphs if re.search(r"Prepared date:\s*(.+)", line, re.I)), "")
    declared = next((int(match.group(1)) for line in paragraphs if (match := re.search(r"Total current vacant posts:\s*(\d+)", line, re.I))), None)

    vacancies = []
    for row in document.tables[0].rows[1:]:
        cells = [cell.text.strip() for cell in row.cells]
        if len(cells) >= 3 and cells[1]:
            try:
                posts = int(cells[2])
            except ValueError:
                continue
            vacancies.append({"Department": cells[0], "Position": cells[1], "Open posts": posts})

    qr_positions = []
    if len(document.tables) > 1:
        for row in document.tables[1].rows[1:]:
            cells = [cell.text.strip() for cell in row.cells]
            if len(cells) < 4:
                continue
            links = [url.rstrip(".,;)") for url in re.findall(r"https?://[^\s<>]+", cells[3])]
            application_url = next((url for url in links if "tally.so/r/" in url.casefold()), "")
            jd_urls = [url for url in links if url != application_url]
            qr_images = extract_cell_images(document, row.cells[2])
            qr_positions.append({
                "department": cells[0],
                "position": cells[1],
                "application_url": application_url,
                "jd_urls": jd_urls,
                "qr_image": qr_images[0] if qr_images else None,
            })
    return vacancies, qr_positions, prepared, declared


def display_date(value):
    if _is_blank(value):
        return ""
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.strftime("%Y-%m-%d")
    parsed = pd.to_datetime(str(value).strip(), dayfirst=True, errors="coerce")
    return str(value).strip() if pd.isna(parsed) else parsed.strftime("%Y-%m-%d")


def employee_status_label(employee):
    if employee["status"]:
        status = employee["status"].casefold()
        translated = {
            "active": "လက်ရှိဝန်ထမ်း (Active)",
            "resigned": "အလုပ်မှနုတ်ထွက် (Resigned)",
            "terminated": "အလုပ်ရပ်စဲ (Terminated)",
        }
        return translated.get(status, employee["status"])
    return "Master File မှာ status မဖြည့်ထား"


def display_match_label(candidate):
    if candidate["employee_state"].startswith("Review needed"):
        return "အမည်တူ record များရှိ၍ ထပ်စစ်ရန်"
    if candidate["employee_state"] == "Matched by name":
        return "အမည်ကိုက်ညီ"
    return "Master File ထဲတွင် အမည်မတွေ့"


def candidate_table(rows):
    return pd.DataFrame([
        {
            "Candidate": row["name"],
            "Name source": row["name_source"],
            "Employee Master": (
                employee_status_label(row["employee"])
                if isinstance(row["employee"], dict)
                else display_match_label(row)
            ),
            "Skills": row["skills"],
            "Education": row["education"],
            "Experience": row["experience"],
        }
        for row in rows
    ])


def match_table_row(candidate, employee):
    return {
        "CV အမည်": candidate["name"],
        "Master File အမည်": employee["name"],
        "အမည်စစ်ဆေးမှု": display_match_label(candidate),
        "Employee ID": employee["employee_id"],
        "NRC": employee.get("nrc", ""),
        "အခြေအနေ": employee_status_label(employee),
        "ရာထူး": employee["designation"],
        "ဌာန": employee["department"],
        "Phone": employee.get("phone", ""),
        "အလုပ်ဝင်ရက်": display_date(employee["joined_date"]),
        "CV ဖိုင်": candidate["cv_path"].name,
    }


st.set_page_config(page_title="Marathon Myanmar — HR Recruitment Dashboard", layout="wide")
st.markdown(
    """
    <style>
    .block-container {max-width: 1180px; padding-top: 1.5rem;}
    [data-testid="stHeader"] {background: rgba(255,255,255,0);}
    [data-testid="stMetric"] {
        background: #f7fafc;
        border: 1px solid #e6edf3;
        border-radius: 12px;
        padding: 14px 16px;
    }
    [data-testid="stTabs"] [data-baseweb="tab-list"] {
        gap: 6px;
        border-bottom: 1px solid #e6edf3;
    }
    [data-testid="stTabs"] [data-baseweb="tab"] {
        height: 44px;
        padding: 0 12px;
        font-weight: 700;
    }
    .stExpander {border: 1px solid #e6edf3; border-radius: 10px;}
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("Marathon Myanmar — Recruitment")
st.caption("CV submissions, vacancies, and posting approvals")

if ROOT is None:
    st.error("Local data folder is not configured. Start the app with start_local_hr_app.ps1 and enter the Marathon Myanmar folder path.")
    st.stop()

CV_ROOT = ROOT / "CV"
CV_RECEIVED_ROOT = ROOT / "04_Recruitment" / "CV_Received"
EMPLOYEE_FILE = ROOT / "02_Employee_Data" / "ManpowerList-MasterData-ZHTE-MERGED-FINAL.xlsx"
JD_DIR = ROOT / "04_Recruitment" / "JD_JR_All_Positions"
RECRUITMENT_ROOT = ROOT / "04_Recruitment"
VACANCY_MASTER_FILE = RECRUITMENT_ROOT / "Marathon - All Position JD JR Master - ZMH - Finance Manager Updated.docx"
PUBLIC_RECRUITMENT_FILE = RECRUITMENT_ROOT / "data.csv"
TRACKING_CV_FILE = RECRUITMENT_ROOT / "tracking CV.xlsx"
BUSINESS_CONTACTS_FILE = ROOT / "12_Admin_Facilities" / "business_contacts.json"
CAR_DRIVER_FILE = ROOT / "12_Admin_Facilities" / "car_driver_directory.json"
ELECTRICAL_PLANS_DIR = ROOT / "12_Admin_Facilities" / "Office_Electrical_Plans"
MASTER_FLOOR_PLAN_PDF = ELECTRICAL_PLANS_DIR / "Mya_Kan_Thar_Master_Floor_Plan_A0_Room_Areas_Estimated.pdf"
CORRECTED_FLOOR_PLAN_PDF = ELECTRICAL_PLANS_DIR / "Mya_Kan_Thar_Master_Floor_Plan_Meeting_Room_Corrected.pdf"
CORRECTED_FLOOR_PLAN_PNG = ELECTRICAL_PLANS_DIR / "Mya_Kan_Thar_Master_Floor_Plan_Meeting_Room_Corrected.png"
JD_MASTER_FILES = [
    VACANCY_MASTER_FILE,
    RECRUITMENT_ROOT / "Marathon_Verified_Current_JD_JR_By_Department.docx",
    RECRUITMENT_ROOT / "Marathon_Current_Vacancies_JD_JR_By_Department.docx",
    RECRUITMENT_ROOT / "Marathon_All_Positions_JD_JR_Master.docx",
]
INTERVIEW_PASS_FILE = RECRUITMENT_ROOT / "interview_pass_list.json"

if not EMPLOYEE_FILE.is_file():
    st.error(f"Employee Master File not found: {EMPLOYEE_FILE}")
    st.stop()
if not CV_ROOT.is_dir():
    st.error(f"CV folder မတွေ့ပါ: {CV_ROOT}")
    st.stop()
if not JD_DIR.is_dir():
    st.error(f"JD/JR folder not found: {JD_DIR}")
    st.stop()
if not VACANCY_MASTER_FILE.is_file():
    st.error(f"လက်ရှိ Vacancy / QR source master မတွေ့ပါ: {VACANCY_MASTER_FILE.name}")
    st.stop()

@st.fragment(run_every="20s")
def watch_local_sources():
    """Refresh the full dashboard when a watched local source file changes."""
    watched_sources = [
        CV_ROOT,
        CV_RECEIVED_ROOT,
        EMPLOYEE_FILE,
        VACANCY_MASTER_FILE,
        JD_DIR,
        PUBLIC_RECRUITMENT_FILE,
        TRACKING_CV_FILE,
        INTERVIEW_PASS_FILE,
        BUSINESS_CONTACTS_FILE,
        CAR_DRIVER_FILE,
        ELECTRICAL_PLANS_DIR,
    ]
    current_signature = source_signature(watched_sources)
    previous_signature = st.session_state.get("hr_source_signature")
    if previous_signature is None:
        st.session_state.hr_source_signature = current_signature
    elif current_signature != previous_signature:
        # Store first so the app does not repeatedly rerun while the same file is being copied.
        st.session_state.hr_source_signature = current_signature
        st.session_state.hr_last_auto_update = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        st.rerun(scope="app")

    last_update = st.session_state.get("hr_last_auto_update")
    if last_update:
        st.caption(f"CV / Master ဖိုင်ပြောင်းလဲမှုကို အလိုအလျောက်စစ်နေပါတယ် · နောက်ဆုံး update {last_update}")
    else:
        st.caption("CV folder, Employee Master, Vacancy/QR master နဲ့ JD/JR folder ကို 20 စက္ကန့်တိုင်း အလိုအလျောက်စစ်ပြီး update လုပ်ပါတယ်။")


watch_local_sources()

try:
    employee_rows = load_employee_roster(EMPLOYEE_FILE)
except Exception as exc:
    st.error(f"Unable to read the Employment Master sheet ({type(exc).__name__}).")
    st.caption("The workbook should contain an 'Employment Master' sheet with column headings on row 1.")
    st.stop()

candidates, unsupported_files, scan_errors = scan_cv_folders(
    [CV_ROOT, CV_RECEIVED_ROOT], employee_rows
)
try:
    interview_pass_rows = build_interview_pass_rows(
        load_interview_pass_list(INTERVIEW_PASS_FILE, ROOT),
        candidates,
    )
    interview_pass_error = None
except (OSError, ValueError) as exc:
    interview_pass_rows = []
    interview_pass_error = f"{type(exc).__name__}: {exc}"
public_rows, public_data_errors = load_public_intake_data(
    PUBLIC_RECRUITMENT_FILE,
    TRACKING_CV_FILE,
)
try:
    sourcing_sources = load_sourcing_sources()
    sourcing_error = None
except ValueError as exc:
    sourcing_sources = []
    sourcing_error = str(exc)
try:
    business_contacts = load_business_contacts(BUSINESS_CONTACTS_FILE)
    business_contacts_error = None
except (OSError, ValueError) as exc:
    business_contacts = []
    business_contacts_error = str(exc)
jd_files = sorted(
    path for path in JD_DIR.rglob("*")
    if path.is_file() and path.suffix.lower() in {".rtf", ".docx", ".csv"}
)
vacancy_rows, qr_positions, vacancy_prepared_date, declared_vacancy_total = load_recruitment_dashboard(VACANCY_MASTER_FILE)
for candidate in candidates:
    candidate["jd_file"] = find_jd_file(candidate["position"], jd_files)

position_names = {row["position"] for row in candidates}
position_names.update(path.name for path in CV_ROOT.iterdir() if path.is_dir())
if CV_RECEIVED_ROOT.is_dir():
    position_names.update(path.name for path in CV_RECEIVED_ROOT.iterdir() if path.is_dir())
positions = sorted(position_names, key=str.casefold)

vacancy_total = sum(row["Open posts"] for row in vacancy_rows)
if declared_vacancy_total is not None and declared_vacancy_total != vacancy_total:
    st.warning(
        f"Master document total ({declared_vacancy_total}) and vacancy table sum ({vacancy_total}) differ; HR should reconcile."
    )

st.caption(f"Vacancy source: {VACANCY_MASTER_FILE.name} · prepared {vacancy_prepared_date or 'date not stated'}")
metric_cols = st.columns(4)
metric_cols[0].metric("Open positions", vacancy_total)
metric_cols[1].metric("Position types", len(vacancy_rows))
metric_cols[2].metric("CV files", len(candidates))
metric_cols[3].metric("Public CV records", len(public_rows))

(
    overview_tab,
    vacancy_tab,
    employees_tab,
    position_tab,
    interview_pass_tab,
    applications_tab,
    public_cv_tab,
    admin_contacts_tab,
    car_drivers_tab,
    electrical_plans_tab,
    floor_plan_dashboard_tab,
    jd_tab,
    scan_tab,
    sourcing_tab,
) = st.tabs(
    [
        "Overview",
        "Vacancies",
        "Employees",
        "CV Inbox",
        "Interview Pass",
        "Candidate Applications",
        "Public CV Search",
        "Admin Contacts",
        "Car Drivers",
        "Electrical Plans",
        "Floor Plan Dashboard",
        "JD & Apply",
        "File Check",
        "LinkedIn",
    ]
)

with overview_tab:
    st.subheader("လက်ရှိခေါ်ယူနေသောရာထူးများ")
    st.dataframe(
        pd.DataFrame(vacancy_rows),
        alt="ဌာနအလိုက် လစ်လပ်နေရာအရေအတွက်",
        hide_index=True,
    )
    st.caption("Vacancy အရေအတွက်ကို 4 December 2026 ပြင်ဆင်ထားသော All Position master မှ ဖတ်ထားပါတယ်။")
    st.subheader("CV နဲ့ Employee Master တိုက်စစ်ချက်")
    st.caption("အမည်ကိုက်တဲ့ CV တွေကို အောက်က ‘အလုပ်ဝင်မှတ်တမ်းနှင့် CV’ tab မှာကြည့်ပါ။ Master File မှာ status မဖြည့်ထားတဲ့ record များကို သီးခြားမှတ်သားထားပါတယ်။")

with employees_tab:
    st.subheader("Employee / Manpower Directory")
    st.caption("Employment Master မှ manpower ID, name, position, department, NRC နဲ့ phone ကိုပြထားပါတယ်။")
    st.metric("Employee master records", len(employee_rows))
    employee_search = st.text_input(
        "Employee Name / ID / Position / Department ရှာရန်",
        key="employee-directory-search",
    )
    filtered_employees = [
        employee
        for employee in employee_rows
        if not employee_search.strip()
        or employee_search.strip().casefold()
        in " ".join([
            employee["employee_id"],
            employee["name"],
            employee["myanmar_name"],
            employee["designation"],
            employee["department"],
            employee["nrc"],
            employee["phone"],
        ]).casefold()
    ]
    st.dataframe(
        pd.DataFrame([
            {
                "Employee ID": employee["employee_id"] or "Not assigned",
                "Employee Name": employee["name"] or "Not listed",
                "Myanmar Name": employee["myanmar_name"] or "Not listed",
                "Position": employee["designation"] or "Not listed",
                "Department": employee["department"] or "Not listed",
                "NRC": employee["nrc"] or "Not entered",
                "Phone": employee["phone"] or "Not entered",
                "Status": employee["status"] or "Not listed",
                "Location": employee["location"] or "Not listed",
                "Work Email": employee["work_email"] or "Not entered",
            }
            for employee in filtered_employees
        ]),
        alt="Employment Master employee manpower directory",
        hide_index=True,
        width="stretch",
    )

with position_tab:
    st.subheader("CV Inbox")
    st.caption("Tally ထဲက CV နှင့် local folder ထဲက CV ဖိုင်များကို ရာထူးအလိုက်ကြည့်နိုင်ပါမယ်။")
    if not positions:
        st.info("CV ဖိုင်မတွေ့ပါ။")
    else:
        selected_position = st.selectbox("CV ရာထူး folder", positions)
        rows = [row for row in candidates if row["position"] == selected_position]
        if rows:
            st.dataframe(candidate_table(rows), alt=f"{selected_position} folder ထဲရှိ CV များနှင့် employee match status", hide_index=True)
        else:
            st.info("ဒီ folder ထဲမှာ PDF, DOCX, JPG သို့မဟုတ် PNG CV မတွေ့ပါ။")
        jd_match = find_jd_file(selected_position, jd_files)
        if jd_match:
            st.download_button(
                f"ကိုက်ညီသော JD/JR ကို download: {jd_match.name}",
                data=jd_match.read_bytes(),
                file_name=jd_match.name,
                key=f"jd-{selected_position}",
            )
        else:
            st.info("Folder အမည်နဲ့တိတိကျကျကိုက်တဲ့ JD/JR ဖိုင်မတွေ့ပါ။ JD/JR အားလုံး tab မှာရှာနိုင်ပါတယ်။")
        for index, row in enumerate(rows):
            with st.expander(f"{row['name']} — {row['employee_state']}"):
                st.write("အမည်ဖတ်ယူပုံ:", row["name_source"])
                st.write("CV ရာထူး folder:", row["position"])
                st.write("Email:", row["email"])
                st.write("Phone:", row["phone"])
                st.write("Skills:", row["skills"])
                st.write("CV ဖိုင်:", row["cv_path"].name)
                st.download_button(
                    "CV ကို download",
                    data=row["cv_path"].read_bytes(),
                    file_name=row["cv_path"].name,
                    key=f"cv-{selected_position}-{index}",
                )
                if row["employee"]:
                    if isinstance(row["employee"], list):
                        st.warning("Master File မှာ အမည်တူ record များရှိပါတယ်။ အောက်ပါ employee records ကို လူကိုယ်တိုင်အတည်ပြုပါ။")
                        for employee in row["employee"]:
                            st.write(match_table_row(row, employee))
                    else:
                        st.write("Master File record:", match_table_row(row, row["employee"]))

with interview_pass_tab:
    st.subheader("Interview Pass")
    st.caption("ဤစာရင်းတွင် သတ်မှတ်ထားသော candidate များကိုသာ ပြထားပြီး CV များကို local Dropbox မှဖတ်ပါတယ်။")
    if interview_pass_error:
        st.error(f"Interview Pass စာရင်းကို ဖတ်မရပါ: {interview_pass_error}")
    else:
        st.metric("Interview Pass candidates", len(interview_pass_rows))
        st.dataframe(pd.DataFrame([
            {
                "Candidate": row["name"],
                "Status": row["status"],
                "CV": row["cv_status"],
                "Position": row["position"],
                "Email": row["email"],
                "Phone": row["phone"],
            }
            for row in interview_pass_rows
        ]), hide_index=True)
        for index, row in enumerate(interview_pass_rows):
            with st.expander(f"{row['name']} — {row['cv_status']}"):
                if row["cv_status"] == "CV pending":
                    st.info("ဒီ candidate ရဲ့ CV ကို ထည့်ပြီးနောက် Interview Pass စာရင်း config မှာ ချိတ်ပါ။")
                elif row["cv_status"] == "CV file not indexed":
                    st.warning("CV ဖိုင်ရှိပေမယ့် dashboard scan ထဲမှာ မတွေ့ပါ။ ဖိုင်အမျိုးအစားကို စစ်ဆေးပါ။")
                else:
                    st.write("Position:", row["position"] or "Not detected")
                    st.write("Email:", row["email"] or "Not extracted")
                    st.write("Phone:", row["phone"] or "Not extracted")
                    st.write("Education:", row["education"] or "Not extracted")
                    st.write("Experience:", row["experience"] or "Not extracted")
                    st.write("Skills:", row["skills"] or "Not extracted")
                for file_index, path in enumerate(row["cv_files"]):
                    if path.suffix.lower() in {".png", ".jpg", ".jpeg"}:
                        st.image(path, caption=path.name, width=240)
                    st.download_button(
                        f"Download CV: {path.name}",
                        data=path.read_bytes(),
                        file_name=path.name,
                        key=f"interview-pass-cv-{index}-{file_index}",
                    )

with applications_tab:
    st.subheader("Candidate Applications")
    st.caption("ဒီစာရင်းမှာ Tally form ကနေဝင်လာတဲ့ CV submissions များကိုသာ ပြပါတယ်။")
    st.link_button("Open Tally application form", TALLY_FORM_URL)
    tally_upload = st.file_uploader(
        "Tally submissions CSV ထည့်ပါ",
        type=["csv"],
        key="tally-submissions-upload",
        help="ဒီ Tally form ရဲ့ Submissions မှ CSV export လုပ်ပြီး upload လုပ်ပါ။ အခြား Public CV search records တွေကို ဒီစာရင်းမှာ မပြပါ။",
    )
    if tally_upload:
        try:
            tally_frame = pd.read_csv(tally_upload)
            if tally_frame.empty:
                st.info("Tally form မှ CV submission မရှိသေးပါ။")
            else:
                st.metric("Tally CV submissions", len(tally_frame))
                st.dataframe(tally_frame, use_container_width=True, hide_index=True)
        except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
            st.error(f"Tally CSV ဖတ်မရပါ: {type(exc).__name__}")

        st.caption("Tally form မှ export လုပ်ထားသော CSV ကိုသာ upload လုပ်ပါ။")
    else:
        st.info("Tally form မှ CV submission မရှိသေးပါ။ Tally CSV export ရရှိမှသာ ဒီမှာပေါ်ပါမယ်။")

with public_cv_tab:
    st.subheader("Public CV Search")
    st.caption("Public CV search/intake records သီးသန့်ဖြစ်ပြီး Tally Candidate Applications ထဲမပါဝင်ပါ။")
    if public_data_errors:
        st.warning("Public data source အချို့ ဖတ်မရပါ: " + ", ".join(f"{name} ({error})" for name, error in public_data_errors))
    if public_rows:
        public_positions = sorted({row["position"] or "Position not provided" for row in public_rows}, key=str.casefold)
        public_locations = sorted({row["location"] or "Location not provided" for row in public_rows}, key=str.casefold)
        filter_cols = st.columns(2)
        selected_public_position = filter_cols[0].selectbox(
            "Position",
            ["All positions", *public_positions],
            key="public-position-filter",
        )
        selected_public_location = filter_cols[1].selectbox(
            "Location",
            ["All locations", *public_locations],
            key="public-location-filter",
        )

        filtered_public_rows = [
            row for row in public_rows
            if (selected_public_position == "All positions" or (row["position"] or "Position not provided") == selected_public_position)
            and (selected_public_location == "All locations" or (row["location"] or "Location not provided") == selected_public_location)
        ]
        consent_path = (ROOT / ".candidate_consent.json") if ROOT else Path(__file__).resolve().parent / ".candidate_consent.json"
        consent_options = [
            row for row in filtered_public_rows
            if row["record_id"]
        ]
        if consent_options:
            selected_consent = st.selectbox(
                "Consent confirmation record",
                consent_options,
                format_func=lambda row: f"{row['name'] or 'Name not provided'} — {row['position'] or 'Position not provided'} — {row['record_id']}",
                key="public-consent-record",
            )
            existing_consent = get_confirmation(consent_path, selected_consent["record_id"])
            if existing_consent:
                st.success(
                    f"Consent confirmed — {existing_consent['confirmed_by']} ({existing_consent['confirmed_at']})"
                )
            else:
                confirmer = st.text_input("Confirmed by", value="Zin Min Htet", key="public-consent-confirmer")
                if st.button("Confirm candidate consent", key="public-consent-confirm"):
                    confirm_candidate(consent_path, selected_consent["record_id"], confirmer)
                    st.rerun()
        st.metric("Matching public/intake records", len(filtered_public_rows))
        public_table = pd.DataFrame([
            {
                "Name": row["name"] or "Name not provided",
                "Job title / applied position": row["position"] or "Position not provided",
                "Experience / skills": row["experience_skills"],
                "Education / certificate": row["education"],
                "Location": row["location"] or "Location not provided",
                "Open to Work / status": row["status"],
                "Public CV / post link": row["public_link"],
                "Source platform": row["source"],
                "Post / submitted date": row["post_date"],
                "HR review status": row["review_status"],
                "Contact status": row["contact_status"],
                "Notes": row["notes"],
                "Consent": (
                    get_confirmation(consent_path, row["record_id"])["status"]
                    if row["record_id"] and get_confirmation(consent_path, row["record_id"])
                    else "Not confirmed"
                ),
            }
            for row in filtered_public_rows
        ])
        st.dataframe(
            public_table,
            column_config={
                "Public CV / post link": st.column_config.LinkColumn("Public CV / post link", display_text="Open link"),
            },
            alt="Position နှင့် location filter လုပ်ထားသော public CV နှင့် candidate intake records",
            hide_index=True,
        )
    else:
        st.info("Public CV/intake source record မတွေ့ပါ။ data.csv သို့မဟုတ် tracking CV.xlsx ထည့်ပါ။")

with admin_contacts_tab:
    st.subheader("Admin & Business Contacts")
    st.caption(
        "Supplier၊ office service နှင့် accommodation contacts များကို source နဲ့ relationship status အလိုက် ခွဲပြထားပါတယ်။"
    )
    with st.expander("Manual အချက်အလက် ထည့်ရန်", expanded=False):
        with st.form("manual-business-contact-form", clear_on_submit=True):
            manual_columns = st.columns(2)
            manual_company = manual_columns[0].text_input(
                "Company / Organization *",
                key="manual-business-company",
            )
            manual_category = manual_columns[1].text_input(
                "Service / Category *",
                key="manual-business-category",
            )
            manual_relationship = manual_columns[0].text_input(
                "Relationship *",
                value="Manual entry",
                key="manual-business-relationship",
            )
            manual_source = manual_columns[1].text_input(
                "Source document *",
                value="Manual entry",
                key="manual-business-source",
            )
            manual_name = manual_columns[0].text_input(
                "Contact name",
                key="manual-business-name",
            )
            manual_role = manual_columns[1].text_input(
                "Role",
                key="manual-business-role",
            )
            manual_phone = manual_columns[0].text_input(
                "Phone",
                key="manual-business-phone",
            )
            manual_email = manual_columns[1].text_input(
                "Email",
                key="manual-business-email",
            )
            manual_address = st.text_area(
                "Address",
                key="manual-business-address",
            )
            manual_url = st.text_input(
                "Public source URL",
                key="manual-business-url",
            )
            manual_notes = st.text_area(
                "Notes",
                key="manual-business-notes",
            )
            if st.form_submit_button("Save contact", key="manual-business-contact-save"):
                if not manual_company.strip() or not manual_category.strip():
                    st.error("Company နှင့် Service/Category ဖြည့်ပါ။")
                else:
                    contact = {
                        "company": manual_company,
                        "category": manual_category,
                        "relationship": manual_relationship,
                        "source_document": manual_source,
                        "contact_name": manual_name,
                        "role": manual_role,
                        "phone": manual_phone,
                        "email": manual_email,
                        "address": manual_address,
                        "source_url": manual_url,
                        "notes": manual_notes,
                    }
                    try:
                        saved_contacts = business_contacts + [contact]
                        save_business_contacts(BUSINESS_CONTACTS_FILE, saved_contacts)
                    except (OSError, ValueError) as exc:
                        st.error(f"Contact ကို သိမ်းမရပါ: {exc}")
                    else:
                        st.success(f"{manual_company.strip()} ကို သိမ်းပြီးပါပြီ။")
                        st.rerun()
    if business_contacts_error:
        st.error(f"Business contacts စာရင်းကို ဖတ်မရပါ: {business_contacts_error}")
    elif business_contacts:
        categories = sorted(
            {contact["category"] for contact in business_contacts},
            key=str.casefold,
        )
        relationships = sorted(
            {contact["relationship"] for contact in business_contacts},
            key=str.casefold,
        )
        filter_columns = st.columns(2)
        selected_category = filter_columns[0].selectbox(
            "Service",
            ["All services", *categories],
            key="business-contact-service-filter",
        )
        selected_relationship = filter_columns[1].selectbox(
            "Relationship",
            ["All relationships", *relationships],
            key="business-contact-relationship-filter",
        )
        visible_contacts = [
            contact
            for contact in business_contacts
            if (
                selected_category == "All services"
                or contact["category"] == selected_category
            )
            and (
                selected_relationship == "All relationships"
                or contact["relationship"] == selected_relationship
            )
        ]
        contact_table = pd.DataFrame([
            {
                "Company": contact["company"],
                "Service": contact["category"],
                "Relationship": contact["relationship"],
                "Contact name": contact["contact_name"] or "Not listed",
                "Role": contact["role"] or "Not listed",
                "Phone": contact["phone"] or "Not found in reviewed sources",
                "Email": contact["email"] or "Not found in reviewed sources",
                "Business address": contact["address"] or "Not found in reviewed sources",
                "Source file": contact["source_document"],
                "Notes": contact["notes"],
                "Public source": contact["source_url"],
            }
            for contact in visible_contacts
        ])
        st.dataframe(
            contact_table,
            column_config={
                "Public source": st.column_config.LinkColumn(
                    "Public source",
                    display_text="Open source",
                ),
            },
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("Admin/business contacts မရှိသေးပါ။ 12_Admin_Facilities/business_contacts.json ကို ဖြည့်ပါ။")
    st.caption(
        "Dropbox-synced company files နှင့် ဖတ်ရှုနိုင်သော public business pages ကို စစ်ထားပါတယ်။ "
        "OneDrive/SharePoint/Google Drive accounts များကို ဒီ dashboard မှ တိုက်ရိုက်မချိတ်ထားပါ။ "
        "Purchase/quotation status ကို source file မှ ခွဲပြထားပြီး မသေချာသော phone/address များကို verify လုပ်ပါ။"
    )

@st.fragment
def render_car_driver_directory():
    try:
        drivers = load_car_drivers(CAR_DRIVER_FILE)
    except (OSError, ValueError) as exc:
        st.error(f"Car Driver စာရင်းကို ဖတ်မရပါ: {exc}")
        return

    st.subheader("Office Car Driver Information")
    st.caption(
        "ဖုန်း၊ နေထိုင်ရာမြို့နယ်၊ ယာဉ်၊ ယာဉ်မောင်းလိုင်စင်သက်တမ်းတို့ကို local Dropbox ထဲမှာသာ ဖြည့်သွင်းထားပါ။ "
        "မူရင်းစာရင်းတွင် status မပြည့်စုံသေးသူများကို Needs confirmation အဖြစ်ထားပါတယ်။"
    )
    saved_name = st.session_state.pop("car-driver-last-saved", "")
    if saved_name:
        st.success(f"{saved_name} အချက်အလက်ကို သိမ်းပြီးပါပြီ။")

    if drivers:
        st.metric("Driver records", len(drivers))
        st.dataframe(
            pd.DataFrame([
                {
                    "Driver": driver["name"],
                    "Department": driver["department"] or "Not listed",
                    "Vehicle plate": driver["vehicle_plate"] or "Not assigned",
                    "Vehicle": driver["vehicle_name"] or "Not listed",
                    "Phone": driver["phone"] or "Not entered",
                    "Home township": driver["home_township"] or "Not entered",
                    "License class": driver["license_class"] or "Not entered",
                    "License expiry": driver["license_expiry"] or "Not entered",
                    "Status": driver["status"] or "Needs confirmation",
                    "Source": driver["source_document"],
                    "Notes": driver["notes"],
                }
                for driver in drivers
            ]),
            hide_index=True,
        )
    else:
        st.info("Driver စာရင်းမရှိသေးပါ။ အောက်က form မှာ အသစ်ထည့်နိုင်ပါတယ်။")

    driver_options = ["Add a driver", *[driver["name"] for driver in drivers]]
    selected_driver = st.selectbox(
        "ရှိပြီးသား Driver ကိုရွေးပါ သို့မဟုတ် အသစ်ထည့်ပါ",
        driver_options,
        key="car-driver-selection",
    )
    current_driver = next(
        (driver for driver in drivers if driver["name"] == selected_driver),
        None,
    )
    selected_index = driver_options.index(selected_driver)
    status_options = ["Needs confirmation", "Active", "Inactive"]
    current_status = (
        current_driver["status"]
        if current_driver and current_driver["status"] in status_options
        else status_options[0]
    )

    with st.form("car-driver-details-form"):
        name = st.text_input(
            "Driver name",
            value=current_driver["name"] if current_driver else "",
            key=f"car-driver-name-{selected_index}",
        )
        department = st.text_input(
            "Department",
            value=current_driver["department"] if current_driver else "",
            key=f"car-driver-department-{selected_index}",
        )
        vehicle_columns = st.columns(2)
        vehicle_plate = vehicle_columns[0].text_input(
            "Vehicle plate",
            value=current_driver["vehicle_plate"] if current_driver else "",
            key=f"car-driver-plate-{selected_index}",
        )
        vehicle_name = vehicle_columns[1].text_input(
            "Vehicle name / model",
            value=current_driver["vehicle_name"] if current_driver else "",
            key=f"car-driver-vehicle-{selected_index}",
        )
        contact_columns = st.columns(2)
        phone = contact_columns[0].text_input(
            "Phone number",
            value=current_driver["phone"] if current_driver else "",
            key=f"car-driver-phone-{selected_index}",
        )
        home_township = contact_columns[1].text_input(
            "Home township / area",
            value=current_driver["home_township"] if current_driver else "",
            key=f"car-driver-township-{selected_index}",
        )
        license_columns = st.columns(2)
        license_class = license_columns[0].text_input(
            "License class",
            value=current_driver["license_class"] if current_driver else "",
            key=f"car-driver-license-class-{selected_index}",
        )
        license_expiry = license_columns[1].text_input(
            "License expiry (YYYY-MM-DD)",
            value=current_driver["license_expiry"] if current_driver else "",
            key=f"car-driver-license-expiry-{selected_index}",
        )
        status = st.selectbox(
            "Status",
            status_options,
            index=status_options.index(current_status),
            key=f"car-driver-status-{selected_index}",
        )
        notes = st.text_area(
            "Notes",
            value=current_driver["notes"] if current_driver else "",
            key=f"car-driver-notes-{selected_index}",
        )
        submitted = st.form_submit_button("Save driver information")

    if submitted:
        if not name.strip():
            st.error("Driver name ထည့်ပါ။")
            return
        saved_driver = {
            "name": name.strip(),
            "department": department.strip(),
            "vehicle_plate": vehicle_plate.strip(),
            "vehicle_name": vehicle_name.strip(),
            "phone": phone.strip(),
            "home_township": home_township.strip(),
            "license_class": license_class.strip(),
            "license_expiry": license_expiry.strip(),
            "status": status,
            "notes": notes.strip(),
            "source_document": (
                current_driver["source_document"]
                if current_driver
                else "Entered locally in dashboard"
            ),
        }
        updated_drivers = [
            saved_driver
            if current_driver and driver["name"] == current_driver["name"]
            else driver
            for driver in drivers
        ]
        if current_driver is None:
            updated_drivers.append(saved_driver)
        try:
            save_car_drivers(CAR_DRIVER_FILE, updated_drivers)
        except (OSError, ValueError) as exc:
            st.error(f"အချက်အလက်ကို သိမ်းမရပါ: {exc}")
            return
        st.session_state["car-driver-last-saved"] = saved_driver["name"]
        st.rerun(scope="fragment")


with car_drivers_tab:
    render_car_driver_directory()


with electrical_plans_tab:
    st.subheader("Office Electrical Plans")
    st.caption(
        "ရုံး၏ Ground Floor၊ First Floor၊ Second Floor နဲ့ MKT Single Line DWG ဖိုင်များကို "
        "local Dropbox မှဖွင့်/ဒေါင်းလုဒ်လုပ်နိုင်ပါတယ်။ DWG preview ကို browser ထဲမှာ မပြနိုင်ပါ။"
    )
    electrical_plan_titles = {
        "01 GF 3.8.26.dwg": "Ground Floor — electrical plan",
        "02 1F 3.8.26.dwg": "First Floor — electrical plan",
        "03 2F 3.8.26.dwg": "Second Floor — electrical plan",
        "MKT Single Line.dwg": "MKT — electrical single-line diagram",
    }
    electrical_plan_files = sorted(
        ELECTRICAL_PLANS_DIR.glob("*.dwg"),
        key=lambda path: path.name.casefold(),
    ) if ELECTRICAL_PLANS_DIR.is_dir() else []
    if not electrical_plan_files:
        st.info("Electrical plan DWG ဖိုင် မရှိသေးပါ။")
        st.caption("12_Admin_Facilities/Office_Electrical_Plans ထဲသို့ DWG ဖိုင်များထည့်ပါ။")
    else:
        st.dataframe(
            pd.DataFrame([
                {
                    "Plan": electrical_plan_titles.get(path.name, "Electrical plan"),
                    "File": path.name,
                    "Size (KB)": round(path.stat().st_size / 1024, 1),
                    "Last updated": datetime.fromtimestamp(
                        path.stat().st_mtime
                    ).strftime("%Y-%m-%d %H:%M"),
                }
                for path in electrical_plan_files
            ]),
            hide_index=True,
        )
        for index, path in enumerate(electrical_plan_files):
            if path.name == "MKT Single Line.dwg":
                continue
            with st.container(border=True):
                st.markdown(f"#### {electrical_plan_titles.get(path.name, path.name)}")
                st.download_button(
                    f"Download DWG: {path.name}",
                    data=path.read_bytes(),
                    file_name=path.name,
                    mime="application/acad",
                    key=f"electrical-plan-download-{index}",
                )
                previews = sorted(
                    (
                        preview
                        for preview in ELECTRICAL_PLANS_DIR.iterdir()
                        if preview.is_file()
                        and preview.stem.casefold() == path.stem.casefold()
                        and preview.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"}
                    ),
                    key=lambda preview: preview.suffix.casefold(),
                )
                if not previews:
                    st.info(
                        "Preview မရှိသေးပါ။ DWG ကို PDF သို့ export လုပ်ပြီး "
                        "အောက်က form မှာထည့်ပါ။"
                    )
                for preview in previews:
                    if preview.suffix.lower() == ".pdf":
                        display_pdf_preview(
                            preview.read_bytes(),
                            document_label=preview.name,
                        )
                    else:
                        st.image(
                            preview,
                            caption=f"{path.name} preview · {preview.name}",
                            width="stretch",
                        )

        mkt_single_line = ELECTRICAL_PLANS_DIR / "MKT Single Line.dwg"
        if mkt_single_line.is_file():
            st.subheader("MKT Single Line — original electrical plan")
            st.caption(
                "ဤဖိုင်သည် မူရင်း CAD drawing ဖြစ်ပြီး generated summary မဟုတ်ပါ။ "
                "DWG ကို browser ထဲတွင် တိုက်ရိုက်မပြနိုင်သဖြင့် CAD viewer ဖြင့်ဖွင့်ပါ။"
            )
            st.download_button(
                "Download MKT Single Line.dwg",
                data=mkt_single_line.read_bytes(),
                file_name=mkt_single_line.name,
                mime="application/acad",
                key="mkt-single-line-dwg-download",
            )
            mkt_previews = sorted(
                (
                    preview
                    for preview in ELECTRICAL_PLANS_DIR.iterdir()
                    if preview.is_file()
                    and preview.stem.casefold() == mkt_single_line.stem.casefold()
                    and preview.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"}
                ),
                key=lambda preview: preview.suffix.casefold(),
            )
            if not mkt_previews:
                st.info(
                    "MKT Single Line DWG preview မရှိသေးပါ။ CAD မှ PDF/PNG export လုပ်ပြီး "
                    "အောက်က preview form မှာထည့်ပါ။"
                )
            for preview in mkt_previews:
                if preview.suffix.lower() == ".pdf":
                    display_pdf_preview(
                        preview.read_bytes(),
                        document_label=preview.name,
                    )
                else:
                    st.image(
                        preview,
                        caption=f"MKT Single Line preview · {preview.name}",
                        width="stretch",
                    )

        st.subheader("Add or replace a plan preview")
        st.caption(
            "PDF၊ PNG သို့မဟုတ် JPG ကိုရွေးထားသော DWG နဲ့တွဲသိမ်းပြီး page မှာပြပေးပါတယ်။ "
            "PowerPoint slide များကို PDF သို့ export လုပ်ပြီးထည့်ပါ။"
        )
        with st.form("electrical-plan-preview-form", clear_on_submit=True):
            preview_plan = st.selectbox(
                "Preview ထည့်မည့် DWG",
                electrical_plan_files,
                format_func=lambda path: path.name,
                key="electrical-plan-preview-target",
            )
            preview_upload = st.file_uploader(
                "PDF / PNG / JPG preview",
                type=["pdf", "png", "jpg", "jpeg"],
                key="electrical-plan-preview-upload",
            )
            save_preview = st.form_submit_button("Save and show preview")

        if save_preview:
            if preview_upload is None:
                st.error("PDF သို့မဟုတ် image preview ဖိုင်ရွေးပါ။")
            else:
                preview_extension = Path(preview_upload.name).suffix.lower()
                if preview_extension not in {".pdf", ".png", ".jpg", ".jpeg"}:
                    st.error("PDF, PNG သို့မဟုတ် JPG ဖိုင်သာ ထည့်နိုင်ပါတယ်။")
                else:
                    preview_path = ELECTRICAL_PLANS_DIR / (
                        preview_plan.stem + preview_extension
                    )
                    try:
                        preview_path.write_bytes(preview_upload.getvalue())
                    except OSError as exc:
                        st.error(f"Preview ဖိုင်ကို သိမ်းမရပါ: {exc}")
                    else:
                        st.session_state["electrical-preview-last-saved"] = preview_path.name
                        st.rerun()

    saved_preview = st.session_state.pop("electrical-preview-last-saved", "")
    if saved_preview:
        st.success(f"{saved_preview} preview ကို သိမ်းပြီးပြသထားပါတယ်။")
    st.caption("DWG နှင့် preview ဖိုင်များကို 12_Admin_Facilities/Office_Electrical_Plans မှ local အတွင်းသာ ဖတ်ရှု/သိမ်းဆည်းပါတယ်။")


with floor_plan_dashboard_tab:
    st.subheader("Mya Kan Thar Master Floor Plan")
    if all(path.is_file() for path in (
        MASTER_FLOOR_PLAN_PDF,
        CORRECTED_FLOOR_PLAN_PDF,
        CORRECTED_FLOOR_PLAN_PNG,
    )):
        annotated_floor_plan = annotate_floor_plan_access_points(CORRECTED_FLOOR_PLAN_PNG)
        selected_room = st.selectbox(
            "အခန်းရွေးပြီး zoom ကြည့်ရန်",
            ["Full floor plan", *FLOOR_PLAN_ROOM_CENTERS],
            key="floor-plan-room-filter",
        )
        if selected_room != "Full floor plan":
            st.image(
                crop_floor_plan_room(annotated_floor_plan, selected_room),
                caption=f"{selected_room} — zoomed view",
                width="stretch",
            )
        st.image(
            annotated_floor_plan,
            caption="Corrected floor plan · AP-01 မှ AP-11 အထိ room များပေါ်တွင် တပ်ဆင်မည့် access point နေရာများ",
            width="stretch",
        )
        st.caption("AP.jpg မှတ်တမ်းအတိုင်း room ၁၁ ခုကို AP marker များဖြင့် ပြထားပါသည်။")
        st.dataframe(
            pd.DataFrame(
                [
                    {"Access point": ap_name, "Room": room_name}
                    for ap_name, room_name in FLOOR_PLAN_ACCESS_POINTS
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        annotated_png = BytesIO()
        annotated_floor_plan.save(annotated_png, format="PNG")
        annotated_png.seek(0)
        download_columns = st.columns(4)
        download_columns[0].download_button(
            "Download corrected PDF",
            data=CORRECTED_FLOOR_PLAN_PDF.read_bytes(),
            file_name=CORRECTED_FLOOR_PLAN_PDF.name,
            mime="application/pdf",
            key="corrected-floor-plan-pdf-download",
        )
        download_columns[1].download_button(
            "Download corrected PNG",
            data=CORRECTED_FLOOR_PLAN_PNG.read_bytes(),
            file_name=CORRECTED_FLOOR_PLAN_PNG.name,
            mime="image/png",
            key="corrected-floor-plan-png-download",
        )
        download_columns[2].download_button(
            "Download AP-marked PNG",
            data=annotated_png,
            file_name="Mya_Kan_Thar_Floor_Plan_AP_Marked.png",
            mime="image/png",
            key="ap-marked-floor-plan-png-download",
        )
        download_columns[3].download_button(
            "Download original PDF",
            data=MASTER_FLOOR_PLAN_PDF.read_bytes(),
            file_name=MASTER_FLOOR_PLAN_PDF.name,
            mime="application/pdf",
            key="original-floor-plan-pdf-download",
        )
    else:
        st.error("Master floor plan သို့မဟုတ် corrected preview ဖိုင်များ မတွေ့ပါ။")


with vacancy_tab:
    st.subheader(f"လက်ရှိလစ်လပ်ရာထူးများ — {vacancy_prepared_date}")
    st.metric("လစ်လပ်နေရာ စုစုပေါင်း", vacancy_total)
    st.dataframe(pd.DataFrame(vacancy_rows), alt="လက်ရှိလစ်လပ်နေရာအရေအတွက်ကို ဌာနနှင့်ရာထူးအလိုက်ပြထားသောစာရင်း", hide_index=True)
    st.caption("ဒီစာရင်းကို 4 December 2026 ရက်စွဲပါ All Position master မှယူထားပါတယ်။ Dropbox master ဖိုင်ပြောင်းပါက app ကို refresh လုပ်ပါ။")
    st.download_button("Current vacancy master ကို download", data=VACANCY_MASTER_FILE.read_bytes(), file_name=VACANCY_MASTER_FILE.name, key="vacancy-master-download")

with jd_tab:
    st.caption("QR ပုံတွေကို နောက်ဆုံး All Position master ထဲက embedded QR images အတိုင်းပြထားပါတယ်။ လျှောက်လွှာ URL ရှိမှသာ Apply ခလုတ်ကိုပြပါတယ်။")
    st.metric("Master ထဲက QR Code", sum(bool(row["qr_image"]) for row in qr_positions))
    for index, row in enumerate(qr_positions):
        with st.container(border=True):
            qr_col, info_col = st.columns([1, 3], vertical_alignment="center")
            if row["qr_image"]:
                qr_col.image(BytesIO(row["qr_image"]), width=180, alt=f"{row['position']} အလုပ်လျှောက်လွှာ QR Code")
            else:
                qr_col.info("Master ထဲတွင် QR ပုံမတွေ့ပါ။")
            info_col.subheader(row["position"])
            info_col.caption(row["department"])
            if row["application_url"]:
                info_col.link_button("လျှောက်လွှာဖောင်ဖွင့်ရန်", row["application_url"], key=f"apply-{index}")
            else:
                info_col.info("Master ထဲတွင် apply URL မပါပါ။")
            for jd_index, url in enumerate(row["jd_urls"]):
                info_col.link_button("JD/JR ကိုကြည့်ရန်", url, key=f"qr-jd-{index}-{jd_index}")

with jd_tab:
    position_docs = [path for path in jd_files if path.suffix.lower() in {".rtf", ".docx"}]
    st.metric("ရာထူး JD/JR ဖိုင်", len(position_docs))
    st.dataframe(pd.DataFrame([
        {"ဖိုင်အမည်": path.name, "ဖိုင်အမျိုးအစား": path.suffix.lstrip(".").upper()}
        for path in jd_files
    ]), alt="JD/JR folder ထဲရှိ ရာထူးစာတမ်းများနှင့် index ဖိုင်", hide_index=True)
    if jd_files:
        selected_jd = st.selectbox("ဖွင့်/Download လုပ်မည့် JD/JR ဖိုင်", jd_files, format_func=lambda path: path.name)
        st.download_button("ရွေးထားသောဖိုင်ကို download", data=selected_jd.read_bytes(), file_name=selected_jd.name, key="selected-jd-download")
    st.subheader("Master နှင့် vacancy စာတမ်းများ")
    for path in JD_MASTER_FILES:
        if path.is_file():
            st.download_button(f"Download: {path.name}", data=path.read_bytes(), file_name=path.name, key=f"master-{path.name}")

with scan_tab:
    st.write(f"CV folder: `{CV_ROOT}`")
    st.write(f"Recruitment CV folder: `{CV_RECEIVED_ROOT}`")
    st.write(f"Employee Master source: `{EMPLOYEE_FILE}` (Employment Master sheet)")
    st.write(f"Vacancy and QR source: `{VACANCY_MASTER_FILE}`")
    st.write(f"JD/JR folder: `{JD_DIR}`")
    st.caption("PDF/DOCX မှ စာသားကိုဖတ်ပြီး JPG/PNG အမည်မသိလျှင် filename ဖြင့်သာမှတ်တမ်းတင်ပါတယ်။ OCR မလုပ်ထားသောပုံဖိုင်များကို ကိုယ်တိုင်စစ်ရန်လိုပါတယ်။")
    if unsupported_files:
        st.subheader("CV folder ထဲက မထောက်ပံ့သောဖိုင်များ")
        st.dataframe(pd.DataFrame([
            {"ဖိုင်": path.name, "Folder": str(path.parent)}
            for path in unsupported_files
        ]), alt="CV folder ထဲက ဖတ်မရသော ZIP နှင့် အခြားဖိုင်များ", hide_index=True)
    if scan_errors:
        st.subheader("စာသားထုတ်မရသောဖိုင်များ")
        st.dataframe(pd.DataFrame([
            {"ဖိုင်": path.name, "အမှားအမျိုးအစား": error}
            for path, error in scan_errors
        ]), alt="စာသားထုတ်ရာတွင် error ရှိသော CV ဖိုင်များ", hide_index=True)

with sourcing_tab:
    st.subheader("LinkedIn Group Post")
    st.caption("Marathon Myanmar branding နှင့် apply email ပါသော exact post draft ကို approval ချပြီးမှ publish လုပ်ပါ။")
    st.divider()
    st.subheader("Daily Open to Work queue")
    st.caption(
        "Daily queue သည် LinkedIn ကို scrape လုပ်ခြင်း သို့မဟုတ် Connect/Invite ကိုအလိုအလျောက်ပို့ခြင်းမလုပ်ပါ။ "
        "ကန့်သတ်ထားသော LinkedIn profile URL နှင့် HR approval အတည်ပြုပြီးမှ manual action log ရိုက်နိုင်ပါမယ်။"
    )
    daily_queue_path = (
        ROOT / ".linkedin_daily_sourcing.json"
        if ROOT
        else Path(__file__).resolve().parent / ".linkedin_daily_sourcing.json"
    )
    daily_queue = load_queue(daily_queue_path)
    if st.button("Create today's approved queue", key="linkedin-daily-create"):
        daily_queue = create_daily_queue(
            daily_queue_path,
            [row["Position"] for row in vacancy_rows],
        )
        st.rerun()

    current_date = datetime.now(timezone.utc).date().isoformat()
    todays_items = [
        item for item in daily_queue["items"]
        if item["date"] == current_date
    ]
    if todays_items:
        for item in todays_items:
            with st.container(border=True):
                st.markdown(f"**{item['position']}**")
                st.link_button("Open LinkedIn search", item["search_url"], key=f"daily-search-{item['id']}")
                st.caption(f"Status: {item['status']}")

                profile_url = st.text_input(
                    "LinkedIn profile URL",
                    value=item["profile_url"],
                    key=f"daily-profile-{item['id']}",
                )
                if st.button("Approve this candidate", key=f"daily-approve-{item['id']}"):
                    try:
                        approve_daily_item(
                            daily_queue_path,
                            item["id"],
                            profile_url,
                            "Zin Min Htet",
                        )
                        st.rerun()
                    except (ValueError, KeyError) as exc:
                        st.error(str(exc))

                if item["status"] == "approved_for_manual_action":
                    action = st.selectbox(
                        "Manual action performed",
                        ["connect_sent", "invite_sent", "message_sent", "skipped"],
                        key=f"daily-action-{item['id']}",
                    )
                    if st.button("Log manual action", key=f"daily-log-{item['id']}"):
                        try:
                            log_manual_action(daily_queue_path, item["id"], action)
                            st.rerun()
                        except (ValueError, KeyError) as exc:
                            st.error(str(exc))
    else:
        st.info("Create today's queue to prepare approved Open to Work search tasks.")

    st.subheader("Open to Work candidates")
    position_options = [row["Position"] for row in vacancy_rows]
    sourcing_position = st.selectbox(
        "Search position",
        position_options,
        key="linkedin-open-to-work-position",
    )
    search_query = f'"{sourcing_position}" AND "#OpenToWork"'
    people_search_url = build_linkedin_people_search_url(search_query)
    st.link_button(
        "Open LinkedIn people search",
        people_search_url,
        key="linkedin-open-to-work-search",
    )
    st.caption(
        "LinkedIn ကို signed-in browser ဖြင့် manually review ပါ။ "
        "No profiles are scraped and no connection requests are sent automatically."
    )
    st.text_input(
        "Search text",
        value=search_query,
        disabled=True,
        key="linkedin-open-to-work-query",
    )
    st.text_area(
        "Consent-aware connection note",
        value=build_connection_note(sourcing_position),
        height=130,
        key="linkedin-open-to-work-note",
    )

    st.divider()
    st.subheader("New LinkedIn group members")
    st.caption(
        "LinkedIn member list ကို group page မှ manual copy ပါ။ "
        "Daily queue အများဆုံး 100 profile URL သာ add လုပ်မယ်။ "
        "Group connection/invite မည်သည့် action ကိုမျှအလိုအလျောက်မပို့ပါ။"
    )
    member_urls_text = st.text_area(
        "New member LinkedIn URLs — one URL per line",
        height=180,
        key="linkedin-new-member-urls",
    )
    st.text_area(
        "Welcome note",
        value=(
            "Welcome to the Marathon Myanmar Recruitment Group. "
            "Please follow the group vacancies and apply using "
            "zinminhtet@marathonmyanmar.com or https://tally.so/r/LDWAN1."
        ),
        height=100,
        key="linkedin-member-welcome-note",
    )
    member_queue_path = (
        ROOT / ".linkedin_group_invites.json"
        if ROOT
        else Path(__file__).resolve().parent / ".linkedin_group_invites.json"
    )
    if st.button("Create daily member invite queue", key="linkedin-member-create"):
        member_urls = [
            line.strip()
            for line in member_urls_text.splitlines()
            if line.strip()
        ]
        try:
            create_daily_member_queue(member_queue_path, member_urls)
            st.success("Daily member invite queue created; maximum 100 members.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    member_queue = load_member_invite_queue(member_queue_path)
    current_date = datetime.now(timezone.utc).date().isoformat()
    todays_members = [
        member for member in member_queue["members"]
        if member["date"] == current_date
    ]
    if todays_members:
        st.caption(f"Today's member queue: {len(todays_members)}")
        for member in todays_members:
            with st.container(border=True):
                st.link_button(
                    "Open LinkedIn member",
                    member["profile_url"],
                    key=f"member-profile-{member['id']}",
                )
                st.caption(f"Status: {member['status']}")
                if st.button("Approve welcome/invite", key=f"member-approve-{member['id']}"):
                    approve_member_invite(
                        member_queue_path,
                        member["id"],
                        "Zin Min Htet",
                    )
                    st.rerun()
                if member["status"] == "approved":
                    member_action = st.selectbox(
                        "Action performed manually",
                        ["invite_sent", "welcome_sent", "skipped", "failed"],
                        key=f"member-action-{member['id']}",
                    )
                    if st.button("Log member action", key=f"member-log-{member['id']}"):
                        log_member_invite_action(
                            member_queue_path,
                            member["id"],
                            member_action,
                        )
                        st.rerun()
    else:
        st.info("No member invite queue for today.")
    if sourcing_error:
        st.error(f"sourcing_sources.json could not be read: {sourcing_error}")
    if not sourcing_sources:
        st.info("No sourcing sources are configured yet. Add them to sourcing_sources.json in this repository folder.")
    for index, source in enumerate(sourcing_sources):
        with st.container(border=True):
            title_col, action_col = st.columns([3, 1], vertical_alignment="center")
            title_col.subheader(source["name"])
            if source["platform"]:
                title_col.caption(source["platform"])
            action_col.link_button("Open source", source["url"], key=f"sourcing-open-{index}")
            if source["note"]:
                st.write(source["note"])
            if source["reach_plan"]:
                st.caption(f"Reach plan: {source['reach_plan']}")
            if source["post_approval_required"]:
                st.warning("Group posting automation is approval-first. No post can be prepared for publishing until you approve the exact draft.")
                default_draft = ""
                if ROOT:
                    draft_file = ROOT / "LinkedIn_Post_Draft.txt"
                    if draft_file.is_file():
                        default_draft = draft_file.read_text(encoding="utf-8")
                draft_key = f"linkedin-draft-{index}"
                draft = st.text_area(
                    "Post draft",
                    value=st.session_state.get(draft_key, default_draft),
                    height=260,
                    key=draft_key,
                )
                queue_path = (ROOT / ".linkedin_post_approval.json") if ROOT else Path(__file__).resolve().parent / ".linkedin_post_approval.json"
                request = latest_request(queue_path, source["url"])
                draft_hash = hashlib.sha256(draft.encode("utf-8")).hexdigest()
                if request and request.get("draft_hash") != draft_hash:
                    request = None
                if request and request["status"] == "awaiting_approval":
                    st.info("Draft is waiting for your approval.")
                    if st.checkbox("I approve this exact post for LinkedIn", key=f"linkedin-approved-{index}-{request['id']}"):
                        if st.button("Approve post", key=f"linkedin-approve-button-{index}-{request['id']}"):
                            approve_request(queue_path, request["id"], "Zin Min Htet")
                            st.rerun()
                elif request and request["status"] == "approved":
                    st.success(f"Approved by {request['approved_by']} at {request['approved_at']}")
                    action_col.link_button("Open approved group", source["url"], key=f"sourcing-approved-open-{index}")
                    if st.button("Mark as posted", key=f"linkedin-posted-{index}-{request['id']}"):
                        mark_posted(queue_path, request["id"])
                        st.rerun()
                elif request and request["status"] == "posted":
                    st.success(f"Recorded as posted at {request['posted_at']}")
                if not request or request["status"] not in {"awaiting_approval", "approved"}:
                    if st.button("Request approval", key=f"linkedin-request-{index}"):
                        create_request(queue_path, source["url"], draft)
                        st.rerun()
            if source["positions"]:
                position_rows = []
                for position in source["positions"]:
                    folder = CV_ROOT / position
                    file_count = len([path for path in folder.rglob("*") if path.is_file()]) if folder.is_dir() else 0
                    position_rows.append(
                        {
                            "Position folder": position,
                            "CV files": file_count,
                            "Folder": "Found" if folder.is_dir() else "Not found",
                        }
                    )
                st.dataframe(pd.DataFrame(position_rows), hide_index=True)
    st.divider()
    st.caption(f"CV folders live under: `{CV_ROOT}`")
    st.caption("Save each CV as '<candidate name> - <role>.<pdf/docx/rtf>' so the filename fallback can read the name.")
