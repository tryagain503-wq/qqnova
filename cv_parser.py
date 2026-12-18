import re
from pathlib import Path

import pdfplumber
from docx import Document
from striprtf.striprtf import rtf_to_text


def extract_text(path):
    path = str(path)
    if path.lower().endswith(".pdf"):
        with pdfplumber.open(path) as pdf:
            return "\n".join(page.extract_text() or "" for page in pdf.pages)
    if path.lower().endswith(".docx"):
        document = Document(path)
        parts = [paragraph.text for paragraph in document.paragraphs]
        parts.extend(cell.text for table in document.tables for row in table.rows for cell in row.cells)
        return "\n".join(parts)
    if path.lower().endswith(".rtf"):
        content = Path(path).read_bytes()
        try:
            rtf = content.decode("utf-8")
        except UnicodeDecodeError:
            rtf = content.decode("cp1252")
        return rtf_to_text(rtf)
    raise ValueError("Unsupported CV format")


def parse_candidate(path, sender=""):
    text = extract_text(path)
    emails = re.findall(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text)
    phones = re.findall(r"(?:\+?95|\+?\d{1,3})[\s()-]*\d(?:[\d\s()-]{6,}\d)", text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    return {
        "name": infer_name(lines),
        "email": emails[0] if emails else sender,
        "phone": phones[0].strip() if phones else "",
        "education": extract_section(text, ["education", "academic"], ["experience", "skills", "employment"]),
        "experience": extract_section(text, ["experience", "employment", "work history"], ["education", "skills", "projects"]),
        "skills": extract_section(text, ["skills", "technical skills"], ["experience", "education", "projects"]),
        "raw_text": text,
    }


def infer_name(lines):
    for line in lines[:8]:
        if re.search(r"@[\w.-]+", line) or re.search(r"\b(phone|mobile|email|address)\b", line, re.I):
            continue
        if 1 < len(line) < 80:
            return line
    return ""


def extract_section(text, starts, stops):
    pattern = re.compile(
        r"(?ims)^\s*(?:" + "|".join(map(re.escape, starts))
        + r")\s*:?\s*$.*?(?=^\s*(?:" + "|".join(map(re.escape, stops)) + r")\s*:?\s*$|\Z)"
    )
    match = pattern.search(text)
    return " ".join(match.group(0).split()) if match else ""
