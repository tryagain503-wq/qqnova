"""Move or copy received CV files into position folders."""

import argparse
import shutil
from pathlib import Path


POSITION_ALIASES = (
    ("retail operation", "Retail Operation Manager"),
    ("cashier", "Cashier"),
    ("sale", "Sale and Admin"),
    ("sales", "Sale and Admin"),
    ("secretary", "Executive Secretary"),
    ("executive secretary", "Executive Secretary"),
    ("finance", "Finance Manager"),
    ("regional accountant", "Regional Accountant"),
    ("accountant", "Junior Accountant"),
    ("junior accountant", "Junior Accountant"),
    ("store supervisor", "Store Supervisor"),
    ("senior purchaser", "Senior Purchaser"),
    ("senior purchase", "Senior Purchaser"),
    ("junior purchaser", "Junior Purchaser"),
    ("junior purchase", "Junior Purchaser"),
    ("procurement", "Procurement Manager"),
    ("assistant manager", "Assistant Manager (Business Operations)"),
    ("business operations", "Assistant Manager (Business Operations)"),
    ("delivery hero", "Delivery Hero"),
    ("fulfilment", "Fulfilment Associate"),
    ("fulfillment", "Fulfilment Associate"),
    ("general worker", "General Worker"),
    ("general workers", "General Worker"),
    ("hr intern", "HR Intern"),
    ("human resource", "HR Intern"),
    ("hr & admin", "Secretary"),
    ("hr admin", "Secretary"),
    ("driver", "Driver"),
)

CURRENT_VACANCY_POSITIONS = [
    "Cashier",
    "Store Supervisor",
    "Senior Purchaser",
    "Junior Purchaser",
    "Junior Accountant",
    "Regional Accountant",
    "Finance Manager",
    "Executive Secretary",
    "Driver",
    "HR Intern",
    "General Worker",
    "Delivery Hero",
    "Fulfilment Associate",
    "Procurement Manager",
    "Assistant Manager (Business Operations)",
]

FILENAME_POSITION_OVERRIDES = {
    "ma-ingyin-may-cv": "Cashier",
    "ma ingyin may": "Cashier",
}

FOLDER_POSITION_OVERRIDES = {
    "am": "AM",
    "bd": "BD",
    "sale and admin": "Sale and Admin",
    "cashier": "Cashier",
    "store supervisor": "Store Supervisor",
    "senior purchaser": "Senior Purchaser",
    "junior purchaser": "Junior Purchaser",
    "junior accountant": "Junior Accountant",
    "accountant": "Junior Accountant",
    "regional accountant": "Regional Accountant",
    "finance manager": "Finance Manager",
    "secretary": "Executive Secretary",
    "executive secretary": "Executive Secretary",
    "driver": "Driver",
    "hr intern": "HR Intern",
    "general worker": "General Worker",
    "delivery hero": "Delivery Hero",
    "fulfilment associate": "Fulfilment Associate",
    "procurement manager": "Procurement Manager",
    "assistant manager": "Assistant Manager (Business Operations)",
}


def normalize(value):
    return " ".join(str(value).casefold().replace("_", " ").replace("-", " ").split())


def infer_position(path, use_content=True):
    filename = normalize(path.stem)
    parent_name = normalize(path.parent.name)
    for alias, position in FOLDER_POSITION_OVERRIDES.items():
        if normalize(alias) == parent_name:
            return position
    for alias, position in FILENAME_POSITION_OVERRIDES.items():
        if normalize(alias) in filename:
            return position

    if use_content and path.suffix.lower() in {".pdf", ".docx", ".rtf"}:
        try:
            from cv_parser import extract_text
            text = normalize(extract_text(str(path)))
        except Exception:
            text = filename
    else:
        text = filename

    for alias, position in POSITION_ALIASES:
        if normalize(alias) in text:
            return position
    return ""


def same_file(source, target):
    if not target.is_file():
        return False
    if source.stat().st_size == target.stat().st_size:
        if source.read_bytes() == target.read_bytes():
            return True
    return False


def candidate_name_key(stem):
    value = normalize(stem)
    for suffix in (" cv", " resume"):
        if value.endswith(suffix):
            value = value[: -len(suffix)].strip()
    return value


def similar_candidate_exists(source, destination_folder):
    source_key = candidate_name_key(source.stem)
    if not source_key:
        return False
    for target in destination_folder.iterdir():
        if not target.is_file():
            continue
        target_key = candidate_name_key(target.stem)
        if source_key == target_key:
            return True
    return False


def organize_received_cvs(source, cv_root, *, move=False, dry_run=False):
    source = Path(source)
    cv_root = Path(cv_root)
    summary = {
        "organized": 0,
        "duplicates": 0,
        "unclassified": 0,
        "previewed": 0,
    }
    if not source.is_dir():
        raise NotADirectoryError(source)
    for position in CURRENT_VACANCY_POSITIONS:
        (cv_root / position).mkdir(parents=True, exist_ok=True)

    for path in sorted(source.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".pdf", ".docx", ".rtf", ".jpg", ".jpeg", ".png"}:
            continue
        position = infer_position(
            path,
            use_content=source.resolve() != cv_root.resolve(),
        )
        if not position:
            summary["unclassified"] += 1
            print(f"Unclassified: {path.name}")
            continue

        destination_folder = cv_root / position
        destination_folder.mkdir(parents=True, exist_ok=True)
        destination = destination_folder / path.name
        if same_file(path, destination) or similar_candidate_exists(path, destination_folder):
            summary["duplicates"] += 1
            print(f"Duplicate: {path.name} -> {position}")
            continue

        if not dry_run:
            shutil.move(str(path), str(destination)) if move else shutil.copy2(str(path), str(destination))
        summary["previewed" if dry_run else "organized"] += 1
        action = "Preview" if dry_run else ("Moved" if move else "Copied")
        print(f"{action}: {path.name} -> {position}")
    return summary


def main():
    parser = argparse.ArgumentParser(description="Organize received CV files into position folders.")
    parser.add_argument("source")
    parser.add_argument("cv_root")
    parser.add_argument("--move", action="store_true", help="Move files instead of copying")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    summary = organize_received_cvs(
        args.source,
        args.cv_root,
        move=args.move,
        dry_run=args.dry_run,
    )
    print("Organization summary:", summary)


if __name__ == "__main__":
    main()
