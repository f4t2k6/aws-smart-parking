"""Run infra/parking_pipeline.asl.json on Step Functions Local. No AWS account is used.

Lambda and SQS answers come from mock.json. Start the emulator first, from the repo root:
  docker run --rm -p 8083:8083 -v "<repo>/tests/stepfunctions:/m" -e SFN_MOCK_CONFIG=/m/mock.json amazon/aws-stepfunctions-local
Then: uv run python tests/stepfunctions/run_local.py
"""

import json
import time
from pathlib import Path

import boto3

ASL = Path(__file__).parents[2] / "infra" / "parking_pipeline.asl.json"
LAMBDA = "arn:aws:lambda:us-east-1:123456789012:function:"
VALUES = {
    "PlateDetectArn": LAMBDA + "plate-detect",
    "ReadTextArn": LAMBDA + "read-text",
    "ProcessEntryExitArn": LAMBDA + "process-entry-exit",
    "DlqUrl": "https://sqs.us-east-1.amazonaws.com/123456789012/recognition-dlq",
}
# scenario: (final status, last working state, failed attempts)
EXPECTED = {
    "happy": ("SUCCEEDED", "ProcessEntryExit", 0),
    "unreadable": ("SUCCEEDED", "SendUnreadableToDLQ", 0),
    "crash": ("FAILED", "SendErrorToDLQ", 3),
    "recover": ("SUCCEEDED", "ProcessEntryExit", 2),
    "throttle": ("SUCCEEDED", "ProcessEntryExit", 1),
}

sfn = boto3.client(
    "stepfunctions", endpoint_url="http://127.0.0.1:8083", region_name="us-east-1",
    aws_access_key_id="x", aws_secret_access_key="x",
)
definition = ASL.read_text(encoding="utf-8")
for name, value in VALUES.items():
    definition = definition.replace("${" + name + "}", value)
# "pp" is the state machine name used in mock.json
machine = sfn.create_state_machine(
    name="pp", definition=definition, roleArn="arn:aws:iam::123456789012:role/LabRole"
)["stateMachineArn"]

photo = json.dumps({"bucket": "b", "key": "raw-images/in/2027/01/01/140000-x.jpg"})
runs = {
    case: sfn.start_execution(stateMachineArn=f"{machine}#{case}", input=photo)["executionArn"]
    for case in EXPECTED
}
passed = 0
for case, arn in runs.items():
    while (status := sfn.describe_execution(executionArn=arn)["status"]) == "RUNNING":
        time.sleep(1)
    events = sfn.get_execution_history(executionArn=arn, maxResults=200)["events"]
    states = [e["stateEnteredEventDetails"]["name"] for e in events if "stateEnteredEventDetails" in e]
    failures = sum(e["type"] == "TaskFailed" for e in events)
    last = [s for s in states if s != "PipelineFailed"][-1]
    ok = (status, last, failures) == EXPECTED[case]
    passed += ok
    print("PASS" if ok else "FAIL", case, status, f"failed_attempts={failures}", " > ".join(states))
print(f"{passed}/{len(EXPECTED)} passed")
