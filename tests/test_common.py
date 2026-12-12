from src.common import parse_decimal, merge_quotes, load_existing


def test_greek_decimal():
    assert parse_decimal("1.234,56") == 1234.56


def test_dot_decimal():
    assert parse_decimal("12.3456") == 12.3456


def test_append_only_preserves_existing_date_and_appends_new_date(tmp_path, monkeypatch):
    import json
    import src.common as common

    monkeypatch.setattr(common, "PUBLIC_JSON", tmp_path)
    (tmp_path / "TEST.json").write_text(
        json.dumps([
            {"date": "2026-12-10", "close": 10.5},
            {"date": "2026-12-11", "close": 10.6},
        ]),
        encoding="utf-8",
    )

    added = merge_quotes(
        "TEST",
        [
            {"date": "2026-12-11", "close": 99.9},
            {"date": "2026-12-12", "close": 10.7},
        ],
        overwrite_existing=False,
    )

    assert added == 1
    assert load_existing("TEST") == {
        "2026-12-10": 10.5,
        "2026-12-11": 10.6,
        "2026-12-12": 10.7,
    }
