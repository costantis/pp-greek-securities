from src.common import parse_decimal

def test_greek_decimal():
    assert parse_decimal("1.234,56") == 1234.56

def test_dot_decimal():
    assert parse_decimal("12.3456") == 12.3456
