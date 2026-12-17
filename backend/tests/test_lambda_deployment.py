import json
from unittest.mock import Mock, patch
from urllib.parse import unquote

from app.entrypoints.lambda_api import handler
from app.integrations.aws_google_auth import workload_credentials
from app.workers import lambda_runner


def http_event(path):
    return {
        "version": "2.0", "routeKey": "$default", "rawPath": path, "rawQueryString": "",
        "headers": {"host": "example.lambda-url.ap-southeast-2.on.aws", "x-forwarded-proto": "https"},
        "requestContext": {"http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1", "protocol": "HTTP/1.1"}},
        "isBase64Encoded": False,
    }


def test_lambda_health_and_api_responses_cannot_be_cached():
    result = handler(http_event("/api/health"), Mock())
    assert result["statusCode"] == 200
    assert json.loads(result["body"])["status"] == "healthy"
    assert result["headers"]["cache-control"] == "private, no-store"
    assert result["headers"]["vercel-cdn-cache-control"] == "no-store"


def test_function_url_keeps_workspace_authentication(client):
    result = handler(http_event("/api/workspace/options"), Mock())
    assert result["statusCode"] == 401
    assert "Sign-in required" in result["body"]


def test_calendar_federation_uses_temporary_lambda_credentials(monkeypatch):
    monkeypatch.setenv("AWS_REGION", "ap-southeast-2")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "example-access")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "example-secret")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "example-session")
    request = Mock(side_effect=AssertionError("No metadata or external HTTP request expected"))
    credentials = workload_credentials("//iam.googleapis.com/projects/123/locations/global/workloadIdentityPools/test/providers/lambda")
    token = json.loads(unquote(credentials.retrieve_subject_token(request)))
    assert "sts.ap-southeast-2.amazonaws.com" in token["url"]
    assert any(header["key"].lower() == "x-amz-security-token" and header["value"] == "example-session" for header in token["headers"])
    request.assert_not_called()


def test_worker_stops_claiming_jobs_before_runtime_deadline(monkeypatch):
    monkeypatch.setattr(lambda_runner, "recover_stale_jobs", lambda: 0)
    monkeypatch.setattr(lambda_runner, "get_engine", Mock())
    monkeypatch.setattr(lambda_runner, "enqueue_due_jobs", lambda db, minutes: 0)
    claim = Mock()
    monkeypatch.setattr(lambda_runner, "claim_jobs", claim)
    with patch.object(lambda_runner, "Session"):
        result = lambda_runner.run_scheduled_batch(Mock(get_remaining_time_in_millis=lambda: 119_999))
    claim.assert_not_called()
    assert result["completed"] == 0


def test_worker_limits_batches_and_counts_provider_failures(monkeypatch):
    monkeypatch.setattr(lambda_runner, "recover_stale_jobs", lambda: 1)
    monkeypatch.setattr(lambda_runner, "get_engine", Mock())
    monkeypatch.setattr(lambda_runner, "enqueue_due_jobs", lambda db, minutes: 12)
    claim = Mock(return_value=["success", "failed", "success", "success"])
    monkeypatch.setattr(lambda_runner, "claim_jobs", claim)
    monkeypatch.setattr(lambda_runner, "execute_job", lambda task: task)
    with patch.object(lambda_runner, "Session"):
        result = lambda_runner.run_scheduled_batch(Mock(get_remaining_time_in_millis=lambda: 240_000))
    assert claim.call_count == 2
    assert result == {"queued": 12, "recovered": 1, "completed": 8, "failed": 2}
