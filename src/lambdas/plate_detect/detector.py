import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

SIZE = 640


class PlateDetector:
    def __init__(self, model_path):
        self.session = ort.InferenceSession(
            str(model_path), providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name

    def detect(self, image):
        """Return (box, confidence); box = (x1, y1, x2, y2) in original pixels."""
        w, h = image.size
        scale = SIZE / max(w, h)
        new_w, new_h = round(w * scale), round(h * scale)
        dx, dy = (SIZE - new_w) // 2, (SIZE - new_h) // 2

        canvas = Image.new("RGB", (SIZE, SIZE), (114, 114, 114))
        canvas.paste(image.resize((new_w, new_h), Image.Resampling.BILINEAR), (dx, dy))
        x = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / 255.0

        out = self.session.run(None, {self.input_name: x})[0][0]  # (5, 8400)
        best = int(out[4].argmax())
        cx, cy, bw, bh, conf = (float(v) for v in out[:, best])

        box = (
            (cx - bw / 2 - dx) / scale,
            (cy - bh / 2 - dy) / scale,
            (cx + bw / 2 - dx) / scale,
            (cy + bh / 2 - dy) / scale,
        )
        return box, conf


def load_image(source):
    """Open an image and apply the phone's EXIF rotation."""
    return ImageOps.exif_transpose(Image.open(source)).convert("RGB")


def crop_plate(image, box, pad=0.15):
    x1, y1, x2, y2 = box
    px, py = (x2 - x1) * pad, (y2 - y1) * pad
    return image.crop((
        max(0, int(x1 - px)),
        max(0, int(y1 - py)),
        min(image.width, int(x2 + px)),
        min(image.height, int(y2 + py)),
    ))


def on_canvas(crop, factor=3):
    """Center the crop on a gray canvas.

    Rekognition splits or drops characters when the text fills the whole image,
    so the plate must take up only a part of it (see scripts/compare_crops.py).
    """
    canvas = Image.new("RGB", (crop.width * factor, crop.height * factor), (128, 128, 128))
    canvas.paste(crop, (crop.width * (factor - 1) // 2, crop.height * (factor - 1) // 2))
    return canvas
