import json
from pathlib import Path


DETAIL_FIELDS = ("position", "email", "phone", "education", "experience", "skills")


def load_interview_pass_list(config_path, root):
    root_path = Path(root).resolve()
    payload = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("candidates"), list):
        raise ValueError("Interview Pass config must contain a candidates list.")

    entries = []
    seen_names = set()
    for index, record in enumerate(payload["candidates"], start=1):
        if not isinstance(record, dict):
            raise ValueError(f"Interview Pass candidate {index} must be an object.")
        name = record.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Interview Pass candidate {index} needs a name.")

        name = name.strip()
        name_key = " ".join(name.casefold().split())
        if name_key in seen_names:
            raise ValueError(f"Duplicate Interview Pass candidate: {name}.")
        seen_names.add(name_key)

        relative_files = record.get("cv_files", [])
        if not isinstance(relative_files, list):
            raise ValueError(f"CV files for {name} must be a list.")
        cv_files = []
        for relative_file in relative_files:
            if not isinstance(relative_file, str) or not relative_file.strip():
                raise ValueError(f"Invalid CV path for {name}.")
            relative_path = Path(relative_file)
            if relative_path.is_absolute():
                raise ValueError(f"CV path for {name} must be relative to the data folder.")
            resolved_path = (root_path / relative_path).resolve()
            try:
                resolved_path.relative_to(root_path)
            except ValueError as exc:
                raise ValueError(f"CV path for {name} must stay inside the data folder.") from exc
            if not resolved_path.is_file():
                raise ValueError(f"CV file for {name} was not found: {relative_file}.")
            cv_files.append(resolved_path)

        entries.append({"name": name, "cv_files": cv_files})
    return entries


def build_interview_pass_rows(entries, candidates):
    candidates_by_path = {
        Path(candidate["cv_path"]).resolve(): candidate
        for candidate in candidates
    }
    rows = []
    for entry in entries:
        matched_candidates = [
            candidates_by_path[path]
            for path in entry["cv_files"]
            if path in candidates_by_path
        ]
        details = {
            field: next(
                (
                    str(candidate.get(field) or "").strip()
                    for candidate in matched_candidates
                    if str(candidate.get(field) or "").strip()
                ),
                "",
            )
            for field in DETAIL_FIELDS
        }
        rows.append({
            **entry,
            **details,
            "status": "Interview Pass",
            "candidate_records": matched_candidates,
            "cv_status": (
                "CV available"
                if matched_candidates
                else "CV pending" if not entry["cv_files"]
                else "CV file not indexed"
            ),
        })
    return rows
