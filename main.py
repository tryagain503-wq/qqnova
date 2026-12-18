from datetime import datetime, timezone

from cv_email_fetcher import download_cv_attachments
from cv_parser import parse_candidate
from candidate_database import save_candidate


def run(max_results=50):
    attachments = download_cv_attachments(max_results=max_results)
    summary = {"processed": 0, "duplicates": 0, "saved": 0}

    for attachment in attachments:
        candidate = parse_candidate(attachment["path"], sender=attachment["sender"])
        candidate.update({
            "status": "NEW",
            "source_message_id": attachment["message_id"],
            "cv_path": attachment["path"],
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        _, duplicate = save_candidate(candidate)
        summary["processed"] += 1
        summary["duplicates"] += int(duplicate)
        summary["saved"] += int(not duplicate)
    return summary


if __name__ == "__main__":
    print(run())
