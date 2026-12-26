import boto3

from normalize import normalize_plate

rekognition = boto3.client("rekognition")


def lambda_handler(event, context):
    """Input: output of plate-detect. Adds plate, plateValid, ocrConfidence, rawText."""
    response = rekognition.detect_text(
        Image={"S3Object": {"Bucket": event["bucket"], "Name": event["cropKey"]}}
    )
    detections = response["TextDetections"]
    best = normalize_plate(detections)

    result = {
        **event,
        "plate": best["plate"] if best else None,
        "plateValid": best is not None,
        "ocrConfidence": best["confidence"] if best else None,
        "rawText": [d["DetectedText"] for d in detections if d["Type"] == "LINE"],
    }
    print(result)
    return result
