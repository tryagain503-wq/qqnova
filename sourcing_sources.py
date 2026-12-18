"""Sourcing sources (groups, pages, job boards) shown in the local dashboard.

The file is plain JSON so HR can add or remove a source without touching code.
Each source needs a name and a URL; the rest is optional.
"""

import json
from pathlib import Path

DEFAULT_SOURCES_FILE = Path(__file__).resolve().parent / "sourcing_sources.json"
REQUIRED_FIELDS = ("name", "url")


def load_sourcing_sources(path=DEFAULT_SOURCES_FILE):
    """Return the configured sourcing sources in file order.

    A missing file means no sources are configured. A malformed file raises
    ValueError so the dashboard can show what needs fixing instead of failing.
    """
    path = Path(path)
    if not path.is_file():
        return []

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path.name} is not valid JSON: {exc.msg} (line {exc.lineno}).") from exc

    if isinstance(data, dict):
        data = data.get("sources", [])
    if not isinstance(data, list):
        raise ValueError('sourcing_sources.json must hold a "sources" list.')

    sources = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("Each sourcing source must be an object.")
        missing = [field for field in REQUIRED_FIELDS if not str(item.get(field, "")).strip()]
        if missing:
            raise ValueError(f"Sourcing source is missing {', '.join(missing)}.")
        sources.append(
            {
                "name": str(item["name"]).strip(),
                "url": str(item["url"]).strip(),
                "platform": str(item.get("platform", "")).strip(),
                "note": str(item.get("note", "")).strip(),
                "reach_plan": str(item.get("reach_plan", "")).strip(),
                "post_approval_required": bool(item.get("post_approval_required", False)),
                "positions": [
                    str(position).strip()
                    for position in item.get("positions", [])
                    if str(position).strip()
                ],
            }
        )
    return sources
