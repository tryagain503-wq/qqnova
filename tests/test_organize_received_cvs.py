from organize_received_cvs import (
    CURRENT_VACANCY_POSITIONS,
    infer_position,
    organize_received_cvs,
)


def test_ma_ingyin_is_cashier(tmp_path):
    cv = tmp_path / "Ma-Ingyin-May-CV.jpg"
    cv.write_bytes(b"not parsed")

    assert infer_position(cv) == "Cashier"


def test_duplicate_is_not_copied(tmp_path):
    source = tmp_path / "received"
    source.mkdir()
    cv_root = tmp_path / "CV"
    destination = cv_root / "Cashier"
    destination.mkdir(parents=True)
    source_cv = source / "Ma-Ingyin-May-CV.jpg"
    source_cv.write_bytes(b"same")
    (destination / source_cv.name).write_bytes(b"same")

    summary = organize_received_cvs(source, cv_root)

    assert summary["duplicates"] == 1
    assert summary["organized"] == 0


def test_creates_all_current_vacancy_folders(tmp_path):
    source = tmp_path / "received"
    source.mkdir()
    cv_root = tmp_path / "CV"

    organize_received_cvs(source, cv_root)

    assert all((cv_root / position).is_dir() for position in CURRENT_VACANCY_POSITIONS)
