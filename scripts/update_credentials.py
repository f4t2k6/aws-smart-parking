"""
Copy the Learner Lab [default] credentials block, then run this script.

It reads the block from the clipboard and updates ~/.aws/credentials.
Keys are never printed or stored inside the repository.
"""
import configparser
import subprocess
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

REGION = "us-east-1"
BUCKET = f"smart-parking-24110118-{REGION}"
KEYS = ("aws_access_key_id", "aws_secret_access_key", "aws_session_token")
CREDENTIALS = Path.home() / ".aws" / "credentials"


def read_clipboard():
    command = ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout


def parse(text):
    """Return the three values, or exit if the clipboard holds something else."""
    values = {}
    for text_line in text.splitlines():
        name, separator, value = text_line.partition("=")
        if separator and name.strip().lower() in KEYS:
            values[name.strip().lower()] = value.strip()
    missing = [key for key in KEYS if not values.get(key)]
    if missing:
        sys.exit(f"Clipboard is missing: {', '.join(missing)}. "
                 "Copy the whole [default] block from AWS Details, then run again.")
    return values


def save(values):
    """Update only the [default] profile, keep any other profile."""
    config = configparser.RawConfigParser()
    config.read(CREDENTIALS, encoding="utf-8-sig")
    if not config.has_section("default"):
        config.add_section("default")
    for key, value in values.items():
        config.set("default", key, value)
    CREDENTIALS.parent.mkdir(exist_ok=True)
    with open(CREDENTIALS, "w", encoding="utf-8") as f:
        config.write(f)


def check(values):
    s3 = boto3.client("s3", region_name=REGION, **values)
    try:
        s3.list_objects_v2(Bucket=BUCKET, MaxKeys=1)
    except ClientError as error:
        sys.exit(f"Saved, but AWS rejected the credentials: {error}\n"
                 "Check that the lab is started (green dot) and copy the block again.")


if __name__ == "__main__":
    credentials = parse(read_clipboard())
    save(credentials)
    subprocess.run("clip", input=" ", text=True, shell=True)  # clear the clipboard
    check(credentials)
    print(f"OK: updated {CREDENTIALS} and connected to s3://{BUCKET}")
