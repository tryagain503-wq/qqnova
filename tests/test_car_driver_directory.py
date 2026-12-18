import json

import pytest

from car_driver_directory import load_car_drivers, save_car_drivers


def test_missing_directory_is_empty_and_save_round_trips(tmp_path):
    directory_path = tmp_path / "12_Admin_Facilities" / "car_driver_directory.json"
    assert load_car_drivers(directory_path) == []

    save_car_drivers(directory_path, [{
        "name": "Test Driver",
        "phone": "09-123456789",
        "status": "Needs confirmation",
    }])

    assert load_car_drivers(directory_path) == [{
        "name": "Test Driver",
        "department": "",
        "vehicle_plate": "",
        "vehicle_name": "",
        "phone": "09-123456789",
        "home_township": "",
        "license_class": "",
        "license_expiry": "",
        "status": "Needs confirmation",
        "notes": "",
        "source_document": "",
    }]
    assert not directory_path.with_name(directory_path.name + ".tmp").exists()


def test_rejects_duplicate_driver_names(tmp_path):
    directory_path = tmp_path / "car_driver_directory.json"
    with pytest.raises(ValueError, match="Duplicate car driver name"):
        save_car_drivers(directory_path, [
            {"name": "Test Driver"},
            {"name": " test   driver "},
        ])


def test_rejects_malformed_directory_json(tmp_path):
    directory_path = tmp_path / "car_driver_directory.json"
    directory_path.write_text("{", encoding="utf-8")

    with pytest.raises(ValueError, match="not valid JSON"):
        load_car_drivers(directory_path)
