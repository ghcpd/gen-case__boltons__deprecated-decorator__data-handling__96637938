"""Synthetic test for format_int_list regression."""
from boltons.strutils import format_int_list


def test_format_int_list():
    """format_int_list should produce compact range strings without spaces."""
    assert format_int_list([1, 3, 5, 6, 7, 8, 10, 11, 15]) == '1,3,5-8,10-11,15'
