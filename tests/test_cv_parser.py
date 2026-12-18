from cv_parser import parse_candidate


def test_parse_candidate_reads_rtf_text(tmp_path):
    path = tmp_path / "candidate.rtf"
    path.write_text(
        r"{\rtf1\ansi\deff0 {\fonttbl{\f0 Arial;}}\f0\fs20 "
        r"Jane Doe\par jane@example.com\par Python, SQL\par}",
        encoding="utf-8",
    )

    candidate = parse_candidate(path)

    assert candidate["name"] == "Jane Doe"
    assert candidate["email"] == "jane@example.com"
    assert "Python, SQL" in candidate["raw_text"]
