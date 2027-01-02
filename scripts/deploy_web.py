"""
Upload web/ to the public web bucket. config.js is generated here, so the API URL
stays out of the repository.

Usage: python scripts/deploy_web.py
"""
from pathlib import Path

import boto3

from send_photo import REGION, api_endpoint

WEB = Path(__file__).parents[1] / "web"
BUCKET = f"smart-parking-24110118-web-{REGION}"
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}

if __name__ == "__main__":
    s3 = boto3.client("s3", region_name=REGION)
    config = f'window.API_BASE = "{api_endpoint()}";\n'.encode()
    for file in sorted(WEB.iterdir()):
        s3.put_object(
            Bucket=BUCKET,
            Key=file.name,
            Body=config if file.name == "config.js" else file.read_bytes(),
            ContentType=f"{TYPES[file.suffix]}; charset=utf-8",
            CacheControl="no-cache",  # browsers check for a new version on every visit
        )
        print("Uploaded", file.name)
    print(f"Open: https://{BUCKET}.s3.{REGION}.amazonaws.com/index.html")
