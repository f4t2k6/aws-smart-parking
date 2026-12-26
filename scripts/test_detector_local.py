import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
LAMBDA_DIR = ROOT / "src" / "lambdas" / "plate_detect"
sys.path.insert(0, str(LAMBDA_DIR))

from detector import PlateDetector, crop_plate, load_image

RAW = ROOT / "data" / "raw"
OUT = RAW / "crops_test"
OUT.mkdir(exist_ok=True)

detector = PlateDetector(LAMBDA_DIR / "model" / "best.onnx")
files = sorted(p for p in RAW.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})

W, H, COLS = 300, 240, 6
rows = -(-len(files) // COLS)
sheet = Image.new("RGB", (W * COLS, H * rows), "white")
draw = ImageDraw.Draw(sheet)

for i, path in enumerate(files):
    image = load_image(path)
    box, conf = detector.detect(image)
    crop = crop_plate(image, box)
    crop.save(OUT / f"{path.stem}_crop.jpg", quality=95)
    print(f"{path.name:12} conf={conf:.3f} crop={crop.width}x{crop.height}")

    x, y = (i % COLS) * W, (i // COLS) * H
    crop.thumbnail((W - 10, H - 30))
    sheet.paste(crop, (x + 5, y + 25))
    draw.text((x + 5, y + 5), f"{path.stem}  {conf:.2f}", fill="black")

sheet.save(OUT / "sheet.jpg", quality=90)
print("Saved", OUT / "sheet.jpg")
