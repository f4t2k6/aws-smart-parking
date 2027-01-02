# Libraries
import hmac
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import boto3
from botocore.config import Config

# ENV params - use .env instead of hard-coding
ACCESS_CODE = os.environ["ACCESS_CODE"]
BUCKET = os.environ["BUCKET_NAME"]
PREFIX = os.environ.get("UPLOAD_PREFIX", "raw-images/")
EXPIRES = int(os.environ.get("URL_EXPIRES", "300"))
ALLOWED_TYPES = {"image/jpeg": "jpg", "image/png": "png"}
VN_TZ = timezone(timedelta(hours=7))

# "virtual" puts the Region in the URL. Without it, uploads to a new bucket outside
# us-east-1 can be redirected (HTTP 307) and fail.
s3 = boto3.client("s3", config=Config(signature_version="s3v4",
                                      s3={"addressing_style": "virtual"}))


def _response(status, body):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }


def lambda_handler(event, context):
    # Only callers with the access code may upload, every photo costs money
    sent = (event.get("headers") or {}).get("x-access-code", "")
    if not hmac.compare_digest(sent.encode(), ACCESS_CODE.encode()):
        return _response(401, {"error": "Wrong or missing access code"})

    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _response(400, {"error": "Body must be valid JSON"})

    # Image type: jpeg / png only
    content_type = body.get("contentType", "image/jpeg")
    if content_type not in ALLOWED_TYPES:
        return _response(400, {"error": f"contentType must be one of {list(ALLOWED_TYPES)}"})

    # Direction: in / out only, 400 error otherwise
    direction = body.get("direction", "in")
    if direction not in ("in", "out"):
        return _response(400, {"error": "direction must be 'in' or 'out'"})

    # Creating key (format: raw-images/in/2026/12/18/231500-a1b2c3d4.jpg)
    now = datetime.now(VN_TZ)
    key = (f"{PREFIX}{direction}/{now:%Y/%m/%d}/"
           f"{now:%H%M%S}-{uuid.uuid4().hex[:8]}.{ALLOWED_TYPES[content_type]}")

    # Generating presigned URL for 'put_object'
    url = s3.generate_presigned_url(
        "put_object",
        Params={"Bucket": BUCKET, "Key": key, "ContentType": content_type},
        ExpiresIn=EXPIRES,
    )
    # Returning corret format API Gateway needs
    return _response(200, {"uploadUrl": url, "key": key,
                           "contentType": content_type, "expiresIn": EXPIRES})