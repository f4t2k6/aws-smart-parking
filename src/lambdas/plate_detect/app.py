import io
import os

import boto3

from detector import PlateDetector, crop_plate, load_image, on_canvas

MIN_CONFIDENCE = float(os.environ.get("MIN_CONFIDENCE", "0.1"))

# Created once per container, reused by every warm invocation
s3 = boto3.client("s3")
detector = PlateDetector(os.path.join(os.path.dirname(__file__), "model", "best.onnx"))


def lambda_handler(event, context):
    """Input: {"bucket", "key"}; key = raw-images/{in|out}/YYYY/MM/DD/<name>.jpg"""
    bucket, key = event["bucket"], event["key"]
    prefix, direction, rest = key.split("/", 2)
    if prefix != "raw-images" or direction not in ("in", "out"):
        raise ValueError(f"Unexpected key: {key}")

    image = load_image(io.BytesIO(s3.get_object(Bucket=bucket, Key=key)["Body"].read()))
    box, confidence = detector.detect(image)
    detected = confidence >= MIN_CONFIDENCE

    if detected:
        crop_key = f"crops/{direction}/{os.path.splitext(rest)[0]}.jpg"
        buffer = io.BytesIO()
        on_canvas(crop_plate(image, box)).save(buffer, "JPEG", quality=92)
        s3.put_object(
            Bucket=bucket, Key=crop_key, Body=buffer.getvalue(), ContentType="image/jpeg"
        )
    else:
        crop_key = key  # no plate found: let Rekognition read the full photo

    result = {
        "bucket": bucket,
        "key": key,
        "direction": direction,
        "cropKey": crop_key,
        "detected": detected,
        "confidence": round(confidence, 3),
    }
    print(result)
    return result
