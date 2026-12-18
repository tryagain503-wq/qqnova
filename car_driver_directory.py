"""Read and update the local office car-driver directory."""

import json
from pathlib import Path


DRIVER_FIELDS = (
    "name",
    "department",
    "vehicle_plate",
    "vehicle_name",
    "phone",
    "home_township",
    "license_class",
    "license_expiry",
    "status",
    "notes",
    "source_document",
)


def _validated_drivers(records):
    if not isinstance(records, list):
        raise ValueError('car_driver_directory.json must contain a "drivers" list.')

    drivers = []
    seen_names = set()
    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            raise ValueError(f"Car driver {index} must be an object.")
        name = record.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Car driver {index} needs a name.")

        normalized_name = " ".join(name.casefold().split())
        if normalized_name in seen_names:
            raise ValueError(f"Duplicate car driver name: {name.strip()}.")
        seen_names.add(normalized_name)

        driver = {}
        for field in DRIVER_FIELDS:
            value = record.get(field, "")
            if not isinstance(value, str):
                raise ValueError(f"{field} for car driver {index} must be text.")
            driver[field] = value.strip()
        drivers.append(driver)

    return drivers


def load_car_drivers(path):
    """Return validated driver records; a missing file is an empty directory."""
    path = Path(path)
    if not path.is_file():
        return []

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{path.name} is not valid JSON: {exc.msg} (line {exc.lineno})."
        ) from exc

    if isinstance(data, dict):
        data = data.get("drivers")
    return _validated_drivers(data)


def save_car_drivers(path, records):
    """Validate and atomically save the local driver directory."""
    path = Path(path)
    drivers = _validated_drivers(records)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")
    temporary_path.write_text(
        json.dumps({"drivers": drivers}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)
