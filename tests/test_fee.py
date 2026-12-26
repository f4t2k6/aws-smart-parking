import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src/lambdas/process_entry_exit"))

from fee import compute_fee

MINUTE, HOUR = 60, 3600


@pytest.mark.parametrize("seconds, expected", [
    (0, 5000),                      # in and out immediately: first block
    (30 * MINUTE, 5000),
    (2 * HOUR, 5000),               # exactly the end of the first block
    (2 * HOUR + 1, 7000),           # one second into the third hour
    (3 * HOUR, 7000),
    (3 * HOUR + 30 * MINUTE, 9000),
    (14 * HOUR + 1, 30000),         # 31,000 without the daily cap
    (24 * HOUR, 30000),
    (24 * HOUR + 1, 35000),         # second day starts with a new first block
    (48 * HOUR, 60000),
])
def test_fee(seconds, expected):
    assert compute_fee(seconds) == expected


def test_exit_before_entry_is_an_error():
    with pytest.raises(ValueError):
        compute_fee(-1)
