import importlib.util
import io
import json
import os
from pathlib import Path

import pytest

os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
PATH = Path(__file__).resolve().parent.parent / "src/lambdas/pipeline_v1/app.py"
spec = importlib.util.spec_from_file_location("pipeline_v1", PATH)
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


class FakeLambda:
    """Each worker adds its name to the data; `failing` names the one that breaks."""

    def __init__(self, failing=None):
        self.failing = failing
        self.called = []

    def invoke(self, FunctionName, Payload):
        self.called.append(FunctionName)
        if FunctionName == self.failing:
            body, extra = {"errorMessage": "boom"}, {"FunctionError": "Unhandled"}
        else:
            body, extra = {**json.loads(Payload), FunctionName: "done", "action": "ENTRY"}, {}
        return {"StatusCode": 200, "Payload": io.BytesIO(json.dumps(body).encode()), **extra}


def s3_event(key):
    return {"Records": [{"s3": {"bucket": {"name": "my-bucket"}, "object": {"key": key}}}]}


def test_workers_run_in_order_and_share_data(monkeypatch):
    fake = FakeLambda()
    monkeypatch.setattr(pipeline, "lambda_client", fake)
    [result] = pipeline.lambda_handler(s3_event("raw-images/in/a.jpg"), None)
    assert fake.called == ["plate-detect", "read-text", "process-entry-exit"]
    assert all(result[name] == "done" for name in fake.called)


def test_key_is_url_decoded(monkeypatch):
    monkeypatch.setattr(pipeline, "lambda_client", FakeLambda())
    [result] = pipeline.lambda_handler(s3_event("raw-images/in/my+photo%281%29.jpg"), None)
    assert result["key"] == "raw-images/in/my photo(1).jpg"


def test_pipeline_stops_when_a_worker_fails(monkeypatch):
    fake = FakeLambda(failing="read-text")
    monkeypatch.setattr(pipeline, "lambda_client", fake)
    with pytest.raises(RuntimeError, match="read-text failed: boom"):
        pipeline.lambda_handler(s3_event("raw-images/in/a.jpg"), None)
    assert fake.called == ["plate-detect", "read-text"]
