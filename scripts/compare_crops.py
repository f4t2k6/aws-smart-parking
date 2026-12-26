"""Which image should be sent to Rekognition? Compare 5 options on the self-taken photos."""
import csv
import io
import sys
from collections import defaultdict
from pathlib import Path

import boto3
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src/lambdas/plate_detect"), str(ROOT / "src/lambdas/read_text")]

from detector import PlateDetector, crop_plate, load_image
from normalize import normalize_plate

RAW = ROOT / "data" / "raw"
detector = PlateDetector(ROOT / "src/lambdas/plate_detect/model/best.onnx")
rekognition = boto3.client("rekognition", region_name="us-east-1")


def on_canvas(crop, factor=3):
    """Put the crop in the middle of a gray canvas, so the text looks smaller."""
    canvas = Image.new("RGB", (crop.width * factor, crop.height * factor), (128, 128, 128))
    canvas.paste(crop, (crop.width * (factor - 1) // 2, crop.height * (factor - 1) // 2))
    return canvas


OPTIONS = {
    "full": lambda image, box: image,
    "pad15": lambda image, box: crop_plate(image, box, 0.15),
    "pad50": lambda image, box: crop_plate(image, box, 0.5),
    "pad100": lambda image, box: crop_plate(image, box, 1.0),
    "canvas": lambda image, box: on_canvas(crop_plate(image, box, 0.15)),
}


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_plate(image):
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=92)
    found = rekognition.detect_text(Image={"Bytes": buffer.getvalue()})["TextDetections"]
    lines = [d["DetectedText"] for d in found if d["Type"] == "LINE"]
    best = normalize_plate(found)
    return (best["plate"] if best else "-"), lines


difficulty = {r["file"]: r["difficulty"] for r in read_csv(ROOT / "data/metadata.csv")}
photos = defaultdict(int)
# option -> group -> [correct, wrong plate, unreadable]
score = {name: defaultdict(lambda: [0, 0, 0]) for name in OPTIONS}
rows = []

for row in read_csv(RAW / "ground_truth.csv"):
    name, truth = row["file"], row["plate_normalized"]
    image = load_image(RAW / name)
    box, _ = detector.detect(image)
    marks = []
    for group in (difficulty[name], "TOTAL"):
        photos[group] += 1
    for option, make in OPTIONS.items():
        plate, lines = read_plate(make(image, box))
        outcome = 0 if plate == truth else 2 if plate == "-" else 1
        for group in (difficulty[name], "TOTAL"):
            score[option][group][outcome] += 1
        marks.append(f"{option}={('OK', 'WRONG', '-')[outcome]:5}")
        rows.append([name, difficulty[name], option, truth, plate, " | ".join(lines)])
    print(f"{name:11}", *marks)

with open(RAW / "crop_comparison.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["file", "difficulty", "option", "truth", "plate", "raw_text"])
    writer.writerows(rows)

print(f"\n{'option':8} {'easy':>7} {'medium':>7} {'hard':>7} {'TOTAL':>7} {'wrong':>6} {'unread':>7}")
for option, groups in score.items():
    cells = [f"{groups[g][0]}/{photos[g]}" for g in ("easy", "medium", "hard", "TOTAL")]
    print(f"{option:8}", *(f"{c:>7}" for c in cells),
          f"{groups['TOTAL'][1]:6} {groups['TOTAL'][2]:7}")
