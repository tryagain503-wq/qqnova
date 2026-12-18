"""File Tally CV submissions into the CV folder, one sub-folder per position.

Tally keeps uploaded CVs on its own storage. When the form is exported (CSV
download or the Google Sheets integration) every file upload answer becomes a
link that works without a Tally login. This script reads such an export,
downloads the files and stores them as:

    <root>/CV/<Position>/<Applicant> - <original-file-name>

Run it from the Tally export, no Tally API key needed.
"""

import argparse
import csv
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_ROOT = Path.home() / "Marathonmyanmar Dropbox" / "Zin Min Htet" / \
    "Marathon Myanmar"
DEFAULT_STATE = ".tally_cv_sync_state.json"
SUPPORTED_EXTENSIONS = {".pdf", ".doc", ".docx", ".rtf", ".odt"}

NAME_HEADERS = ["full name", "applicant name", "name", "candidate"]
POSITION_HEADERS = ["position", "applying for", "applied for", "role",
                    "vacancy", "job title"]
FILE_HEADERS = ["cv", "resume", "résumé", "curriculum vitae", "upload",
                "attachment", "file"]

# Form answer (normalized) -> folder name already used in the CV folder.
FOLDER_ALIASES = {
    "accountant": "Accountant",
    "assistantmanager": "AM",
    "assistantmanagerbusinessoperations": "AM",
    "businessdevelopment": "BD",
    "cashier": "Cashier",
    "driver": "Driver",
    "financemanager": "Finance Manager",
    "hrintern": "HR Intern",
    "junioraccountant": "Junior Accountant",
    "procurementmanager": "Procurement Manager",
    "regionalaccountant": "Regional Accountant",
    "saleandadmin": "Sale and Admin",
    "salesandadmin": "Sale and Admin",
    "secretary": "Secretary",
    "executivesecretary": "Secretary",
    "seniorpurchaser": "Senior Purchaser",
    "shwezayoperationmanager": "Shwe Zay Operation Manager",
}

URL_SPLIT = re.compile(r"[\s,;|]+")
LOCATION_SUFFIX = re.compile(
    r"\s*[-–—(/]\s*(?:nay\s*pyi\s*taw|npt|mandalay|mdy|yangon|ygn)\b.*$",
    re.IGNORECASE,
)
ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def pick_column(headers, candidates):
    """Return the first header matching the candidates, most specific first."""
    for candidate in candidates:
        for header in headers:
            if candidate in str(header).lower():
                return header
    return None


def resolve_position(raw):
    """Map a free-text position answer to a folder name."""
    text = re.sub(r"\((?:[^)]*)\)", "", str(raw or ""))
    text = re.sub(r"[-–—]\s*\d+\s*(?:posts?|ဦး)?\s*$", "", text).strip()
    text = LOCATION_SUFFIX.sub("", text).strip()
    if not text:
        return "Unsorted"
    alias = FOLDER_ALIASES.get(normalize(text))
    if alias:
        return alias
    cleaned = ILLEGAL.sub(" ", text)
    return re.sub(r"\s+", " ", cleaned).strip().title()


def split_urls(cell):
    return [part for part in URL_SPLIT.split(str(cell or "")) if
            part.lower().startswith("http")]


def original_filename(url, fallback="cv.pdf"):
    name = Path(urllib.parse.urlparse(url).path).name
    name = urllib.parse.unquote(name)
    if not name or "." not in name:
        return fallback
    return ILLEGAL.sub("_", name)


def resolve_cv_root(root):
    """Accept the Marathon Myanmar folder or the CV folder itself."""
    path = Path(root)
    if path.name.lower() == "cv":
        return path
    return path / "CV"


def destination(root, applicant, position, filename):
    stem, suffix = Path(filename).stem, Path(filename).suffix
    if suffix.lower() not in SUPPORTED_EXTENSIONS:
        suffix = ".pdf"
    cleaned_stem = ILLEGAL.sub("_", stem)[:80]
    applicant = ILLEGAL.sub("_", str(applicant or "Applicant")).strip()
    folder = resolve_cv_root(root) / position
    return folder / f"{applicant} - {cleaned_stem}{suffix}".replace("  ", " ")


def load_state(path):
    try:
        return set(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def save_state(path, state):
    Path(path).write_text(json.dumps(sorted(state), indent=2),
                          encoding="utf-8")


def read_rows(csv_path):
    with open(csv_path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return list(reader), list(reader.fieldnames or [])


def download(url, target):
    headers = {"User-Agent": "Mozilla/5.0"}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        target.write_bytes(response.read())
    return target.stat().st_size


def sync(csv_path, root, state_file=DEFAULT_STATE, dry_run=False):
    rows, headers = read_rows(csv_path)
    name_column = pick_column(headers, NAME_HEADERS)
    position_column = pick_column(headers, POSITION_HEADERS)
    file_columns = [header for header in headers if any(
        word in str(header).lower() for word in FILE_HEADERS)]
    summary = {"rows": len(rows), "downloaded": 0, "skipped": 0,
               "missing": 0, "bytes": 0}

    if not file_columns:
        raise ValueError(
            "No CV / resume / file-upload column found in the export. "
            f"Columns seen: {headers}"
        )

    root = Path(root)
    state = load_state(state_file)
    for row in rows:
        applicant = row.get(name_column, "").strip() if name_column else ""
        position = resolve_position(row.get(position_column, ""))
        urls = [url for column in file_columns for url in
                split_urls(row.get(column, ""))]
        if not urls:
            summary["missing"] += 1
            continue
        for url in urls:
            if url in state:
                summary["skipped"] += 1
                continue
            target = destination(root, applicant, position,
                                 original_filename(url))
            print(f"{'[dry-run] ' if dry_run else ''}{target}")
            if not dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                summary["bytes"] += download(url, target)
                state.add(url)
                summary["downloaded"] += 1
    if not dry_run:
        save_state(state_file, state)
    return summary


def find_latest_export(downloads=None):
    """Return the newest Tally / CV CSV in the Downloads folder."""
    downloads = Path(downloads or (Path.home() / "Downloads"))
    if not downloads.is_dir():
        raise FileNotFoundError(f"Downloads folder not found: {downloads}")
    candidates = [
        path for path in downloads.glob("*.csv")
        if any(word in path.name.lower() for word in ("tally", "export", "cv"))
    ]
    if not candidates:
        raise FileNotFoundError(
            "No Tally CSV found in Downloads. Export the submissions from "
            "Tally first, or pass the file path explicitly."
        )
    return max(candidates, key=lambda path: path.stat().st_mtime)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Download Tally CV uploads into CV/<Position> folders.")
    parser.add_argument("csv", nargs="?",
                        help="Tally CSV export (default: newest in Downloads)")
    parser.add_argument("--root", default=str(DEFAULT_ROOT),
                        help="Marathon Myanmar folder or the CV folder itself")
    parser.add_argument("--state", default=DEFAULT_STATE,
                        help="JSON file remembering downloaded links")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show where each CV would be stored")
    args = parser.parse_args(argv)
    try:
        summary = sync(args.csv or find_latest_export(), args.root,
                       args.state, args.dry_run)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print("Sync summary:", summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
