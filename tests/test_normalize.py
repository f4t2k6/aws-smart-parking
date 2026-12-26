import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src/lambdas/read_text"))

from normalize import normalize_plate


def line(text, top, conf=99.0):
    box = {"Left": 0.1, "Top": top, "Width": 0.8, "Height": 0.3}
    return {"Type": "LINE", "DetectedText": text, "Confidence": conf,
            "Geometry": {"BoundingBox": box}}


# All plates below are made up
@pytest.mark.parametrize("lines, expected", [
    ([line("59-X1", 0.1), line("234.56", 0.5)], "59X123456"),       # motorbike, letter + digit
    ([line("50-AA", 0.1), line("123.45", 0.5)], "50AA12345"),       # motorbike, two letters
    ([line("234.56", 0.5), line("59-X1", 0.1)], "59X123456"),       # lines returned out of order
    ([line("59-X1", 0.1), line("2345", 0.5)], "59X12345"),          # old 4-digit plate
    ([line("51G-123.45", 0.3)], "51G12345"),                        # car, one line
    ([line("51G", 0.1), line("123.45", 0.5)], "51G12345"),          # car, two lines
    ([line("59 - x1", 0.1), line("234 56", 0.5)], "59X123456"),     # spaces, lower case
    ([line("S9-X1", 0.1), line("234.S6", 0.5)], "59X123456"),       # S read instead of 5
    ([line("59-X1", 0.1), line("O34.B6", 0.5)], "59X103486"),       # O -> 0, B -> 8
    ([line("50-8A", 0.1), line("123.45", 0.5)], "50BA12345"),       # 8 read instead of B
    ([line("HONDA", 0.0), line("59-X1", 0.2), line("234.56", 0.6)], "59X123456"),  # brand logo
    ([line("59-X1", 0.1), line("234.56", 0.4), line("0909123456", 0.9)], "59X123456"),  # phone no.
])
def test_valid_plates(lines, expected):
    assert normalize_plate(lines)["plate"] == expected


@pytest.mark.parametrize("lines", [
    [],                                             # no text at all
    [line("HONDA", 0.1)],                           # logo only
    [line("59-X1", 0.1)],                           # bottom line missing
    [line("234.56", 0.1), line("59-X1", 0.5)],      # wrong vertical order
    [line("50", 0.1), line("1 152.34 1", 0.5)],     # digits only must not become 11S2341
    [line("59-X1", 0.1), line("34.56", 0.5)],       # first digit lost, must not become 59X13456
    [line("59-X1", 0.1), line("234.5 .5", 0.5)],    # broken dot position
])
def test_unreadable_plates(lines):
    assert normalize_plate(lines) is None


def test_confidence_is_the_weaker_line():
    result = normalize_plate([line("59-X1", 0.1, 98.0), line("234.56", 0.5, 91.0)])
    assert result["confidence"] == 91.0
