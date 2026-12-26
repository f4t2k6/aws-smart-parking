"""Turn Rekognition DetectText output into a normalized Vietnamese plate."""
import re

# Characters OCR often confuses, corrected by position in the plate
TO_DIGIT = str.maketrans("OQDILZASGTB", "00011245678")
TO_LETTER = str.maketrans("0124568", "DLZASGB")

HEAD = re.compile(r"\d{2}[A-Z][A-Z0-9]?")  # 51G, 59X1, 50AA
TAIL = re.compile(r"\d{4,5}")              # 1234, 12345


def clean(text):
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def dot_is_valid(text):
    """5-digit plates are printed as 123.45: any other dot position means lost digits."""
    text = re.sub(r"\s", "", text).rstrip(".,-")
    return "." not in text or re.search(r"^[^.]*[^.\W]{3}\.\w{2}$", text) is not None


def fix_head(text):
    """Province code must be digits, series must start with a letter."""
    return text[:2].translate(TO_DIGIT) + text[2:3].translate(TO_LETTER) + text[3:]


def build(head, tail):
    """Return (plate, number of corrected characters), or None if invalid."""
    fixed_head, fixed_tail = fix_head(head), tail.translate(TO_DIGIT)
    if not (HEAD.fullmatch(fixed_head) and TAIL.fullmatch(fixed_tail)):
        return None
    before, after = head + tail, fixed_head + fixed_tail
    return after, sum(a != b for a, b in zip(before, after))


def center_y(line):
    box = line["Geometry"]["BoundingBox"]
    return box["Top"] + box["Height"] / 2


def normalize_plate(detections):
    """Return {"plate", "confidence"} for the best candidate, or None."""
    lines = sorted((d for d in detections if d["Type"] == "LINE"), key=center_y)
    items = [
        (clean(d["DetectedText"]), d["Confidence"], dot_is_valid(d["DetectedText"]))
        for d in lines
    ]
    candidates = []

    for i, (text, conf, dot_ok) in enumerate(items):
        # One-line plate (cars): try 5 trailing digits, then 4.
        # The series must be read as a letter, so a plain number is never a plate.
        for n in (5, 4):
            if dot_ok and text[2:3].isalpha() and (result := build(text[:-n], text[-n:])):
                candidates.append((*result, conf))
                break
        # Two-line plate (motorbikes): this line on top, any lower line below
        for below, below_conf, below_dot_ok in items[i + 1:]:
            if below_dot_ok and (result := build(text, below)):
                candidates.append((*result, min(conf, below_conf)))

    if not candidates:
        return None
    # Fewest corrected characters first, then highest confidence
    plate, _, confidence = min(candidates, key=lambda c: (c[1], -c[2]))
    return {"plate": plate, "confidence": round(confidence, 1)}
