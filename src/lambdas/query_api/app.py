"""Read-only API for the web page: one photo result, the session list, daily statistics."""
import hmac
import json
import os
import re
import time
from datetime import date

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

ACCESS_CODE = os.environ["ACCESS_CODE"]
BUCKET = os.environ["BUCKET_NAME"]
DATABASE = os.environ["GLUE_DATABASE"]
WORKGROUP = os.environ["ATHENA_WORKGROUP"]  # empty: count the event files without Athena
MAX_SESSIONS = 50
ATHENA_WAIT_SECONDS = 20

PHOTO_KEY = re.compile(r"raw-images/(in|out)/\d{4}/\d{2}/\d{2}/[\w-]+\.(jpg|png)")
RESULT_FIELDS = ("action", "plate", "entryTime", "eventTime", "durationMinutes", "fee")
SESSION_FIELDS = ("plate", "entryTime", "exitTime", "durationMinutes", "fee", "status")
STATS_SQL = """
SELECT hour,
       count_if(eventtype = 'ENTRY') AS entries,
       count_if(eventtype = 'EXIT') AS exits,
       coalesce(sum(fee), 0) AS revenue
FROM events
WHERE dt = ?
GROUP BY hour
ORDER BY hour
"""

s3 = boto3.client("s3")
athena = boto3.client("athena")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def _response(status, body):
    # DynamoDB returns numbers as Decimal, which json cannot write by itself
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=int),
    }


def has_access(event):
    sent = (event.get("headers") or {}).get("x-access-code", "")
    return hmac.compare_digest(sent.encode(), ACCESS_CODE.encode())


def scan(**options):
    """Read the whole table. Fine for a small parking lot, not for a very large one."""
    while True:
        page = table.scan(**options)
        yield from page["Items"]
        if "LastEvaluatedKey" not in page:
            return
        options["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def get_result(query):
    """The state machine writes results/<photo key>.json when it finishes."""
    key = query.get("key", "")
    if not PHOTO_KEY.fullmatch(key):
        return _response(400, {"error": "key is not a photo key"})
    try:
        body = s3.get_object(Bucket=BUCKET, Key=f"results/{key}.json")["Body"].read()
    except ClientError as error:
        if error.response["Error"]["Code"] == "NoSuchKey":
            return _response(200, {"action": "PENDING"})
        raise
    result = json.loads(body)
    return _response(200, {name: result.get(name) for name in RESULT_FIELDS})


def get_sessions(query):
    newest = sorted(scan(), key=lambda item: item["entryTime"], reverse=True)[:MAX_SESSIONS]
    items = []
    for session in newest:
        item = {name: session.get(name) for name in SESSION_FIELDS}
        item["plate"] = item["plate"][:-3] + "***"
        items.append(item)
    return _response(200, {"items": items})


def run_athena(sql, parameters):
    """Start the query, wait for it, return the rows without the header."""
    query_id = athena.start_query_execution(
        QueryString=sql,
        ExecutionParameters=parameters,
        QueryExecutionContext={"Database": DATABASE},
        WorkGroup=WORKGROUP,
    )["QueryExecutionId"]

    deadline = time.time() + ATHENA_WAIT_SECONDS
    while True:
        status = athena.get_query_execution(QueryExecutionId=query_id)["QueryExecution"]["Status"]
        if status["State"] == "SUCCEEDED":
            break
        if status["State"] in ("FAILED", "CANCELLED") or time.time() > deadline:
            raise RuntimeError(f"Athena query {query_id}: {status}")
        time.sleep(0.3)

    rows = athena.get_query_results(QueryExecutionId=query_id)["ResultSet"]["Rows"]
    return [[cell.get("VarCharValue") for cell in row["Data"]] for row in rows[1:]]


def count_event_files(day):
    """Same rows as STATS_SQL. One request per file, so only for days with few vehicles."""
    hours = {}
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=f"events/dt={day}/")
    for page in pages:
        for file in page.get("Contents", []):
            event = json.loads(s3.get_object(Bucket=BUCKET, Key=file["Key"])["Body"].read())
            row = hours.setdefault(event["hour"], [event["hour"], 0, 0, 0])
            row[1 if event["eventType"] == "ENTRY" else 2] += 1
            row[3] += event["fee"] or 0
    return [hours[hour] for hour in sorted(hours)]


def get_stats(query):
    try:
        day = date.fromisoformat(query.get("date", "")).isoformat()
    except ValueError:
        return _response(400, {"error": "date must be YYYY-MM-DD"})

    rows = run_athena(STATS_SQL, [f"'{day}'"]) if WORKGROUP else count_event_files(day)
    hours, revenue = [], 0
    for hour, entries, exits, fees in rows:
        hours.append({"hour": int(hour), "entries": int(entries), "exits": int(exits)})
        revenue += int(fees)
    return _response(200, {
        "inside": sum(1 for _ in scan(FilterExpression=Attr("status").eq("OPEN"))),
        "entries": sum(row["entries"] for row in hours),
        "exits": sum(row["exits"] for row in hours),
        "revenue": revenue,
        "hours": hours,
    })


ROUTES = {
    "GET /result": get_result,
    "GET /sessions": get_sessions,
    "GET /stats": get_stats,
}


def lambda_handler(event, context):
    if not has_access(event):
        return _response(401, {"error": "Wrong or missing access code"})
    return ROUTES[event["routeKey"]](event.get("queryStringParameters") or {})
