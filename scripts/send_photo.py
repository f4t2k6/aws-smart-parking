"""
Act like a gate camera: get an upload URL, upload the photo, wait for the result.

Usage: python scripts/send_photo.py in data/raw/img_01.jpg
"""
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

import boto3

API_NAME = "smart-parking-api"
REGION = boto3.Session().region_name  # from the AWS CLI configuration
BUCKET = f"smart-parking-24110118-{REGION}"
WAIT_SECONDS = 90
TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


def api_endpoint():
    """Look the URL up by name, so it is not published in this repository."""
    for api in boto3.client("apigatewayv2", region_name=REGION).get_apis()["Items"]:
        if api["Name"] == API_NAME:
            return api["ApiEndpoint"]
    sys.exit(f"API {API_NAME} not found")


def upload(direction, photo):
    content_type = TYPES[photo.suffix.lower()]
    body = json.dumps({"direction": direction, "contentType": content_type}).encode()
    request = Request(f"{api_endpoint()}/upload-url", data=body,
                      headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request) as response:
        answer = json.load(response)
    with urlopen(Request(answer["uploadUrl"], data=photo.read_bytes(),
                         headers={"Content-Type": content_type}, method="PUT")):
        pass
    return answer["key"]


def wait_for_event(key):
    """raw-images/in/2026/12/26/080000-ab.jpg -> events/dt=2026-12-26/080000-ab.json"""
    s3 = boto3.client("s3", region_name=REGION)
    *_, year, month, day, name = key.split("/")
    event_key = f"events/dt={year}-{month}-{day}/{Path(name).stem}.json"
    start = time.time()
    while time.time() - start < WAIT_SECONDS:
        try:
            body = s3.get_object(Bucket=BUCKET, Key=event_key)["Body"].read()
            return json.loads(body), time.time() - start
        except s3.exceptions.NoSuchKey:
            time.sleep(1)
    sys.exit("No event after 90 s: the plate was unreadable, the vehicle was already "
             "inside / not inside, or a function failed. Check the parking-pipeline executions.")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("in", "out"):
        sys.exit(__doc__)
    image_key = upload(sys.argv[1], Path(sys.argv[2]))
    print("Uploaded:", image_key)
    event, seconds = wait_for_event(image_key)
    event["plate"] = event["plate"][:-3] + "***"  # safe to screenshot
    print(f"Result after {seconds:.0f} s:", json.dumps(event, indent=2))
