"""Compare Rekognition accuracy on full photos vs YOLO crops (self-taken photos)."""
import csv
import sys
from collections import defaultdict
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "lambdas" / "read_text"))

from normalize import normalize_plate

RAW = ROOT / "data" / "raw"
rekognition = boto3.client("rekognition", region_name="us-east-1")


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_plate(path):
    detections = rekognition.detect_text(Image={"Bytes": path.read_bytes()})["TextDetections"]
    best = normalize_plate(detections)
    raw = " | ".join(d["DetectedText"] for d in detections if d["Type"] == "LINE")
    return (best["plate"] if best else "-"), raw


difficulty = {r["file"]: r["difficulty"] for r in read_csv(ROOT / "data" / "metadata.csv")}
score = defaultdict(lambda: [0, 0, 0])  # group -> [photos, full photo correct, crop correct]
rows = []

for row in read_csv(RAW / "ground_truth.csv"):
    name, truth = row["file"], row["plate_normalized"]
    full, full_raw = read_plate(RAW / name)
    crop, crop_raw = read_plate(RAW / "crops_test" / f"{Path(name).stem}_crop.jpg")
    for group in (difficulty[name], "TOTAL"):
        score[group][0] += 1
        score[group][1] += full == truth
        score[group][2] += crop == truth
    print(f"{name:11} truth={truth:10} full={full:10} {'OK ' if full == truth else 'BAD'} "
          f"crop={crop:10} {'OK' if crop == truth else 'BAD'}")
    if crop != truth:
        print("            crop raw text:", crop_raw)
    rows.append([name, difficulty[name], truth, full, full_raw, crop, crop_raw])

with open(RAW / "ocr_results.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["file", "difficulty", "truth", "full", "full_raw", "crop", "crop_raw"])
    writer.writerows(rows)

print(f"\n{'group':8} {'photos':>6} {'full photo':>12} {'YOLO crop':>12}")
for group in ("easy", "medium", "hard", "TOTAL"):
    n, full_ok, crop_ok = score[group]
    if n:
        print(f"{group:8} {n:6} {full_ok:5} ({full_ok / n:4.0%}) {crop_ok:5} ({crop_ok / n:4.0%})")
