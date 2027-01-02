import importlib.util
import io
import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

LAMBDAS = Path(__file__).parents[1] / "src" / "lambdas"
CODE = "correct-code"
KEY = "raw-images/in/2027/01/02/131935-72a45ecf.jpg"


def load(name, **env):
    """Every Lambda file is called app.py, so load each one under its own module name."""
    os.environ.update(AWS_DEFAULT_REGION="ap-south-1", ACCESS_CODE=CODE, BUCKET_NAME="bucket", **env)
    spec = importlib.util.spec_from_file_location(f"{name}_app", LAMBDAS / name / "app.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def app(monkeypatch):
    module = load("query_api", TABLE_NAME="t", GLUE_DATABASE="db", ATHENA_WORKGROUP="wg")
    for client in ("s3", "athena", "table"):
        monkeypatch.setattr(module, client, MagicMock())
    return module


def call(app, route, code=CODE, **query):
    event = {"routeKey": route, "headers": {"x-access-code": code}, "queryStringParameters": query or None}
    answer = app.lambda_handler(event, None)
    return answer["statusCode"], json.loads(answer["body"])


@pytest.mark.parametrize("route", ["GET /result", "GET /sessions", "GET /stats"])
@pytest.mark.parametrize("code", ["", "wrong", "sai-mã"])
def test_wrong_code_reads_nothing(app, route, code):
    assert call(app, route, code)[0] == 401
    assert not (app.s3.mock_calls or app.athena.mock_calls or app.table.mock_calls)


def test_missing_header(app):
    assert app.lambda_handler({"routeKey": "GET /sessions"}, None)["statusCode"] == 401


def test_upload_url_needs_the_code():
    upload = load("get_upload_url")
    event = {"body": '{"direction": "in"}', "headers": {}}
    assert upload.lambda_handler(event, None)["statusCode"] == 401
    event["headers"]["x-access-code"] = CODE
    os.environ.update(AWS_ACCESS_KEY_ID="x", AWS_SECRET_ACCESS_KEY="x")
    answer = upload.lambda_handler(event, None)
    assert answer["statusCode"] == 200
    assert json.loads(answer["body"])["key"].startswith("raw-images/in/")


def test_result_pending(app):
    app.s3.get_object.side_effect = ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
    assert call(app, "GET /result", key=KEY) == (200, {"action": "PENDING"})


def test_result_other_error_is_not_hidden(app):
    app.s3.get_object.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "GetObject")
    with pytest.raises(ClientError):
        call(app, "GET /result", key=KEY)


def test_result_returns_only_public_fields(app):
    saved = {"action": "EXIT", "plate": "59X112345", "fee": 5000, "rawText": ["x"], "bucket": "b"}
    app.s3.get_object.return_value = {"Body": io.BytesIO(json.dumps(saved).encode())}
    status, body = call(app, "GET /result", key=KEY)
    assert status == 200 and body["fee"] == 5000 and "rawText" not in body and "bucket" not in body
    assert app.s3.get_object.call_args.kwargs["Key"] == f"results/{KEY}.json"


@pytest.mark.parametrize("key", ["", "events/dt=2027-01-02/a.json", "raw-images/in/../../x.jpg", KEY + "/x"])
def test_result_rejects_other_keys(app, key):
    assert call(app, "GET /result", key=key)[0] == 400
    assert not app.s3.mock_calls


def test_sessions_masked_newest_first_all_pages(app):
    app.table.scan.side_effect = [
        {"Items": [{"plate": "59X112345", "entryTime": "2027-01-01T08:00:00+07:00", "status": "CLOSED",
                    "fee": Decimal(5000), "entryImage": "secret"}], "LastEvaluatedKey": {"plate": "x"}},
        {"Items": [{"plate": "50AC23456", "entryTime": "2027-01-02T08:00:00+07:00", "status": "OPEN"}]},
    ]
    status, body = call(app, "GET /sessions")
    assert status == 200
    assert [item["plate"] for item in body["items"]] == ["50AC23***", "59X112***"]
    assert body["items"][1]["fee"] == 5000 and "entryImage" not in body["items"][1]


def athena_answer(app, state, rows=()):
    app.athena.start_query_execution.return_value = {"QueryExecutionId": "q"}
    app.athena.get_query_execution.return_value = {"QueryExecution": {"Status": {"State": state}}}
    header = ("hour", "entries", "exits", "revenue")
    app.athena.get_query_results.return_value = {
        "ResultSet": {"Rows": [{"Data": [{"VarCharValue": v} for v in row]} for row in (header, *rows)]}
    }


def test_stats(app):
    athena_answer(app, "SUCCEEDED", [("8", "3", "0", "0"), ("13", "1", "2", "14000")])
    app.table.scan.return_value = {"Items": [{}, {}]}
    status, body = call(app, "GET /stats", date="2027-01-02")
    assert status == 200
    assert (body["inside"], body["entries"], body["exits"], body["revenue"]) == (2, 4, 2, 14000)
    assert body["hours"][1] == {"hour": 13, "entries": 1, "exits": 2}
    assert app.athena.start_query_execution.call_args.kwargs["ExecutionParameters"] == ["'2027-01-02'"]


def test_stats_without_athena(app, monkeypatch):
    monkeypatch.setattr(app, "WORKGROUP", "")
    events = [
        {"hour": 13, "eventType": "ENTRY", "fee": None},
        {"hour": 13, "eventType": "EXIT", "fee": 5000},
        {"hour": 8, "eventType": "EXIT", "fee": 9000},
    ]
    app.s3.get_paginator.return_value.paginate.return_value = [
        {"Contents": [{"Key": "0"}, {"Key": "1"}]}, {"Contents": [{"Key": "2"}]}]
    app.s3.get_object.side_effect = lambda Bucket, Key: {"Body": io.BytesIO(json.dumps(events[int(Key)]).encode())}
    app.table.scan.return_value = {"Items": []}
    status, body = call(app, "GET /stats", date="2027-01-02")
    assert status == 200 and (body["entries"], body["exits"], body["revenue"]) == (1, 2, 14000)
    assert [row["hour"] for row in body["hours"]] == [8, 13]
    assert not app.athena.mock_calls


def test_stats_day_without_events(app):
    athena_answer(app, "SUCCEEDED")
    app.table.scan.return_value = {"Items": []}
    assert call(app, "GET /stats", date="2027-01-03")[1]["hours"] == []


@pytest.mark.parametrize("day", ["", "02/01/2027", "2027-13-01", "2027-01-02' OR '1'='1"])
def test_stats_rejects_bad_date(app, day):
    assert call(app, "GET /stats", date=day)[0] == 400
    assert not app.athena.mock_calls


def test_stats_query_failure_is_an_error(app):
    athena_answer(app, "FAILED")
    with pytest.raises(RuntimeError):
        call(app, "GET /stats", date="2027-01-02")
