import io
import json
import socket
import urllib.error

from fastapi.testclient import TestClient

from app import main
from conftest import (
    select_openai,
    create_project,
    create_requirement,
    install_openai_response,
    register,
    sample_generated_cases,
)


def requirement_for(client: TestClient, email: str):
    _, headers = register(client, email)
    project = create_project(client, headers)
    requirement = create_requirement(client, headers, project["id"])
    return headers, project, requirement


def test_valid_ai_response_uses_uploaded_requirement_and_persists_drafts(client, monkeypatch):
    headers, project, requirement = requirement_for(client, "ai-valid@example.test")
    document = client.post(
        f"/api/v1/projects/{project['id']}/requirements/upload",
        headers=headers,
        files={"file": ("recovery.md", b"A customer requests a recovery link and securely resets the account password.", "text/markdown")},
    )
    assert document.status_code == 201
    cases = sample_generated_cases()
    observed = install_openai_response(monkeypatch, {"test_cases": cases})

    generated = client.post(
        f"/api/v1/requirements/{document.json()['id']}/generate-test-cases", headers=headers
    )

    assert generated.status_code == 200, generated.text
    payload = observed["payload"]
    assert observed["url"] == "https://api.openai.com/v1/responses"
    assert observed["timeout"] == 45
    assert payload["text"]["format"]["strict"] is True
    assert "securely resets the account password" in payload["input"]
    assert "A valid reset link updates the password." in payload["input"] or "acceptance_criteria" in payload["input"]
    returned = generated.json()
    assert {case["category"] for case in returned} == {"Positive", "Negative", "Boundary", "Edge case"}
    assert all(case["status"] == "Draft" for case in returned)
    assert all(case["steps"] == cases[i]["steps"] for i, case in enumerate(returned))
    assert all({"title", "description", "preconditions", "steps", "expected_result", "category", "priority"} <= set(case) for case in returned)
    assert b"test-only-backend-key" not in generated.content
    saved = client.get(f"/api/v1/requirements/{document.json()['id']}/test-cases", headers=headers)
    assert saved.status_code == 200
    assert [case["id"] for case in saved.json()] == [case["id"] for case in returned]
    assert all(case["status"] == "Draft" for case in saved.json())
    rejected = client.patch(f"/api/v1/test-cases/{returned[0]['id']}", headers=headers, json={"status": "Rejected"})
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "Rejected"


def test_invalid_json_from_provider_is_rejected_without_saving_cases(client, monkeypatch):
    headers, _, requirement = requirement_for(client, "ai-bad-json@example.test")
    install_openai_response(monkeypatch, "not valid JSON")

    response = client.post(f"/api/v1/requirements/{requirement['id']}/generate-test-cases", headers=headers)

    assert response.status_code == 502
    assert client.get(f"/api/v1/requirements/{requirement['id']}/test-cases", headers=headers).json() == []


def test_incomplete_or_malformed_structured_response_is_rejected(client, monkeypatch):
    headers, _, requirement = requirement_for(client, "ai-incomplete@example.test")
    install_openai_response(monkeypatch, {"test_cases": [{"title": "Missing fields"}]})

    response = client.post(f"/api/v1/requirements/{requirement['id']}/generate-test-cases", headers=headers)

    assert response.status_code == 502
    assert client.get(f"/api/v1/requirements/{requirement['id']}/test-cases", headers=headers).json() == []


def test_response_must_cover_all_categories(client, monkeypatch):
    headers, _, requirement = requirement_for(client, "ai-categories@example.test")
    cases = sample_generated_cases()
    cases[-1]["category"] = "Positive"
    install_openai_response(monkeypatch, {"test_cases": cases})

    response = client.post(f"/api/v1/requirements/{requirement['id']}/generate-test-cases", headers=headers)

    assert response.status_code == 502
    assert client.get(f"/api/v1/requirements/{requirement['id']}/test-cases", headers=headers).json() == []


def test_incomplete_provider_response_is_rejected(client, monkeypatch):
    headers, _, requirement = requirement_for(client, "ai-provider-incomplete@example.test")
    install_openai_response(monkeypatch, {"test_cases": sample_generated_cases()}, status="incomplete")

    response = client.post(f"/api/v1/requirements/{requirement['id']}/generate-test-cases", headers=headers)

    assert response.status_code == 502


def test_missing_api_key_is_explicit_and_does_not_fallback(client, monkeypatch):
    headers, _, requirement = requirement_for(client, "ai-no-key@example.test")
    select_openai(monkeypatch)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    called = False

    def unexpected_request(*_args, **_kwargs):
        nonlocal called
        called = True
        raise AssertionError("Provider must not be called without an API key")

    monkeypatch.setattr(main.urllib.request, "urlopen", unexpected_request)
    response = client.post(f"/api/v1/requirements/{requirement['id']}/generate-test-cases", headers=headers)

    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.json()["detail"]
    assert not called
    assert client.get(f"/api/v1/requirements/{requirement['id']}/test-cases", headers=headers).json() == []


def test_rate_limit_and_provider_failure_are_reported(client, monkeypatch):
    headers, _, requirement = requirement_for(client, "ai-errors@example.test")

    def rate_limited(*_args, **_kwargs):
        raise urllib.error.HTTPError("https://api.openai.com/v1/responses", 429, "rate limited", {}, io.BytesIO())

    select_openai(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-backend-key")
    monkeypatch.setattr(main.urllib.request, "urlopen", rate_limited)
    limited = client.post(f"/api/v1/requirements/{requirement['id']}/generate-test-cases", headers=headers)
    assert limited.status_code == 429

    def provider_error(*_args, **_kwargs):
        raise urllib.error.HTTPError("https://api.openai.com/v1/responses", 500, "provider error", {}, io.BytesIO())

    monkeypatch.setattr(main.urllib.request, "urlopen", provider_error)
    failed = client.post(f"/api/v1/requirements/{requirement['id']}/generate-test-cases", headers=headers)
    assert failed.status_code == 502
    assert client.get(f"/api/v1/requirements/{requirement['id']}/test-cases", headers=headers).json() == []


def test_provider_timeout_is_reported(client, monkeypatch):
    headers, _, requirement = requirement_for(client, "ai-timeout@example.test")
    select_openai(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-backend-key")

    def timed_out(*_args, **_kwargs):
        raise socket.timeout("timed out")

    monkeypatch.setattr(main.urllib.request, "urlopen", timed_out)
    response = client.post(f"/api/v1/requirements/{requirement['id']}/generate-test-cases", headers=headers)

    assert response.status_code == 504
    assert client.get(f"/api/v1/requirements/{requirement['id']}/test-cases", headers=headers).json() == []


def test_user_cannot_trigger_generation_for_another_users_requirement(client, monkeypatch):
    headers_a, _, _ = requirement_for(client, "ai-owner-a@example.test")
    headers_b, _, requirement_b = requirement_for(client, "ai-owner-b@example.test")
    select_openai(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-backend-key")

    def unexpected_request(*_args, **_kwargs):
        raise AssertionError("Unauthorized requests must be rejected before contacting OpenAI")

    monkeypatch.setattr(main.urllib.request, "urlopen", unexpected_request)
    response = client.post(f"/api/v1/requirements/{requirement_b['id']}/generate-test-cases", headers=headers_a)

    assert response.status_code == 404
