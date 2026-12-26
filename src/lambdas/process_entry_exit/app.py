import json
import os
import re
from datetime import datetime, timedelta, timezone

import boto3
from boto3.dynamodb.conditions import Attr, Key

from fee import compute_fee

VN_TZ = timezone(timedelta(hours=7))
KEY_TIME = re.compile(r"/(\d{4}/\d{2}/\d{2}/\d{6})-")

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
s3 = boto3.client("s3")


def time_from_key(key):
    """raw-images/in/2026/12/26/080000-ab12cd34.jpg -> 2026-12-26 08:00:00+07:00"""
    match = KEY_TIME.search(key)
    if not match:
        raise ValueError(f"No timestamp in key: {key}")
    return datetime.strptime(match.group(1), "%Y/%m/%d/%H%M%S").replace(tzinfo=VN_TZ)


def latest_session(plate):
    items = table.query(
        KeyConditionExpression=Key("plate").eq(plate),
        ScanIndexForward=False,  # newest entryTime first
        Limit=1,
        ConsistentRead=True,
    )["Items"]
    return items[0] if items else None


def enter(plate, when, image_key):
    last = latest_session(plate)
    if last and last["entryTime"] == when.isoformat():
        return {"action": "ENTRY"}  # same photo processed again (retry)
    if last and last["status"] == "OPEN":
        return {"action": "ALREADY_INSIDE", "entryTime": last["entryTime"]}

    table.put_item(
        Item={
            "plate": plate,
            "entryTime": when.isoformat(),
            "status": "OPEN",
            "entryImage": image_key,
        },
        ConditionExpression=Attr("plate").not_exists(),  # never overwrite a session
    )
    return {"action": "ENTRY"}


def leave(plate, when, image_key):
    last = latest_session(plate)
    is_retry = last and last.get("exitTime") == when.isoformat()
    if not last or (last["status"] != "OPEN" and not is_retry):
        return {"action": "NO_OPEN_SESSION"}

    seconds = (when - datetime.fromisoformat(last["entryTime"])).total_seconds()
    result = {
        "action": "EXIT",
        "entryTime": last["entryTime"],
        "durationMinutes": int(seconds // 60),
        "fee": compute_fee(seconds),
    }
    if not is_retry:
        table.update_item(
            Key={"plate": plate, "entryTime": last["entryTime"]},
            UpdateExpression="SET #s = :closed, exitTime = :t, exitImage = :i, "
                             "durationMinutes = :m, fee = :f",
            ConditionExpression="#s = :open",  # a session can be closed only once
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":closed": "CLOSED", ":open": "OPEN", ":t": when.isoformat(),
                ":i": image_key, ":m": result["durationMinutes"], ":f": result["fee"],
            },
        )
    return result


def write_event(bucket, image_key, plate, when, result):
    """One JSON file per vehicle movement, used later by Athena."""
    name = os.path.splitext(os.path.basename(image_key))[0]
    event = {
        "eventTime": when.strftime("%Y-%m-%d %H:%M:%S"),
        "hour": when.hour,
        "eventType": result["action"],
        "plate": plate,
        "durationMinutes": result.get("durationMinutes"),
        "fee": result.get("fee"),
    }
    s3.put_object(
        Bucket=bucket,
        Key=f"events/dt={when:%Y-%m-%d}/{name}.json",
        Body=json.dumps(event),
        ContentType="application/json",
    )


def lambda_handler(event, context):
    """Input: output of read-text. Adds action (and fee, durationMinutes on exit)."""
    if not event["plateValid"]:
        return {**event, "action": "UNREADABLE"}

    when = time_from_key(event["key"])
    process = enter if event["direction"] == "in" else leave
    result = process(event["plate"], when, event["key"])

    if result["action"] in ("ENTRY", "EXIT"):
        write_event(event["bucket"], event["key"], event["plate"], when, result)

    output = {**event, "eventTime": when.isoformat(), **result}
    print(json.dumps(output))
    return output
