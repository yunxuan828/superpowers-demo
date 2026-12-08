import sys

import pytest


@pytest.fixture
def int_digit_limit():
    """Pin Python's int<->str digit limit so tests do not depend on the ambient
    setting (PYTHONINTMAXSTRDIGITS, -X int_max_str_digits). Yields the limit."""
    if not hasattr(sys, "set_int_max_str_digits"):
        pytest.skip("this interpreter has no integer string conversion limit")
    previous = sys.get_int_max_str_digits()
    limit = 4300
    sys.set_int_max_str_digits(limit)
    try:
        yield limit
    finally:
        sys.set_int_max_str_digits(previous)
