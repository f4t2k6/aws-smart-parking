"""Pipeline v1: an S3 upload triggers this function, which calls the workers in order."""
import json
import os
from urllib.parse import unquote_plus

import boto3
from botocore.config import Config

STEPS = os.environ.get("STEPS", "plate-detect,read-text,process-entry-exit").split(",")

# Wait longer than the slowest worker (60 s) and never send the same call twice
lambda_client = boto3.client(
    "lambda", config=Config(read_timeout=70, retries={"total_max_attempts": 1})
)


def call(function_name, payload):
    response = lambda_client.invoke(FunctionName=function_name, Payload=json.dumps(payload))
    result = json.loads(response["Payload"].read())
    if "FunctionError" in response:  # StatusCode is 200 even when the worker fails
        raise RuntimeError(f"{function_name} failed: {result.get('errorMessage')}")
    return result


def lambda_handler(event, context):
    results = []
    for record in event["Records"]:
        data = {
            "bucket": record["s3"]["bucket"]["name"],
            "key": unquote_plus(record["s3"]["object"]["key"]),  # S3 URL-encodes keys
        }
        for step in STEPS:
            data = call(step, data)
        # No plate number in this log line
        print(json.dumps({"key": data["key"], "action": data["action"], "fee": data.get("fee")}))
        results.append(data)
    return results
