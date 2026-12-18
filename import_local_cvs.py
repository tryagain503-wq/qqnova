import argparse
from datetime import datetime, timezone
from pathlib import Path

from candidate_database import save_candidate
from cv_parser import parse_candidate
from local_cv_ai import (
    DEFAULT_MODEL,
    MAX_CV_TEXT_LENGTH,
    LocalCVExtractionError,
    enrich_candidate,
)


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".rtf"}


def supported_cv_files(folder):
    root = Path(folder)
    if not root.is_dir():
        raise NotADirectoryError(root)
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def import_local_cvs(folder, *, use_ai=False, model=DEFAULT_MODEL, dry_run=False):
    files = supported_cv_files(folder)
    total_files = sum(1 for path in Path(folder).rglob("*") if path.is_file())
    summary = {
        "parsed": 0,
        "saved": 0,
        "duplicates": 0,
        "empty_text": 0,
        "ai_processed": 0,
        "ai_skipped": 0,
        "previewed": 0,
    }

    for path in files:
        candidate = parse_candidate(path)
        summary["parsed"] += 1
        if not candidate.get("raw_text", "").strip():
            summary["empty_text"] += 1
            print(f"Skipped (no extractable text): {path.name}")
            continue

        if use_ai:
            if len(candidate["raw_text"]) > MAX_CV_TEXT_LENGTH:
                candidate["review_note"] = (
                    "AI extraction skipped because the CV text exceeds the local model input "
                    "limit; verify every field against the original CV."
                )
                summary["ai_skipped"] += 1
            else:
                candidate = enrich_candidate(candidate, model=model)
                candidate["review_note"] = (
                    "AI-assisted extraction; verify every field against the original CV before "
                    "making any hiring decision."
                )
                summary["ai_processed"] += 1

        candidate.update({
            "status": "REVIEW_REQUIRED" if use_ai else "NEW",
            "source_message_id": "",
            "cv_path": str(path.resolve()),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        if dry_run:
            summary["previewed"] += 1
            continue

        _, duplicate = save_candidate(candidate)
        summary["duplicates" if duplicate else "saved"] += 1

    summary["unsupported"] = total_files - len(files)
    return summary


def main():
    parser = argparse.ArgumentParser(
        description="Extract metadata from local PDF, DOCX, and RTF CVs and optionally import it."
    )
    parser.add_argument("folder", help="Folder containing local CV files")
    parser.add_argument(
        "--ai",
        action="store_true",
        help="Use the local Ollama model to fill missing fields; HR must verify the results.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Ollama model to use with --ai (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse CVs without writing any records to Google Sheets.",
    )
    args = parser.parse_args()

    try:
        summary = import_local_cvs(
            args.folder,
            use_ai=args.ai,
            model=args.model,
            dry_run=args.dry_run,
        )
    except LocalCVExtractionError as exc:
        parser.error(str(exc))
    print("Import summary:", summary)


if __name__ == "__main__":
    main()
