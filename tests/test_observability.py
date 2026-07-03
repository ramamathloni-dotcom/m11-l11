import pytest
import json
from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)

def test_request_id_header_is_set():
    response = client.get("/healthz")
    assert "x-request-id" in response.headers
    assert len(response.headers["x-request-id"]) > 0

def test_requests_total_counter_increments():
    client.get("/healthz")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert 'requests_total{path="/healthz",status="200"}' in response.text

def test_structured_log_matches_request_id(caplog):
    with caplog.at_level("INFO", logger="m11.api"):
        response = client.get("/healthz")
        
    req_id = response.headers["x-request-id"]
    
    log_found = False
    for record in caplog.records:
        if record.levelname == "INFO":
            log_payload = json.loads(record.message)
            if log_payload.get("request_id") == req_id:
                log_found = True
                assert log_payload["path"] == "/healthz"
                assert log_payload["status"] == 200
                break
    
    assert log_found
